"""Postać gracza: odczyt sterowania, ruch i animacja.

Jeden krok symulacji (`Player.update`) składa się z krótkich faz wykonywanych
zawsze w tej samej kolejności:

    drabina -> zejście przez półkę -> bieg -> skok -> kształt skoku
    -> grawitacja -> kolizje (GameSession.move_player) -> lądowanie -> animacja

Każda faza to osobna metoda, więc pojedynczy element „game feel” (coyote time,
bufor skoku, zawis w szczycie) da się czytać i stroić bez śledzenia reszty.
Wartości liczbowe pochodzą z `tuning.py`.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import TYPE_CHECKING

import pygame

from gamemath import approach, clamp
from tuning import (
    ACCEL, AIR_ACCEL, AIR_DRAG, AIR_LEAN_PX, AIR_TURN_ACCEL_BOOST, APEX_GRAVITY_FACTOR,
    APEX_HANG_SPEED, BUFFER_MS, CHARACTER_PROFILES, CLIMB_FRAME_SECONDS, CLIMB_SIDE_SPEED,
    CLIMB_SPEED, COYOTE_MS,
    CREAM, DRAG, DROP_THROUGH_MS, DROP_THROUGH_NUDGE_PX, EXTRA_FALL_GRAVITY, GRAVITY, HUMAN_SPRITE_SCALE,
    HURT_REACTION_MS, IDLE_BREATH_MS, JUMP_CUT_FACTOR, JUMP_CUT_MIN_RISE, JUMP_VEL, LADDER_JUMP_FACTOR,
    LADDER_REGRAB_MS, LAND_SQUASH_MS, LEDGE_STAND_TOLERANCE_PX, MAX_VEL_Y, MOVE_SPEED,
    PAD_CLIMB_DEADZONE, PAD_RUN_DEADZONE, PAD_RUN_FULL_TILT, PLAYER_SIZE, RED, RUN_LEAN_PX,
    SHOOT_POSE_MS, TURN_ACCEL_BOOST, TURN_SQUASH_MS, WALK_CYCLE_SPEED, WALK_FRAME_COUNT,
)

if TYPE_CHECKING:
    from game_assets import Assets
    from game_session import GameSession


# Znacznik czasu zdarzenia, które jeszcze nie nastąpiło (albo zostało zużyte).
NEVER = -9999

# Dopiero upadek szybszy niż ta wartość daje kurz, dźwięk i squash lądowania.
LANDING_FX_MIN_SPEED = 260.0
LANDING_FX_FULL_RANGE = 640.0
# Od tej siły lądowania (0.35–1.0) dochodzi lekki wstrząs kadru i wibracja pada.
HARD_LANDING_IMPACT = 0.85
# Poświata Gwiazdy Szeryfa: złote powidoki za rozpędzoną postacią.
STAR_GHOST_INTERVAL_MS = 42
STAR_GHOST_LIFE_MS = 240
STAR_GHOST_MIN_SPEED = 110.0
STAR_GHOST_ALPHA = 105
WALK_ANIM_MIN_SPEED = 20.0
TURN_DUST_MIN_SPEED = 120.0
RUN_DUST_MIN_SPEED = 150.0
RUN_DUST_INTERVAL = 0.13
RUN_DUST_FIRST_DELAY = 0.04
LEAN_RESPONSE = 12.0


@dataclass(frozen=True, slots=True)
class PlayerInput:
    """Stan sterowania w jednym kroku symulacji, niezależny od urządzenia.

    Pola `*_pressed` to zbocza (wciśnięcie w tej klatce), pozostałe to stan
    trzymania. Dzięki temu logika ruchu nie wie nic o klawiaturze ani padzie.
    """

    left: bool = False
    right: bool = False
    up: bool = False
    down: bool = False
    jump_held: bool = False
    # Trzymanie samej Spacji / „A” (bez strzałki w górę) — liczy się po
    # odskoku z drabiny, gdzie strzałka w górę oznacza wspinaczkę, nie skok.
    hop_held: bool = False
    jump_pressed: bool = False
    # Spacja / „A” na padzie: odskok z drabiny i zejście przez półkę. Strzałka
    # w górę celowo tu nie należy — na drabinie oznacza wspinaczkę.
    hop_pressed: bool = False
    # Skok wciśnięty i puszczony w tej samej klatce (krótkie stuknięcie).
    quick_tap: bool = False
    run_strength: float = 1.0

    @classmethod
    def read(cls, game: "GameSession") -> "PlayerInput":
        keys = pygame.key.get_pressed()
        keyboard_up = bool(keys[pygame.K_UP] or keys[pygame.K_w])
        up = keyboard_up or game.pad_axis_y < -PAD_CLIMB_DEADZONE or game.pad_hat_y > 0
        hop_held = bool(keys[pygame.K_SPACE] or game.pad_jump_held)
        left = bool(keys[pygame.K_LEFT] or keys[pygame.K_a] or game.pad_hat_x < 0)
        right = bool(keys[pygame.K_RIGHT] or keys[pygame.K_d] or game.pad_hat_x > 0)
        run_strength = 1.0
        if not (left or right) and abs(game.pad_axis_x) > PAD_RUN_DEADZONE:
            left = game.pad_axis_x < 0
            right = not left
            run_strength = clamp(
                (abs(game.pad_axis_x) - PAD_RUN_DEADZONE) / (PAD_RUN_FULL_TILT - PAD_RUN_DEADZONE),
                0.0, 1.0,
            )
        return cls(
            left=left,
            right=right,
            up=up,
            down=bool(keys[pygame.K_DOWN] or keys[pygame.K_s]
                      or game.pad_axis_y > PAD_CLIMB_DEADZONE or game.pad_hat_y < 0),
            jump_held=keyboard_up or hop_held,
            hop_held=hop_held,
            jump_pressed=bool(game.jump_pressed),
            hop_pressed=bool(game.space_pressed),
            quick_tap=bool(game.quick_jump_tap),
            run_strength=run_strength,
        )

    @property
    def axis_x(self) -> int:
        """-1, 0 albo 1; przeciwne kierunki naraz znoszą się."""
        return int(self.right) - int(self.left)

    @property
    def move_x(self) -> float:
        return self.axis_x * self.run_strength

    @property
    def axis_y(self) -> int:
        """-1 w górę, 1 w dół; góra ma pierwszeństwo."""
        return -1 if self.up else 1 if self.down else 0

    @property
    def any_direction(self) -> bool:
        return self.left or self.right or self.up or self.down


class Player:
    def __init__(self, x: float, bottom: float, skin: str):
        self.rect = pygame.Rect((0, 0), PLAYER_SIZE)
        self.rect.centerx = int(x)
        self.rect.bottom = int(bottom)
        self.pos = pygame.Vector2(self.rect.x, self.rect.y)
        self.vel = pygame.Vector2(0, 0)
        self.facing = 1
        self.skin = skin
        self.grounded = False
        self.was_grounded = True
        self.on_ladder = False
        self.ladder_regrab_at = 0
        self.last_grounded_at = NEVER
        self.jump_pressed_at = NEVER
        self.buffered_short_jump = False
        self.jump_was_held = False
        # Skrócenie skoku po puszczeniu przycisku dotyczy tylko własnego skoku,
        # nie sprężyny, odbicia od wroga ani odrzutu po trafieniu.
        self.jump_cut_armed = False
        # Lot po odskoku z drabiny: skok steruje wtedy tylko Spacja / „A”.
        self.ladder_hop = False
        self.step_index = 0
        self.death_angle = 0.0
        self.walk_phase = 0.0
        self.shoot_pose_until = NEVER
        self.climb_anim = 0.0
        self.climb_frame = 0
        self.run_dust_t = 0.0
        self.land_at = NEVER
        self.land_impact = 0.0
        self.turn_at = NEVER
        self.anim_lean = 0.0
        self.drop_through_until = 0
        self.slow_until = 0
        self.slow_factor = 1.0
        self.hit_react_started_at = NEVER
        self.hit_react_until = NEVER
        self.hit_react_direction = 1
        self.hit_flash_color = RED
        # Powidoki Gwiazdy Szeryfa: (obraz, x, y w świecie, chwila powstania).
        self.star_ghosts: list[tuple[pygame.Surface, float, float, int]] = []
        self.star_ghost_at = NEVER

    def sync_pos_from_rect(self):
        self.pos.update(self.rect.x, self.rect.y)

    def leave_ground(self, vel_y: float | None = None):
        """Wymuszone opuszczenie ziemi (sprężyna, odbicie, odrzut).

        Coyote time należy do zejścia z krawędzi o własnych siłach; po
        wymuszonym wybiciu wciśnięcie skoku nie może nadpisać prędkości
        słabszym skokiem ani dać „podwójnego skoku” w powietrzu.
        """
        self.grounded = False
        self.last_grounded_at = NEVER
        self.jump_cut_armed = False
        if vel_y is not None:
            self.vel.y = vel_y

    def teleport(self, x, bottom):
        self.rect.centerx = int(x)
        self.rect.bottom = int(bottom)
        self.sync_pos_from_rect()
        self.vel.update(0, 0)
        self.grounded = False
        self.on_ladder = False
        self.ladder_regrab_at = 0
        self.last_grounded_at = NEVER
        self.jump_pressed_at = NEVER
        self.buffered_short_jump = False
        self.jump_was_held = False
        self.jump_cut_armed = False
        self.ladder_hop = False
        self.was_grounded = True
        self.drop_through_until = 0

    def trigger_damage_reaction(self, now: int, from_x: float, color=RED):
        """Uruchom krótki odskok i błysk na samym sprite'cie gracza."""
        if from_x < self.rect.centerx:
            direction = 1
        elif from_x > self.rect.centerx:
            direction = -1
        else:
            direction = -self.facing
        self.hit_react_started_at = now
        self.hit_react_until = now + HURT_REACTION_MS
        self.hit_react_direction = direction
        self.hit_flash_color = tuple(color)

    # ------------------------------ symulacja ------------------------------

    def update(self, game: "GameSession", dt: float, now: int, controls: PlayerInput | None = None) -> bool:
        """Wykonaj krok ruchu i zwróć, czy gracz właśnie się wybił."""
        if controls is None:
            controls = PlayerInput.read(game)
        if controls.jump_pressed:
            self.jump_pressed_at = now
            self.buffered_short_jump = controls.quick_tap and not controls.jump_held
        elif self.jump_was_held and not controls.jump_held and now - self.jump_pressed_at < BUFFER_MS:
            self.buffered_short_jump = True

        self._update_ladder_grip(game.world.ladders, controls, now)
        if self.on_ladder:
            return self._climb(game, controls, dt, now)

        self._drop_through_ledge(game, controls, now)
        self._run(game, controls, dt, now)
        jumped = self._jump(game, controls, now)
        if (jumped and controls.hop_pressed and (controls.up or controls.down)
                and self.rect.collidelist(game.world.ladders) != -1):
            self.ladder_regrab_at = now + LADDER_REGRAB_MS
        self._shape_jump(controls)
        self._apply_gravity(controls, dt)

        fall_speed = self.vel.y
        game.move_player(self, dt, climbing=False)

        self._land(game, fall_speed, now)
        self._animate(game, dt)
        return jumped

    def _speed_factor(self, now: int) -> float:
        """Mnożnik prędkości: poniżej 1, dopóki trwa spowolnienie."""
        return self.slow_factor if now < self.slow_until else 1.0

    def _update_ladder_grip(self, ladders: list[pygame.Rect], controls: PlayerInput, now: int) -> None:
        touching = self.rect.collidelist(ladders) != -1
        # Na przecięciu drabiny i półki Spacja / A ma pierwszeństwo
        # nad wejściem na drabinę, ale nadal pozwala odskoczyć z jej środka.
        if (touching and not self.on_ladder and (controls.up or controls.down)
                and not controls.hop_pressed
                and now >= max(self.ladder_regrab_at, self.drop_through_until)):
            self.on_ladder = True
            self.jump_pressed_at = NEVER
        if self.on_ladder and not touching:
            self.on_ladder = False

    def _climb(self, game: "GameSession", controls: PlayerInput, dt: float, now: int) -> bool:
        factor = self._speed_factor(now)
        self.vel.y = CLIMB_SPEED * factor * controls.axis_y
        self.vel.x = CLIMB_SIDE_SPEED * factor * controls.move_x
        # Kierunek patrzenia zostaje taki, z jakim gracz wszedł na drabinę
        # (zmienia go tylko świadomy ruch w bok), żeby strzał z drabiny
        # nie leciał zawsze w prawo.
        if controls.move_x:
            self.facing = 1 if controls.move_x > 0 else -1
        self.anim_lean = 0.0
        if controls.any_direction:
            self.climb_anim += dt
            if self.climb_anim >= CLIMB_FRAME_SECONDS:
                self.climb_anim = 0
                self.climb_frame = 1 - self.climb_frame
        self.ladder_hop = False
        if controls.hop_pressed:
            self._hop_off_ladder(game, controls, now)
        self.jump_was_held = self._jump_held(controls)
        # Drabina podtrzymuje gracza jak podłoże: zejście z niej na ziemię
        # nie jest lądowaniem po upadku.
        self.was_grounded = True
        game.move_player(self, dt, climbing=True)
        return controls.hop_pressed

    def _hop_off_ladder(self, game: "GameSession", controls: PlayerInput, now: int):
        self.on_ladder = False
        self.ladder_regrab_at = now + LADDER_REGRAB_MS
        self.vel.y = game.jump_velocity * LADDER_JUMP_FACTOR
        if controls.quick_tap and not controls.hop_held:
            self.vel.y *= JUMP_CUT_FACTOR
        self.jump_pressed_at = NEVER
        self.last_grounded_at = NEVER
        self.jump_cut_armed = True
        self.ladder_hop = True
        game.sounds.play("jump")

    def _stands_on_ledge(self, game: "GameSession") -> bool:
        return any(
            self.rect.right > support.left + 2
            and self.rect.left < support.right - 2
            and abs(self.rect.bottom - support.top) <= LEDGE_STAND_TOLERANCE_PX
            for support in game.world.one_way_near(self.rect, LEDGE_STAND_TOLERANCE_PX)
        )

    def _drop_through_ledge(self, game: "GameSession", controls: PlayerInput, now: int):
        """Dół + Spacja: zejście przez półkę, na której gracz faktycznie stoi.

        Zwykłe podłoże pozostaje nieprzenikalne.
        """
        if not (controls.down and controls.hop_pressed and self.grounded
                and self._stands_on_ledge(game)):
            return
        self.drop_through_until = now + DROP_THROUGH_MS
        self.jump_pressed_at = NEVER
        self.last_grounded_at = NEVER
        self.grounded = False
        self.pos.y += DROP_THROUGH_NUDGE_PX
        self.rect.y = int(self.pos.y)

    def _run(self, game: "GameSession", controls: PlayerInput, dt: float, now: int):
        """Przyspieszenie w stronę prędkości docelowej albo opór bez sterowania."""
        direction = controls.axis_x
        target = controls.move_x * MOVE_SPEED * self._speed_factor(now)
        previous_facing = self.facing
        if direction:
            self.facing = direction

        if self.facing != previous_facing and self.grounded:
            self.turn_at = now
            # Gwałtowny zwrot w biegu: obłoczek kurzu spod butów.
            if abs(self.vel.x) > TURN_DUST_MIN_SPEED:
                game.particle_burst(self.rect.centerx, self.rect.bottom - 2, CREAM, 3, 80, upward=True)
                # Buty ślizgają się jeszcze w starą stronę — tam leci kurz.
                game.dust_puff(self.rect.centerx, self.rect.bottom - 2, 2, 95,
                               direction=1 if self.vel.x > 0 else -1)

        if target != 0:
            acceleration = ACCEL if self.grounded else AIR_ACCEL
            if self.vel.x * target < 0:
                # Zwrot: hamowanie przeciwnego pędu jest mocniejsze niż samo
                # rozpędzanie, więc zmiana kierunku jest natychmiast czytelna.
                acceleration *= TURN_ACCEL_BOOST if self.grounded else AIR_TURN_ACCEL_BOOST
            self.vel.x = approach(self.vel.x, target, acceleration * dt)
        else:
            drag = DRAG if self.grounded else AIR_DRAG
            self.vel.x = approach(self.vel.x, 0.0, drag * dt)

    def _jump(self, game: "GameSession", controls: PlayerInput, now: int) -> bool:
        """Skok z bufora wciśnięcia i coyote time."""
        if self.grounded:
            self.last_grounded_at = now
        buffered = now - self.jump_pressed_at < BUFFER_MS
        can_leave_ground = now - self.last_grounded_at < COYOTE_MS
        if not (buffered and can_leave_ground):
            return False
        short = self.buffered_short_jump and not controls.jump_held
        self.vel.y = game.jump_velocity * (JUMP_CUT_FACTOR if short else 1.0)
        self.jump_pressed_at = NEVER
        # Coyote time należy do jednego zejścia z krawędzi, nigdy do drugiego skoku.
        self.last_grounded_at = NEVER
        self.grounded = False
        self.jump_cut_armed = not short
        self.ladder_hop = False
        game.particle_burst(self.rect.centerx, self.rect.bottom - 2, CREAM, 3, 85, upward=True)
        game.dust_puff(self.rect.centerx, self.rect.bottom - 2, 2, 64)
        game.sounds.play("jump")
        return True

    def _shape_jump(self, controls: PlayerInput):
        """Zmienna wysokość skoku: puszczenie przycisku w locie w górę ucina prędkość.

        Krótkie naciśnięcie z bufora jest uwzględniane już przy odbiciu.
        """
        if self.vel.y >= 0:
            self.jump_cut_armed = False
        elif (self.jump_cut_armed and self.jump_was_held
              and not self._jump_held(controls) and self.vel.y < -JUMP_CUT_MIN_RISE):
            self.vel.y *= JUMP_CUT_FACTOR
            self.jump_cut_armed = False
        self.jump_was_held = self._jump_held(controls)

    def _jump_held(self, controls: PlayerInput) -> bool:
        return controls.hop_held if self.ladder_hop else controls.jump_held

    def _apply_gravity(self, controls: PlayerInput, dt: float):
        """Grawitacja z zawisem w szczycie i szybszym opadaniem niż wznoszeniem."""
        scale = 1.0
        if not self.grounded and self._jump_held(controls) and abs(self.vel.y) < APEX_HANG_SPEED:
            scale = APEX_GRAVITY_FACTOR
        self.vel.y += GRAVITY * scale * dt
        if self.vel.y > 0:
            self.vel.y += EXTRA_FALL_GRAVITY * scale * dt
        self.vel.y = min(self.vel.y, MAX_VEL_Y)

    def _land(self, game: "GameSession", fall_speed: float, now: int):
        if self.grounded and not self.was_grounded and fall_speed > LANDING_FX_MIN_SPEED:
            self.land_at = now
            self.land_impact = impact = clamp(
                0.35 + (fall_speed - LANDING_FX_MIN_SPEED) / LANDING_FX_FULL_RANGE, 0.35, 1.0)
            # Im mocniejszy upadek, tym więcej kurzu i dalej się rozchodzi.
            game.particle_burst(self.rect.centerx, self.rect.bottom - 3, CREAM,
                                3 + int(4 * impact), 105, upward=True)
            game.dust_puff(self.rect.centerx, self.rect.bottom - 2,
                           2 + 2 * int(impact * 2.4), 75 + 110 * impact, size=5.5 + 3.5 * impact)
            game.spawn_ring(self.rect.centerx, self.rect.bottom - 2, 4, 30, 0.28, CREAM, 2)
            game.sounds.land(impact)
            if impact >= HARD_LANDING_IMPACT:
                # Upadek z dużej wysokości czuć w kadrze i w padzie.
                game.shake(2.0 + 2.5 * impact, 110)
                game.app.rumble(0.3 * impact, 70)
        if self.grounded:
            self.ladder_hop = False
        self.was_grounded = self.grounded

    def _animate(self, game: "GameSession", dt: float):
        # Pochylenie sylwetki: do przodu w biegu, do tyłu przy hamowaniu
        # i zawracaniu (prędkość przeciwna do kierunku patrzenia).
        lean_px = RUN_LEAN_PX if self.grounded else AIR_LEAN_PX
        lean_target = lean_px * clamp(self.vel.x * self.facing / MOVE_SPEED, -1.0, 1.0)
        self.anim_lean += (lean_target - self.anim_lean) * min(1.0, dt * LEAN_RESPONSE)

        speed = abs(self.vel.x)
        if self.grounded and speed > WALK_ANIM_MIN_SPEED:
            # Tempo kroków rośnie z prędkością, więc stopy nie „ślizgają się”
            # przy rozpędzaniu, hamowaniu ani spowolnieniu.
            pace = clamp(speed / MOVE_SPEED, 0.45, 1.2)
            self.walk_phase += dt * WALK_CYCLE_SPEED * pace
            # Jeden cichy krok na każde postawienie stopy (pół cyklu chodu).
            step_index = int(self.walk_phase / math.pi)
            if step_index != self.step_index:
                self.step_index = step_index
                game.sounds.step()
        elif self.grounded:
            self.walk_phase = 0.0
            self.step_index = 0

        # Drobinki kurzu spod butów podczas szybkiego biegu.
        if self.grounded and speed > RUN_DUST_MIN_SPEED:
            self.run_dust_t -= dt
            if self.run_dust_t <= 0:
                self.run_dust_t = RUN_DUST_INTERVAL
                game.dust_puff(
                    self.rect.centerx - self.facing * 12, self.rect.bottom - 2,
                    1, 46, direction=-self.facing, size=4.6,
                )
        else:
            self.run_dust_t = RUN_DUST_FIRST_DELAY

    # ------------------------------ rysowanie ------------------------------

    def _draw_star_ghosts(self, surface, img, world_x, world_y, cam_x, cam_y, now, active):
        """Złote powidoki za postacią pod ochroną Gwiazdy Szeryfa.

        Czysto wizualne: pokazują pęd i „moc” ochrony, nie zmieniają hitboxu.
        """
        ghosts = [ghost for ghost in self.star_ghosts if 0 <= now - ghost[3] < STAR_GHOST_LIFE_MS]
        moving = (abs(self.vel.x) > STAR_GHOST_MIN_SPEED
                  or abs(self.vel.y) > STAR_GHOST_MIN_SPEED * 2)
        if active and moving and now - self.star_ghost_at >= STAR_GHOST_INTERVAL_MS:
            self.star_ghost_at = now
            ghost = img.copy()
            ghost.fill((255, 214, 120, 255), special_flags=pygame.BLEND_RGBA_MULT)
            ghost.fill((70, 48, 0, 0), special_flags=pygame.BLEND_RGB_ADD)
            ghosts.append((ghost, world_x, world_y, now))
        self.star_ghosts = ghosts
        for ghost, ghost_x, ghost_y, born in ghosts:
            fade = 1.0 - (now - born) / STAR_GHOST_LIFE_MS
            ghost.set_alpha(int(STAR_GHOST_ALPHA * fade * fade))
            surface.blit(ghost, (int(ghost_x - cam_x), int(ghost_y - cam_y)))

    def draw(self, surface, assets: "Assets", cam_x, cam_y, now, invulnerable=False, immortal=False):
        profile = CHARACTER_PROFILES.get(self.skin, CHARACTER_PROFILES["A"])
        prefix = profile["prefix"]
        sprite_scale = HUMAN_SPRITE_SCALE * profile["scale"]
        if self.on_ladder:
            key = f"{prefix}_climb{1 if self.climb_frame == 0 else 2}"
        elif now < self.shoot_pose_until:
            key = f"{prefix}_shoot"
        elif not self.grounded:
            key = f"{prefix}_jump"
        else:
            key = f"{prefix}_stand"

        flip = self.facing < 0 and not self.on_ladder
        running = self.grounded and abs(self.vel.x) > 20 and not self.on_ladder
        shooting = now < self.shoot_pose_until

        step = None
        breathe = 0.0
        lean = 0.0
        sx = sy = 1.0
        x_offset = 0.0
        bob = 0.0

        if running:
            step = int((self.walk_phase % math.tau) / (math.tau / WALK_FRAME_COUNT))
        elif self.grounded and not self.on_ladder and not shooting:
            # Spokojny oddech w bezruchu — postać nie wygląda jak zamrożona.
            breathe = math.sin(now / IDLE_BREATH_MS * math.tau)

        if not self.on_ladder:
            lean = self.anim_lean
            since_land = now - self.land_at
            if self.grounded and 0 <= since_land < LAND_SQUASH_MS:
                # Sprężynujące lądowanie: mocny squash, lekkie odbicie w górę
                # i wygaszenie — siła zależy od prędkości upadku.
                t = since_land / LAND_SQUASH_MS
                wobble = (1.0 - t) * math.exp(-2.5 * t) * math.cos(t * math.pi * 2.2)
                amount = wobble * self.land_impact
                sy = 1.0 - 0.17 * amount
                sx = 1.0 + 0.19 * amount
            elif not self.grounded:
                if self.vel.y < 0:
                    # Wybicie: rozciągnięcie, zanikające przy szczycie skoku.
                    k = clamp(-self.vel.y / abs(JUMP_VEL), 0.0, 1.0)
                    sy, sx = 1.0 + 0.09 * k, 1.0 - 0.06 * k
                else:
                    # Opadanie: delikatne wydłużenie przy dużej prędkości.
                    k = clamp((self.vel.y - 150) / 750, 0.0, 1.0)
                    sy, sx = 1.0 + 0.05 * k, 1.0 - 0.035 * k

            since_turn = now - self.turn_at
            if self.grounded and 0 <= since_turn < TURN_SQUASH_MS:
                # Zawrócenie: sylwetka na moment się zwęża, jakby się obracała.
                k = 1.0 - since_turn / TURN_SQUASH_MS
                sx *= 1.0 - 0.18 * k * k

            if shooting:
                # Odrzut rewolweru: krótki odskok i odchylenie do tyłu.
                t = clamp(1.0 - (self.shoot_pose_until - now) / SHOOT_POSE_MS, 0.0, 1.0)
                recoil = (1.0 - t) ** 3
                lean -= 9.0 * recoil
                x_offset -= self.facing * 3.0 * recoil

        reaction_offset = 0.0
        reaction_remaining = 0.0
        if now < self.hit_react_until:
            elapsed = now - self.hit_react_started_at
            progress = clamp(elapsed / HURT_REACTION_MS, 0.0, 1.0)
            reaction_remaining = 1.0 - progress
            reaction_offset = self.hit_react_direction * math.sin(progress * math.pi) * 13.0
            bob -= math.sin(progress * math.pi) * 2.0
            # Głowa „zostaje w tyle” za odrzuconym ciałem (zamiast obrotu
            # całej bitmapy, który zmieniał jej rozmiar i środek).
            world_lean = -self.hit_react_direction * 14.0 * reaction_remaining
            lean += world_lean * (1 if not flip else -1)

        img, anchor_x, anchor_y = assets.character_pose(
            key, sprite_scale, flip,
            step=step, stride=profile["stride"], breathe=breathe,
            lean=lean, sx=sx, sy=sy,
        )

        if immortal:
            pulse = 0.5 + 0.5 * math.sin(now * 0.008)
            glow_rect = pygame.Rect(0, 0, 96, 106)
            glow_rect.center = (int(self.rect.centerx - cam_x), int(self.rect.centery - cam_y))
            glow = pygame.Surface(glow_rect.size, pygame.SRCALPHA)
            pygame.draw.ellipse(glow, (255, 220, 70, int(48 + 40 * pulse)), glow.get_rect())
            pygame.draw.ellipse(glow, (255, 240, 160, int(90 + 90 * pulse)), glow.get_rect(), 3)
            surface.blit(glow, glow_rect)

        if invulnerable and (now // 100) % 2 == 0:
            img = img.copy()
            img.set_alpha(100)

        # Kotwica pozy to środek stóp — niezależnie od klatki, squashu czy
        # pochylenia buty zawsze stoją dokładnie na krawędzi hitboxu.
        x = self.rect.centerx - cam_x - anchor_x + reaction_offset + x_offset
        y = self.rect.bottom - cam_y - anchor_y + bob
        self._draw_star_ghosts(surface, img, x + cam_x, y + cam_y, cam_x, cam_y, now,
                               immortal and not self.death_angle)
        if self.death_angle:
            # Animacja śmierci: obrót wokół środka sylwetki.
            center = (x + img.get_width() / 2, y + img.get_height() / 2)
            img = pygame.transform.rotate(img, self.death_angle)
            x = center[0] - img.get_width() / 2
            y = center[1] - img.get_height() / 2
        surface.blit(img, (int(x), int(y)))

        # Błysk jest ograniczony do maski postaci: tło i reszta sceny nie
        # robią się czerwone, więc kierunek trafienia pozostaje czytelny.
        if reaction_remaining:
            flash = img.copy()
            flash.fill((*self.hit_flash_color, 255), special_flags=pygame.BLEND_RGBA_MULT)
            base_alpha = img.get_alpha() if img.get_alpha() is not None else 255
            flash.set_alpha(min(base_alpha, int(175 * reaction_remaining)))
            surface.blit(flash, (int(x), int(y)))
