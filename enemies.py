"""Przeciwnicy: statystyki, zachowanie, animacja i ich pociski."""

from __future__ import annotations

import math
import random
from typing import TYPE_CHECKING

import pygame

import bandit_rig

from gamemath import clamp, distance
from levels import TILE
from tuning import (
    BANDIT_AIM_LEAN, BANDIT_RIG_STRIDE_PX, BANDIT_WALK_LEAN,
    BANDIT_GAIT_SPEEDS, BANDIT_RIG_STRIDE_MAX, OUTLAW_GAIT_SPEEDS, OUTLAW_RIG_STRIDE_MAX,
    OUTLAW_RIG_STRIDE_PX, OUTLAW_WALK_LEAN, CREAM, ENEMY_RECOIL_MS, GOLD, GRAVITY,
    GRIZZLY_ROAR_MS, GRIZZLY_STRIDE_PX, HUMAN_SPRITE_SCALE, INDIAN_RUN_LEAN_PX,
    INDIAN_CHARGE_GAIT, INDIAN_GAIT, INDIAN_WALK_LEAN_PX, LAND_SQUASH_MS, MAX_VEL_Y,
    RED, SCORPION_LEG_FRAMES, SCORPION_STRIDE_PX, TURN_SQUASH_MS, VULTURE_FLAP_HZ,
    WALK_FRAME_COUNT,
)

if TYPE_CHECKING:
    from game_assets import Assets
    from game_session import GameSession


ENEMY_STATS = {
    "bandit": {"hp": 1, "score": 25, "range": 110, "speed0": 45, "speed_lvl": 18},
    "vulture": {"hp": 1, "score": 40},
    "scorpion": {"hp": 2, "score": 60, "range": 140, "speed0": 85, "speed_lvl": 20},
    "indian": {"hp": 2, "score": 50, "range": 130, "speed0": 50, "speed_lvl": 12},
    "boss": {"hp": 3, "score": 500, "range": 140, "speed0": 45, "speed_lvl": 0},
    "outlaw": {"hp": 3, "score": 180, "range": 150, "speed0": 55, "speed_lvl": 8},
    "sidewinder": {"hp": 2, "score": 65, "range": 150, "speed0": 100, "speed_lvl": 22},
    "coyote": {"hp": 1, "score": 35, "range": 160, "speed0": 95, "speed_lvl": 25},
}


class EnemyProjectile:
    """Lekki pocisk przeciwnika: kula bandyty albo wirujący tomahawk."""

    def __init__(self, x, y, vx, vy=0.0, kind="bullet", gravity=0.0, life_ms=1500, *, now=None):
        self.x = float(x)
        self.y = float(y)
        self.vx = float(vx)
        self.vy = float(vy)
        self.gravity = float(gravity)
        self.kind = kind
        self.born = pygame.time.get_ticks() if now is None else now
        self.life_ms = int(life_ms)
        self.active = True
        self.rotation = 0.0
        self.rect = pygame.Rect(0, 0, 16, 10)
        self.rect.center = round(self.x), round(self.y)

    def update(self, dt):
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.vy += self.gravity * dt
        self.rotation += dt * (14.0 if self.vx >= 0 else -14.0)
        self.rect.center = (round(self.x), round(self.y))

    def draw(self, surface, cam_x, cam_y):
        x, y = int(self.x - cam_x), int(self.y - cam_y)
        if self.kind == "tomahawk":
            sine, cosine = math.sin(self.rotation), math.cos(self.rotation)

            def turned(dx, dy):
                return round(x + dx * cosine - dy * sine), round(y + dx * sine + dy * cosine)

            pygame.draw.line(surface, (61, 37, 22), turned(-11, 8), turned(8, -10), 3)
            pygame.draw.polygon(
                surface,
                (190, 196, 201),
                (turned(6, -12), turned(14, -5), turned(5, 1), turned(-1, -5)),
            )
            pygame.draw.line(surface, (244, 234, 205), turned(5, -10), turned(11, -5), 2)
        else:
            pygame.draw.line(surface, (120, 58, 32), (x - 12, y), (x - 3, y), 3)
            pygame.draw.circle(surface, (255, 192, 90), (x, y), 5)
            pygame.draw.circle(surface, (255, 238, 172), (x - 1, y - 1), 2)


