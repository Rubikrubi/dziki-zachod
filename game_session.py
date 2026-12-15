# -*- coding: utf-8 -*-
"""Sesja gry na jednej planszy: stan, sterowanie, aktualizacja, zbieranie, sklep i checkpointy."""

from __future__ import annotations

import math
import random

import pygame

from camera import Camera
from checkpoint_compat import can_resume_older_checkpoint
from effects import Crater, DefeatFx, Particle, PickupFx, Popup, Puff, Ring
from enemies import EnemyProjectile
from entities import Bullet, Checkpoint, Chest, CoinBox, DynamiteStick, Pickup, Shop
from gamemath import clamp, distance
from levels import LEVELS, TILE
from player import Player, PlayerInput
from tuning import (
    ARTIFACT_SCORE, BANK_VAULT_COINS, BANK_VAULT_SCORE, BOSS_SLOWMO_EASE_MS, BOSS_SLOWMO_SCALE,
    BULLET_LIFE_MS, COIN_STREAK_MS, COIN_VALUE, CREAM, DEATH_GRAVITY,
    DEATH_SPIN_DEG, DUMDUM_PACK_SIZE, DUST, FIRE_COOLDOWN_MS, GEM_COINS, GEM_MIN, GOLD, GREEN,
    HEART_FULL_SCORE, JUMP_KEYS, JUMP_VEL, LEVEL_BONUS_BASE, LEVEL_BONUS_PER_HEART, MAX_AMMO, RED,
    SHERIFF_STAR_MS, SHOP_AMMO_PACK, SHOP_DYNAMITE_PACK, SHOP_STOCK, SPRING_VEL, STORY_REWARD_COINS,
    STORY_REWARD_SCORE, TUTORIAL_DONE_MS, TUTORIAL_MIN_STEP_MS, UPGRADE_DEFS, UPGRADE_OFFERS, WHITE,
)
from config import HEIGHT, WIDTH
from ui_layout import (
    PAUSE_BUTTON_RECTS, RESULT_CARD_MS, RESULT_SKIP_AFTER_MS, SHOP_PANEL_RECT, SHOP_ROW_RECTS,
    format_coins, gold_time_limit_ms,
)
from save_io import sanitize_upgrades
from world import World, pickup_look
from session_combat import GameSessionCombatMixin
from session_physics import GameSessionPhysicsMixin
from session_draw import GameSessionDrawMixin

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app import App


