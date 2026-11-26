"""Planer tras: przeszukuje planszę prawdziwą fizyką gracza.

Moduł nie zgaduje, czy skok „powinien się udać”. Każdy manewr (bieg, skok,
zejście z półki, drabina, sprężyna, ruchoma platforma) jest odgrywany tymi
samymi metodami, których używa gra, a wynik staje się węzłem grafu. Dzięki temu
plan przejścia jest zapisem wejść, który można odtworzyć w pełnej sesji gry.

Wynik analizy odpowiada na cztery pytania projektowe:

* czy meta jest osiągalna bez utraty serca,
* które skarby są w zasięgu gracza,
* czy istnieje miejsce, z którego nie da się już dojść do mety,
* ile trwa sprawne przejście (porównanie z limitem złotego medalu).
"""

from __future__ import annotations

import heapq
import math
from dataclasses import dataclass, field

import pygame

import game_session
import player
from game_loop import STEP_SECONDS as STEP
from levels import TILE
from tuning import JUMP_VEL, SPRING_VEL

NEUTRAL = (0, 0, False, False)
UP, DOWN = 1, -1
ROLLOUT_LIMIT = 620
MOVING_PHASE_STEP = 60
MOVING_PHASES = 8
MOVING_NEAR_PX = 9 * TILE


class _Quiet:
    """Zastępuje dźwięk i efekty, które nie wpływają na fizykę."""

    def __getattr__(self, name):
        return lambda *args, **kwargs: None


@dataclass
class Outcome:
    kind: str                      # rest | spring | dead | timeout
    key: tuple | None
    snapshot: tuple | None
    frames: int
    log: list
    touched: set
    goal_at: int | None            # liczba klatek do dotknięcia mety


@dataclass
class Node:
    key: tuple
    snapshot: tuple
    cost: int
    parent: tuple | None = None
    log: list = field(default_factory=list)
    pos: tuple = (0, 0)
    closed: bool = False


@dataclass
class Report:
    goal_frames: int | None
    goal_log: list | None
    nodes: dict
    touched: set
    targets: dict
    softlocks: list
    rollouts: int

    @property
    def missing(self) -> list:
        return sorted(
            (name for name in self.targets if name not in self.touched),
            key=lambda name: (name[0], self.targets[name].x, self.targets[name].y),
        )