class Enemy:
    def __init__(
        self,
        etype: str,
        x: float,
        y_or_bottom: float,
        level_index: int,
        seed: int = 0,
        custom_sprite: str | None = None,
        custom_scale: float = 1.0,
        speed_multiplier: float = 1.0,
        finale: bool = False,
    ):
        self.type = etype
        self.finale = finale
        self.custom_sprite = custom_sprite
        self.custom_scale = clamp(float(custom_scale), 0.03, 4.0)
        self.speed_multiplier = clamp(float(speed_multiplier), 0.10, 4.0)
        st = ENEMY_STATS[etype]
        self.hp = 7 if finale else st["hp"]
        self.max_hp = self.hp
        self.score = st["score"]
        self.active = True
        self.dir = 1 if seed % 2 == 0 else -1
        self.charging = False
        self.walk_t = 0.0
        self.walk_frame = 0
        self.roaring_until = 0
        self.next_roar = 0
        self.vy = 0.0
        self.falling_in_hole = False
        self.crater = None
        self.flash_until = 0
        self.next_attack = 0
        self.bank_guard = False
        # Krótki telegraph przed strzałem daje graczowi czas na skok lub
        # schowanie się za przeszkodą. Zamiast natychmiastowej kary za wejście
        # w zasięg przeciwnika, atak staje się czytelną decyzją do odczytania.
        self.attack_warning_until = 0
        self.attack_warning_ms = 360
        self.attack_flash_until = 0
        self.followup_shot_at = 0
        self.charge_until = 0
        self.diving = False
        self.dive_until = 0
        self.dive_vx = 0.0
        self.dive_vy = 0.0
        # Stan wyłącznie wizualny (animacja), bez wpływu na rozgrywkę.
        self.walk_dist = 0.0
        self.anim_dir = self.dir
        self.aim_dir = self.dir
        self.turn_at = -9999
        self.shot_at = -9999
        self.hit_dir = 0
        self.anim_lean = 0.0
        self.flap_t = random.random() * 10.0
        self.anim_tilt = 0.0
        self.land_at = -9999
        self.land_impact = 0.0
        self.alert = False
        self.alert_at = -9999
        self.anim_charging = False
        self.anim_tail = 0.0
        self.anim_reach = 0.0
        self.moving = False
        self.anim_seed = random.random() * 10.0

        threat_rank = min(level_index, 9) + min(6.0, max(0, level_index - 9) * 0.27)
        if etype == "vulture":
            self.rect = pygame.Rect(int(x - 36), int(y_or_bottom - 23), 72, 46)
            self.base_x = x
            self.base_y = y_or_bottom
            self.range = 90 + threat_rank * 24
            self.flight_t = random.random() * 3.0
            self.speed = 0
            self.min_x = self.max_x = x
            self.no_stomp = False
        else:
            dims = {
                "bandit": (48, 70),
                "scorpion": (68, 40),
                "indian": (58, 72),
                "boss": (126, 180),
                "outlaw": (58, 82),
                # Statystyki tych typów istniały bez wymiarów — utworzenie
                # takiego wroga kończyło się KeyError.
                "sidewinder": (64, 34),
                "coyote": (62, 44),
            }[etype]
            self.rect = pygame.Rect(0, 0, *dims)
            self.rect.centerx = int(x)
            self.rect.bottom = int(y_or_bottom)
            self.base_x = x
            self.base_y = self.rect.bottom
            self.range = st["range"]
            self.min_x = x - self.range
            self.max_x = x + self.range
            self.speed = (st["speed0"] + threat_rank * st["speed_lvl"]) * self.speed_multiplier
            self.charge_speed = (180 + threat_rank * 17) * self.speed_multiplier
            self.no_stomp = etype in ("scorpion", "boss", "outlaw")

        # Wrogowie przechowują pozycję także jako float. Bez tego prędkość była
        # zaokrąglana w każdej klatce i zależała od liczby FPS.
        self.pos = pygame.Vector2(self.rect.x, self.rect.y)
        # Czas bez podłoża. Na płaskim terenie vy co drugą klatkę wynosi
        # GRAVITY*dt (pozycja nie zdąży wejść w podłoże po zaokrągleniu),
        # więc animacje nie mogą polegać na samym „vy == 0”.
        self.air_time = 0.0
        # Chód bandytów: wygładzona prędkość i długość kroku (px ekranu).
        self.gait_speed = float(self.speed)
        self.stride_px = self.gait_stride() if etype in ("bandit", "outlaw", "indian") else 18.0
        self.muzzle_offset = (0.0, 0.0)
        self.muzzle_world = None

    @property
    def airborne(self) -> bool:
        """Naprawdę w powietrzu (nie tylko jedna klatka bez kontaktu)."""
        return self.air_time > 0.05 and not self.falling_in_hole

    @property
    def center(self):
        return self.rect.center

    def update(self, game: "GameSession", dt: float, now: int):
        if not self.active:
            return
        rules = game.world.rules

        # Po wejściu w wyrwę przeciwnik przestaje patrolować i spada przez
        # warstwy terenu znajdujące się pod otworem.
        if self.falling_in_hole:
            self.charging = False
            self.vy = min(self.vy + GRAVITY * 1.35 * dt, MAX_VEL_Y)
            game.move_enemy_vertical(self, dt)
            if self.crater and self.rect.top > self.crater.top + 118:
                game.finish_enemy_in_crater(self)
            return

        if self.type == "vulture":
            # Przy nurkowaniu skrzydła są złożone, w locie patrolowym sęp
            # macha nimi; tempo rośnie, gdy wznosi się po ataku.
            flap_speed = 0.35 if self.diving else 1.0
            self.flap_t += dt * flap_speed * self.speed_multiplier
            # Pochylenie dziobem (+ = w górę): przy nurkowaniu wzdłuż toru
            # lotu, w patrolu zgodnie z falowaniem wysokości.
            if self.diving:
                tilt_target = -math.degrees(math.atan2(self.dive_vy, abs(self.dive_vx) + 1.0)) * 0.8
            else:
                tilt_target = -9.0 * math.cos(self.flight_t * 2.5)
            self.anim_tilt += (tilt_target - self.anim_tilt) * min(1.0, dt * 8.0)
            if self.diving:
                self.pos.x += self.dive_vx * dt
                self.pos.y += self.dive_vy * dt
                self.rect.topleft = round(self.pos.x), round(self.pos.y)
                self.dive_vy += GRAVITY * 0.45 * dt
                if (
                    now >= self.dive_until
                    or self.rect.centery > self.base_y + 210
                    or self.rect.left < -120
                    or self.rect.right > game.world.world_w + 120
                ):
                    self.diving = False
                    self.flight_t = 0.0
                    self.rect.centerx = int(self.base_x)
                    self.rect.centery = int(self.base_y - 15)
                    self.pos.update(self.rect.x, self.rect.y)
                return
            dx = game.player.rect.centerx - self.rect.centerx
            dy = game.player.rect.centery - self.rect.centery
            if not game.dead and now >= self.next_attack and abs(dx) < 430 and dy > -30:
                self.diving = True
                self.dive_until = now + 720
                self.dive_vx = clamp(dx * 1.7, -360, 360)
                self.dive_vy = clamp(dy * 1.15, 170, 460)
                self.next_attack = now + round(2300 * rules.enemy_recovery)
                game.add_message("NURKOWANIE!", self.rect.centerx, self.rect.top - 18, 650, RED)
            self.flight_t += dt * self.speed_multiplier
            self.rect.centerx = int(self.base_x + math.sin(self.flight_t * 1.7) * self.range)
            self.rect.centery = int(self.base_y + math.sin(self.flight_t * 2.5) * 15 - 15)
            self.pos.update(self.rect.x, self.rect.y)
            return

        if self.type == "boss" and not self.finale:
            if self.next_roar == 0:
                self.next_roar = now + 3200
            if now >= self.next_roar:
                self.roaring_until = now + GRIZZLY_ROAR_MS
                self.next_roar = now + 3200
                game.sounds.roar()
                game.add_message("GRRRR!", self.rect.centerx, self.rect.top - 30, 800, GOLD)
            if now < self.roaring_until:
                self.vy = min(self.vy + GRAVITY * dt, MAX_VEL_Y)
                game.move_enemy_vertical(self, dt)
                return

        speed = self.final_boss_speed(game, now) if self.finale else self.speed
        alerted = self.bank_guard and game.world.bank_alarm
        if alerted:
            speed *= 1.30
        nearby_dynamite = None
        if self.type not in ("boss", "outlaw"):
            active_sticks = [stick for stick in game.sticks if stick.active]
            if active_sticks:
                nearby_dynamite = min(
                    active_sticks,
                    key=lambda stick: distance((stick.x, stick.bottom), self.rect.center),
                )
                if distance((nearby_dynamite.x, nearby_dynamite.bottom), self.rect.center) > 210:
                    nearby_dynamite = None
        fleeing = nearby_dynamite is not None
        if fleeing:
            # Zwykli wrogowie próbują uciec od lontu, co daje graczowi
            # czytelną chwilę na ustawienie pułapki. Mini-boss pozostaje odporny.
            self.charging = False
            self.dir = 1 if self.rect.centerx >= nearby_dynamite.x else -1
            speed *= 1.65
        if self.type == "indian":
            dx = game.player.rect.centerx - self.rect.centerx
            dy = abs(game.player.rect.centery - self.rect.centery)
            sees = abs(dx) < 320 and dy < TILE * 1.6 and not game.dead
            # Ucieczka przed lontem ma pierwszeństwo przed szarżą na gracza.
            if sees and not fleeing:
                if not self.charging:
                    game.add_message("!", self.rect.centerx, self.rect.top - 20, 500, RED)
                self.charging = True
                self.dir = 1 if dx >= 0 else -1
                speed = self.charge_speed
                if abs(dx) > 135 and now >= self.next_attack:
                    game.enemy_attack(self)
                    self.next_attack = now + round(1750 * rules.enemy_recovery)
            else:
                self.charging = False

        if self.type in ("bandit", "outlaw"):
            dx = game.player.rect.centerx - self.rect.centerx
            dy = abs(game.player.rect.centery - self.rect.centery)
            in_attack_range = not game.dead and abs(dx) < 430 and dy < 110
            if not in_attack_range:
                self.attack_warning_until = 0
                self.followup_shot_at = 0
            elif self.followup_shot_at and now >= self.followup_shot_at:
                game.enemy_attack(self)
                self.followup_shot_at = 0
            elif now >= self.next_attack:
                if self.attack_warning_until <= 0:
                    self.attack_warning_ms = rules.bandit_warning_ms
                    self.attack_warning_until = now + self.attack_warning_ms
                    self.aim_dir = 1 if dx >= 0 else -1
                    warning = "SALWA!" if rules.bandit_followup_ms else "OGIEŃ!"
                    game.add_message(warning, self.rect.centerx,
                                     self.rect.top - 20, max(420, self.attack_warning_ms), RED)
                elif now >= self.attack_warning_until:
                    game.enemy_attack(self)
                    recovery = 1350 if alerted else 1850
                    self.next_attack = now + round(recovery * rules.enemy_recovery)
                    if rules.bandit_followup_ms:
                        self.followup_shot_at = now + rules.bandit_followup_ms
                    self.attack_warning_until = 0

        if self.type == "scorpion":
            dx = game.player.rect.centerx - self.rect.centerx
            dy = abs(game.player.rect.centery - self.rect.centery)
            if (
                not game.dead
                and not fleeing
                and self.vy == 0
                and abs(dx) < 250
                and dy < 130
                and now >= self.next_attack
            ):
                self.dir = 1 if dx >= 0 else -1
                self.vy = -445
                self.next_attack = now + round(1450 * rules.enemy_recovery)
                game.add_message("SKOK SKORPIONA!", self.rect.centerx, self.rect.top - 18, 700, RED)

        # Uciekający wróg może wyjść poza trasę patrolu; po wybuchu wróci na nią.
        if not fleeing and not self.charging and (not self.finale or not self.attack_warning_until):
            if self.rect.centerx <= self.min_x:
                self.dir = 1
            if self.rect.centerx >= self.max_x:
                self.dir = -1

        dx = self.dir * speed * dt
        if dx and self.vy == 0 and game.enemy_at_ledge(self, dx):
            if self.finale and self.charging:
                self.charge_until = 0
                self.charging = False
                dx = 0
            elif fleeing:
                # Przyparty do krawędzi wróg nie zawraca prosto na lont.
                dx = 0
            else:
                self.dir *= -1
                dx *= -1
        old_x = self.pos.x
        game.move_enemy_horizontal(self, dx)
        if game.try_drop_enemy_into_crater(self):
            return
        self.vy = min(self.vy + GRAVITY * dt, MAX_VEL_Y)
        fall_speed = self.vy
        game.move_enemy_vertical(self, dt)
        if self.rect.top > game.world.world_h + 100:
            if self.type == "boss":
                self.rect.midbottom = round(self.base_x), round(self.base_y)
                self.pos.update(self.rect.topleft)
                self.vy = 0.0
            else:
                self.active = False
            return
        self.air_time = 0.0 if self.vy == 0 else self.air_time + dt
        if fall_speed > 220 and self.vy == 0:
            self.land_at = now
            self.land_impact = clamp(0.4 + (fall_speed - 220) / 500, 0.4, 1.0)

        if self.type == "scorpion":
            self.walk_dist += abs(self.pos.x - old_x)
            pdx = game.player.rect.centerx - self.rect.centerx
            pdy = abs(game.player.rect.centery - self.rect.centery)
            # Gracz w pobliżu: skorpion unosi ogon i rozwiera szczypce.
            self.alert = not game.dead and abs(pdx) < 300 and pdy < 150
            # Ogon i szczypce mają własny, wygładzany stan. Cel zmienia się
            # skokowo (spokój / czujność / skok), ale sam ruch zawsze płynnie
            # do niego dochodzi — bez szarpnięć i drgań.
            t = now / 1000.0 + self.anim_seed
            if self.vy < 0:
                tail_target, reach_target, rate = -32.0, 6.0, 16.0
            elif self.vy > 60:
                tail_target, reach_target, rate = -20.0, 4.0, 10.0
            elif self.alert:
                tail_target = 10.0 + 2.5 * math.sin(t * 2.6)
                reach_target = 2.0 + 2.0 * math.sin(t * 4.0)
                rate = 6.0
            else:
                tail_target, reach_target, rate = 5.0 * math.sin(t * 2.0), 0.0, 5.0
            blend = min(1.0, dt * rate)
            self.anim_tail += (tail_target - self.anim_tail) * blend
            self.anim_reach += (reach_target - self.anim_reach) * blend
        elif self.type == "indian":
            # Faza kroku z przebytej drogi; krok wydłuża się z prędkością
            # (patrol → trucht → szarża susami), więc nogi nie drobią.
            moved = abs(self.pos.x - old_x)
            self.moving = moved > 0.05
            if dt > 0:
                self.gait_speed += (moved / dt - self.gait_speed) * min(1.0, dt * 8.0)
            self.stride_px = self.gait_stride()
            self.walk_dist += moved
            self.walk_t = (self.walk_t + moved / (2.0 * self.stride_px)) % 1.0
            if self.charging and not self.anim_charging:
                self.alert_at = now  # podskok zaskoczenia przy „!”
            self.anim_charging = self.charging
            lean_target = INDIAN_RUN_LEAN_PX if self.charging else INDIAN_WALK_LEAN_PX
            self.anim_lean += (lean_target - self.anim_lean) * min(1.0, dt * 8.0)
        elif self.type == "boss":
            before = int(self.walk_dist / GRIZZLY_STRIDE_PX)
            self.walk_dist += abs(self.pos.x - old_x)
            self.moving = abs(self.pos.x - old_x) > 0.05
            self.walk_t = (self.walk_dist / (2.0 * GRIZZLY_STRIDE_PX)) % 1.0
            self.walk_frame = self.walk_t * WALK_FRAME_COUNT
            if int(self.walk_dist / GRIZZLY_STRIDE_PX) != before and self.vy == 0:
                # Ciężkie stąpnięcie: obłoczek kurzu spod tylnej łapy.
                game.particle_burst(
                    self.rect.centerx - self.dir * 34, self.rect.bottom - 2, CREAM, 3, 60, upward=True,
                )

        if self.dir != self.anim_dir:
            self.anim_dir = self.dir
            self.turn_at = now

        if self.type in ("bandit", "outlaw"):
            # Pełny cykl obejmuje dwa kroki. Faza rośnie z faktycznie przebytą
            # drogą, więc animacja nie przyspiesza od liczby klatek ani przy
            # ścianie. Długość kroku rośnie z prędkością: szybki bandyta
            # stawia dłuższe kroki (aż do biegu), zamiast drobić nogami.
            moved = abs(self.pos.x - old_x)
            self.moving = moved > 0.05
            if dt > 0:
                speed_now = moved / dt
                self.gait_speed += (speed_now - self.gait_speed) * min(1.0, dt * 3.0)
            self.stride_px = self.gait_stride()
            steps_before = int(self.walk_t * 2.0)
            self.walk_dist += moved
            self.walk_t = (self.walk_t + moved / (2.0 * self.stride_px)) % 1.0
            self.walk_frame = int(self.walk_t * WALK_FRAME_COUNT)
            # Kapitan pochyla się w marszu; zwykły bandyta idzie wyprostowany.
            lean_px = BANDIT_WALK_LEAN if self.type == "bandit" else OUTLAW_WALK_LEAN
            lean_target = lean_px * clamp(moved / max(dt, 1e-4) / 120.0, 0.0, 1.0)
            self.anim_lean += (lean_target - self.anim_lean) * min(1.0, dt * 10.0)
            if (self.type == "outlaw" and self.moving and not self.airborne
                    and int(self.walk_t * 2.0) != steps_before):
                # Ciężki krok bossa: obłoczek kurzu spod stawianej pięty.
                game.particle_burst(
                    self.rect.centerx + self.dir * 16, self.rect.bottom - 2, CREAM, 3, 55, upward=True,
                )

    def gait_stride(self) -> float:
        """Długość kroku (px ekranu) dla bieżącej prędkości, zaokrąglona do 1 px."""
        if self.type == "indian":
            table = INDIAN_CHARGE_GAIT if self.charging else INDIAN_GAIT
            v = self.gait_speed
            if v <= table[0][0]:
                return table[0][1]
            for (v0, s0), (v1, s1) in zip(table, table[1:]):
                if v <= v1:
                    return float(round(s0 + (s1 - s0) * (v - v0) / (v1 - v0)))
            return table[-1][1]
        if self.type == "outlaw":
            base, longest, slow, fast = OUTLAW_RIG_STRIDE_PX, OUTLAW_RIG_STRIDE_MAX, *OUTLAW_GAIT_SPEEDS
        else:
            base, longest, slow, fast = BANDIT_RIG_STRIDE_PX, BANDIT_RIG_STRIDE_MAX, *BANDIT_GAIT_SPEEDS
        k = clamp((self.gait_speed - slow) / max(1.0, fast - slow), 0.0, 1.0)
        return float(round(base + (longest - base) * k))

    def final_boss_speed(self, game: "GameSession", now: int) -> float:
        """Telegraph the charge, commit to its direction, then give the player a recovery window."""
        rules = game.world.rules
        enraged = self.hp <= self.max_hp // 2
        if self.attack_warning_until:
            if now < self.attack_warning_until:
                return 0.0
            self.attack_warning_until = 0
            self.charge_until = now + (1040 if enraged else 840)
            self.next_attack = self.charge_until + round((1050 if enraged else 1690) * rules.enemy_recovery)
            self.dir = self.aim_dir

        self.charging = now < self.charge_until
        if self.charging:
            return (425.0 if enraged else 355.0) * self.speed_multiplier

        dx = game.player.rect.centerx - self.rect.centerx
        dy = game.player.rect.bottom - self.rect.bottom
        if not game.dead and now >= self.next_attack and abs(dx) <= 570 and abs(dy) <= 135:
            self.aim_dir = 1 if dx >= 0 else -1
            self.dir = self.aim_dir
            self.attack_warning_ms = (530 if enraged else 720) + rules.boss_warning_offset_ms
            self.attack_warning_until = now + self.attack_warning_ms
            self.roaring_until = self.attack_warning_until
            game.sounds.roar()
            game.add_message("GRIZZLY · SZARŻA!", self.rect.centerx, self.rect.top - 48,
                             self.attack_warning_ms, GOLD)
            return 0.0
        return self.speed

    def visual_dir(self, now: int) -> int:
        """Kierunek, w którym patrzy sprite (celujący bandyta patrzy na gracza)."""
        if self.type in ("bandit", "outlaw") and (
            now < self.attack_warning_until or 0 <= now - self.shot_at < ENEMY_RECOIL_MS + 140
        ):
            return self.aim_dir
        if self.type == "vulture":
            if self.diving:
                return 1 if self.dive_vx >= 0 else -1
            return 1 if math.cos(self.flight_t * 1.7) >= 0 else -1
        return self.dir

    def _hit_progress(self, now: int) -> float | None:
        """0..1 od początku reakcji na trafienie albo None, gdy jej nie ma."""
        start = self.flash_until - 90
        if self.flash_until <= 0 or not 0 <= now - start < 220:
            return None
        return (now - start) / 220

    @staticmethod
    def _blit_with_flash(surface, img, pos, strength: float):
        surface.blit(img, pos)
        if strength > 0:
            white = img.copy()
            white.fill((255, 255, 255), special_flags=pygame.BLEND_RGB_ADD)
            white.set_alpha(int(235 * clamp(strength, 0.0, 1.0)))
            surface.blit(white, pos)

    def _draw_bandit(self, surface, assets: Assets, cam_x, cam_y, now):
        """Bandyta i kapitan: nogi ze szkieletu (bandit_rig) plus reakcje ciała."""
        facing = self.visual_dir(now)
        flip = facing < 0
        captain = self.type == "outlaw"
        key = "outlaw_captain" if captain else "bandit_walk1"
        scale = 0.48 if captain else HUMAN_SPRITE_SCALE
        unit = scale / HUMAN_SPRITE_SCALE

        lean = self.anim_lean
        sx = sy = 1.0
        x_off = 0.0
        if self.falling_in_hole:
            sy, sx = 1.08, 0.93
            lean = 0.0
        else:
            if now < self.attack_warning_until or (captain and self.followup_shot_at):
                # Przygotowanie do strzału: odchylenie z wyciągniętą bronią.
                lean = BANDIT_AIM_LEAN
            since_shot = now - self.shot_at
            if 0 <= since_shot < ENEMY_RECOIL_MS:
                recoil = (1.0 - since_shot / ENEMY_RECOIL_MS) ** 3
                lean -= 13.0 * recoil
                x_off -= facing * 4.0 * recoil * unit

            since_turn = now - self.turn_at
            if 0 <= since_turn < TURN_SQUASH_MS:
                k = 1.0 - since_turn / TURN_SQUASH_MS
                sx *= 1.0 - 0.2 * k * k

            lx, ly = self._landing_squash(now)
            sx, sy = sx * lx, sy * ly

        hit = self._hit_progress(now)
        flash = 0.0
        if hit is not None:
            remaining = 1.0 - hit
            flash = 1.0 - hit * 2.5
            if self.hit_dir:
                world_lean = -self.hit_dir * 14.0 * remaining
                lean += world_lean * facing
            else:
                sy *= 1.0 - 0.24 * remaining
                sx *= 1.0 + 0.2 * remaining

        # Szkielet sam opuszcza i unosi tułów w rytmie kroków.
        img, ax, ay = self._bandit_rig_pose(assets, key, scale, flip, now, lean, sx, sy)
        pos = (int(self.rect.centerx - cam_x - ax + x_off), int(self.rect.bottom - cam_y - ay))
        if captain:
            self.visual_top = pos[1]
        dx, dy = self.muzzle_offset
        self.muzzle_world = (self.rect.centerx + x_off + facing * dx, self.rect.bottom + dy)
        self._blit_with_flash(surface, img, pos, flash)

    def _bandit_rig_pose(self, assets: Assets, key, scale, flip, now, lean, sx, sy):
        """Poza bandyty i kapitana: nogi ze szkieletu zamiast ścinania bitmapy."""
        captain = self.type == "outlaw"
        stride = self.stride_px
        aiming = now < self.attack_warning_until or 0 <= now - self.shot_at < ENEMY_RECOIL_MS
        aiming = aiming or bool(captain and self.followup_shot_at)   # salwa: broń w ręce
        phase = None
        if self.falling_in_hole:
            mode = "idle"
        elif self.airborne:
            # W powietrzu: nogi rozstawione jak w skoku przez przeszkodę.
            mode, phase = "walk", 0.22
        elif aiming:
            mode = "brace"
        elif self.moving:
            mode, phase = "walk", self.walk_t
            # Tułów kiwa się do przodu przy każdym postawieniu stopy (boss mocniej).
            lean += (1.6 if captain else 1.0) * math.cos(2.0 * self.walk_t * math.tau)
        else:
            mode = "idle"
            # Spokojny oddech w miejscu (zakotwiczony w stopach).
            sy *= 1.0 + (0.016 if captain else 0.012) * math.sin(now / 520.0 + self.rect.x * 0.05)
        # Wylot lufy dla tej pozy — błysk strzału rysujemy dokładnie tam.
        self.muzzle_offset = bandit_rig.muzzle_offset(
            None if phase is None else phase * math.tau, mode,
            2.0 * stride / scale, scale, lean, sx, sy, rig=bandit_rig.RIGS[key],
        )
        return assets.bandit_pose(
            key, scale, flip, phase=phase, mode=mode, stride=stride,
            lean=lean, sx=sx, sy=sy,
        )

    def _draw_vulture(self, surface, assets: Assets, cam_x, cam_y, now):
        facing = self.visual_dir(now)
        scale = 0.42
        size = round(256 * scale)
        bob = 0.0
        sx = 1.0
        if self.diving:
            wing = 0.3  # skrzydła podkulone w nurkowaniu
        else:
            phase = self.flap_t * VULTURE_FLAP_HZ * math.tau
            # Seria machnięć przeplatana krótkim szybowaniem.
            envelope = clamp(0.55 + 0.75 * math.sin(self.flap_t * 0.8), 0.0, 1.0)
            flap = 0.3 + 0.7 * math.cos(phase)
            wing = 0.45 + envelope * (flap - 0.45)
            # Ciało unosi się przy ruchu skrzydeł w dół.
            bob = 3.0 * envelope * math.cos(phase)
            # Zawracanie na końcu patrolu: sylwetka zwęża się i odwraca.
            turn = clamp(abs(math.cos(self.flight_t * 1.7)) / 0.3, 0.0, 1.0)
            sx = 0.45 + 0.55 * turn

        hit = self._hit_progress(now)
        flash = 0.0
        if hit is not None:
            flash = 1.0 - hit * 2.5
            bob -= 5.0 * (1.0 - hit)

        img, px, py = assets.vulture_pose(
            "vulture", scale, facing < 0, wing, self.anim_tilt * facing, sx,
        )
        # Ten sam punkt na ekranie co w poprzedniej wersji (środek tułowia
        # nieobróconego sprite'a), więc trafienia wyglądają identycznie.
        pivot_x = self.rect.centerx + (0.51 * size - size / 2) * facing
        pivot_y = self.rect.bottom - size + 0.5 * size
        pos = (int(pivot_x - cam_x - px), int(pivot_y - cam_y - py + bob))
        self._blit_with_flash(surface, img, pos, flash)

    def _landing_squash(self, now: int) -> tuple[float, float]:
        """Sprężynujące spłaszczenie po lądowaniu (sx, sy)."""
        since = now - self.land_at
        if not 0 <= since < LAND_SQUASH_MS:
            return 1.0, 1.0
        t = since / LAND_SQUASH_MS
        amount = (1.0 - t) * math.exp(-2.5 * t) * math.cos(t * math.pi * 2.2) * self.land_impact
        return 1.0 + 0.2 * amount, 1.0 - 0.18 * amount

    def _turn_squash(self, now: int, depth: float = 0.2) -> float:
        since = now - self.turn_at
        if not 0 <= since < TURN_SQUASH_MS:
            return 1.0
        k = 1.0 - since / TURN_SQUASH_MS
        return 1.0 - depth * k * k

    def _draw_scorpion(self, surface, assets: Assets, cam_x, cam_y, now):
        facing = self.dir
        scale = 0.38
        airborne = self.airborne
        leg_step = None
        # Ogon i szczypce: wygładzany stan z update() (spokój, czujność, skok).
        tail = self.anim_tail
        reach = self.anim_reach
        tilt = 0.0
        sx = sy = 1.0
        bob = 0.0

        if self.falling_in_hole:
            tail, tilt = -10.0, -22.0
            sx, sy = 0.95, 1.06
        elif airborne:
            leg_step = 0  # nóżki rozczapierzone w locie
            if self.vy < 0:
                # Skok-atak: żądło wystrzeliwuje do przodu, głowa w górę.
                k = clamp(-self.vy / 445.0, 0.0, 1.0)
                tilt = 16.0 * k
                sy, sx = 1.0 + 0.07 * k, 1.0 - 0.05 * k
            else:
                k = clamp(self.vy / 600.0, 0.0, 1.0)
                tilt = -18.0 * k
        else:
            cycle = self.walk_dist / SCORPION_STRIDE_PX
            leg_step = int(cycle * SCORPION_LEG_FRAMES) % SCORPION_LEG_FRAMES
            # Tułów kołysze się minimalnie razem z nóżkami (bez skoków o piksel
            # w każdej klatce — ruch jest powolny i zaokrąglany raz).
            bob = -0.6 * abs(math.sin(cycle * math.pi))
            lx, ly = self._landing_squash(now)
            sx, sy = sx * lx, sy * ly
            sx *= self._turn_squash(now)

        hit = self._hit_progress(now)
        flash = 0.0
        if hit is not None:
            remaining = 1.0 - hit
            flash = 1.0 - hit * 2.5
            tilt += 10.0 * remaining * (1 if self.hit_dir == facing else -1 if self.hit_dir else 0)
            sy *= 1.0 - 0.15 * remaining
            sx *= 1.0 + 0.12 * remaining

        img, ax, ay = assets.scorpion_pose(
            "scorpion", scale, facing < 0,
            leg_step=leg_step, tail=tail, reach=reach, sx=sx, sy=sy, tilt=tilt,
        )
        pos = (int(self.rect.centerx - cam_x - ax), int(self.rect.bottom - cam_y - ay + bob))
        self._blit_with_flash(surface, img, pos, flash)

    def _draw_grizzly(self, surface, assets: Assets, cam_x, cam_y, now):
        facing = self.dir
        scale = 0.42
        src_h = assets.images["grizzly"].get_height()
        unit = src_h / 256.0
        forward = 0.0   # pochylenie do przodu w px (dla bitmapy 256 px)
        sx = sy = 1.0
        x_off = 0.0
        breathe = 0.0
        step = None

        def ease(v: float) -> float:
            v = clamp(v, 0.0, 1.0)
            return v * v * (3.0 - 2.0 * v)

        if now < self.roaring_until:
            # Ryk: odchylenie i nabranie powietrza, wyrzut do przodu z drżeniem,
            # a na koniec powrót do postawy. Zastępuje skok skali 0.42→0.46.
            t = 1.0 - (self.roaring_until - now) / GRIZZLY_ROAR_MS
            if t < 0.2:
                e = ease(t / 0.2)
                forward = -11.0 * e
                sy, sx = 1.0 + 0.05 * e, 1.0 - 0.03 * e
            elif t < 0.8:
                e = ease((t - 0.2) / 0.12)
                forward = -11.0 + 17.0 * e
                sy = 1.05 - 0.02 * e + 0.012 * math.sin(now * 0.06)
                sx = 0.97 + 0.06 * e
                x_off = math.sin(now * 0.11) * 2.2 * e
            else:
                e = ease((t - 0.8) / 0.2)
                forward = 6.0 * (1.0 - e)
                sy = 1.03 - 0.03 * e
                sx = 1.03 - 0.03 * e
        else:
            if self.moving:
                # Łapy stawiają naprzemienne kroki. Faza zależy od przebytej
                # drogi, więc niedźwiedź nie przebiera łapami przy przeszkodzie.
                steps = self.walk_dist / GRIZZLY_STRIDE_PX
                s = steps % 1.0
                contact = (1.0 - s) ** 3
                step = self.walk_frame
                forward = 3.0 + 3.5 * math.sin(steps * math.pi)
                sy, sx = 1.0 - 0.04 * contact, 1.0 + 0.03 * contact
            else:
                breathe = math.sin(now / 1300.0 * math.tau)
            lx, ly = self._landing_squash(now)
            sx, sy = sx * lx, sy * ly
            sx *= self._turn_squash(now, 0.14)

        hit = self._hit_progress(now)
        flash = 0.0
        if hit is not None:
            remaining = 1.0 - hit
            flash = 1.0 - hit * 2.5
            forward -= 8.0 * remaining
            x_off += (self.hit_dir or -facing) * 4.0 * remaining

        # Grafika grizzly patrzy w lewo: „do przodu” to ujemne X bitmapy,
        # a odbicie potrzebne jest przy ruchu w prawo.
        img, ax, ay = assets.character_pose(
            "grizzly", scale, facing > 0,
            step=step, stride=6.0, breathe=breathe,
            lean=-forward * unit, sx=sx, sy=sy,
        )
        x = int(self.rect.centerx - cam_x - ax + x_off)
        y = int(self.rect.bottom - cam_y - ay)
        if not self.airborne and not self.falling_in_hole:
            # Po deformacji pozy najniższy widoczny piksel łapy ma dotykać
            # podłoża. Sama kotwica może różnić się od niego o kilka pikseli.
            y += int(round(self.rect.bottom - cam_y - (y + img.get_bounding_rect().bottom)))
        self.visual_top = y
        pos = (x, y)
        self._blit_with_flash(surface, img, pos, flash)

    def _draw_indian(self, surface, assets: Assets, cam_x, cam_y, now):
        """Indianin: nogi ze szkieletu (bandit_rig) — chód w patrolu, susy w szarży."""
        facing = self.visual_dir(now)
        scale = 0.42
        lean = self.anim_lean
        sx = sy = 1.0
        bob = 0.0
        x_off = 0.0
        key = "indian_run" if self.charging else "indian"
        since_throw = now - self.shot_at
        throwing = 0 <= since_throw < ENEMY_RECOIL_MS + 80

        phase = None
        if self.falling_in_hole:
            mode = "idle"
        elif self.airborne:
            mode, phase = "walk", 0.22
        elif throwing and not self.charging:
            mode = "brace"          # stopy wbite w ziemię przy rzucie
        elif self.moving:
            mode, phase = "walk", self.walk_t
            lean += 1.2 * math.cos(2.0 * self.walk_t * math.tau)
        else:
            mode = "idle"
            sy *= 1.0 + 0.014 * math.sin(now / 480.0 + self.rect.x * 0.05)

        if self.falling_in_hole:
            sx, sy = 0.94, 1.07
        else:
            # Zaskoczenie przy „!”: mały podskok z przysiadem przed i po.
            since_alert = now - self.alert_at
            if 0 <= since_alert < 320:
                t = since_alert / 320
                bob -= math.sin(t * math.pi) * 9.0
                if t < 0.2:
                    k = 1.0 - t / 0.2
                    sy *= 1.0 - 0.1 * k
                    sx *= 1.0 + 0.08 * k
                lean -= 6.0 * math.sin(t * math.pi)

            # Rzut tomahawkiem: zamach do tyłu i wyrzut całego ciała do przodu.
            if throwing:
                t = since_throw / (ENEMY_RECOIL_MS + 80)
                throw = math.sin(t * math.pi) * (1.0 - t)
                lean += 22.0 * throw
                x_off += facing * 5.0 * throw
                sx *= 1.0 + 0.05 * throw

            lx, ly = self._landing_squash(now)
            sx, sy = sx * lx, sy * ly
            sx *= self._turn_squash(now)

        hit = self._hit_progress(now)
        flash = 0.0
        if hit is not None:
            remaining = 1.0 - hit
            flash = 1.0 - hit * 2.5
            if self.hit_dir:
                lean += -self.hit_dir * 14.0 * remaining * facing
            else:
                sy *= 1.0 - 0.24 * remaining
                sx *= 1.0 + 0.2 * remaining

        img, ax, ay = assets.bandit_pose(
            key, scale, facing < 0, phase=phase, mode=mode, stride=self.stride_px,
            lean=lean, sx=sx, sy=sy,
        )
        pos = (int(self.rect.centerx - cam_x - ax + x_off), int(self.rect.bottom - cam_y - ay + bob))
        self._blit_with_flash(surface, img, pos, flash)

    def draw(self, surface, assets: Assets, cam_x, cam_y, now, overlays=True):
        """Narysuj przeciwnika; `overlays=False` pomija pasek zdrowia i
        ostrzeżenia (używane przy zdejmowaniu „klatki” do animacji pokonania)."""
        if not self.active:
            return
        if not self.custom_sprite and self.type in ("bandit", "outlaw", "vulture", "scorpion", "boss", "indian"):
            if self.type == "indian":
                self._draw_indian(surface, assets, cam_x, cam_y, now)
            elif self.type == "vulture":
                self._draw_vulture(surface, assets, cam_x, cam_y, now)
            elif self.type == "scorpion":
                self._draw_scorpion(surface, assets, cam_x, cam_y, now)
            elif self.type == "boss":
                self._draw_grizzly(surface, assets, cam_x, cam_y, now)
            else:
                self._draw_bandit(surface, assets, cam_x, cam_y, now)
            if overlays:
                self._draw_overlays(surface, cam_x, cam_y, now)
            return
        flip = self.dir < 0
        if self.type == "bandit":
            key, scale = "bandit_walk1", HUMAN_SPRITE_SCALE
        elif self.type == "outlaw":
            key, scale = "outlaw_captain", 0.48
        elif self.type == "vulture":
            key, scale = "vulture", 0.42
            flip = math.sin(self.flight_t * 1.7) < 0  # jak w oryginale — lot
        elif self.type == "scorpion":
            key, scale = "scorpion", 0.38
        elif self.type == "indian":
            key = "indian_run" if self.charging else "indian"
            scale = 0.42
        else:
            key = "grizzly"
            scale = 0.46 if now < self.roaring_until else 0.42

        if self.custom_sprite:
            img = assets.custom_image(self.custom_sprite, self.custom_scale, flip)
        else:
            img = assets.image(key, scale, flip)
        x = self.rect.centerx - cam_x - img.get_width() / 2
        y = self.rect.bottom - cam_y - img.get_height()
        if self.type in ("bandit", "scorpion", "boss", "outlaw"):
            # Te sprite'y mają przezroczysty margines pod stopami. Wyrównujemy
            # faktycznie widoczne piksele, a nie dolną krawędź całego pliku PNG.
            y += assets.opaque_bottom_padding(img)
        elif self.type == "indian":
            y += 6
        if now < self.flash_until:
            flash = (
                assets.custom_white(self.custom_sprite, self.custom_scale, flip)
                if self.custom_sprite
                else assets.white_of(key, scale, flip)
            )
            surface.blit(flash, (int(x), int(y)))
        else:
            surface.blit(img, (int(x), int(y)))
        if overlays:
            self._draw_overlays(surface, cam_x, cam_y, now)

    def _draw_overlays(self, surface, cam_x, cam_y, now):
        """Błysk z lufy, ostrzeżenie przed strzałem i pasek zdrowia."""
        if now < self.attack_flash_until:
            muzzle_dir = self.visual_dir(now)
            muzzle_x = int(self.rect.centerx + muzzle_dir * (self.rect.width * 0.42) - cam_x)
            muzzle_y = int(self.rect.centery - 10 - cam_y)
            if self.muzzle_world is not None:
                # Bandyta ma narysowany rewolwer: błysk na końcu lufy.
                muzzle_x = int(self.muzzle_world[0] - cam_x)
                muzzle_y = int(self.muzzle_world[1] - cam_y)
            pygame.draw.circle(surface, (255, 226, 132), (muzzle_x, muzzle_y), 7)
            pygame.draw.circle(surface, (255, 248, 205), (muzzle_x, muzzle_y), 3)

        if now < self.attack_warning_until:
            # Sygnał jest zakotwiczony przy głowie, więc pozostaje czytelny
            # także wtedy, gdy animacja chodzenia zmienia wysokość sprite'a.
            remaining = clamp((self.attack_warning_until - now) / self.attack_warning_ms, 0.0, 1.0)
            pulse = 0.5 + 0.5 * math.sin(now * 0.028)
            cx = int(self.rect.centerx - cam_x)
            cy = int(self.rect.top - cam_y - 34 - pulse * 3)
            radius = int(10 + pulse * 3)
            pygame.draw.circle(surface, (38, 13, 8), (cx, cy), radius + 4)
            pygame.draw.circle(surface, (224, 58, 42), (cx, cy), radius, 2)
            pygame.draw.line(surface, (255, 228, 156), (cx, cy - 6), (cx, cy + 2), 3)
            pygame.draw.circle(surface, (255, 228, 156), (cx, cy + 6), 2)
            bar_w = 34
            pygame.draw.rect(surface, (48, 21, 13),
                             (cx - bar_w // 2, cy + radius + 5, bar_w, 4), border_radius=2)
            pygame.draw.rect(surface, (255, 174, 72),
                             (cx - bar_w // 2, cy + radius + 5, max(1, int(bar_w * remaining)), 4),
                             border_radius=2)

        if self.type in ("boss", "outlaw") and self.active:
            bar_w = 150 if self.type == "boss" else 92
            bx = self.rect.centerx - cam_x - bar_w // 2
            top = self.rect.top - cam_y
            if hasattr(self, "visual_top"):
                top = min(top, self.visual_top)
            by = top - 22
            outer = pygame.Rect(bx - 2, by - 2, bar_w + 4, 14)
            pygame.draw.rect(surface, (28, 14, 10), outer, border_radius=7)
            frac = int(bar_w * self.hp / self.max_hp)
            if frac > 0:
                pygame.draw.rect(surface, (168, 34, 28), (bx, by, frac, 10))
                pygame.draw.rect(surface, (238, 86, 58), (bx, by, frac, 5))
            pygame.draw.rect(surface, (214, 178, 110), outer, 2, border_radius=7)