class GameSession(GameSessionCombatMixin, GameSessionPhysicsMixin, GameSessionDrawMixin):
    def __init__(
        self,
        app: "App",
        level_index=0,
        score=0,
        hearts=None,
        ammo=None,
        dynamites=0,
        dumdum=0,
        upgrades=None,
        checkpoint=None,
        coins=0,
        collected_collectibles=0,
        *,
        show_intro: bool = True,
    ):
        self.app = app
        self.step_time: int | None = None
        self.assets = app.assets
        self.sounds = app.sounds
        self.level_index = level_index
        self.world = World(
            LEVELS[level_index],
            level_index,
            app.save.get("difficulty", "normal"),
        )
        self.upgrades = sanitize_upgrades(upgrades)
        self.shield_charges = self.upgrades.get("shield", 0)
        self.level_origin_x = float(self.world.spawn.x)
        if (not isinstance(checkpoint, dict) or checkpoint.get("level") != level_index
                or not 0 <= checkpoint.get("x", -1) <= self.world.world_w
                or not 0 <= checkpoint.get("bottom", -1) <= self.world.world_h):
            checkpoint = None
        if checkpoint is not None:
            self.shield_charges = min(self.shield_charges, checkpoint.get("shield_charges", self.shield_charges))
            layout_version = self.world.level.get("layout_version", 0)
            if (checkpoint.get("layout_version", 0) != layout_version
                    and not can_resume_older_checkpoint(self.world, checkpoint)):
                # W nowym układzie stare pozycje i stan obiektów już nie pasują.
                checkpoint = {
                    "level": level_index,
                    "x": self.world.spawn.x,
                    "bottom": self.world.spawn.y,
                    "coins": checkpoint.get("coins", coins),
                }
                collected_collectibles = 0
        self.score = score
        self.max_hearts = self.world.rules.hearts
        self.hearts = self.max_hearts if hearts is None else max(1, min(self.max_hearts, int(hearts)))
        starting_ammo = self.world.rules.start_ammo
        ammo_floor = 0 if checkpoint is not None else starting_ammo
        self.ammo = starting_ammo if ammo is None else max(ammo_floor, int(ammo))
        self.refresh_upgrade_stats()
        self.dynamites = max(0, int(dynamites))
        # DUM-DUM jest osobnym zapasem kupowanym w sklepie i nie powinien
        # znikać podczas przejścia do kolejnej planszy.
        self.dumdum = max(0, int(dumdum))
        self.coin_count = max(0, int(checkpoint.get("coins", coins) if isinstance(checkpoint, dict) else coins))
        treasure_kinds = {"coin", "gem", "artifact"}
        self.collectibles_total = sum(item.kind in treasure_kinds for item in self.world.pickups)
        self.collectibles_total += sum(box.coins for box in self.world.coin_boxes) + len(self.world.chests)
        saved_collectibles = checkpoint.get("collectibles", collected_collectibles) if isinstance(checkpoint, dict) else collected_collectibles
        self._restore_checkpoint_world(checkpoint)
        if checkpoint is not None:
            saved_spawn = self.world.checkpoint_position(float(checkpoint["x"]), float(checkpoint["bottom"]))
            if saved_spawn is not None:
                self.world.spawn.update(saved_spawn)
                for saved_cp in self.world.checkpoints:
                    if saved_cp.x == saved_spawn[0] and abs(saved_cp.bottom - saved_spawn[1]) <= TILE:
                        saved_cp.active = True
        if isinstance(checkpoint, dict) and any(
            field in checkpoint
            for field in ("collected_pickups", "coin_boxes", "opened_chests", "purchased_shops")
        ):
            restored_collectibles = sum(
                item.kind in treasure_kinds and not item.active
                for item in self.world.pickups
            )
            restored_collectibles += sum(3 - box.coins for box in self.world.coin_boxes)
            restored_collectibles += sum(chest.opened for chest in self.world.chests)
            self.collectibles_collected = max(
                0, min(self.collectibles_total, restored_collectibles)
            )
        else:
            self.collectibles_collected = max(0, min(self.collectibles_total, int(saved_collectibles)))
        self.immortal = False
        self.invuln_until = 0
        self.damage_flash_until = 0
        self.shield_flash_until = 0
        self.combat_flash_until = 0
        self.combat_flash_color = GOLD
        self.hitstop_until = 0
        self.slowmo_until = 0
        self.dead = False
        self.level_done = False
        self.transition_at = 0
        self.death_at = 0
        self.death_retry_at: int | None = None
        self.last_shot_at = -9999
        self.last_plant_at = -9999
        self.last_boss_hint = -9999
        self.player = Player(self.world.spawn.x, self.world.spawn.y, app.save.get("skin", "A"))
        self.bullets: list[Bullet] = []
        self.enemy_projectiles: list[EnemyProjectile] = []
        self.sticks: list[DynamiteStick] = []
        self.craters: list[Crater] = []
        self.popups: list[Popup] = []
        self.particles: list[Particle] = []
        self.rings: list[Ring] = []
        self.birds: list[dict] = []
        self.next_flock_at = pygame.time.get_ticks() + 5000
        self.muzzle_until = 0
        self.muzzle_pos = (0.0, 0.0)
        self.motes = [
            {
                "x": random.uniform(0, WIDTH),
                "y": random.uniform(0, HEIGHT),
                "vx": -random.uniform(4, 16),
                "vy": random.uniform(-4, 5),
                "r": random.uniform(1.0, 2.4),
                "a": random.randint(18, 42),
                "ph": random.uniform(0, math.tau),
            }
            for _ in range(34)
        ]
        self._dust_layer = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        self.shake_until = 0
        self.shake_strength = 0
        self.shake_total_ms = 1
        self.shake_seed = 0.0
        self.defeat_fx: list[DefeatFx] = []
        self.coin_streak = 0
        self.coin_streak_until = 0
        self.respawn_fade_at = -9999
        self.camera = Camera()
        # Kadr od pierwszej klatki stoi na graczu, zamiast dojeżdżać z rogu mapy.
        self.camera.snap(
            self.player.rect, (self.world.world_w, self.world.world_h), (WIDTH, HEIGHT),
        )
        self.combo = 0
        self.combo_until = 0
        self.clean_streak = 0
        self.damage_taken = isinstance(checkpoint, dict) and checkpoint.get("damage_taken", False)
        self.level_medal = None
        self.level_done_at = 0
        self.level_gold_limit_ms = 0
        self.level_new_best_time = False
        self.level_campaign_record = False
        self.level_previous_best_ms = 0
        self.level_elapsed_ms = 0
        self.level_completion_percent = 0
        self.level_completion_bonus = 0
        self.level_clean_bonus = 0
        self.context_tip = None
        self.context_tip_started_at = 0
        self.context_tip_until = 0
        self.tips_seen = set(str(value) for value in app.save.get("tips_seen", []))
        self.reset_frame_inputs()
        # Strzał może być przytrzymany. `shoot_pressed` pozostaje impulsem
        # pierwszej klatki, a `shoot_held` pozwala broni rytmicznie strzelać
        # zgodnie z FIRE_COOLDOWN_MS bez zależności od autorepeat klawiatury.
        self.shoot_held = False
        self.shoot_sources: set[tuple[str, int]] = set()
        # DUM-DUM to rzadki zasób przeciw bossowi. Nie wybieramy go
        # automatycznie po zakupie, żeby zwykła walka nie zużywała go przez
        # przypadek. Stan dotyczy tylko bieżącej planszy i zawsze zaczyna od
        # standardowej amunicji.
        self.use_dumdum = False
        self.active_shop: Shop | None = None
        self.shop_selected = 0
        self.pause_selected = 0
        self.skills_open = False
        self.pad_axis_x = 0.0
        self.pad_axis_y = 0.0
        self.pad_hat_x = 0
        self.pad_hat_y = 0
        self.pad_jump_held = False
        self.level_start_score = score
        self.level_start_hearts = self.hearts
        self.level_start_ammo = self.ammo
        self.level_start_dynamites = self.dynamites
        self.level_start_dumdum = self.dumdum
        self.level_start_upgrades = self.upgrades.copy()
        self.level_start_spawn = (float(self.world.spawn.x), float(self.world.spawn.y))
        self.level_start_coins = self.coin_count
        self.level_start_collectibles = self.collectibles_collected
        self.show_intro = show_intro
        self.scene_started_at = pygame.time.get_ticks()
        star_ms = min(SHERIFF_STAR_MS, checkpoint.get("star_ms", 0)) if checkpoint is not None else 0
        self.star_until = self.scene_started_at + star_ms if star_ms else 0
        elapsed = checkpoint.get("elapsed_ms", 0) if isinstance(checkpoint, dict) else 0
        self.level_started_at = self.scene_started_at - elapsed
        # Zegar poziomu zatrzymuje się razem z pauzą. Bez osobnego znacznika
        # wejścia do pauzy czas medalowy obejmowałby także menu opcji.
        self.pause_started_at: int | None = None
        self.banner_until = self.scene_started_at + (1800 if show_intro else 0)
        self.tutorial_step = 0 if app.save.get("tutorials", True) and level_index == 0 else -1
        self.tutorial_step_started_at = self.banner_until
        self.tutorial_complete_until = 0
        self.tutorial_origin_x = float(self.player.rect.centerx)
        self.tutorial_actions = {"move": False, "jump": False, "shoot": False}
        # Stan zapisany w checkpointcie jest też bazą dla retry po śmierci.
        self.level_start_world_state = self.world_progress_snapshot()

    @staticmethod
    def _progress_point_key(kind: str, x: float, y: float):
        return kind, round(float(x), 2), round(float(y), 2)

    def _restore_checkpoint_world(self, checkpoint):
        """Odtwórz jednorazowe obiekty zapisane w checkpointcie.

        Starsze zapisy nie mają tych pól i wtedy świat zachowuje się jak
        wcześniej — wszystkie obiekty startują ponownie aktywne.
        """
        if not isinstance(checkpoint, dict):
            return

        defeated = {
            self._progress_point_key(item["kind"], item["x"], item["y"])
            for item in checkpoint.get("defeated_enemies", [])
        }
        for enemy in self.world.enemies:
            if self._progress_point_key(enemy.type, enemy.base_x, enemy.base_y) in defeated:
                enemy.active = False

        opened = {(item["x"], item["y"]) for item in checkpoint.get("destroyed_walls", [])}
        self.world.remove_destructible_walls(opened)

        collected = set()
        for item in checkpoint.get("collected_pickups", []):
            if not isinstance(item, dict):
                continue
            try:
                collected.add(self._progress_point_key(item["kind"], item["x"], item["y"]))
            except (KeyError, TypeError, ValueError, OverflowError):
                continue
        for pickup in self.world.pickups:
            key = self._progress_point_key(pickup.kind, pickup.x, pickup.y)
            if key in collected:
                pickup.active = False
        if self.world.story is not None:
            self.world.story.open_shortcut(self.world)

        for saved in checkpoint.get("coin_boxes", []):
            if not isinstance(saved, dict):
                continue
            try:
                sx = float(saved["x"])
                sy = float(saved["y"])
                saved_coins = max(0, min(3, int(saved["coins"])))
            except (KeyError, TypeError, ValueError, OverflowError):
                continue
            for box in self.world.coin_boxes:
                if abs(box.rect.centerx - sx) < 2 and abs(box.rect.centery - sy) < 2:
                    box.coins = saved_coins
                    break

        for field, collection, attr, y_attr in (
            ("opened_chests", self.world.chests, "opened", "bottom"),
            ("purchased_shops", self.world.shops, "purchased", "bottom"),
        ):
            saved_points = set()
            for item in checkpoint.get(field, []):
                if not isinstance(item, dict):
                    continue
                try:
                    saved_points.add((round(float(item["x"]), 2), round(float(item[y_attr]), 2)))
                except (KeyError, TypeError, ValueError, OverflowError):
                    continue
            for obj in collection:
                if (round(float(obj.x), 2), round(float(getattr(obj, y_attr)), 2)) in saved_points:
                    setattr(obj, attr, True)

    def world_progress_snapshot(self) -> dict:
        """Zwróć mały, stabilny zapis jednorazowego stanu planszy."""
        walls = {tile.rect.topleft for tile in self.world.tiles if tile.kind == "destructible"}
        return {
            "layout_version": self.world.level.get("layout_version", 0),
            "coins": max(0, int(self.coin_count)),
            "collectibles": max(0, int(self.collectibles_collected)),
            "elapsed_ms": max(0, self.now() - self.level_started_at),
            "damage_taken": self.damage_taken,
            "shield_charges": self.shield_charges,
            "star_ms": self.star_remaining(self.now()),
            "defeated_enemies": [
                {"kind": enemy.type, "x": enemy.base_x, "y": enemy.base_y}
                for enemy in self.world.enemies if not enemy.active
            ],
            "destroyed_walls": [
                {"x": x, "y": y} for x, y in sorted(self.world.destructible_origins - walls)
            ],
            "collected_pickups": [
                {"kind": item.kind, "x": float(item.x), "y": float(item.y)}
                for item in self.world.pickups
                if not item.active
            ],
            "coin_boxes": [
                {"x": float(box.rect.centerx), "y": float(box.rect.centery), "coins": box.coins}
                for box in self.world.coin_boxes
            ],
            "opened_chests": [
                {"x": float(chest.x), "bottom": float(chest.bottom)}
                for chest in self.world.chests
                if chest.opened
            ],
            "purchased_shops": [
                {"x": float(shop.x), "bottom": float(shop.bottom)}
                for shop in self.world.shops
                if shop.purchased
            ],
        }

    def reset_frame_inputs(self):
        self.jump_pressed = False
        self.quick_jump_tap = False
        self.space_pressed = False
        self.shoot_pressed = False
        self.dynamite_pressed = False

    def now(self) -> int:
        if self.step_time is not None:
            return self.step_time
        if self.app.paused and self.pause_started_at is not None:
            return self.pause_started_at
        return pygame.time.get_ticks()

    def set_shoot_source(self, source: tuple[str, int], held: bool):
        if held:
            self.shoot_sources.add(source)
            self.shoot_pressed = True
        else:
            self.shoot_sources.discard(source)
        self.shoot_held = bool(self.shoot_sources)

    def release_held_inputs(self):
        """Wyczyść wejścia zależne od urządzenia po utracie fokusu okna.

        Pygame nie zawsze emituje KEYUP/JOYBUTTONUP, gdy użytkownik przełączy
        się do innego programu. Bez tego po powrocie można było oddać strzał
        albo kontynuować jazdę mimo puszczenia przycisku.
        """
        self.shoot_held = False
        self.shoot_sources.clear()
        self.reset_frame_inputs()
        self.player.jump_pressed_at = -9999
        self.pad_jump_held = False
        self.pad_axis_x = 0.0
        self.pad_axis_y = 0.0
        self.pad_hat_x = 0
        self.pad_hat_y = 0

    def toggle_pause(self, *, show_skills=False):
        """Przełącz pauzę tylko podczas aktywnej rozgrywki.

        Animacja śmierci i wynik poziomu mają własne, krótkie przejście. Pauza
        w tym momencie blokowałaby zegar przejścia i mogłaby zatrzymać grę na
        ekranie końcowym bez jasnego powodu.
        """
        if self.dead or self.level_done:
            return False
        if self.app.paused and show_skills:
            self.skills_open = True
            self.sounds.play("click")
            return True
        now = pygame.time.get_ticks()
        self.app.paused = not self.app.paused
        self.skills_open = self.app.paused and show_skills
        if self.app.paused:
            self.pause_started_at = now
            self.pause_selected = 0
            self.release_held_inputs()
        elif self.pause_started_at is not None:
            paused_for = max(0, now - self.pause_started_at)
            self.shift_pause_timers(paused_for)
            self.pause_started_at = None
        self.sounds.play("click")
        return True

    @staticmethod
    def _shift_timer_value(value, paused_for: int):
        """Przesuń aktywny timestamp; 0 i wartości sentinelów pozostają gotowe."""
        if isinstance(value, (int, float)) and value > 0:
            return value + paused_for
        return value

    def shift_pause_timers(self, paused_for: int):
        """Zamroź czasowe efekty rozgrywki na czas pauzy.

        Pętla główna nie aktualizuje świata podczas pauzy, ale timestampy
        oparte o pygame.time.get_ticks() nadal rosną. Bez przesunięcia lont
        dynamitu, pociski, cooldowny AI i efekty wizualne kończyłyby się w
        tle, a po wznowieniu wykonywały się natychmiast.
        """
        paused_for = max(0, int(paused_for))
        if not paused_for:
            return

        scene_timers = (
            "banner_until",
            "tutorial_step_started_at", "tutorial_complete_until",
            "context_tip_started_at", "context_tip_until", "next_flock_at",
            "muzzle_until", "shake_until", "combo_until", "invuln_until",
            "damage_flash_until", "shield_flash_until", "combat_flash_until",
            "hitstop_until", "slowmo_until", "last_shot_at", "last_plant_at", "last_boss_hint",
            "coin_streak_until", "respawn_fade_at", "star_until",
        )
        self.level_started_at += paused_for
        self.scene_started_at += paused_for
        for name in scene_timers:
            setattr(self, name, self._shift_timer_value(getattr(self, name), paused_for))

        player_timers = (
            "jump_pressed_at", "last_grounded_at", "shoot_pose_until",
            "drop_through_until", "slow_until", "hit_react_started_at",
            "hit_react_until", "land_at", "turn_at", "ladder_regrab_at",
        )
        for name in player_timers:
            setattr(self.player, name, self._shift_timer_value(getattr(self.player, name), paused_for))

        for timers in (self.world.spring_anim, self.world.box_anim):
            for key, value in list(timers.items()):
                timers[key] = self._shift_timer_value(value, paused_for)

        enemy_timers = (
            "roaring_until", "next_roar", "flash_until", "next_attack",
            "attack_warning_until", "attack_flash_until", "dive_until", "charge_until",
            "followup_shot_at", "turn_at", "shot_at", "land_at", "alert_at",
        )
        for enemy in self.world.enemies:
            for name in enemy_timers:
                setattr(enemy, name, self._shift_timer_value(getattr(enemy, name), paused_for))

        for bullet in self.bullets:
            bullet.born = self._shift_timer_value(bullet.born, paused_for)
        for projectile in self.enemy_projectiles:
            projectile.born = self._shift_timer_value(projectile.born, paused_for)
        for stick in self.sticks:
            stick.explode_at = self._shift_timer_value(stick.explode_at, paused_for)
        for popup in self.popups:
            popup.until = self._shift_timer_value(popup.until, paused_for)
            popup.born = self._shift_timer_value(popup.born, paused_for)

    def activate_pause_action(self, index: int):
        """Uruchom jedną z pozycji menu pauzy, wspólnie dla myszy i klawiatury."""
        if index == 0:
            # Wspólna ścieżka z ESC/P przesuwa timestampy i czyści
            # pause_started_at. Samo ustawienie flagi gubiłoby czas pauzy.
            self.toggle_pause()
        elif index == 1:
            self.app.open_options("game")
        elif index == 2:
            self.sounds.play("click")
            self.app.restart_level()
        elif index == 3:
            self.sounds.play("click")
            self.app.return_to_title()

    def toggle_ammo_mode(self):
        """Przełącz zwykłe naboje i DUM-DUM bez marnowania specjalnej amunicji."""
        if self.dumdum <= 0:
            self.use_dumdum = False
            self.sounds.empty()
            self.add_message(
                "BRAK POCISKÓW DUM-DUM",
                self.player.rect.centerx,
                self.player.rect.top - 16,
                850,
                RED,
            )
            return False
        self.use_dumdum = not self.use_dumdum
        label = "DUM-DUM" if self.use_dumdum else "ZWYKŁA AMUNICJA"
        self.add_message(
            f"AMUNICJA: {label}",
            self.player.rect.centerx,
            self.player.rect.top - 16,
            850,
            GOLD if self.use_dumdum else CREAM,
        )
        self.sounds.play("click")
        return True

    def can_retry_after_death(self, now: int) -> bool:
        return self.dead and self.death_retry_at is not None and now >= self.death_retry_at

    def _handle_death_event(self, event: pygame.event.Event) -> None:
        fresh_confirm = (
            (event.type == pygame.KEYDOWN and not getattr(event, "repeat", False)
             and event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE))
            or (event.type == pygame.JOYBUTTONDOWN and event.button == 0)
        )
        if fresh_confirm and self.app.game is self and self.can_retry_after_death(self.now()):
            # Te same zasady punktu ponowienia, zapisu i ekwipunku co na ekranie
            # porażki; skrót pomija tylko resztę animacji i ekran pośredni.
            self.app.show_gameover(self)
            self.app.retry_level()

    def handle_event(self, event: pygame.event.Event) -> None:
        if self.dead:
            self._handle_death_event(event)
            return
        if self.level_done:
            self._handle_result_screen_event(event)
            return
        if self.skills_open:
            close = (
                (event.type == pygame.KEYDOWN and not getattr(event, "repeat", False)
                 and event.key in (pygame.K_u, pygame.K_ESCAPE, pygame.K_p))
                or (event.type == pygame.JOYBUTTONDOWN and event.button in (1, 7))
            )
            if close:
                self.toggle_pause()
            return
        if event.type == pygame.JOYAXISMOTION:
            if event.axis == 0:
                self.pad_axis_x = float(event.value)
            elif event.axis == 1:
                self.pad_axis_y = float(event.value)
            return
        if event.type == pygame.JOYHATMOTION:
            self.pad_hat_x, self.pad_hat_y = event.value
            if self.app.paused and self.pad_hat_y:
                self._move_pause_selection(-1 if self.pad_hat_y > 0 else 1)
            return
        if event.type == pygame.JOYBUTTONUP:
            if event.button == 0:
                self.pad_jump_held = False
                self.quick_jump_tap = self.jump_pressed
            elif event.button == 2:  # X — strzał
                self.set_shoot_source(("pad", getattr(event, "instance_id", 0)), False)
            return
        if event.type == pygame.JOYBUTTONDOWN:
            self._handle_joy_button_down(event)
            return
        if event.type == pygame.KEYDOWN:
            self._handle_keydown(event)
            return
        if event.type == pygame.KEYUP:
            if event.key in (pygame.K_x, pygame.K_f):
                self.set_shoot_source(("key", event.key), False)
            elif event.key in JUMP_KEYS:
                self.quick_jump_tap = self.jump_pressed
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self._handle_mouse_click(event)
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            self.set_shoot_source(("mouse", 1), False)

    def _move_pause_selection(self, step: int):
        self.pause_selected = (self.pause_selected + step) % len(PAUSE_BUTTON_RECTS)
        self.sounds.play("click")

    def _handle_result_screen_event(self, event):
        # Kartę wyniku można pominąć po krótkiej chwili — ale nie od razu,
        # żeby skok wykonany tuż przy mecie nie zamknął jej przypadkiem.
        confirm = (
            (event.type == pygame.KEYDOWN
             and event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE))
            or (event.type == pygame.JOYBUTTONDOWN and event.button == 0)
            or (event.type == pygame.MOUSEBUTTONDOWN and event.button == 1)
        )
        now = self.now()
        if confirm and now - self.level_done_at >= RESULT_SKIP_AFTER_MS:
            self.transition_at = min(self.transition_at, now + 200)

    def _handle_joy_button_down(self, event):
        if event.button == 7:  # START
            self.toggle_pause()
        elif self.app.paused:
            if event.button == 0:  # A — wybierz
                self.activate_pause_action(self.pause_selected)
            elif event.button == 1:  # B — wróć do gry
                self.activate_pause_action(0)
        elif event.button == 0:  # A — skok
            self.pad_jump_held = True
            self.jump_pressed = True
            self.player.jump_pressed_at = pygame.time.get_ticks()
            self.space_pressed = True
        elif event.button == 2:  # X — strzał
            self.set_shoot_source(("pad", getattr(event, "instance_id", 0)), True)
        elif event.button == 1:  # B — dynamit
            self.dynamite_pressed = True
        elif event.button == 3:  # Y — zmiana amunicji
            self.toggle_ammo_mode()
        elif event.button == 4 and self.active_shop is not None:  # LB — wybór towaru
            self.shop_selected = (self.shop_selected + 1) % len(self.shop_items(self.active_shop))
            self.sounds.play("click")
        elif event.button == 5 and self.active_shop is not None:  # RB — kup
            self.shop_purchase(self.active_shop, self.shop_selected, pygame.time.get_ticks())

    def _handle_keydown(self, event):
        if getattr(event, "repeat", False):
            return
        if event.key == pygame.K_u:
            self.toggle_pause(show_skills=True)
            return
        if event.key in (pygame.K_ESCAPE, pygame.K_p):
            self.toggle_pause()
            return
        if self.app.paused:
            if event.key == pygame.K_r:
                self.activate_pause_action(2)
            elif event.key == pygame.K_q:
                self.activate_pause_action(3)
            elif event.key == pygame.K_o:
                self.activate_pause_action(1)
            elif event.key in (pygame.K_UP, pygame.K_w):
                self._move_pause_selection(-1)
            elif event.key in (pygame.K_DOWN, pygame.K_s):
                self._move_pause_selection(1)
            elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                self.activate_pause_action(self.pause_selected)
            return
        if event.key in JUMP_KEYS:
            self.jump_pressed = True
            # Keep the press even if combat hitstop skips this update.
            self.player.jump_pressed_at = pygame.time.get_ticks()
        if event.key == pygame.K_SPACE:
            self.space_pressed = True
        if event.key == pygame.K_r:
            self.toggle_ammo_mode()
        if event.key in (pygame.K_x, pygame.K_f):
            self.set_shoot_source(("key", event.key), True)
        if event.key == pygame.K_c:
            self.dynamite_pressed = True
        shop_keys = (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4, pygame.K_5)
        if self.active_shop is not None and event.key in shop_keys:
            index = shop_keys.index(event.key)
            self.shop_selected = index
            self.shop_purchase(self.active_shop, index, pygame.time.get_ticks())

    def _handle_mouse_click(self, event):
        if self.app.paused:
            for index, rect in enumerate(PAUSE_BUTTON_RECTS):
                if rect.collidepoint(event.pos):
                    self.pause_selected = index
                    self.activate_pause_action(index)
                    break
        elif self.active_shop and SHOP_PANEL_RECT.collidepoint(getattr(event, "pos", (-1, -1))):
            for index, rect in enumerate(SHOP_ROW_RECTS):
                if rect.collidepoint(event.pos):
                    self.shop_selected = index
                    self.shop_purchase(self.active_shop, index, pygame.time.get_ticks())
                    break
        else:
            self.set_shoot_source(("mouse", 1), True)

    def add_message(self, text, x, y, ms=900, color=WHITE):
        now = self.now()
        self.popups.append(Popup(str(text), x, y, now + ms, color, now))

    def add_score(self, value):
        self.score += int(value)

    def update_tutorial(self, now: int, *, jumped=False, shot=False):
        """Prowadź nowego gracza przez trzy podstawowe akcje bez zatrzymywania gry."""
        if self.tutorial_step < 0:
            return
        if self.tutorial_step >= 3:
            if now >= self.tutorial_complete_until:
                self.tutorial_step = -1
            return

        self.tutorial_actions["move"] |= abs(self.player.rect.centerx - self.tutorial_origin_x) >= 64
        self.tutorial_actions["jump"] |= jumped
        self.tutorial_actions["shoot"] |= shot

        required = ("move", "jump", "shoot")
        if (
            now >= self.tutorial_step_started_at + TUTORIAL_MIN_STEP_MS
            and self.tutorial_actions[required[self.tutorial_step]]
        ):
            self.tutorial_step += 1
            self.tutorial_step_started_at = now
            if self.tutorial_step >= len(required):
                self.tutorial_complete_until = now + TUTORIAL_DONE_MS

    def particle_burst(self, x, y, color, count=10, speed=150, upward=False):
        for _ in range(count):
            angle = random.uniform(math.pi, math.tau) if upward else random.uniform(0, math.tau)
            velocity = random.uniform(speed * .45, speed)
            self.particles.append(Particle(
                float(x), float(y),
                math.cos(angle) * velocity,
                math.sin(angle) * velocity,
                color,
                random.uniform(2.5, 5.5),
                random.uniform(.35, .75),
            ))

    def dust_puff(self, x, y, count=2, speed=70.0, direction=0, color=DUST, size=6.0, life=1.0):
        """Kłęby kurzu tuż przy ziemi.

        `direction` -1/1 kieruje je w jedną stronę (np. za biegnącą postacią),
        0 rozkłada naprzemiennie na boki (wybicie, lądowanie). `life` wydłuża
        czas zaniku (dym po wybuchu wisi dłużej niż kurz spod butów).
        """
        for index in range(count):
            side = direction or (1 if index % 2 else -1)
            velocity = random.uniform(speed * 0.55, speed)
            self.particles.append(Puff(
                float(x) + side * random.uniform(0.0, 7.0),
                float(y) - random.uniform(0.0, 3.0),
                side * velocity,
                -random.uniform(4.0, 20.0),
                color,
                random.uniform(size * 0.7, size * 1.1),
                random.uniform(size * 0.9, size * 1.7),
                random.uniform(0.30, 0.52) * life,
            ))

    def spawn_ring(self, x, y, r0, r1, life, color, width=3):
        self.rings.append(Ring(float(x), float(y), r0, r1, life, color, width))

    def show_context_tip(self, key: str, text: str, now: int, duration_ms: int = 3600):
        """Pokaż kontekstową podpowiedź tylko przy pierwszym spotkaniu."""
        if not self.app.save.get("tutorials", True) or key in self.tips_seen or now < self.context_tip_until:
            return
        self.tips_seen.add(key)
        self.context_tip = str(text)
        self.context_tip_started_at = now
        self.context_tip_until = now + duration_ms
        if not self.app.test_mode and not self.app.replay_mode:
            self.app.save["tips_seen"] = sorted(self.tips_seen)
            self.app.persist_save()

    def refresh_upgrade_stats(self):
        """Przelicz działanie ulepszeń po wczytaniu lub zakupie."""
        self.max_ammo = MAX_AMMO + self.upgrades.get("magazine", 0) * 3
        self.fire_cooldown_ms = max(
            135,
            FIRE_COOLDOWN_MS - self.upgrades.get("rapid_fire", 0) * 45,
        )
        self.bullet_damage = 1 + self.upgrades.get("power", 0)
        self.jump_velocity = JUMP_VEL - self.upgrades.get("high_jump", 0) * 70
        self.ammo = min(self.max_ammo, self.ammo)

    def acquired_skills(self):
        effects = {
            "magazine": f"Magazynek mieści {self.max_ammo} naboi",
            "rapid_fire": f"Przerwa między strzałami {self.fire_cooldown_ms} ms",
            "power": f"Zwykły pocisk zadaje {self.bullet_damage} pkt. obrażeń",
            "high_jump": f"Prędkość wybicia +{round((self.jump_velocity / JUMP_VEL - 1) * 100)}%",
            "shield": f"Pozostałe blokady trafień {self.shield_charges}/{self.upgrades.get('shield', 0)}",
        }
        return [
            (UPGRADE_DEFS[key]["label"], self.upgrades[key], effects[key])
            for key in UPGRADE_OFFERS if self.upgrades.get(key, 0) > 0
        ]

    def update_birds(self, dt, now):
        """Co jakiś czas przelatuje kłobuk ptaków wysoko w tle."""
        if now >= self.next_flock_at:
            self.next_flock_at = now + random.randint(13000, 22000)
            base_y = random.uniform(70, 240)
            going_right = random.random() < 0.5
            n = random.randint(3, 5)
            for i in range(n):
                self.birds.append({
                    "x": (-60 - i * random.uniform(28, 46)) if going_right
                    else (WIDTH + 60 + i * random.uniform(28, 46)),
                    "y": base_y + random.uniform(-26, 26),
                    "vx": random.uniform(52, 70) * (1 if going_right else -1),
                    "size": random.uniform(7, 11),
                    "flap": random.uniform(0, math.tau),
                })
        for bird in self.birds:
            bird["x"] += bird["vx"] * dt
            bird["flap"] += dt * 9.0
            bird["y"] += math.sin(bird["flap"] * 0.5) * 4 * dt
        self.birds = [b for b in self.birds if -120 < b["x"] < WIDTH + 120]

    def shake(self, strength=6, duration_ms=180):
        if self.app.save.get("reduced_shake", False):
            strength *= 0.25
        now = self.now()
        # Wstrząs wygasa liniowo (patrz shake_offset). Nowy impuls zastępuje
        # trwający tylko wtedy, gdy jest od niego w tej chwili silniejszy —
        # słabe trafienie nie skraca więc drżenia po wybuchu.
        if strength >= self.shake_amplitude(now):
            self.shake_strength = strength
            self.shake_total_ms = max(1, int(duration_ms))
            self.shake_until = now + self.shake_total_ms
            self.shake_seed = random.uniform(0.0, math.tau)

    def shake_amplitude(self, now: int) -> float:
        """Bieżąca siła wstrząsu w pikselach, malejąca do zera."""
        if now >= self.shake_until or not self.shake_strength:
            return 0.0
        remaining = clamp((self.shake_until - now) / self.shake_total_ms, 0.0, 1.0)
        return self.shake_strength * remaining

    def respawn_player(self):
        """Odstaw gracza na ostatni punkt odrodzenia z krótkim przejściem."""
        player = self.player
        player.teleport(self.world.spawn.x, self.world.spawn.y)
        self.camera.snap(
            player.rect, (self.world.world_w, self.world.world_h), (WIDTH, HEIGHT),
        )
        self.respawn_fade_at = self.now()
        self.spawn_ring(player.rect.centerx, player.rect.centery, 12, 78, 0.42, CREAM, 3)

    def play_coin_sound(self):
        """Moneta w serii brzmi coraz wyżej — nagroda za płynne zbieranie."""
        now = self.now()
        self.coin_streak = self.coin_streak + 1 if now < self.coin_streak_until else 0
        self.coin_streak_until = now + COIN_STREAK_MS
        self.sounds.coin(self.coin_streak)

    # ---- loot ----
    def hit_coin_box(self, box: CoinBox):
        if box.coins <= 0:
            return
        box.coins -= 1
        self.coin_count += 1
        self.collectibles_collected = min(self.collectibles_total, self.collectibles_collected + 1)
        self.add_score(COIN_VALUE)
        self.add_message(f"+{COIN_VALUE}", box.rect.centerx, box.rect.top - 10, 700, GOLD)
        self.world.box_anim[id(box)] = self.now() + 180
        self.particle_burst(box.rect.centerx, box.rect.top, GOLD, 5, 110, upward=True)
        self.play_coin_sound()

    def star_remaining(self, now: int) -> int:
        return max(0, self.star_until - now)

    def star_active(self, now: int) -> bool:
        return self.immortal or self.star_remaining(now) > 0

    def boss_alive(self) -> bool:
        return any(enemy.active and enemy.type == "boss" for enemy in self.world.enemies)

    def collect_story_objective(self, pickup: Pickup):
        story = self.world.story
        item = next(data for goal, data in story.goals if goal is pickup)
        if story.open_shortcut(self.world):
            self.add_score(STORY_REWARD_SCORE)
            self.coin_count += STORY_REWARD_COINS
            self.context_tip = (f"{story.definition['completion']} "
                                f"+{STORY_REWARD_SCORE} pkt · +{STORY_REWARD_COINS} monet")
            self.sounds.play("win")
        else:
            self.context_tip = item["detail"]
            self.sounds.play("checkpoint")
        now = self.now()
        self.context_tip_started_at = now
        self.context_tip_until = now + 5000
        self.add_message(item["title"], pickup.x, pickup.y - 33, 1600, GOLD)
        self.spawn_ring(pickup.x, pickup.y, 8, 55, 0.42, GOLD, 3)
        self.particle_burst(pickup.x, pickup.y, GOLD, 12, 145)

    def collect(self, it: Pickup):
        if not it.active:
            return
        it.active = False
        if it.kind == "story":
            self.collect_story_objective(it)
            return
        if it.kind in {"coin", "gem", "artifact"}:
            self.collectibles_collected = min(self.collectibles_total, self.collectibles_collected + 1)
        if it.kind == "coin":
            self.coin_count += 1
            self.add_score(COIN_VALUE)
            self.add_message(f"+{COIN_VALUE}", it.x, it.y, 700, GOLD)
            self.play_coin_sound()
        elif it.kind == "gem":
            val = max(GEM_MIN, self.coin_count * COIN_VALUE * 2)
            self.add_score(val)
            self.coin_count += GEM_COINS
            self.add_message(f"DIAMENT +{GEM_COINS} monet", it.x, it.y, 1200, GOLD)
            self.sounds.play("coin")
        elif it.kind == "heart":
            if self.hearts < self.max_hearts:
                self.hearts += 1
                self.add_message("+1 życie", it.x, it.y, 900, GREEN)
            else:
                self.add_score(HEART_FULL_SCORE)
                self.add_message(f"+{HEART_FULL_SCORE}", it.x, it.y, 900, GOLD)
            self.sounds.play("win")
        elif it.kind == "ammo":
            amount = self.world.rules.ammo_pickup
            self.ammo = min(self.max_ammo, self.ammo + amount)
            self.add_message(f"+{amount} amunicji", it.x, it.y, 900, WHITE)
            self.sounds.reload()
        elif it.kind == "dynamite":
            self.dynamites += 1
            self.add_message("+1 dynamit", it.x, it.y, 900, WHITE)
            self.sounds.reload()
        elif it.kind == "artifact":
            self.star_until = self.now() + SHERIFF_STAR_MS
            self.add_score(ARTIFACT_SCORE)
            self.add_message(f"GWIAZDA SZERYFA! Ochrona przez {SHERIFF_STAR_MS // 1000} s",
                             it.x, it.y, 1800, GOLD)
            self.sounds.play("win")
        pickup_colors = {
            "coin": GOLD, "gem": (255, 235, 80), "heart": RED,
            "ammo": CREAM, "dynamite": (255, 120, 55), "artifact": GOLD,
        }
        self.particle_burst(it.x, it.y, pickup_colors[it.kind], 11, 145)
        # Przedmiot wyskakuje w górę i znika, zamiast wyparować w pół klatki.
        self.particles.append(PickupFx(
            pickup_look(self.assets, it)[0], float(it.x), float(it.y), spin=it.kind == "coin",
        ))
        if it.kind != "coin":
            self.spawn_ring(it.x, it.y, 8, 44, 0.34, pickup_colors[it.kind], 3)

    def open_chest(self, chest: Chest):
        if chest.opened:
            return
        chest.opened = True
        self.collectibles_collected = min(self.collectibles_total, self.collectibles_collected + 1)
        if chest is self.world.vault:
            self.add_score(BANK_VAULT_SCORE)
            self.coin_count += BANK_VAULT_COINS
            self.add_message(f"+{BANK_VAULT_SCORE} pkt · +{BANK_VAULT_COINS} monet",
                             chest.x, chest.bottom - 134, 1800, GOLD)
            self.particle_burst(chest.x, chest.bottom - 42, GOLD, 25, 230, upward=True)
            self.spawn_ring(chest.x, chest.bottom - 42, 12, 92, 0.55, GOLD, 4)
            self.shake(3, 180)
            self.sounds.play("bank_alarm")
            return

        roll = random.random()
        if roll < .35:
            amount = random.randint(30, 60)
            self.add_score(amount)
            self.coin_count += amount // COIN_VALUE
            self.add_message(f"Skarb +{amount}", chest.x, chest.bottom - 60, 1200, GOLD)
        elif roll < .60:
            self.ammo = min(self.max_ammo, self.ammo + 5)
            self.add_message("+5 amunicji", chest.x, chest.bottom - 60, 1200)
        elif roll < .80:
            self.dynamites += 2
            self.add_message("+2 dynamity", chest.x, chest.bottom - 60, 1200)
        else:
            if self.hearts < self.max_hearts:
                self.hearts += 1
                self.add_message("+1 życie", chest.x, chest.bottom - 60, 1200, GREEN)
            else:
                self.add_score(75)
                self.add_message("+75", chest.x, chest.bottom - 60, 1200, GOLD)
        self.particle_burst(chest.x, chest.bottom - 45, GOLD, 18, 190, upward=True)
        self.spawn_ring(chest.x, chest.bottom - 45, 8, 60, 0.45, GOLD, 3)
        self.sounds.play("win")

    def activate_checkpoint(self, cp: Checkpoint):
        if cp.active:
            return
        position = self.world.checkpoint_position(cp.x, cp.bottom)
        if position is None:
            return
        cp.active = True
        self.world.spawn.update(position)
        healed = self.world.rules.checkpoint_heals and self.hearts < self.max_hearts
        if healed:
            self.hearts = self.max_hearts
        self.level_start_score = self.score
        self.level_start_hearts = self.hearts
        self.level_start_ammo = self.ammo
        self.level_start_dynamites = self.dynamites
        self.level_start_dumdum = self.dumdum
        self.level_start_upgrades = self.upgrades.copy()
        self.level_start_spawn = position
        self.level_start_coins = self.coin_count
        self.level_start_collectibles = self.collectibles_collected
        self.level_start_world_state = self.world_progress_snapshot()
        message = "CHECKPOINT! Zdrowie odnowione" if healed else "CHECKPOINT!"
        self.add_message(message, cp.x, cp.bottom - 100, 1200, GOLD)
        self.particle_burst(cp.x, cp.bottom - 80, GOLD, 18, 180)
        self.spawn_ring(cp.x, cp.bottom - 80, 8, 70, 0.5, GOLD, 4)
        self.app.save_checkpoint(self)
        self.sounds.checkpoint()

    def shop_special_offer(self, shop: Shop) -> str:
        """Specjalne wyposażenie sklepu (ulepszenie). Stare sklepy z ofertą
        DUM-DUM dostają deterministycznie wybrane ulepszenie."""
        if shop.offer in UPGRADE_OFFERS:
            return shop.offer
        return UPGRADE_OFFERS[int(shop.x // TILE) % len(UPGRADE_OFFERS)]

    def shop_items(self, shop: Shop) -> list[dict]:
        items = [dict(item) for item in SHOP_STOCK]
        dumdum = items[1]
        if self.dumdum == 0 and self.coin_count < dumdum["price"] and self.boss_alive():
            dumdum.update(price=0, description="Awaryjny zapas przeciw bossowi")
        special = self.shop_special_offer(shop)
        definition = UPGRADE_DEFS[special]
        items.append({
            "key": special,
            "label": definition["label"],
            "price": definition["price"],
            "description": definition["description"],
            "special": True,
            "sold_out": shop.purchased or self.upgrades.get(special, 0) >= 3,
        })
        return items

    def shop_purchase(self, shop: Shop, index: int, now):
        """Wymiana monet na towar ze sklepu."""
        items = self.shop_items(shop)
        if not 0 <= index < len(items) or now < shop.next_try_at:
            return
        shop.next_try_at = now + 180
        item = items[index]
        key, price = item["key"], item["price"]
        fail_y = shop.bottom - 160
        if item.get("sold_out"):
            self.add_message(f"{item['label']}: wyprzedane", shop.x, fail_y, 1300, RED)
            self.sounds.empty()
            return
        if key == "ammo" and self.ammo >= self.max_ammo:
            self.add_message("Magazynek pełny", shop.x, fail_y, 1300, RED)
            self.sounds.empty()
            return
        if key == "heart" and self.hearts >= self.max_hearts:
            self.add_message("Masz pełne zdrowie", shop.x, fail_y, 1300, RED)
            self.sounds.empty()
            return
        if self.coin_count < price:
            self.add_message(
                f"{item['label']}: potrzeba {price} monet (masz {self.coin_count})",
                shop.x, fail_y, 1500, RED,
            )
            self.sounds.empty()
            return

        self.coin_count -= price
        if key == "ammo":
            self.ammo = min(self.max_ammo, self.ammo + SHOP_AMMO_PACK)
            result = f"+{SHOP_AMMO_PACK} AMUNICJI"
        elif key == "dumdum":
            self.dumdum += DUMDUM_PACK_SIZE
            result = f"+{DUMDUM_PACK_SIZE} DUM-DUM" if price else "AWARYJNY ZAPAS DUM-DUM"
            self.show_context_tip(
                "dumdum",
                "DUM-DUM: naciśnij R lub Y na padzie, by wybrać specjalną amunicję.",
                now,
                4400,
            )
        elif key == "dynamite":
            self.dynamites += SHOP_DYNAMITE_PACK
            result = f"+{SHOP_DYNAMITE_PACK} DYNAMIT"
        elif key == "heart":
            self.hearts = min(self.max_hearts, self.hearts + 1)
            result = "+1 ŻYCIE"
        else:
            shop.purchased = True
            self.upgrades[key] = min(3, self.upgrades.get(key, 0) + 1)
            if key == "shield":
                self.shield_charges += 1
            self.refresh_upgrade_stats()
            result = item["label"]

        # Zakup jest trwały — restart planszy nie cofa wydanych monet.
        self.level_start_upgrades = self.upgrades.copy()
        self.level_start_ammo = self.ammo
        self.level_start_dumdum = self.dumdum
        self.level_start_dynamites = self.dynamites
        self.level_start_hearts = max(self.level_start_hearts, self.hearts)
        self.level_start_coins = self.coin_count
        self.level_start_world_state = self.world_progress_snapshot()
        message = f"-{format_coins(price)} · {result}" if price else result
        self.add_message(message, shop.x, shop.bottom - 160, 1500, GOLD)
        self.particle_burst(shop.x, shop.bottom - 90, GOLD, 16, 170)
        self.spawn_ring(shop.x, shop.bottom - 90, 8, 76, 0.5, GOLD, 4)
        self.app.save_checkpoint(self)
        self.sounds.play("win" if item.get("special") else "coin")

    def complete_level(self, now):
        if self.level_done:
            return
        self.level_done = True
        elapsed_ms = max(0, now - self.level_started_at)
        gold_limit = gold_time_limit_ms(self.world.world_w)
        silver_limit = int(gold_limit * 1.45)
        medal = "gold" if elapsed_ms <= gold_limit else "silver" if elapsed_ms <= silver_limit else "bronze"
        medal_bonus = {"gold": 300, "silver": 180, "bronze": 80}[medal]
        clean_bonus = 150 + self.level_index * 10 if not self.damage_taken else 0
        time_bonus = max(0, 220 - int(elapsed_ms / 1000) * 8)
        completion = int(round(100 * self.collectibles_collected / max(1, self.collectibles_total)))
        collection_bonus = completion * 2
        base_bonus = LEVEL_BONUS_BASE + self.hearts * LEVEL_BONUS_PER_HEART
        bonus = base_bonus + medal_bonus + clean_bonus + time_bonus + collection_bonus
        self.level_medal = medal
        self.level_done_at = now
        self.level_gold_limit_ms = gold_limit
        self.level_previous_best_ms = self.app.best_time(self.level_index)
        self.level_new_best_time = self.app.record_best_time(self.level_index, elapsed_ms, persist=False)
        self.level_elapsed_ms = elapsed_ms
        self.level_completion_percent = completion
        self.level_completion_bonus = bonus
        self.level_clean_bonus = clean_bonus
        self.add_score(bonus)
        self.app.record_medal(self.level_index, medal, persist=False)
        self.app.record_completion(self.level_index, completion, persist=False)
        # Szczegóły (medal, czas, zbiory) pokazuje karta wyniku — nad graczem
        # zostaje krótki napis, który nie wychodzi poza krawędź ekranu.
        self.add_message(
            f"META! +{bonus}",
            self.player.rect.centerx, self.player.rect.top - 80, 1900, GOLD,
        )
        if clean_bonus:
            self.add_message("CZYSTY POZIOM! +%d" % clean_bonus,
                             self.player.rect.centerx, self.player.rect.top - 112, 1500, GREEN)
        self.particle_burst(self.player.rect.centerx, self.player.rect.centery, GOLD, 32, 240)
        self.spawn_ring(self.player.rect.centerx, self.player.rect.centery, 10, 150, 0.7, GOLD, 5)
        self.app.rumble(1.0 if medal == "gold" else 0.7, 260)
        self.sounds.play("win")
        self.transition_at = now + RESULT_CARD_MS
        next_level = self.level_index + 1
        if next_level < len(LEVELS) and not self.app.replay_mode:
            self.app.save_campaign_progress(
                next_level,
                self.score,
                self.hearts,
                self.ammo,
                self.dynamites,
                self.dumdum,
                self.upgrades,
            )
        elif not self.app.test_mode:
            if not self.app.replay_mode:
                self.app.save.update({"continue": None, "checkpoint": None})
                self.level_campaign_record = self.app.update_highscore(self.score, persist=False)
            self.app.persist_save()

    # ---- aktualizacja ----
    def update(self, dt: float, now: int | None = None):
        self.step_time = pygame.time.get_ticks() if now is None else now
        try:
            self._update(min(dt, 1 / 30) * self.time_scale(self.step_time), self.step_time)
        finally:
            self.step_time = None

    def time_scale(self, now: int) -> float:
        """Mnożnik upływu czasu symulacji: poniżej 1 w zwolnionym tempie.

        Skaluje sam ruch (krok dt). Znaczniki czasu w milisekundach biegną
        normalnie, więc efekt jest krótki i nie rozstraja liczników gry.
        """
        remaining = self.slowmo_until - now
        if remaining <= 0:
            return 1.0
        ease = clamp(remaining / BOSS_SLOWMO_EASE_MS, 0.0, 1.0)
        ease = ease * ease * (3.0 - 2.0 * ease)   # smoothstep: miękki powrót tempa
        return 1.0 + (BOSS_SLOWMO_SCALE - 1.0) * ease

    def _update(self, dt: float, now: int):
        self._update_effects(dt, now)

        # Mikrozatrzymanie po trafieniu wzmacnia informację zwrotną, ale
        # nadal pozwala rysować animację pierścienia i cząstek.
        if now < self.hitstop_until:
            self.popups = [p for p in self.popups if p.until > now]
            return

        if self.dead:
            self._update_death_fall(dt, now)
            return
        if self.level_done:
            if now >= self.transition_at:
                self._advance_after_level()
            return

        for mp in self.world.moving:
            mp.update(dt)

        player_before = self.player.rect.copy()
        controls = PlayerInput.read(self)
        jumped = self.player.update(self, dt, now, controls)
        shot = (self.shoot_pressed or self.shoot_held) and self.try_shoot(now)
        if self.dynamite_pressed:
            self.try_dynamite(now)
        self.update_tutorial(now, jumped=jumped, shot=shot)

        self._show_proximity_tips(now)
        self._handle_touch_interactions(player_before, now)

        # lawa / upadek
        if any(self.player.rect.colliderect(r) for r in self.world.lava):
            self.particle_burst(self.player.rect.centerx, self.player.rect.centery, (130, 195, 255), 14, 210, upward=True)
            self.damage_player(self.player.rect.centerx, True)
        elif self.player.rect.top > self.world.world_h + 80:
            self.damage_player(self.player.rect.centerx, True)
        if self.dead:
            return

        self._update_motes(dt)

        # AI wrogów
        for e in self.world.enemies:
            e.update(self, dt, now)
            if e.active and not e.falling_in_hole and self.player.rect.colliderect(e.rect):
                self.touch_enemy(e)
                if self.dead:
                    return

        # pociski
        for b in self.bullets:
            if not b.active:
                continue
            if now - b.born > BULLET_LIFE_MS:
                b.active = False
                continue
            destination = b.destination(dt)
            if not self.resolve_player_bullet(b, destination):
                b.rect = destination
        self.bullets = [b for b in self.bullets if b.active]

        self._update_enemy_projectiles(dt, now)
        if self.dead:
            return

        # dynamit
        for s in self.sticks:
            if s.active and now >= s.explode_at:
                self.explode(s)
        self.sticks = [s for s in self.sticks if s.active]
        if self.dead:
            return

        self._check_finish_flag(now)

        # popupy i kamera
        self.popups = [p for p in self.popups if p.until > now]
        self._follow_camera(dt, controls)

    def _update_effects(self, dt: float, now: int):
        """Cząstki, pierścienie, ptaki oraz wygasanie wstrząsu i combo."""
        for particle in self.particles:
            particle.update(dt)
        self.particles = [particle for particle in self.particles if particle.active]
        for ring in self.rings:
            ring.update(dt)
        self.rings = [ring for ring in self.rings if ring.active]
        for fx in self.defeat_fx:
            fx.update(dt)
        self.defeat_fx = [fx for fx in self.defeat_fx if fx.active]
        self.update_birds(dt, now)
        if now >= self.shake_until:
            self.shake_strength = 0
        if self.combo and now >= self.combo_until:
            self.combo = 0

    def _update_death_fall(self, dt: float, now: int):
        # Świat stoi, a postać wykonuje ostatni wyskok i spada bez kolizji.
        player = self.player
        player.vel.y = min(player.vel.y + DEATH_GRAVITY * dt, 1400.0)
        player.pos += player.vel * dt
        player.rect.topleft = (int(player.pos.x), int(player.pos.y))
        player.death_angle += -player.facing * DEATH_SPIN_DEG * dt
        if now >= self.death_at:
            self.app.show_gameover(self)

    def _advance_after_level(self):
        """Po ukończeniu planszy: kolejna próba, powrót do wyboru, następny poziom lub zakończenie."""
        if self.app.test_mode:
            # Test z generatora: od razu kolejna próba tej samej planszy.
            self.app.game = GameSession(self.app, self.level_index)
        elif self.app.replay_mode:
            # Powtórka z ekranu wyboru poziomu wraca na ten ekran.
            self.app.finish_replay()
        elif self.level_index + 1 < len(LEVELS):
            self.app.game = GameSession(
                self.app,
                self.level_index + 1,
                self.score,
                self.hearts,
                self.ammo,
                self.dynamites,
                self.dumdum,
                self.upgrades,
            )
        else:
            self.app.show_ending(self.score, self.level_campaign_record)

    def _show_proximity_tips(self, now: int):
        """Podpowiedzi kontekstowe zależne od tego, przy czym stoi gracz."""
        if any(self.player.rect.colliderect(ladder) for ladder in self.world.ladders):
            self.show_context_tip("ladder", "DRABINA: W/S lub góra/dół. Spacja pozwala odskoczyć.", now)
        if any(chest is not self.world.vault and not chest.opened and self.player.rect.colliderect(chest.rect)
               for chest in self.world.chests):
            self.show_context_tip("chest", "SKRZYNIA: podejdź do niej, by odebrać losowy skarb.", now)
        for shop in self.world.shops:
            if self.player.rect.colliderect(shop.rect):
                self.show_context_tip(
                    "shop_menu",
                    "SKLEP: wymieniaj monety na amunicję, DUM-DUM i wyposażenie (klawisze 1-5).",
                    now,
                )
                break
        if self.dynamite_pressed:
            self.show_context_tip("dynamite", "DYNAMIT: rzuć go i odczekaj chwilę — wybuch tworzy wyrwę.", now)
        for enemy in self.world.enemies:
            if not enemy.active or enemy.type != "boss" or distance(enemy.rect.center, self.player.rect.center) >= 600:
                continue
            if enemy.finale:
                self.show_context_tip("finale", "GRIZZLY: ryk zapowiada szarżę. Przeskocz nad nim i strzelaj DUM-DUM.", now, 4800)
            else:
                self.show_context_tip("boss", "BOSS: potrzebujesz DUM-DUM. Szukaj zapasu w sklepie.", now)
            break

    def _handle_touch_interactions(self, player_before, now: int):
        """Pickupy, skrzynie, punkty kontrolne, sklepy i sprężyny pod graczem."""
        # interakcje z pickupami
        for it in self.world.pickups:
            if it.active and self.player.rect.colliderect(it.rect):
                self.collect(it)

        for chest in self.world.chests:
            if not chest.opened and self.player.rect.colliderect(chest.rect):
                self.open_chest(chest)

        for cp in self.world.checkpoints:
            if self.player.rect.colliderect(cp.rect):
                self.activate_checkpoint(cp)

        self.active_shop = None
        for shop in self.world.shops:
            if self.player.rect.colliderect(shop.rect):
                self.active_shop = shop
                break

        # sprężyny
        for spring in self.world.springs:
            horizontal = self.player.rect.right > spring.left and self.player.rect.left < spring.right
            crossed_top = player_before.bottom <= spring.top + 4 and self.player.rect.bottom >= spring.top
            if horizontal and crossed_top and self.player.vel.y >= 0:
                self.player.rect.bottom = spring.top
                self.player.sync_pos_from_rect()
                self.player.vel.y = SPRING_VEL
                self.player.grounded = False
                self.world.spring_anim[id(spring)] = now + 220
                self.particle_burst(self.player.rect.centerx, spring.top, CREAM, 10, 150, upward=True)
                self.dust_puff(self.player.rect.centerx, spring.top, 4, 120)
                self.spawn_ring(self.player.rect.centerx, spring.top, 6, 40, 0.32, CREAM, 3)
                self.shake(3, 100)
                self.sounds.play("jump")

    def _update_motes(self, dt: float):
        # dryfujące drobinki pyłu na ekranie
        for m in self.motes:
            m["ph"] += dt * 1.7
            m["x"] += (m["vx"] + math.sin(m["ph"]) * 6) * dt
            m["y"] += m["vy"] * dt
            if m["x"] < -8:
                m["x"] = WIDTH + 8
                m["y"] = random.uniform(0, HEIGHT)
            elif m["x"] > WIDTH + 8:
                m["x"] = -8
            if m["y"] < -8:
                m["y"] = HEIGHT + 8
            elif m["y"] > HEIGHT + 8:
                m["y"] = -8

    def _update_enemy_projectiles(self, dt: float, now: int):
        # Pociski przeciwników mają krótki czas życia i znikają po kontakcie
        # z terenem, dzięki czemu nie mogą śledzić gracza przez pół planszy.
        for projectile in self.enemy_projectiles:
            if not projectile.active:
                continue
            start = projectile.rect.copy()
            projectile.update(dt)
            if (
                now - projectile.born > projectile.life_ms
                or projectile.x < -80
                or projectile.x > self.world.world_w + 80
                or projectile.y < -80
                or projectile.y > self.world.world_h + 160
            ):
                projectile.active = False
                continue
            fraction, player = self.first_projectile_contact(start, projectile.rect, (self.player,))
            if fraction is None:
                continue
            impact_x, impact_y = self.projectile_impact_position(start, projectile.rect, fraction)
            projectile.active = False
            if player is None:
                self.particle_burst(impact_x, impact_y, CREAM, 4, 85)
            else:
                if self.damage_player(start.centerx) and projectile.kind == "tomahawk":
                    self.player.slow_factor = 0.55
                    self.player.slow_until = max(self.player.slow_until, now + 1800)
                    self.add_message("SPOWOLNIENIE!", self.player.rect.centerx,
                                     self.player.rect.top - 20, 900, RED)
        self.enemy_projectiles = [p for p in self.enemy_projectiles if p.active]

    def _check_finish_flag(self, now: int):
        # meta
        if self.world.flag:
            fx, fb = self.world.flag
            if distance(self.player.rect.center, (fx, fb - 40)) < 72:
                if self.boss_alive():
                    if now - self.last_boss_hint > 1200:
                        self.last_boss_hint = now
                        self.add_message("POKONAJ GRIZZLY", fx, fb - 120, 900, RED)
                else:
                    self.complete_level(now)

    def _follow_camera(self, dt: float, controls):
        self.camera.follow(
            self.player.rect,
            self.player.vel.x,
            (self.world.world_w, self.world.world_h),
            (WIDTH, HEIGHT),
            dt,
            look_up=self.player.on_ladder and controls.up,
            look_down=controls.axis_y > 0 and controls.axis_x == 0 and self.player.grounded,
            grounded=self.player.grounded or self.player.on_ladder,
            velocity_y=self.player.vel.y,
        )
