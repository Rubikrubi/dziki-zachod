# -*- coding: utf-8 -*-
"""Aplikacja: okno, pętla główna, zapis postępu, ustawienia i przełączanie ekranów."""

from __future__ import annotations

import asyncio

import pygame

from audio import Sounds
import web
from collections import OrderedDict
from copy import deepcopy
from difficulty import DIFFICULTIES, normalize_difficulty
from fonts import load_game_font
from game_loop import FixedStep
from gamemath import clamp
from hud import TrailHUD
from interface import (
    ACCENT, BORDER, MUTED as UI_MUTED, PAPER, SECONDARY, draw_panel, shorten, wrap_lines,
)
from levels import LEVELS
from save_data import SaveConflict
from viewport import Viewport
from tuning import MAX_AMMO, MAX_HEARTS, MEDAL_ORDER
from config import FPS, HEIGHT, WIDTH
from ui_layout import (
    GAMEOVER_BACK_RECT, GAMEOVER_RETRY_RECT, NEW_GAME_CONFIRM_RECT, NEW_GAME_NO_RECT,
    NEW_GAME_YES_RECT, OPTIONS_VOLUME_TRACK,
)
from graphics import build_menu_background, build_vignette
from save_io import load_save_result, sanitize_upgrades, write_save
from game_assets import Assets
from game_session import GameSession
from app_menus import AppMenusMixin


def loadout_snapshot(score, hearts, ammo, dynamites, dumdum=0, upgrades=None) -> dict:
    """Wyposażenie gracza w postaci gotowej do zapisu, z wartościami przyciętymi do dozwolonych zakresów."""
    return {
        "score": max(0, int(score)),
        "hearts": max(1, min(MAX_HEARTS, int(hearts))),
        "ammo": max(0, min(MAX_AMMO + 9, int(ammo))),
        "dynamites": max(0, int(dynamites)),
        "dumdum": max(0, int(dumdum)),
        "upgrades": sanitize_upgrades(upgrades),
    }