class Lab:
    def __init__(self, app, index: int, *, speed: float = 1.0, jump: float = 1.0):
        app.test_level = index
        self.app = app
        self.index = index
        self.speed_factor = speed
        self.jump_factor = jump
        self.game = game = game_session.GameSession(app, index)
        self.world = world = game.world
        world.enemies.clear()
        game.sounds = _Quiet()
        for name in ("particle_burst", "dust_puff", "spawn_ring", "add_message", "shake"):
            setattr(game, name, lambda *args, **kwargs: None)
        self.hit_boxes: set = set()
        game.hit_coin_box = self._hit_box
        game.jump_velocity = JUMP_VEL * jump
        self.player = game.player
        self.t0 = game.scene_started_at
        self.frame = 0
        self.dead = False
        self.sprung: int | None = None
        self.goal = False
        self.touched: set = set()

        self.targets: dict[tuple, pygame.Rect] = {}
        self._cells: dict[tuple[int, int], list] = {}
        for i, item in enumerate(world.pickups):
            self._register((item.kind, i), item.rect)
        for i, chest in enumerate(world.chests):
            self._register(("chest", i), chest.rect)
        for i, cp in enumerate(world.checkpoints):
            self._register(("checkpoint", i), cp.rect)
        for i, shop in enumerate(world.shops):
            self._register(("shop", i), shop.rect)
        self._box_names = {id(box): ("box", i) for i, box in enumerate(world.coin_boxes)}
        for i, box in enumerate(world.coin_boxes):
            self.targets[("box", i)] = box.rect

        self.ladder_cells = {(r.centerx // TILE, r.y // TILE) for r in world.ladders}
        self.has_moving = bool(world.moving)

    # ------------------------------------------------------------------ state
    def _register(self, name, rect):
        self.targets[name] = rect
        for cx in range(rect.left // TILE, (rect.right - 1) // TILE + 1):
            for cy in range(rect.top // TILE, (rect.bottom - 1) // TILE + 1):
                self._cells.setdefault((cx, cy), []).append((rect, name))

    def _hit_box(self, box):
        self.touched.add(self._box_names[id(box)])

    def snapshot(self):
        p = self.player
        state = dict(p.__dict__)
        state["rect"], state["pos"], state["vel"] = p.rect.copy(), p.pos.copy(), p.vel.copy()
        moving = [(m.t, m.rect.copy(), m.prev.copy()) for m in self.world.moving]
        return self.frame, state, moving

    def restore(self, snap):
        self.frame, state, moving = snap
        p = self.player
        p.__dict__.update(state)
        p.rect, p.pos, p.vel = state["rect"].copy(), state["pos"].copy(), state["vel"].copy()
        for m, (t, rect, prev) in zip(self.world.moving, moving):
            m.t, m.rect, m.prev = t, rect.copy(), prev.copy()
        self.dead = False
        self.sprung = None
        self.goal = False

    def step(self, inp):
        ax, vdir, hold, press = inp
        game, world, p = self.game, self.world, self.player
        self.frame += 1
        now = self.t0 + round(self.frame * STEP * 1000)
        game.step_time = now
        saved_speed = player.MOVE_SPEED
        player.MOVE_SPEED = saved_speed * self.speed_factor
        try:
            for mp in world.moving:
                mp.update(STEP)
            before_bottom = p.rect.bottom
            game.reset_frame_inputs()
            game.pad_axis_x = float(ax)
            game.pad_hat_y = vdir
            game.pad_jump_held = bool(hold)
            if press:
                game.jump_pressed = True
                game.space_pressed = True
            p.update(game, STEP, now)
        finally:
            player.MOVE_SPEED = saved_speed
            game.step_time = None

        self.sprung = None
        rect = p.rect
        for i, spring in enumerate(world.springs):
            if (rect.right > spring.left and rect.left < spring.right
                    and before_bottom <= spring.top + 4 and rect.bottom >= spring.top
                    and p.vel.y >= 0):
                rect.bottom = spring.top
                p.sync_pos_from_rect()
                p.vel.y = SPRING_VEL * self.jump_factor
                p.grounded = False
                self.sprung = i
        if rect.top > world.world_h + 80 or any(rect.colliderect(r) for r in world.lava):
            self.dead = True
            return
        for cx in range(rect.left // TILE, (rect.right - 1) // TILE + 1):
            for cy in range(rect.top // TILE, (rect.bottom - 1) // TILE + 1):
                for target, name in self._cells.get((cx, cy), ()):
                    if rect.colliderect(target):
                        self.touched.add(name)
        if world.flag:
            fx, fb = world.flag
            if math.hypot(rect.centerx - fx, rect.centery - (fb - 40)) < 72:
                self.goal = True

    # -------------------------------------------------------------- geometry
    def moving_under(self):
        rect = self.player.rect
        for i, m in enumerate(self.world.moving):
            if abs(rect.bottom - m.rect.top) <= 3 and rect.right > m.rect.left and rect.left < m.rect.right:
                return i
        return None

    def on_one_way(self) -> bool:
        rect = self.player.rect
        return any(
            rect.right > s.left + 2 and rect.left < s.right - 2 and abs(rect.bottom - s.top) <= 5
            for s in self.world.one_way_near(rect, 5)
        )

    def ladder_segment(self):
        """Zwróć (kolumna, górny wiersz, dolny wiersz) dotykanej drabiny."""
        rect = self.player.rect
        for ladder in self.world.ladders:
            if rect.colliderect(ladder):
                col, row = ladder.centerx // TILE, ladder.y // TILE
                top = bottom = row
                while (col, top - 1) in self.ladder_cells:
                    top -= 1
                while (col, bottom + 1) in self.ladder_cells:
                    bottom += 1
                return col, top, bottom
        return None

    def rest_key(self):
        p = self.player
        if p.on_ladder:
            segment = self.ladder_segment()
            if segment:
                return ("l", segment[0], segment[1])
        moving = self.moving_under()
        if moving is not None:
            return ("m", moving)
        return ("s", p.rect.bottom, p.rect.centerx // TILE)

    def near_moving(self) -> bool:
        x = self.player.rect.centerx
        return any(abs(m.base.x - x) <= MOVING_NEAR_PX for m in self.world.moving)

    def near_ladder(self) -> bool:
        col = self.player.rect.centerx // TILE
        return any(abs(c - col) <= 6 for c, _ in self.ladder_cells)

    # --------------------------------------------------------------- rollout
    def run(self, snap, plan, wait: int = 0) -> Outcome:
        self.restore(snap)
        self.touched = set()
        start = self.frame
        log = []
        goal_at = None
        p = self.player
        for _ in range(wait):
            log.append(NEUTRAL)
            self.step(NEUTRAL)
            if self.dead:
                return Outcome("dead", None, None, self.frame - start, log, set(), None)
        gen = plan(self)
        done = False
        still = 0
        while self.frame - start < ROLLOUT_LIMIT + wait:
            inp = NEUTRAL
            if not done:
                try:
                    inp = next(gen)
                except StopIteration:
                    done = True
            log.append(inp)
            self.step(inp)
            if self.dead:
                return Outcome("dead", None, None, self.frame - start, log, set(), None)
            if self.goal and goal_at is None:
                goal_at = self.frame - start
                return Outcome("rest", None, None, goal_at, log, set(self.touched), goal_at)
            if self.sprung is not None:
                return Outcome("spring", ("j", self.sprung), self.snapshot(),
                               self.frame - start, log, set(self.touched), goal_at)
            if done:
                resting = (p.grounded and abs(p.vel.x) < 1) or (p.on_ladder and p.vel.length_squared() < 1)
                still = still + 1 if resting else 0
                if still >= 3:
                    return Outcome("rest", self.rest_key(), self.snapshot(),
                                   self.frame - start, log, set(self.touched), goal_at)
        return Outcome("timeout", None, None, self.frame - start, log, set(), goal_at)

    # -------------------------------------------------------------- manoeuvres
    def plans(self, key):
        """Lista (nazwa, funkcja-generator) możliwa z danego węzła."""
        kind = key[0]
        plans = []
        ladder_near = self.near_ladder()
        if kind == "j":
            for d in (-1, 1):
                plans.append((f"fly{d}", _flight([(999, d)])))
                for frames in (15, 30, 50, 75, 110):
                    plans.append((f"fly{d}/{frames}", _flight([(frames, d), (999, 0)])))
                for frames in (40, 80):
                    plans.append((f"fly0/{frames}>{d}", _flight([(frames, 0), (999, d)])))
                if ladder_near:
                    plans.append((f"flygrab{d}", _flight([(999, d)], grab=True)))
            plans.append(("fly0", _flight([(999, 0)])))
            return plans

        segment = self.ladder_segment()
        if segment is not None:
            col, top, bottom = segment
            targets = [None]
            for k in range(top + 1, bottom + 2):
                targets.extend((k * TILE - 4, k * TILE - 22))
            for target in targets:
                for d in (-1, 1):
                    plans.append((f"lad{target}step{d}", _ladder(target, "step", d)))
                    plans.append((f"lad{target}jump{d}", _ladder(target, "jump", d)))
            plans.append(("ladbottom", _ladder((bottom + 1) * TILE, "stay", 0)))
        if kind == "l":
            return plans

        for d in (-1, 1):
            plans.append((f"walk{d}", _walk(d)))
            plans.append((f"off{d}hold", _walk_off(d, d)))
            plans.append((f"off{d}back", _walk_off(d, -d)))
            plans.append((f"off{d}drop", _walk_off(d, 0)))
            steers = (
                [(999, d)],
                [(12, d), (999, 0)],
                [(30, d), (999, 0)],
                [(55, d), (999, 0)],
                [(25, 0), (999, d)],
                [(50, 0), (999, d)],
                [(28, d), (999, -d)],
                [(55, d), (999, -d)],
            )
            for i, steer in enumerate(steers):
                plans.append((f"jump{d}s{i}", _jump(steer, 999)))
            plans.append((f"hop{d}", _jump([(999, d)], 22)))
            plans.append((f"hop{d}s", _jump([(30, d), (999, 0)], 22)))
            for i, steer in enumerate(([(999, d)], [(40, d), (999, 0)], [(70, d), (999, 0)])):
                plans.append((f"edge{d}s{i}", _edge_jump(d, steer, 999)))
            plans.append((f"edge{d}hop", _edge_jump(d, [(999, d)], 22)))
            if ladder_near:
                plans.append((f"grab{d}", _jump([(999, d)], 999, grab=True)))
                plans.append((f"grab{d}s", _jump([(30, d), (999, 0)], 999, grab=True)))
        plans.append(("jump0", _jump([(999, 0)], 999)))
        if ladder_near:
            plans.append(("grab0", _jump([(999, 0)], 999, grab=True)))
        if kind == "m" or self.on_one_way():
            for d in (-1, 0, 1):
                plans.append((f"drop{d}", _drop(d)))
        return plans

    # ---------------------------------------------------------------- search
    def explore(self, *, stop_at_goal: bool = False, max_nodes: int = 4000) -> Report:
        # A reachability test needs one playable route. Full exploration
        # still processes states in order of elapsed time.
        flag = self.world.flag if stop_at_goal else None
        run_step = max(1.0, player.MOVE_SPEED * self.speed_factor * STEP)

        def priority(cost, pos):
            if flag is None:
                return cost
            x, y = pos
            return cost + 1.3 * abs(flag[0] - x) / run_step + abs(flag[1] - y) / 6

        self.restore(self.snapshot())
        first = self.run(self.snapshot(), lambda lab: iter(()))
        if first.kind != "rest":
            return Report(None, None, {}, set(), dict(self.targets), [], 1)
        root = Node(first.key, first.snapshot, first.frames, None, first.log,
                    first.snapshot[1]["rect"].midbottom)
        nodes = {root.key: root}
        heap = [(priority(root.cost, root.pos), 0, root.cost, root.key)]
        counter = 1
        touched = set(first.touched)
        edges: dict[tuple, set] = {}
        goal_nodes: set = set()
        best_goal = None
        rollouts = 1
        while heap and len(nodes) < max_nodes and (not stop_at_goal or best_goal is None):
            _, _, cost, key = heapq.heappop(heap)
            node = nodes[key]
            if node.closed or cost > node.cost:
                continue
            node.closed = True
            self.restore(node.snapshot)
            waits = [0]
            if self.has_moving and (key[0] == "m" or self.near_moving()):
                waits = [i * MOVING_PHASE_STEP for i in range(MOVING_PHASES)]
            plans = self.plans(key)
            for wait in waits:
                for name, plan in plans:
                    out = self.run(node.snapshot, plan, wait)
                    rollouts += 1
                    if out.kind in ("dead", "timeout"):
                        continue
                    touched |= out.touched
                    if out.goal_at is not None:
                        goal_nodes.add(key)
                        total = node.cost + out.goal_at
                        if best_goal is None or total < best_goal[0]:
                            best_goal = (total, key, out.log)
                        continue
                    edges.setdefault(key, set()).add(out.key)
                    total = node.cost + out.frames
                    known = nodes.get(out.key)
                    if known is None or (not known.closed and total < known.cost):
                        pos = out.snapshot[1]["rect"].midbottom
                        nodes[out.key] = Node(out.key, out.snapshot, total, key, out.log, pos)
                        heapq.heappush(heap, (priority(total, pos), counter, total, out.key))
                        counter += 1

        goal_log = None
        goal_frames = None
        if best_goal is not None:
            goal_frames, key, tail = best_goal
            chain = []
            while key is not None:
                chain.append(nodes[key].log)
                key = nodes[key].parent
            goal_log = [inp for part in reversed(chain) for inp in part] + list(tail)

        softlocks = []
        if goal_nodes and not stop_at_goal:
            reverse: dict[tuple, set] = {}
            for src, dsts in edges.items():
                for dst in dsts:
                    reverse.setdefault(dst, set()).add(src)
            alive = set(goal_nodes)
            stack = list(goal_nodes)
            while stack:
                for src in reverse.get(stack.pop(), ()):
                    if src not in alive:
                        alive.add(src)
                        stack.append(src)
            softlocks = sorted(
                (nodes[k].pos, k) for k in nodes if k not in alive and nodes[k].closed
            )
        return Report(goal_frames, goal_log, nodes, touched, dict(self.targets), softlocks, rollouts)


# ------------------------------------------------------------------ plan parts
def _direction(steer, i):
    for frames, d in steer:
        if i < frames:
            return d
        i -= frames
    return steer[-1][1]


def _airborne(lab, steer, hold, grab, start=0):
    p = lab.player
    i = start
    while True:
        if p.on_ladder or (p.grounded and i > start + 1):
            return
        yield (_direction(steer, i), UP if grab else 0, i < hold, False)
        i += 1


def _jump(steer, hold, grab=False):
    def plan(lab):
        yield (_direction(steer, 0), UP if grab else 0, True, True)
        yield from _airborne(lab, steer, hold, grab, 1)
    return plan


def _edge_jump(d, steer, hold):
    def plan(lab):
        p = lab.player
        n = 0
        while p.grounded and n < 220:
            yield (d, 0, False, False)
            n += 1
            if n > 12 and abs(p.vel.x) < 1:
                return
        if p.grounded or p.on_ladder:
            return
        yield (_direction(steer, 0), 0, True, True)
        yield from _airborne(lab, steer, hold, False, 1)
    return plan


def _walk(d):
    def plan(lab):
        p = lab.player
        target = (p.rect.centerx // TILE + d) * TILE + TILE // 2
        n = 0
        while (target - p.rect.centerx) * d > 16 and n < 70:
            yield (d, 0, False, False)
            n += 1
            if n > 12 and abs(p.vel.x) < 1:
                return
    return plan


def _walk_off(d, air):
    def plan(lab):
        p = lab.player
        n = 0
        while p.grounded and n < 34:
            yield (d, 0, False, False)
            n += 1
        if p.grounded:
            return
        i = 0
        while not p.grounded and not p.on_ladder and i < ROLLOUT_LIMIT:
            yield (air, 0, False, False)
            i += 1
    return plan


def _drop(d):
    def plan(lab):
        p = lab.player
        yield (0, DOWN, False, True)
        i = 0
        while not p.grounded and i < ROLLOUT_LIMIT:
            yield (d, 0, False, False)
            i += 1
    return plan


def _flight(steer, grab=False):
    def plan(lab):
        yield from _airborne(lab, steer, 999, grab, 0)
    return plan


def _ladder(target, exit_kind, d):
    def plan(lab):
        p = lab.player
        n = 0
        if not p.on_ladder:
            yield (0, UP, False, False)
            n += 1
        if target is None:
            while p.on_ladder and n < 420:
                yield (0, UP, False, False)
                n += 1
                if exit_kind == "jump" and p.rect.bottom <= lab.ladder_top_px() + 14:
                    break
        else:
            stuck = 0
            while p.on_ladder and abs(p.rect.bottom - target) > 2 and n < 420:
                before = p.rect.bottom
                yield (0, UP if p.rect.bottom > target else DOWN, False, False)
                n += 1
                stuck = stuck + 1 if p.rect.bottom == before else 0
                if stuck > 6:
                    break
        if exit_kind == "stay":
            return
        if exit_kind == "jump":
            if not p.on_ladder:
                return
            yield (d, 0, True, True)
            yield from _airborne(lab, [(999, d)], 999, False, 1)
            return
        i = 0
        hold_up = UP if target is None else 0
        while (p.on_ladder or not p.grounded) and i < 200:
            yield (d, hold_up if (p.on_ladder or i < 60) else 0, False, False)
            i += 1
    return plan


def _ladder_top_px(self):
    segment = self.ladder_segment()
    return segment[1] * TILE if segment else -10 ** 6


Lab.ladder_top_px = _ladder_top_px


# ---------------------------------------------------------------------- replay
def replay(app, index: int, log, *, speed: float = 1.0, jump: float = 1.0):
    """Odtwórz zapis wejść w pełnej sesji gry. Zwraca (sesja, liczba klatek)."""
    app.test_level = index
    game = game_session.GameSession(app, index)
    game.world.enemies.clear()
    game.jump_velocity = JUMP_VEL * jump
    saved_speed, saved_spring = player.MOVE_SPEED, game_session.SPRING_VEL
    player.MOVE_SPEED, game_session.SPRING_VEL = saved_speed * speed, saved_spring * jump
    frames = 0
    try:
        for frames, (ax, vdir, hold, press) in enumerate(log, 1):
            game.reset_frame_inputs()
            game.pad_axis_x = float(ax)
            game.pad_hat_y = vdir
            game.pad_jump_held = bool(hold)
            if press:
                game.jump_pressed = True
                game.space_pressed = True
            game.update(STEP, game.scene_started_at + round(frames * STEP * 1000))
            if game.level_done or game.dead:
                break
    finally:
        player.MOVE_SPEED, game_session.SPRING_VEL = saved_speed, saved_spring
    return game, frames
