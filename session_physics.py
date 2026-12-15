# -*- coding: utf-8 -*-
"""Ruch i kolizje w sesji gry (mixin klasy GameSession)."""

from __future__ import annotations

import pygame

from enemies import Enemy
from gamemath import clamp
from player import Player
from tuning import CORNER_NUDGE_PX, LEDGE_SNAP_PX


class GameSessionPhysicsMixin:
    """Ruch i kolizje gracza oraz przeciwników z terenem.

    Część klasy GameSession (game_session.py) — metody operują na jej stanie.
    """

    # ---- kolizje ----
    def _player_fits(self, rect: pygame.Rect) -> bool:
        """Czy prostokąt gracza mieści się w świecie bez wchodzenia w bryły."""
        if rect.left < 0 or rect.right > self.world.world_w:
            return False
        return not any(
            rect.colliderect(solid) for solid, _tag, _obj in self.world.solid_near(rect)
        )

    def _snap_onto_ledge(self, p: Player) -> bool:
        """Wciągnij gracza na półkę, o której krawędź zahaczył stopami.

        Bez tego skok krótszy o kilka pikseli kończył się zatrzymaniem na
        ścianie i ześlizgnięciem, choć postać wyraźnie „doleciała”.
        """
        hits = [
            solid for solid, _tag, _obj in self.world.solid_near(p.rect)
            if p.rect.colliderect(solid)
        ]
        if not hits:
            return False
        ledge_top = min(solid.top for solid in hits)
        if not 0 < p.rect.bottom - ledge_top <= LEDGE_SNAP_PX:
            return False
        lifted = p.rect.copy()
        lifted.bottom = ledge_top
        if not self._player_fits(lifted):
            return False
        p.rect.bottom = ledge_top
        p.pos.y = float(p.rect.y)
        return True

    def _nudge_around_corner(self, p: Player, solid: pygame.Rect) -> bool:
        """Przesuń gracza w bok, gdy w locie w górę zawadził głową o róg."""
        if 0 < p.rect.right - solid.left <= CORNER_NUDGE_PX:
            target_x = solid.left - p.rect.width
        elif 0 < solid.right - p.rect.left <= CORNER_NUDGE_PX:
            target_x = solid.right
        else:
            return False
        moved = p.rect.copy()
        moved.x = target_x
        if not self._player_fits(moved):
            return False
        p.rect.x = target_x
        p.pos.x = float(target_x)
        return True

    def _carry_player(self, player: Player):
        for platform in self.world.moving:
            previous = platform.prev
            if (abs(player.rect.bottom - previous.top) > 2
                    or player.rect.right <= previous.left or player.rect.left >= previous.right):
                continue
            dx = platform.rect.x - previous.x
            dy = platform.rect.y - previous.y
            if dx:
                self._move_player_x(player, dx, allow_ledge_snap=False)
            if dy:
                carried = player.rect.move(0, dy)
                if self._player_fits(carried):
                    player.pos.y += dy
                    player.rect.y = carried.y
            break

    def _move_player_x(self, player: Player, dx: float, *, allow_ledge_snap: bool):
        previous_x = player.rect.x
        player.pos.x = clamp(player.pos.x + dx, 0, self.world.world_w - player.rect.width)
        player.rect.x = round(player.pos.x)
        if player.rect.x == previous_x:
            return
        if allow_ledge_snap and self._snap_onto_ledge(player):
            return
        obstacles = self.world.solid_near(player.rect)
        if not obstacles:
            return
        if dx > 0:
            player.rect.right = min(rect.left for rect, _, _ in obstacles)
        else:
            player.rect.left = max(rect.right for rect, _, _ in obstacles)
        player.pos.x = player.rect.x
        if allow_ledge_snap or player.vel.x * dx > 0:
            player.vel.x = 0

    def move_player(self, p: Player, dt: float, climbing=False):
        dropping = self.now() < p.drop_through_until
        if not dropping and not climbing and p.vel.y >= 0:
            self._carry_player(p)
        self._move_player_x(p, p.vel.x * dt, allow_ledge_snap=not climbing and not p.grounded)

        previous = p.rect.copy()
        p.grounded = False
        p.pos.y += p.vel.y * dt
        p.rect.y = round(p.pos.y)
        motion = previous.union(p.rect)
        if p.vel.y < 0:
            ceilings = [
                (rect, kind, obj) for rect, kind, obj in self.world.solid_near(motion)
                if p.rect.top < rect.bottom <= previous.top + 12 and rect.top < previous.top
            ]
            for ceiling, kind, obj in sorted(ceilings, key=lambda entry: -entry[0].bottom):
                if p.rect.right <= ceiling.left or p.rect.left >= ceiling.right:
                    continue
                if kind != "coinbox" and not climbing and self._nudge_around_corner(p, ceiling):
                    continue
                p.rect.top = ceiling.bottom
                p.pos.y = p.rect.y
                p.vel.y = 0
                if kind == "coinbox":
                    self.hit_coin_box(obj)
                break
            return

        gap = 0 if climbing else 2
        supports = [rect for rect, _, _ in self.world.solid_near(motion, gap + 1)]
        if not climbing and not dropping:
            supports.extend(platform.rect for platform in self.world.platforms
                            if motion.right > platform.rect.left and motion.left < platform.rect.right)
        top = min(
            (rect.top for rect in supports
             if previous.bottom <= rect.top <= p.rect.bottom + gap
             and p.rect.right > rect.left and p.rect.left < rect.right),
            default=None,
        )
        if not climbing and not dropping:
            for platform in self.world.moving:
                rect = platform.rect
                # Gracz był nad platformą przed jej ruchem (prev) albo po
                # przeniesieniu przez _carry_player (rect). Przy jeździe w dół
                # stopy są już na rect.top, więc samo prev.top gubiłoby podporę
                # co klatkę — postać migała między staniem a spadaniem.
                if (previous.bottom <= max(platform.prev.top, rect.top)
                        and rect.top <= p.rect.bottom + gap
                        and p.rect.right > rect.left and p.rect.left < rect.right
                        and (top is None or rect.top < top)):
                    lifted = p.rect.copy()
                    lifted.bottom = rect.top
                    if self._player_fits(lifted):
                        top = rect.top
        if top is not None:
            p.rect.bottom = top
            p.pos.y = p.rect.y
            p.vel.y = 0
            p.grounded = True

    def move_enemy_horizontal(self, e: Enemy, dx):
        e.pos.x += dx
        e.rect.x = int(round(e.pos.x))
        collided = False
        for solid, _, _ in self.world.solid_near(e.rect):
            if e.rect.colliderect(solid):
                collided = True
                if dx > 0:
                    e.rect.right = solid.left
                else:
                    e.rect.left = solid.right
        if collided:
            e.dir *= -1
            e.pos.x = e.rect.x

    def enemy_at_ledge(self, enemy: Enemy, dx: float) -> bool:
        feet = enemy.rect.bottom
        center = enemy.rect.centerx
        direction = 1 if dx > 0 else -1
        ahead = center + round(dx) + direction * min(24, enemy.rect.width // 3)
        if not 0 < ahead < self.world.world_w:
            return True
        probe = pygame.Rect(min(center, ahead), feet, abs(ahead - center) + 1, 5)
        ground = [rect for rect, _, _ in self.world.solid_near(probe)]
        ground.extend(self.world.one_way_near(probe))
        return (any(rect.collidepoint(center, feet) for rect in ground)
                and not any(rect.collidepoint(ahead, feet) for rect in ground))

    def move_enemy_vertical(self, e: Enemy, dt):
        prev = e.rect.copy()
        e.pos.y += e.vy * dt
        e.rect.y = int(round(e.pos.y))
        grounded = False
        for solid, _, _ in self.world.solid_near(e.rect):
            if self.crater_opens_support(e, solid):
                continue
            if e.rect.colliderect(solid) and e.vy >= 0 and prev.bottom <= solid.top + 12:
                e.rect.bottom = solid.top
                e.vy = 0
                grounded = True
            elif e.rect.colliderect(solid) and e.vy < 0 and prev.top >= solid.bottom - 12:
                # Sufit: skaczący skorpion uderza w spód półki zamiast
                # przelatywać przez nią i lądować na górze.
                e.rect.top = solid.bottom
                e.vy = 0
        if not grounded and e.vy >= 0:
            for plat in self.world.platforms:
                r = plat.rect
                if self.crater_opens_support(e, r):
                    continue
                if e.rect.right > r.left and e.rect.left < r.right and prev.bottom <= r.top + 8 and e.rect.bottom >= r.top:
                    e.rect.bottom = r.top
                    e.vy = 0
                    grounded = True
                    break
        if grounded:
            e.pos.y = e.rect.y