class App(AppMenusMixin):
    def __init__(self, start_level: int | None = None):
        if web.WEB:
            # Większy bufor audio usuwa trzaski, gdy klatka w przeglądarce trwa dłużej.
            pygame.mixer.pre_init(44100, -16, 2, 4096)
        pygame.init()
        # Powtarzanie przytrzymanych klawiszy nawigacji w menu; pętla gry
        # odrzuca repeaty poza menu i dla klawiszy akcji (allow_key_repeat).
        pygame.key.set_repeat(350, 70)
        self.controllers: dict[int, pygame.joystick.Joystick] = {}
        for device_index in range(pygame.joystick.get_count()):
            self.add_controller(device_index)
        pygame.display.set_caption("Dziki Zachód — Python / pygame-ce")
        self.read_saved_session()
        self.fullscreen = bool(self.save["fullscreen"]) and not web.WEB
        try:
            self.viewport = Viewport((WIDTH, HEIGHT), self.fullscreen)
        except pygame.error:
            self.fullscreen = False
            self.save["fullscreen"] = False
            self.viewport = Viewport((WIDTH, HEIGHT), False)
        self.screen = self.viewport.canvas
        self.clock = pygame.time.Clock()
        self.web_fullscreen_check_at = 0
        self.simulation = FixedStep()
        self.simulation_game: GameSession | None = None
        self.assets = Assets()
        self.sounds = Sounds(self.save["muted"], self.save["volume"])
        self.font_tiny = load_game_font("menu", 15)
        self.font_small = load_game_font("menu", 20)
        self.font_ui = load_game_font("menu", 24)
        self.font_big = load_game_font("logo", 40)
        self.font_title = load_game_font("logo", 70)
        self.font_menu = load_game_font("menu", 31)
        self.font_logo = load_game_font("logo", 92)
        self.font_type = load_game_font("type", 22)
        self.font_type_big = load_game_font("type", 30)
        self.font_sign = load_game_font("sign", 34)
        self._text_cache: OrderedDict[tuple, pygame.Surface] = OrderedDict()
        self._text_fit_cache: OrderedDict[tuple[str, str, int], str] = OrderedDict()
        self.hud = TrailHUD(self, WIDTH)
        self.menu_background = build_menu_background(self.assets)
        self.menu_shade = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        self.menu_shade.fill((26, 17, 14, 219))
        self.pause_shade = self.menu_shade.copy()
        self.pause_shade.set_alpha(189)
        self.menu_selected = 1 if self.resume_data() is not None else 0
        self.vignette = build_vignette(WIDTH, HEIGHT)
        self.state = "title"
        self.game: GameSession | None = None
        self.paused = False
        self.gameover_data = None
        self.ending_score = 0
        self.ending_new_record = False
        self.running = True
        self.options_selected = 0
        self.options_volume_dragging = False
        self.options_return_state = "title"
        self.new_game_confirmation = False
        self.exit_confirmation = False
        # Fokus dialogów potwierdzeń: 0 = akcja destrukcyjna, 1 = bezpieczna.
        # Start zawsze na bezpiecznej opcji, żeby odruchowy Enter nie kasował
        # postępu ani nie zamykał gry z niezapisanymi zmianami.
        self.new_game_focus = 1
        self.exit_focus = 1
        self.ignore_focus_loss_until = 0
        self.debug_mode = False
        # Test planszy uruchomiony z generatora nie może nadpisywać zapisu
        # kampanii, rekordu ani medali — to tylko próbne przejście.
        self.test_level: int | None = None
        # Powtórka pojedynczej planszy z ekranu wyboru poziomu. Zapisuje
        # medale i rekordy czasu, ale nie rusza postępu kampanii.
        self.replay_level: int | None = None
        self.level_select_index = 0
        if start_level is not None and 0 <= start_level < len(LEVELS):
            self.test_level = int(start_level)
            self.game = GameSession(self, start_level)
            self.state = "game"

    @property
    def test_mode(self) -> bool:
        return self.test_level is not None

    @property
    def replay_mode(self) -> bool:
        return self.replay_level is not None

    def read_saved_session(self):
        loaded = load_save_result()
        self.save = loaded.data
        self.save_baseline = deepcopy(self.save)
        self.save_notice = loaded.notice
        self.save_notice_until = pygame.time.get_ticks() + 9000 if loaded.notice else 0
        self.save_error = ""
        self.save_retry_at = 0

    def persist_save(self) -> bool:
        if self.test_mode:
            return True
        try:
            written = write_save(self.save, baseline=self.save_baseline)
        except SaveConflict:
            self.save_error = "Inna sesja zmieniła kampanię. Uruchom grę ponownie, aby wczytać jej zapis."
            self.save_retry_at = 0
            return False
        if written is False:
            self.save_error = "Zapis nie powiódł się. F5 — ponów teraz."
            self.save_retry_at = pygame.time.get_ticks() + 3000
            return False
        self.save_baseline = deepcopy(self.save)
        if self.save_error:
            self.save_notice = "Zapisano postępy."
            self.save_notice_until = pygame.time.get_ticks() + 3000
        self.save_error = ""
        self.save_retry_at = 0
        return True

    def add_controller(self, device_index: int):
        """Podłącz kontroler także wtedy, gdy został wpięty podczas gry."""
        try:
            controller = pygame.joystick.Joystick(device_index)
            controller.init()
            self.controllers[controller.get_instance_id()] = controller
        except pygame.error:
            pass

    def remove_controller(self, instance_id: int):
        controller = self.controllers.pop(instance_id, None)
        if controller is not None:
            try:
                controller.quit()
            except pygame.error:
                pass
        if self.game:
            self.game.pad_axis_x = 0.0
            self.game.pad_axis_y = 0.0
            self.game.pad_hat_x = 0
            self.game.pad_hat_y = 0
            self.game.pad_jump_held = False
            self.game.set_shoot_source(("pad", instance_id), False)

    def rumble(self, strength: float = 0.5, duration_ms: int = 100):
        """Wibracja jest opcjonalna — brak obsługi kontrolera nie blokuje gry."""
        strength = clamp(float(strength), 0.0, 1.0)
        try:
            for controller in self.controllers.values():
                controller.rumble(strength, strength * 0.7, max(0, int(duration_ms)))
        except (AttributeError, NotImplementedError, pygame.error):
            pass

    def toggle_fullscreen(self):
        # Zmiana trybu okna w Windows może chwilowo wygenerować utratę fokusu.
        # Nie traktujemy jej jak prawdziwego przełączenia do innej aplikacji.
        self.ignore_focus_loss_until = pygame.time.get_ticks() + 800
        if web.WEB:
            self.fullscreen = web.set_fullscreen(not web.is_fullscreen())
            return
        wanted = not self.fullscreen
        try:
            self.viewport.set_mode(wanted)
        except pygame.error:
            return
        self.fullscreen = wanted
        self.save["fullscreen"] = self.fullscreen
        self.persist_save()

    def mouse_position(self):
        return self.viewport.to_game(pygame.mouse.get_pos())

    def outline_text(self, size_key: str, text: str, color: tuple, ow: int = 2,
                     outline_color: tuple = (24, 12, 6)) -> pygame.Surface:
        """Tekst z ciemnym obrysem — cache'owany, bo komunikaty się powtarzają."""
        key = (size_key, text, color, ow, outline_color)
        cached = self._text_cache.get(key)
        if cached is not None:
            self._text_cache.move_to_end(key)
            return cached
        font = {
            "tiny": self.font_tiny,
            "small": self.font_small,
            "ui": self.font_ui,
            "big": self.font_big,
            "title": self.font_title,
            "menu": self.font_menu,
            "logo": self.font_logo,
            "type": self.font_type,
            "type_big": self.font_type_big,
            "sign": self.font_sign,
        }[size_key]
        base = font.render(text, True, color)
        surf = base
        if ow:
            w, h = base.get_size()
            surf = pygame.Surface((w + ow * 2, h + ow * 2), pygame.SRCALPHA)
            shadow = font.render(text, True, outline_color)
            for dx in (-ow, 0, ow):
                for dy in (-ow, 0, ow):
                    if dx or dy:
                        surf.blit(shadow, (ow + dx, ow + dy))
            surf.blit(base, (ow, ow))
        if len(self._text_cache) >= 600:
            self._text_cache.popitem(last=False)
        self._text_cache[key] = surf
        return surf

    def fitted_text(self, size, label, color, width):
        key = (size, label, width)
        fitted = self._text_fit_cache.get(key)
        if fitted is None:
            font = {"tiny": self.font_tiny, "small": self.font_small, "ui": self.font_ui}[size]
            fitted = shorten(label, lambda value: font.size(value)[0], width)
            if len(self._text_fit_cache) >= 256:
                self._text_fit_cache.popitem(last=False)
            self._text_fit_cache[key] = fitted
        else:
            self._text_fit_cache.move_to_end(key)
        return self.outline_text(size, fitted, color, 0)

    def draw_ui_button(self, rect, label, *, selected=False, enabled=True, primary=False,
                       shortcut=None, align_left=False, surface=None):
        surface = self.screen if surface is None else surface
        selected = selected and enabled
        fill = (222, 161, 87) if primary else (77, 47, 35) if selected else (48, 33, 31)
        edge = (255, 220, 153) if primary else ACCENT if selected else BORDER
        color = (36, 18, 13) if primary else PAPER if enabled else UI_MUTED
        draw_panel(surface, rect, fill, edge, radius=7)
        if selected:
            pygame.draw.rect(surface, edge, rect, 2, border_radius=7)
        label_width = rect.width - 30
        if shortcut:
            chip = self.outline_text("tiny", shortcut, color, 0)
            bounds = chip.get_rect(midright=(rect.right - 14, rect.centery)).inflate(14, 8)
            chip_fill = (190, 132, 67) if primary else (34, 24, 24)
            chip_edge = (146, 89, 45) if primary else BORDER
            draw_panel(surface, bounds, chip_fill, chip_edge, radius=5, shadow=False)
            surface.blit(chip, chip.get_rect(center=bounds.center))
            label_width = bounds.left - rect.left - 30
        text = self.fitted_text("small", label, color, label_width)
        anchor = text.get_rect(midleft=(rect.left + 15, rect.centery)) if shortcut or align_left else text.get_rect(center=rect.center)
        surface.blit(text, anchor)

    def toggle_mute(self):
        muted = self.sounds.toggle()
        self.save["muted"] = muted
        self.persist_save()
        if not muted:
            self.sounds.play("click")

    def change_volume(self, delta: float, *, persist: bool = True, sound: bool = True):
        volume = round(clamp(self.sounds.volume + delta, 0.0, 1.0), 1)
        if volume == self.sounds.volume:
            return
        self.sounds.set_volume(volume)
        self.save["volume"] = volume
        if persist:
            self.persist_save()
        if sound and not self.sounds.muted:
            self.sounds.play("click")

    def set_volume_from_mouse(self, x: int):
        bar = OPTIONS_VOLUME_TRACK
        wanted = round(clamp((x - bar.left) / bar.width, 0.0, 1.0), 1)
        # Podczas przeciągania suwaka nie zapisujemy co krok 10% ani nie
        # gramy serii klików — zapis i dźwięk dopiero przy puszczeniu myszy.
        self.change_volume(wanted - self.sounds.volume, persist=False, sound=False)

    def toggle_reduced_shake(self):
        self.save["reduced_shake"] = not bool(self.save.get("reduced_shake", False))
        self.persist_save()
        self.sounds.play("click")

    def toggle_tutorials(self):
        self.save["tutorials"] = not bool(self.save.get("tutorials", True))
        self.persist_save()
        self.sounds.play("click")

    def set_difficulty(self, difficulty):
        if difficulty == self.save.get("difficulty"):
            return
        self.save["difficulty"] = difficulty
        self.persist_save()
        self.sounds.play("click")

    def change_difficulty(self, direction=0):
        choices = tuple(DIFFICULTIES)
        index = choices.index(normalize_difficulty(self.save.get("difficulty")))
        if direction:
            index = max(0, min(len(choices) - 1, index + direction))
        else:
            index = (index + 1) % len(choices)
        self.set_difficulty(choices[index])

    def open_options(self, return_state="title"):
        self.options_return_state = return_state if return_state in ("title", "game") else "title"
        self.options_selected = 0
        if self.game:
            self.game.pad_jump_held = False
        self.state = "options"
        self.sounds.play("click")

    def close_options(self):
        self.options_volume_dragging = False
        self.state = self.options_return_state
        self.sounds.play("click")

    def update_highscore(self, score, *, persist=True) -> bool:
        # Rekord dotyczy całej kampanii, a nie powtórki jednej planszy.
        if self.test_mode or self.replay_mode:
            return False
        if score > int(self.save.get("highscore", 0)):
            self.save["highscore"] = int(score)
            if persist:
                self.persist_save()
            return True
        return False

    def record_medal(self, level_index: int, medal: str, *, persist=True):
        """Zachowaj najlepszy medal dla planszy, nigdy nie obniżając rekordu."""
        if medal not in MEDAL_ORDER or self.test_mode:
            return
        medals = self.save.setdefault("medals", {})
        key = str(int(level_index))
        if MEDAL_ORDER.get(medals.get(key, ""), 0) >= MEDAL_ORDER[medal]:
            return
        medals[key] = medal
        if persist:
            self.persist_save()

    def record_completion(self, level_index: int, completion: int, *, persist=True):
        """Zapamiętaj najlepszy procent zebranych skarbów na planszy."""
        if self.test_mode:
            return
        completion = max(0, min(100, int(completion)))
        records = self.save.setdefault("completion", {})
        key = str(int(level_index))
        if key in records and completion <= int(records.get(key, 0)):
            return
        records[key] = completion
        if persist:
            self.persist_save()

    def best_time(self, level_index: int) -> int:
        """Najlepszy zapisany czas planszy w ms (0, gdy jeszcze go nie ma)."""
        try:
            return max(0, int(self.save.get("best_times", {}).get(str(int(level_index)), 0)))
        except (TypeError, ValueError, AttributeError):
            return 0

    def record_best_time(self, level_index: int, elapsed_ms: int, *, persist=True) -> bool:
        """Zapisz czas przejścia, jeśli jest lepszy od rekordu. Zwraca True przy rekordzie."""
        if self.test_mode:
            return False
        elapsed_ms = int(elapsed_ms)
        if elapsed_ms <= 0:
            return False
        previous = self.best_time(level_index)
        if previous and elapsed_ms >= previous:
            return False
        records = self.save.get("best_times")
        if not isinstance(records, dict):
            records = self.save["best_times"] = {}
        records[str(int(level_index))] = elapsed_ms
        if persist:
            self.persist_save()
        return True

    def highest_unlocked_level(self) -> int:
        """Indeks najdalszej planszy, do której gracz już dotarł w kampanii."""
        highest = 0
        for key in self.save.get("medals", {}):
            try:
                highest = max(highest, int(key) + 1)
            except (TypeError, ValueError):
                continue
        for data in (self.continue_data(), self.checkpoint_data()):
            if data:
                try:
                    highest = max(highest, int(data.get("level", 0)))
                except (TypeError, ValueError):
                    pass
        return max(0, min(len(LEVELS) - 1, highest))

    def level_unlocked(self, level_index: int) -> bool:
        return 0 <= int(level_index) <= self.highest_unlocked_level()

    def continue_data(self) -> dict | None:
        data = self.save.get("continue")
        return data if isinstance(data, dict) else None

    def resume_data(self) -> dict | None:
        """Zwróć najdokładniejszy zapis: checkpoint ma pierwszeństwo przed poziomem."""
        return self.checkpoint_data() or self.continue_data()

    def save_campaign_progress(self, level, score, hearts, ammo, dynamites, dumdum=0, upgrades=None):
        """Zapisz stan początku następnego poziomu kampanii."""
        if self.test_mode or self.replay_mode or not 0 < int(level) < len(LEVELS):
            return
        self.save["continue"] = {
            "level": int(level),
            **loadout_snapshot(score, hearts, ammo, dynamites, dumdum, upgrades),
        }
        self.save["checkpoint"] = None
        self.persist_save()

    def save_checkpoint(self, game: GameSession):
        """Zapisz aktualny punkt odrodzenia, także na pierwszym poziomie."""
        if self.test_mode or self.replay_mode:
            return
        checkpoint = {
            "level": int(game.level_index),
            "x": float(game.world.spawn.x),
            "bottom": float(game.world.spawn.y),
            **loadout_snapshot(game.score, game.hearts, game.ammo, game.dynamites, game.dumdum, game.upgrades),
        }
        checkpoint.update(game.world_progress_snapshot())
        self.save["checkpoint"] = checkpoint
        self.persist_save()

    def clear_campaign_progress(self):
        if self.test_mode or self.replay_mode:
            return
        if self.save.get("continue") is not None or self.save.get("checkpoint") is not None:
            self.save["continue"] = None
            self.save["checkpoint"] = None
            self.persist_save()

    def checkpoint_data(self) -> dict | None:
        data = self.save.get("checkpoint")
        return data if isinstance(data, dict) else None

    def return_to_title(self):
        if self.test_mode:
            self.read_saved_session()
            self.sounds.set_muted(self.save["muted"])
            self.sounds.set_volume(self.save["volume"])
            if self.fullscreen != self.save["fullscreen"]:
                try:
                    self.viewport.set_mode(self.save["fullscreen"])
                    self.fullscreen = self.save["fullscreen"]
                except pygame.error:
                    self.save["fullscreen"] = self.fullscreen
            self.menu_selected = 1 if self.resume_data() else 0
        self.test_level = None
        self.replay_level = None
        self.paused = False
        self.new_game_confirmation = False
        self.state = "title"
        self.game = None

    def restart_level(self):
        if not self.game:
            return
        game = self.game
        checkpoint = {
            "level": game.level_index,
            "x": game.level_start_spawn[0],
            "bottom": game.level_start_spawn[1],
        }
        checkpoint.update(game.level_start_world_state)
        self.game = GameSession(
            self, game.level_index, game.level_start_score, game.level_start_hearts,
            game.level_start_ammo, game.level_start_dynamites, game.level_start_dumdum,
            game.level_start_upgrades, checkpoint,
            game.level_start_coins,
            game.level_start_collectibles,
            show_intro=False,
        )
        self.paused = False
        self.state = "game"

    def start_game(self, fresh=False):
        self.sounds.play("click")
        self.replay_level = None
        self.paused = False
        self.new_game_confirmation = False
        progress = None if fresh else (self.checkpoint_data() or self.continue_data())
        if progress:
            self.game = GameSession(
                self,
                progress["level"],
                progress["score"],
                progress["hearts"],
                progress["ammo"],
                progress["dynamites"],
                progress.get("dumdum", 0),
                progress.get("upgrades", {}),
                progress if "x" in progress else None,
                progress.get("coins", 0),
                progress.get("collectibles", 0),
            )
        else:
            if fresh:
                self.clear_campaign_progress()
            self.game = GameSession(self)
        self.state = "game"

    def ask_new_game_confirmation(self):
        if self.resume_data() is None:
            self.start_game(fresh=True)
            return
        self.new_game_confirmation = True
        self.new_game_focus = 1
        self.sounds.play("click")

    def cancel_new_game_confirmation(self):
        self.new_game_confirmation = False
        self.sounds.play("click")

    def show_gameover(self, game: GameSession):
        self.state = "gameover"
        new_record = self.update_highscore(game.score)
        self.gameover_data = {
            "score": game.score,
            "level": game.level_index,
            "new_record": new_record,
            "retry_score": game.level_start_score,
            "retry_hearts": max(game.level_start_hearts, 2),
            "ammo": game.level_start_ammo,
            "dynamites": game.level_start_dynamites,
            "dumdum": game.level_start_dumdum,
            "upgrades": game.level_start_upgrades,
            "spawn_x": game.level_start_spawn[0],
            "spawn_bottom": game.level_start_spawn[1],
            "coins": game.level_start_coins,
            "collectibles": game.level_start_collectibles,
            "world": game.level_start_world_state,
        }

    def retry_level(self):
        d = self.gameover_data
        self.game = GameSession(
            self,
            d["level"],
            d["retry_score"],
            d["retry_hearts"],
            d["ammo"],
            d["dynamites"],
            d.get("dumdum", 0),
            d.get("upgrades", {}),
            {
                "level": d["level"],
                "x": d.get("spawn_x", 100),
                "bottom": d.get("spawn_bottom", 100),
                **d.get("world", {}),
            },
            d.get("coins", 0),
            d.get("collectibles", 0),
            show_intro=False,
        )
        self.state = "game"
        self.paused = False

    def leave_gameover(self):
        """Wyjście z ekranu przegranej: powtórka wraca do wyboru poziomu."""
        if self.replay_mode:
            self.finish_replay()
        else:
            self.return_to_title()

    def show_ending(self, score, campaign_record=False):
        self.clear_campaign_progress()
        self.ending_score = score
        self.ending_new_record = self.update_highscore(score) or campaign_record
        self.state = "ending"

    def set_skin(self, skin):
        if skin not in ("A", "B") or self.save.get("skin") == skin:
            return
        self.save["skin"] = skin
        self.persist_save()
        self.sounds.play("click")

    def advance_game(self, dt: float, frame_time: int):
        game = self.game if self.state == "game" and not self.paused else None
        if game is not self.simulation_game:
            self.simulation.reset()
            self.simulation_game = game
        if game is None:
            return
        for step, now in self.simulation.ticks(dt, frame_time):
            accepts_input = now >= game.hitstop_until
            game.update(step, now)
            if accepts_input:
                game.reset_frame_inputs()
            if self.game is not game or self.state != "game":
                break

    def request_exit(self):
        if self.exit_confirmation:
            return
        if self.save_error and not self.persist_save():
            self.exit_confirmation = True
            self.exit_focus = 1
            if self.state == "game" and self.game and not self.paused:
                self.game.toggle_pause()
            return
        self.running = False

    def handle_exit_confirmation(self, event):
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.exit_confirmation = False
            elif event.key in (pygame.K_LEFT, pygame.K_RIGHT, pygame.K_TAB):
                self.exit_focus = 1 - self.exit_focus
                self.sounds.play("click")
            elif event.key in (pygame.K_t, pygame.K_y):
                self.running = False
            elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                # Enter aktywuje fokus, a fokus startuje na „Zostań w grze”.
                if self.exit_focus == 0:
                    self.running = False
                else:
                    self.exit_confirmation = False
        elif event.type == pygame.MOUSEMOTION:
            if NEW_GAME_YES_RECT.collidepoint(event.pos):
                self.exit_focus = 0
            elif NEW_GAME_NO_RECT.collidepoint(event.pos):
                self.exit_focus = 1
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if NEW_GAME_YES_RECT.collidepoint(event.pos):
                self.running = False
            elif NEW_GAME_NO_RECT.collidepoint(event.pos):
                self.exit_confirmation = False
        elif event.type == pygame.JOYHATMOTION and event.value[0]:
            self.exit_focus = 1 - self.exit_focus
            self.sounds.play("click")
        elif event.type == pygame.JOYBUTTONDOWN:
            if event.button == 1:
                self.exit_confirmation = False
            elif event.button == 0:
                if self.exit_focus == 0:
                    self.running = False
                else:
                    self.exit_confirmation = False

    def draw_save_status(self, now):
        if self.exit_confirmation:
            self.screen.blit(self.pause_shade, (0, 0))
            panel = NEW_GAME_CONFIRM_RECT
            draw_panel(self.screen, panel, (43, 28, 21), ACCENT)
            title = self.outline_text("ui", "Wyjść z niezapisanymi zmianami?", PAPER, 0)
            self.screen.blit(title, title.get_rect(midtop=(panel.centerx, panel.top + 36)))
            lines = wrap_lines(self.save_error, lambda value: self.font_small.size(value)[0], panel.width - 56)
            for index, line in enumerate(lines):
                text = self.outline_text("small", line, SECONDARY, 0)
                self.screen.blit(text, text.get_rect(midtop=(panel.centerx, panel.top + 94 + index * 27)))
            self.draw_ui_button(NEW_GAME_YES_RECT, "Wyjdź", shortcut="T",
                                primary=self.exit_focus == 0,
                                selected=self.exit_focus == 0)
            self.draw_ui_button(NEW_GAME_NO_RECT, "Zostań w grze", shortcut="Esc",
                                primary=self.exit_focus == 1,
                                selected=self.exit_focus == 1)
            return
        message = self.save_error or (self.save_notice if now < self.save_notice_until else "")
        if message:
            color = (255, 163, 141) if self.save_error else ACCENT
            text = self.outline_text("small", message, PAPER, 0)
            panel = text.get_rect(midbottom=(WIDTH // 2, HEIGHT - 25)).inflate(32, 18)
            draw_panel(self.screen, panel, (43, 28, 21), color, radius=9)
            self.screen.blit(text, text.get_rect(center=panel.center))

    # Klawisze, których przytrzymanie ma powtarzać ruch w menu (siatka
    # poziomów, głośność). Enter/Spacja nigdy się nie powtarzają, a w grze
    # repeat jest odrzucany jak dotychczas.
    MENU_REPEAT_KEYS = frozenset({
        pygame.K_UP, pygame.K_DOWN, pygame.K_LEFT, pygame.K_RIGHT,
        pygame.K_w, pygame.K_a, pygame.K_s, pygame.K_d,
        pygame.K_PAGEUP, pygame.K_PAGEDOWN, pygame.K_HOME, pygame.K_END,
    })

    def allow_key_repeat(self, event) -> bool:
        return (
            self.state in ("title", "options", "levels")
            and not self.new_game_confirmation
            and not self.exit_confirmation
            and event.key in self.MENU_REPEAT_KEYS
        )

    def run(self):
        return asyncio.run(self.run_async())

    async def run_async(self):
        # Asynchroniczna pętla pozwala uruchomić grę w przeglądarce (pygbag).
        while self.running:
            dt = self.clock.tick(FPS) / 1000.0

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.request_exit()
                    if not self.running:
                        break
                    continue
                if event.type == pygame.JOYDEVICEADDED:
                    self.add_controller(event.device_index)
                    continue
                if event.type == pygame.JOYDEVICEREMOVED:
                    self.remove_controller(event.instance_id)
                    continue
                if event.type == pygame.WINDOWFOCUSLOST and self.game:
                    self.game.release_held_inputs()
                    if (self.state == "game" and not self.paused
                            and pygame.time.get_ticks() >= self.ignore_focus_loss_until):
                        self.game.toggle_pause()
                        continue
                if event.type in (pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP):
                    event.pos = self.viewport.to_game(event.pos)
                    if event.type == pygame.MOUSEBUTTONDOWN and event.pos == (-1, -1):
                        continue
                if (event.type == pygame.KEYDOWN and getattr(event, "repeat", False)
                        and not self.allow_key_repeat(event)):
                    continue
                if event.type == pygame.KEYDOWN and event.key == pygame.K_F5 and self.save_error:
                    if self.persist_save():
                        self.exit_confirmation = False
                    continue
                if self.exit_confirmation:
                    self.handle_exit_confirmation(event)
                    if not self.running:
                        break
                    continue
                if event.type == pygame.KEYDOWN and (event.key == pygame.K_F11 or (event.key == pygame.K_RETURN and (pygame.key.get_mods() & pygame.KMOD_ALT))):
                    self.toggle_fullscreen()
                    continue
                if event.type == pygame.KEYDOWN and event.key == pygame.K_F1:
                    self.debug_mode = not self.debug_mode
                    continue
                if event.type == pygame.KEYDOWN and event.key == pygame.K_m and self.state != "options":
                    self.toggle_mute()
                    continue

                if self.state == "title":
                    self.handle_title_event(event)
                elif self.state == "options":
                    self.handle_options_event(event)
                elif self.state == "credits":
                    self.handle_credits_event(event)
                elif self.state == "levels":
                    self.handle_level_select_event(event)
                elif self.state == "game" and self.game:
                    self.game.handle_event(event)
                elif self.state == "gameover":
                    if event.type == pygame.KEYDOWN:
                        if event.key in (pygame.K_RETURN, pygame.K_SPACE):
                            self.retry_level()
                        elif event.key == pygame.K_ESCAPE:
                            self.leave_gameover()
                    elif event.type == pygame.JOYBUTTONDOWN:
                        if event.button == 0:
                            self.retry_level()
                        elif event.button in (1, 7):
                            self.leave_gameover()
                    elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                        if GAMEOVER_RETRY_RECT.collidepoint(event.pos):
                            self.retry_level()
                        elif GAMEOVER_BACK_RECT.collidepoint(event.pos):
                            self.leave_gameover()
                elif self.state == "ending":
                    if event.type == pygame.KEYDOWN and event.key in (pygame.K_RETURN, pygame.K_ESCAPE, pygame.K_SPACE):
                        self.return_to_title()
                    elif event.type == pygame.JOYBUTTONDOWN and event.button in (0, 1, 7):
                        self.return_to_title()
                    elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                        self.return_to_title()

            if not self.running:
                break
            now = pygame.time.get_ticks()
            if web.WEB and now >= self.web_fullscreen_check_at:
                # Użytkownik mógł wyjść z pełnego ekranu klawiszem Esc przeglądarki.
                self.web_fullscreen_check_at = now + 500
                self.fullscreen = web.is_fullscreen()
            if self.save_retry_at and now >= self.save_retry_at:
                if self.persist_save():
                    self.exit_confirmation = False
            if not self.exit_confirmation:
                self.advance_game(dt, now)
            game_suspended = self.paused and (
                self.state == "game"
                or (self.state == "options" and self.options_return_state == "game")
            )
            self.sounds.set_ducked(game_suspended)

            if self.state == "title":
                self.draw_title()
            elif self.state == "options":
                self.draw_options()
            elif self.state == "credits":
                self.draw_credits()
            elif self.state == "levels":
                self.draw_level_select()
            elif self.state == "game" and self.game:
                self.game.draw(self.screen)
            elif self.state == "gameover":
                self.draw_gameover()
            elif self.state == "ending":
                self.draw_ending()

            self.draw_save_status(now)
            self.viewport.present()
            await asyncio.sleep(0)

        pygame.quit()
        return 0
