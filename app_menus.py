# -*- coding: utf-8 -*-
"""Ekrany menu aplikacji (mixin klasy App)."""

from __future__ import annotations

import math
import random

import pygame

from difficulty import DIFFICULTIES, normalize_difficulty
from gamemath import clamp
from interface import (
    ACCENT, BORDER, MUTED as UI_MUTED, PAPER, SECONDARY, chevron, draw_panel, wrap_lines,
)
from levels import LEVELS
from tuning import MEDAL_LABELS, MEDAL_ORDER
from config import HEIGHT, WIDTH
from ui_layout import (
    CREDITS_BACK_RECT, CREDITS_PANEL_RECT, DIFFICULTY_BUTTON_RECTS, GAMEOVER_BACK_RECT,
    GAMEOVER_RETRY_RECT, LEVEL_DETAILS_RECT, LEVEL_GRID_LEFT, LEVEL_PAGE_NEXT_RECT,
    LEVEL_PAGE_PREV_RECT, LEVEL_PLAY_RECT, LEVEL_SELECT_BACK_RECT, LEVEL_SELECT_COLS,
    LEVEL_SELECT_PER_PAGE, MEDAL_COLORS, MENU_BUTTON_RECTS, MENU_FOOTER_RECT, MENU_HERO_RECTS,
    MENU_ITEMS, MENU_LOGO_RECT, NEW_GAME_CONFIRM_RECT, NEW_GAME_NO_RECT, NEW_GAME_YES_RECT,
    OPTIONS_BACK_RECT, OPTIONS_PANEL_RECT, OPTIONS_ROW_RECTS, OPTIONS_VOLUME_TRACK,
    format_level_time, level_cell_rect, level_gold_limit_ms,
)
from graphics import build_wood_plank
from game_session import GameSession


class AppMenusMixin:
    """Menu główne, wybór poziomu, opcje, autorzy, koniec gry i zakończenie.

    Część klasy App (app.py) — metody operują na jej stanie.
    """

    # ------------------------- menu główne -------------------------

    def menu_item_enabled(self, key: str) -> bool:
        if key == "continue":
            return self.resume_data() is not None
        return True

    def move_menu_selection(self, step: int):
        count = len(MENU_ITEMS)
        index = self.menu_selected
        for _ in range(count):
            index = (index + step) % count
            if self.menu_item_enabled(MENU_ITEMS[index][0]):
                break
        if index != self.menu_selected:
            self.menu_selected = index
            self.sounds.play("click")

    def toggle_skin(self):
        self.set_skin("B" if self.save.get("skin", "A") == "A" else "A")

    def activate_menu_item(self, index: int | None = None):
        if index is None:
            index = self.menu_selected
        key = MENU_ITEMS[index][0]
        if not self.menu_item_enabled(key):
            return
        self.menu_selected = index
        if key == "new":
            self.ask_new_game_confirmation()
        elif key == "continue":
            self.start_game()
        elif key == "levels":
            self.open_level_select()
        elif key == "hero":
            self.toggle_skin()
        elif key == "options":
            self.open_options("title")
        elif key == "credits":
            self.open_credits()
        elif key == "quit":
            self.request_exit()

    def menu_index_at(self, pos) -> int | None:
        for index, rect in enumerate(MENU_BUTTON_RECTS):
            if rect.collidepoint(pos):
                return index
        return None

    # ------------------------- wybór poziomu -------------------------

    def open_level_select(self):
        self.state = "levels"
        self.replay_level = None
        self.game = None
        self.paused = False
        self.level_select_index = max(0, min(len(LEVELS) - 1, self.level_select_index))
        if not self.level_unlocked(self.level_select_index):
            self.level_select_index = self.highest_unlocked_level()
        self.sounds.play("click")

    def close_level_select(self):
        self.state = "title"
        self.sounds.play("click")

    def start_replay(self, level_index: int):
        """Uruchom pojedynczą planszę bez naruszania zapisu kampanii."""
        level_index = int(level_index)
        if not self.level_unlocked(level_index):
            self.sounds.empty()
            return
        self.sounds.play("click")
        self.level_select_index = level_index
        self.replay_level = level_index
        self.paused = False
        self.new_game_confirmation = False
        # Ulepszenia kupione w kampanii działają też w powtórkach, żeby
        # późniejsze plansze nie były trudniejsze niż za pierwszym razem.
        upgrades = (self.resume_data() or {}).get("upgrades")
        self.game = GameSession(self, level_index, upgrades=upgrades)
        self.state = "game"

    def finish_replay(self):
        """Powrót z ukończonej powtórki na ekran wyboru poziomu."""
        self.replay_level = None
        self.paused = False
        self.game = None
        self.state = "levels"

    def level_select_page(self) -> int:
        return self.level_select_index // LEVEL_SELECT_PER_PAGE

    def level_select_index_at(self, pos) -> int | None:
        first = self.level_select_page() * LEVEL_SELECT_PER_PAGE
        for slot in range(LEVEL_SELECT_PER_PAGE):
            index = first + slot
            if index >= len(LEVELS):
                break
            if level_cell_rect(slot).collidepoint(pos):
                return index
        return None

    def move_level_selection(self, dx: int, dy: int):
        count = len(LEVELS)
        index = self.level_select_index
        if dx:
            index = (index + dx) % count
        if dy:
            target = index + dy * LEVEL_SELECT_COLS
            if 0 <= target < count:
                index = target
        if index != self.level_select_index:
            self.level_select_index = index
            self.sounds.play("click")

    def change_level_page(self, step: int):
        current = self.level_select_page()
        last_page = (len(LEVELS) - 1) // LEVEL_SELECT_PER_PAGE
        target = clamp(current + step, 0, last_page)
        if target != current:
            slot = self.level_select_index % LEVEL_SELECT_PER_PAGE
            self.level_select_index = min(len(LEVELS) - 1, target * LEVEL_SELECT_PER_PAGE + slot)
            self.sounds.play("click")

    def handle_level_select_event(self, e):
        if e.type == pygame.KEYDOWN:
            if e.key in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
                self.close_level_select()
            elif e.key in (pygame.K_LEFT, pygame.K_a):
                self.move_level_selection(-1, 0)
            elif e.key in (pygame.K_RIGHT, pygame.K_d):
                self.move_level_selection(1, 0)
            elif e.key in (pygame.K_UP, pygame.K_w):
                self.move_level_selection(0, -1)
            elif e.key in (pygame.K_DOWN, pygame.K_s):
                self.move_level_selection(0, 1)
            elif e.key == pygame.K_PAGEDOWN:
                self.change_level_page(1)
            elif e.key == pygame.K_PAGEUP:
                self.change_level_page(-1)
            elif e.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                self.start_replay(self.level_select_index)
        elif e.type == pygame.MOUSEMOTION:
            index = self.level_select_index_at(e.pos)
            if index is not None and index != self.level_select_index:
                self.level_select_index = index
                self.sounds.play("click")
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            if LEVEL_SELECT_BACK_RECT.collidepoint(e.pos):
                self.close_level_select()
                return
            if LEVEL_PAGE_PREV_RECT.collidepoint(e.pos):
                self.change_level_page(-1)
                return
            if LEVEL_PAGE_NEXT_RECT.collidepoint(e.pos):
                self.change_level_page(1)
                return
            if LEVEL_PLAY_RECT.collidepoint(e.pos):
                self.start_replay(self.level_select_index)
                return
            index = self.level_select_index_at(e.pos)
            if index is not None:
                self.level_select_index = index
                self.start_replay(index)
        elif e.type == pygame.MOUSEWHEEL and e.y:
            self.change_level_page(-1 if e.y > 0 else 1)
        elif e.type == pygame.JOYHATMOTION:
            if e.value[0]:
                self.move_level_selection(1 if e.value[0] > 0 else -1, 0)
            elif e.value[1]:
                self.move_level_selection(0, -1 if e.value[1] > 0 else 1)
        elif e.type == pygame.JOYBUTTONDOWN:
            if e.button in (0, 7):
                self.start_replay(self.level_select_index)
            elif e.button == 1:
                self.close_level_select()
            elif e.button in (4, 5):
                self.change_level_page(-1 if e.button == 4 else 1)

    def draw_level_select(self):
        self.screen.blit(self.menu_background, (0, 0))
        self.screen.blit(self.menu_shade, (0, 0))
        title = self.outline_text("big", "WYBÓR POZIOMU", PAPER, 0)
        self.screen.blit(title, (LEVEL_GRID_LEFT, 30))

        medals = self.save.get("medals", {})
        earned = sum(medals.get(str(i)) in MEDAL_ORDER for i in range(len(LEVELS)))
        summary = self.outline_text("small", f"Medale  {earned} / {len(LEVELS)}", SECONDARY, 0)
        self.screen.blit(summary, summary.get_rect(topright=(1232, 54)))
        pygame.draw.line(self.screen, BORDER, (48, 94), (1232, 94))

        page = self.level_select_page()
        first = page * LEVEL_SELECT_PER_PAGE
        for slot, index in enumerate(range(first, min(first + LEVEL_SELECT_PER_PAGE, len(LEVELS)))):
            self.draw_level_tile(index, level_cell_rect(slot), medals.get(str(index)))

        mouse = self.mouse_position()
        self.draw_ui_button(LEVEL_SELECT_BACK_RECT, "Wstecz", selected=LEVEL_SELECT_BACK_RECT.collidepoint(mouse),
                            shortcut="Esc")
        hint = self.outline_text("tiny", "Strzałki — wybór   ·   Enter — zagraj", SECONDARY, 0)
        self.screen.blit(hint, hint.get_rect(midleft=(LEVEL_SELECT_BACK_RECT.right + 24, 652)))
        pages = math.ceil(len(LEVELS) / LEVEL_SELECT_PER_PAGE)
        for rect, direction, enabled in (
            (LEVEL_PAGE_PREV_RECT, -1, page > 0),
            (LEVEL_PAGE_NEXT_RECT, 1, page + 1 < pages),
        ):
            self.draw_ui_button(rect, "", selected=rect.collidepoint(mouse), enabled=enabled)
            chevron(self.screen, rect.center, direction, PAPER if enabled else UI_MUTED, 7)
        caption = self.outline_text("small", f"{page + 1} / {pages}", PAPER, 0)
        self.screen.blit(caption, caption.get_rect(center=(736, 652)))
        self.draw_level_details(medals.get(str(self.level_select_index)))

    def draw_level_tile(self, index, rect, medal):
        selected = index == self.level_select_index
        unlocked = self.level_unlocked(index)
        fill = (76, 49, 32) if selected else (46, 31, 24) if unlocked else (40, 31, 28)
        draw_panel(self.screen, rect, fill, ACCENT if selected else BORDER, radius=10)
        if selected:
            pygame.draw.rect(self.screen, ACCENT, rect, 2, border_radius=10)

        number = self.outline_text("small", f"{index + 1:02d}", ACCENT if unlocked else UI_MUTED, 0)
        self.screen.blit(number, (rect.left + 10, rect.top + 6))
        center = (rect.right - 17, rect.top + 17)
        if medal in MEDAL_COLORS and unlocked:
            self.draw_star(self.screen, center, 8, MEDAL_COLORS[medal])
        elif not unlocked:
            x, y = center
            pygame.draw.arc(self.screen, UI_MUTED, (x - 5, y - 9, 10, 12), 0, math.pi, 2)
            pygame.draw.rect(self.screen, UI_MUTED, (x - 7, y - 3, 14, 10), border_radius=2)
            pygame.draw.circle(self.screen, fill, (x, y + 2), 1)

        name = str(LEVELS[index].get("name", f"Poziom {index + 1}"))
        lines = wrap_lines(name, lambda s: self.font_tiny.size(s)[0], rect.width - 20)
        color = PAPER if unlocked else UI_MUTED
        if len(lines) > 3:
            lines = [*lines[:2], " ".join(lines[2:])]
        top, line_height = (33, 15) if len(lines) == 3 else (37, 18)
        for row, line in enumerate(lines):
            label = self.fitted_text("tiny", line, color, rect.width - 20)
            self.screen.blit(label, (rect.left + 10, rect.top + top + row * line_height))

    def draw_level_details(self, medal):
        index = self.level_select_index
        level = LEVELS[index]
        unlocked = self.level_unlocked(index)
        panel = LEVEL_DETAILS_RECT
        draw_panel(self.screen, panel, (41, 28, 21))
        left, right = panel.left + 24, panel.right - 24
        cover = pygame.Rect(left, panel.top + 24, right - left, 145)
        if getattr(self, "_level_preview", None) is None or self._level_preview[0] != index:
            self._level_preview = (index, self.level_preview(level, cover.size))
        self.screen.blit(self._level_preview[1], cover.topleft)
        pygame.draw.rect(self.screen, BORDER, cover, 1, border_radius=2)

        mode = "PLANSZA WŁASNA" if level.get("_custom") else "KAMPANIA"
        section = self.outline_text("tiny", f"{mode}  ·  {index + 1:02d}", ACCENT, 0)
        self.screen.blit(section, (left, panel.top + 193))
        name = str(level["name"])
        if self.font_ui.size(name)[0] <= right - left:
            self.screen.blit(self.outline_text("ui", name, PAPER, 0), (left, panel.top + 220))
        else:
            lines = wrap_lines(name, lambda value: self.font_small.size(value)[0], right - left)
            if len(lines) > 2:
                lines = [lines[0], " ".join(lines[1:])]
            for row, line in enumerate(lines):
                text = self.fitted_text("small", line, PAPER, right - left)
                self.screen.blit(text, (left, panel.top + 218 + row * 25))

        if unlocked:
            time = self.best_time(index)
            completion = self.save.get("completion", {}).get(str(index))
            rows = (
                ("Medal", MEDAL_LABELS.get(medal, "—"), MEDAL_COLORS.get(medal, PAPER)),
                ("Najlepszy czas", format_level_time(time) if time else "—", PAPER),
                ("Czas na złoto", format_level_time(level_gold_limit_ms(index)), ACCENT),
                ("Zebrane skarby", f"{completion}%" if completion is not None else "—", PAPER),
            )
            for row, (label, value, color) in enumerate(rows):
                y = panel.top + 276 + 42 * row
                pygame.draw.line(self.screen, BORDER, (left, y - 6), (right, y - 6))
                self.screen.blit(self.outline_text("small", label, SECONDARY, 0), (left, y))
                number = self.outline_text("small", value, color, 0)
                self.screen.blit(number, number.get_rect(topright=(right, y)))
        else:
            label = self.outline_text("small", "Plansza zablokowana", ACCENT, 0)
            self.screen.blit(label, (left, panel.top + 281))
            for row, line in enumerate(("Ukończ poprzednią planszę", "w kampanii, aby ją odblokować.")):
                label = self.outline_text("small", line, SECONDARY, 0)
                self.screen.blit(label, (left, panel.top + 322 + 27 * row))

        self.draw_ui_button(LEVEL_PLAY_RECT, "Zagraj w poziom" if unlocked else "Zablokowana",
                            selected=LEVEL_PLAY_RECT.collidepoint(self.mouse_position()),
                            primary=unlocked, enabled=unlocked)

    def level_preview(self, level, size):
        width, height = size
        background = self.assets.background_for(level["theme"])
        scale = max(width / background.get_width(), height / background.get_height())
        art = pygame.transform.smoothscale(
            background, (round(background.get_width() * scale), round(background.get_height() * scale)),
        )
        preview = pygame.Surface(size).convert()
        preview.blit(art, art.get_rect(center=preview.get_rect().center))

        rows = level["rows"]
        columns = max(len(row) for row in rows)
        cell = min((width - 16) / columns, (height - 20) / len(rows))
        left = (width - cell * columns) / 2
        top = height - 8 - cell * len(rows)
        colors = {
            "#": (108, 66, 42), "=": (75, 48, 35), "!": (170, 105, 67),
            "-": (207, 156, 103), "M": (207, 156, 103), "V": (207, 156, 103),
            "^": (90, 153, 183), "L": (198, 149, 94),
        }
        markers = {"P": (161, 231, 169), "F": ACCENT}
        points = []
        for row, line in enumerate(rows):
            for col, value in enumerate(line):
                x, y = round(left + col * cell), round(top + row * cell)
                if value in colors:
                    tile = pygame.Rect(x, y, max(1, round(left + (col + 1) * cell) - x),
                                       max(1, round(top + (row + 1) * cell) - y))
                    pygame.draw.rect(preview, colors[value], tile)
                elif value in markers:
                    center = (round(x + cell / 2), round(y + cell / 2))
                    points.append((center, markers[value]))
        for center, color in points:
            pygame.draw.circle(preview, (42, 28, 22), center, 5)
            pygame.draw.circle(preview, color, center, 3)
        return preview

    def open_credits(self):
        self.state = "credits"
        self.sounds.play("click")

    def close_credits(self):
        self.state = "title"
        self.sounds.play("click")

    def handle_credits_event(self, e):
        if e.type == pygame.KEYDOWN and e.key in (pygame.K_ESCAPE, pygame.K_RETURN,
                                                  pygame.K_SPACE, pygame.K_BACKSPACE):
            self.close_credits()
        elif e.type == pygame.JOYBUTTONDOWN and e.button in (0, 1, 7):
            self.close_credits()
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            self.close_credits()

    def handle_title_event(self, e):
        if self.new_game_confirmation:
            if e.type == pygame.KEYDOWN:
                if e.key in (pygame.K_RETURN, pygame.K_t, pygame.K_y):
                    self.start_game(fresh=True)
                elif e.key in (pygame.K_ESCAPE, pygame.K_n):
                    self.cancel_new_game_confirmation()
            elif e.type == pygame.JOYBUTTONDOWN:
                if e.button == 0:
                    self.start_game(fresh=True)
                elif e.button == 1:
                    self.cancel_new_game_confirmation()
            elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                if NEW_GAME_YES_RECT.collidepoint(e.pos):
                    self.start_game(fresh=True)
                elif NEW_GAME_NO_RECT.collidepoint(e.pos):
                    self.cancel_new_game_confirmation()
            return

        if not self.menu_item_enabled(MENU_ITEMS[self.menu_selected][0]):
            self.menu_selected = 0
        hero_index = next(i for i, (key, _) in enumerate(MENU_ITEMS) if key == "hero")
        quit_index = len(MENU_ITEMS) - 1

        if e.type == pygame.MOUSEMOTION:
            index = self.menu_index_at(e.pos)
            if index is not None and index != self.menu_selected \
                    and self.menu_item_enabled(MENU_ITEMS[index][0]):
                self.menu_selected = index
                self.sounds.play("click")
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            index = self.menu_index_at(e.pos)
            if index is not None:
                self.activate_menu_item(index)
            else:
                for rect, skin in zip(MENU_HERO_RECTS, ("A", "B")):
                    if rect.collidepoint(e.pos):
                        self.set_skin(skin)
                        break
        elif e.type == pygame.KEYDOWN:
            if e.key in (pygame.K_UP, pygame.K_w):
                self.move_menu_selection(-1)
            elif e.key in (pygame.K_DOWN, pygame.K_s):
                self.move_menu_selection(1)
            elif e.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
                self.activate_menu_item()
            elif e.key in (pygame.K_LEFT, pygame.K_RIGHT):
                self.menu_selected = hero_index
                self.set_skin("A" if e.key == pygame.K_LEFT else "B")
            elif e.key == pygame.K_a:
                self.set_skin("A")
            elif e.key == pygame.K_b:
                self.set_skin("B")
            elif e.key == pygame.K_n:
                self.ask_new_game_confirmation()
            elif e.key == pygame.K_o:
                self.open_options("title")
            elif e.key == pygame.K_l:
                self.open_level_select()
            elif e.key == pygame.K_ESCAPE:
                # „Wstecz” w menu głównym: najpierw podświetl WYJŚCIE.
                if self.menu_selected != quit_index:
                    self.menu_selected = quit_index
                    self.sounds.play("click")
        elif e.type == pygame.JOYHATMOTION:
            if e.value[1]:
                self.move_menu_selection(-1 if e.value[1] > 0 else 1)
            elif e.value[0]:
                self.menu_selected = hero_index
                self.set_skin("A" if e.value[0] < 0 else "B")
        elif e.type == pygame.JOYBUTTONDOWN:
            if e.button == 0:  # A — wybierz
                self.activate_menu_item()
            elif e.button == 7:  # START — graj
                self.start_game()
            elif e.button == 1:  # B — wstecz
                self.menu_selected = quit_index
                self.sounds.play("click")
            elif e.button == 2:  # X
                self.ask_new_game_confirmation()
            elif e.button == 3:  # Y
                self.open_options("title")

    def handle_options_event(self, e):
        if e.type == pygame.MOUSEMOTION and self.options_volume_dragging:
            if e.pos != (-1, -1):
                self.set_volume_from_mouse(e.pos[0])
            return
        if (e.type == pygame.MOUSEBUTTONUP and e.button == 1) or e.type == pygame.WINDOWFOCUSLOST:
            self.options_volume_dragging = False
            return
        if e.type == pygame.KEYDOWN:
            if e.key in (pygame.K_ESCAPE, pygame.K_o):
                self.close_options()
            elif e.key in (pygame.K_UP, pygame.K_w):
                self.options_selected = (self.options_selected - 1) % len(OPTIONS_ROW_RECTS)
                self.sounds.play("click")
            elif e.key in (pygame.K_DOWN, pygame.K_s):
                self.options_selected = (self.options_selected + 1) % len(OPTIONS_ROW_RECTS)
                self.sounds.play("click")
            elif e.key in (pygame.K_LEFT, pygame.K_a):
                if self.options_selected == 0:
                    self.change_volume(-0.1)
                elif self.options_selected == 1 and not self.sounds.muted:
                    self.toggle_mute()
                elif self.options_selected == 2 and self.fullscreen:
                    self.toggle_fullscreen()
                elif self.options_selected == 3 and not self.save.get("reduced_shake", False):
                    self.toggle_reduced_shake()
                elif self.options_selected == 4 and self.save.get("tutorials", True):
                    self.toggle_tutorials()
                elif self.options_selected == 5:
                    self.change_difficulty(-1)
            elif e.key in (pygame.K_RIGHT, pygame.K_d):
                if self.options_selected == 0:
                    self.change_volume(0.1)
                elif self.options_selected == 1 and self.sounds.muted:
                    self.toggle_mute()
                elif self.options_selected == 2 and not self.fullscreen:
                    self.toggle_fullscreen()
                elif self.options_selected == 3 and self.save.get("reduced_shake", False):
                    self.toggle_reduced_shake()
                elif self.options_selected == 4 and not self.save.get("tutorials", True):
                    self.toggle_tutorials()
                elif self.options_selected == 5:
                    self.change_difficulty(1)
            elif e.key in (pygame.K_RETURN, pygame.K_SPACE):
                if self.options_selected == 1:
                    self.toggle_mute()
                elif self.options_selected == 2:
                    self.toggle_fullscreen()
                elif self.options_selected == 3:
                    self.toggle_reduced_shake()
                elif self.options_selected == 4:
                    self.toggle_tutorials()
                elif self.options_selected == 5:
                    self.change_difficulty()
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            if OPTIONS_BACK_RECT.collidepoint(e.pos):
                self.close_options()
                return
            for index, rect in enumerate(OPTIONS_ROW_RECTS):
                if not rect.collidepoint(e.pos):
                    continue
                self.options_selected = index
                if index == 0:
                    if OPTIONS_VOLUME_TRACK.inflate(24, 32).collidepoint(e.pos):
                        self.options_volume_dragging = True
                        self.set_volume_from_mouse(e.pos[0])
                elif index == 1:
                    self.toggle_mute()
                elif index == 2:
                    self.toggle_fullscreen()
                elif index == 3:
                    self.toggle_reduced_shake()
                elif index == 4:
                    self.toggle_tutorials()
                else:
                    for difficulty, button in zip(DIFFICULTIES, DIFFICULTY_BUTTON_RECTS):
                        if button.collidepoint(e.pos):
                            self.set_difficulty(difficulty)
                            break
                break
        elif e.type == pygame.JOYHATMOTION:
            if e.value[1]:
                step = -1 if e.value[1] > 0 else 1
                self.options_selected = (self.options_selected + step) % len(OPTIONS_ROW_RECTS)
                self.sounds.play("click")
            elif e.value[0]:
                direction = -1 if e.value[0] < 0 else 1
                if self.options_selected == 0:
                    self.change_volume(direction * 0.1)
                elif self.options_selected == 1 and (direction < 0) != self.sounds.muted:
                    self.toggle_mute()
                elif self.options_selected == 2 and (direction < 0) == self.fullscreen:
                    self.toggle_fullscreen()
                elif self.options_selected == 3 and (direction < 0) != bool(self.save.get("reduced_shake", False)):
                    self.toggle_reduced_shake()
                elif self.options_selected == 4 and (direction < 0) == bool(self.save.get("tutorials", True)):
                    self.toggle_tutorials()
                elif self.options_selected == 5:
                    self.change_difficulty(direction)
        elif e.type == pygame.JOYBUTTONDOWN:
            if e.button == 1:  # B — wróć
                self.close_options()
            elif e.button == 0:  # A — przełącz
                if self.options_selected == 1:
                    self.toggle_mute()
                elif self.options_selected == 2:
                    self.toggle_fullscreen()
                elif self.options_selected == 3:
                    self.toggle_reduced_shake()
                elif self.options_selected == 4:
                    self.toggle_tutorials()
                elif self.options_selected == 5:
                    self.change_difficulty()

    def _draw_tumbleweed(self):
        x, rot = self.tumble_x, self.tumble_rot
        y = 662
        for i in range(7):
            ang = rot + i * math.tau / 7
            px = x + math.cos(ang) * 15
            py = y + math.sin(ang) * 10
            pygame.draw.circle(self.screen, (104, 78, 48), (int(px), int(py)), 5)
            pygame.draw.circle(self.screen, (134, 102, 62), (int(px), int(py)), 2)
        pygame.draw.circle(self.screen, (118, 88, 54), (int(x), int(y)), 4)

    # ---------------------- rysowanie menu głównego ----------------------

    def wood_plank(self, size, seed=0, tone=1.0, boards=1) -> pygame.Surface:
        cache = self.__dict__.setdefault("_plank_cache", {})
        key = (tuple(size), seed, round(tone, 2), boards)
        surf = cache.get(key)
        if surf is None:
            surf = build_wood_plank(size, seed, tone, boards)
            cache[key] = surf
        return surf

    def gradient_text(self, size_key: str, text: str,
                      top=(255, 240, 160), bottom=(232, 132, 30),
                      outline=(104, 26, 12), outline_w=4,
                      rim=(26, 10, 4), rim_w=2, shadow=5) -> pygame.Surface:
        """Złocisty napis z gradientem, czerwonawym obrysem i cieniem (jak na szyldzie)."""
        key = ("grad", size_key, text, top, bottom, outline, outline_w, rim, rim_w, shadow)
        cached = self._text_cache.get(key)
        if cached is not None:
            self._text_cache.move_to_end(key)
            return cached
        font = {
            "menu": self.font_menu, "logo": self.font_logo, "big": self.font_big,
            "title": self.font_title, "ui": self.font_ui, "sign": self.font_sign,
        }[size_key]
        mask = font.render(text, True, (255, 255, 255))
        w, h = mask.get_size()
        fill = pygame.Surface((w, h), pygame.SRCALPHA)
        for y in range(h):
            t = clamp((y / max(1, h - 1) - 0.18) / 0.7, 0.0, 1.0)
            col = tuple(int(a + (b - a) * t) for a, b in zip(top, bottom))
            pygame.draw.line(fill, (*col, 255), (0, y), (w, y))
        fill.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)

        pad = outline_w + rim_w + 1
        out = pygame.Surface((w + pad * 2, h + pad * 2 + shadow), pygame.SRCALPHA)
        rim_s = font.render(text, True, rim)
        outline_s = font.render(text, True, outline)
        total = outline_w + rim_w
        if shadow:
            shadow_s = rim_s.copy()
            shadow_s.set_alpha(150)
            for dx in range(-total, total + 1, 2):
                out.blit(shadow_s, (pad + dx, pad + shadow))
        for radius, surf in ((total, rim_s), (outline_w, outline_s)):
            if radius <= 0:
                continue
            steps = max(12, radius * 6)
            for i in range(steps):
                ang = i * math.tau / steps
                out.blit(surf, (pad + round(math.cos(ang) * radius),
                                pad + round(math.sin(ang) * radius)))
        out.blit(fill, (pad, pad))
        if len(self._text_cache) >= 600:
            self._text_cache.popitem(last=False)
        self._text_cache[key] = out
        return out

    @staticmethod
    def _star_points(cx, cy, r_outer, r_inner=None, points=5, rotation=-math.pi / 2):
        r_inner = r_inner if r_inner is not None else r_outer * 0.45
        pts = []
        for i in range(points * 2):
            r = r_outer if i % 2 == 0 else r_inner
            ang = rotation + i * math.pi / points
            pts.append((cx + math.cos(ang) * r, cy + math.sin(ang) * r))
        return pts

    def draw_star(self, surface, center, radius, color=(255, 200, 70), edge=(92, 46, 10)):
        cx, cy = center
        pygame.draw.polygon(surface, edge, self._star_points(cx, cy + 1, radius + 2))
        pygame.draw.polygon(surface, color, self._star_points(cx, cy, radius))
        hi = tuple(min(255, c + 45) for c in color)
        pygame.draw.polygon(surface, hi, self._star_points(cx - radius * 0.12, cy - radius * 0.12,
                                                           radius * 0.45))

    def draw_nail(self, surface, pos, r=5):
        x, y = pos
        pygame.draw.circle(surface, (22, 12, 6), (x, y + 1), r)
        pygame.draw.circle(surface, (120, 104, 86), (x, y), r - 1)
        pygame.draw.circle(surface, (196, 180, 150), (x - 1, y - 1), max(1, r - 3))

    def draw_menu_logo(self):
        rect = MENU_LOGO_RECT
        board = self.wood_plank(rect.size, seed=91, tone=0.80, boards=2)
        draw_panel(self.screen, rect, (57, 32, 20), BORDER, radius=10)
        self.screen.blit(board, rect)
        pygame.draw.rect(self.screen, BORDER, rect.inflate(-14, -14), 1, border_radius=7)
        for x in (rect.left + 20, rect.right - 20):
            for y in (rect.top + 20, rect.bottom - 20):
                self.draw_nail(self.screen, (x, y), 4)
        title = self.gradient_text("logo", "DZIKI ZACHÓD")
        max_width = rect.width - 48
        if title.get_width() > max_width:
            title = pygame.transform.smoothscale(title, (max_width, round(title.get_height() * max_width / title.get_width())))
        self.screen.blit(title, title.get_rect(midtop=(rect.centerx, rect.top + 21)))
        subtitle = self.outline_text("small", "PRZYGODA NA POGRANICZU", PAPER, 1)
        self.screen.blit(subtitle, subtitle.get_rect(midbottom=(rect.centerx, rect.bottom - 18)))
        for x in (rect.left + 64, rect.right - 64):
            pygame.draw.line(self.screen, ACCENT, (x - 18, rect.bottom - 30), (x + 18, rect.bottom - 30), 1)

    def draw_menu_footer(self):
        rect = MENU_FOOTER_RECT
        draw_panel(self.screen, rect, (44, 29, 22), radius=10)
        bindings = (("W / S", "Nawiguj"), ("Enter", "Wybierz"), ("Esc", "Wstecz"))
        for i, (key, label) in enumerate(bindings):
            x = rect.left + 17 + i * 160
            cap = self.outline_text("tiny", key, PAPER, 0)
            chip = cap.get_rect(midleft=(x + 8, rect.centery)).inflate(16, 8)
            draw_panel(self.screen, chip, (63, 43, 30), BORDER, radius=5, shadow=False)
            self.screen.blit(cap, cap.get_rect(center=chip.center))
            hint = self.outline_text("tiny", label, SECONDARY, 0)
            self.screen.blit(hint, hint.get_rect(midleft=(chip.right + 8, rect.centery)))

    def draw_menu_heroes(self, now):
        title = self.outline_text("small", "WYBIERZ POSTAĆ", PAPER, 1)
        self.screen.blit(title, (MENU_HERO_RECTS[0].left, MENU_HERO_RECTS[0].top - 34))
        skin = self.save.get("skin", "A")
        mouse = self.mouse_position()
        for rect, value, key, label in zip(
            MENU_HERO_RECTS, ("A", "B"), ("cowboy_stand", "cowgirl_stand"), ("Kowboj", "Kowbojka"),
        ):
            active = skin == value
            focused = active or rect.collidepoint(mouse)
            fill = (73, 46, 30) if active else (44, 30, 24)
            draw_panel(self.screen, rect, fill, ACCENT if focused else BORDER, radius=14)
            if focused:
                pygame.draw.rect(self.screen, ACCENT, rect, 2, border_radius=14)
            portrait_area = pygame.Rect(rect.left + 15, rect.top + 15, rect.width - 30, 174)
            draw_panel(self.screen, portrait_area, (55, 37, 28), (91, 63, 46), radius=9, shadow=False)
            floor = portrait_area.bottom - 14
            backlight = self.assets.glow(144, (231, 153, 83))
            self.screen.blit(backlight, backlight.get_rect(center=(rect.centerx, floor - 70)))
            pygame.draw.ellipse(self.screen, (39, 24, 18), (rect.centerx - 49, floor - 9, 98, 16))
            portrait = self.assets.image(key, 0.67)
            bob = round(2 * math.sin(now / 380)) if active else 0
            self.screen.blit(portrait, portrait.get_rect(midbottom=(rect.centerx, floor + bob)))
            name = self.outline_text("ui", label, PAPER, 0)
            self.screen.blit(name, name.get_rect(midtop=(rect.centerx, rect.top + 201)))
            if active:
                marker = self.outline_text("tiny", "WYBRANA POSTAĆ", ACCENT, 0)
                self.screen.blit(marker, marker.get_rect(midbottom=(rect.centerx, rect.bottom - 12)))

    def draw_wanted_poster(self, now: int):
        """List gończy z rekordem — krój Smokum jak na prawdziwych plakatach."""
        poster = self.__dict__.get("_wanted_cache")
        record = int(self.save.get("highscore", 0))
        if poster is None or poster[0] != record:
            w, h = 196, 252
            surf = pygame.Surface((w, h), pygame.SRCALPHA)
            rng = random.Random(7)
            pts = [(rng.randint(0, 5), rng.randint(0, 5)), (w - rng.randint(1, 6), rng.randint(0, 4)),
                   (w - rng.randint(1, 5), h - rng.randint(1, 6)), (rng.randint(0, 4), h - rng.randint(1, 5))]
            pygame.draw.polygon(surf, (226, 198, 150), pts)
            specks = pygame.Surface((w, h), pygame.SRCALPHA)
            for _ in range(160):
                x, y = rng.randint(8, w - 10), rng.randint(8, h - 10)
                pygame.draw.circle(specks, (150, 112, 66, rng.randint(20, 60)), (x, y), rng.randint(1, 3))
            surf.blit(specks, (0, 0))
            pygame.draw.rect(surf, (96, 60, 30), (10, 10, w - 20, h - 20), 2)
            ink = (62, 34, 18)
            head = self.font_sign.render("POSZUKIWANY", True, ink)
            if head.get_width() > w - 28:
                head = pygame.transform.smoothscale(
                    head, (w - 28, int(head.get_height() * (w - 28) / head.get_width())))
            surf.blit(head, (w // 2 - head.get_width() // 2, 18))
            label = self.font_type.render("rekordzista", True, ink)
            surf.blit(label, (w // 2 - label.get_width() // 2, 18 + head.get_height() + 4))
            sheriff = self.assets.image("artifact", 0.18)
            surf.blit(sheriff, (w // 2 - sheriff.get_width() // 2, 94))
            reward = self.font_type.render("NAGRODA", True, ink)
            surf.blit(reward, (w // 2 - reward.get_width() // 2, h - 76))
            amount = self.font_sign.render(f"${record}", True, (120, 30, 18))
            if amount.get_width() > w - 28:
                amount = pygame.transform.smoothscale(
                    amount, (w - 28, int(amount.get_height() * (w - 28) / amount.get_width())))
            surf.blit(amount, (w // 2 - amount.get_width() // 2, h - 52))
            self.draw_nail(surf, (w // 2, 9), 5)
            poster = (record, pygame.transform.rotate(surf, -4))
            self.__dict__["_wanted_cache"] = poster
        image = poster[1]
        sway = math.sin(now / 900) * 1.5
        self.screen.blit(image, (WIDTH - image.get_width() - 34, 22 + int(sway)))

    def draw_title(self):
        now = pygame.time.get_ticks()
        progress = self.resume_data()
        if not self.menu_item_enabled(MENU_ITEMS[self.menu_selected][0]):
            self.menu_selected = 0
        self.screen.blit(self.menu_background, (0, 0))
        self._draw_tumbleweed()
        self.screen.blit(self.vignette, (0, 0))
        self.draw_wanted_poster(now)
        self.draw_menu_logo()
        self.draw_menu_heroes(now)

        for index, (key, label) in enumerate(MENU_ITEMS):
            active = index == self.menu_selected
            shortcut = f"Poziom {progress['level'] + 1}" if key == "continue" and progress else None
            self.draw_ui_button(MENU_BUTTON_RECTS[index], label, selected=active,
                                enabled=self.menu_item_enabled(key), primary=active and key in ("new", "continue"),
                                shortcut=shortcut, align_left=True)
        self.draw_menu_footer()
        if self.new_game_confirmation:
            self.draw_new_game_confirmation()

    def draw_credits(self):
        self.screen.blit(self.menu_background, (0, 0))
        shade = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        shade.fill((20, 10, 4, 150))
        self.screen.blit(shade, (0, 0))

        # Pożółkły list — Special Elite udaje maszynę do pisania.
        rect = CREDITS_PANEL_RECT
        paper = self.__dict__.get("_credits_paper")
        if paper is None:
            paper = pygame.Surface(rect.size)
            paper.fill((232, 212, 170))
            specks = pygame.Surface(rect.size, pygame.SRCALPHA)
            rng = random.Random(3)
            for _ in range(260):
                x, y = rng.randint(0, rect.w - 1), rng.randint(0, rect.h - 1)
                pygame.draw.circle(specks, (176, 140, 92, rng.randint(12, 40)), (x, y), rng.randint(2, 7))
            paper.blit(specks, (0, 0))
            pygame.draw.rect(paper, (120, 84, 46), paper.get_rect(), 3)
            pygame.draw.rect(paper, (150, 110, 64), paper.get_rect().inflate(-18, -18), 1)
            self.__dict__["_credits_paper"] = paper
        pygame.draw.rect(self.screen, (12, 6, 2), rect.move(6, 8))
        self.screen.blit(paper, rect.topleft)

        title = self.gradient_text("title", "TWÓRCY", outline_w=3, rim_w=2, shadow=3)
        self.screen.blit(title, (rect.centerx - title.get_width() // 2, rect.top + 18))
        ink = (54, 30, 16)
        lines = (
            ("Gra", "Dziki Zachód — przygoda na pograniczu"),
            ("Silnik", "Python + pygame-ce (port z Phasera)"),
            ("Grafika", "postacie i tła z assets/; teren, obiekty"),
            # Teren, skrzynie, dekoracje, checkpointy i serca rysuje kod gry
            # (terrain_art.py, decor_art.py).
            ("", "i ikony rysowane w kodzie gry"),
            ("Muzyka", "„Two Guns, One Destiny” — Shane Ivers"),
            # Wymóg licencji CC BY 4.0: autor, źródło i licencja.
            ("", "silvermansound.com · licencja CC BY 4.0"),
            ("Kroje pisma", "Rye, Roboto Slab, Special Elite, Smokum,"),
            ("", "Alfa Slab One — licencje w assets/fonts/"),
        )
        y = rect.top + 122
        for head, body in lines:
            if head:
                h = self.font_type_big.render(head, True, (120, 34, 20))
                self.screen.blit(h, (rect.left + 60, y))
            b = self.font_type.render(body, True, ink)
            self.screen.blit(b, (rect.left + 290, y + 6))
            y += 44
        thanks_y = rect.bottom - 138
        thanks = self.font_type_big.render("Dziękujemy za grę, kowboju!", True, (120, 34, 20))
        self.screen.blit(thanks, (rect.centerx - thanks.get_width() // 2, thanks_y))
        for sx in (rect.centerx - thanks.get_width() // 2 - 28, rect.centerx + thanks.get_width() // 2 + 28):
            self.draw_star(self.screen, (sx, thanks_y + thanks.get_height() // 2), 12)

        hovered = CREDITS_BACK_RECT.collidepoint(self.mouse_position())
        self.draw_ui_button(CREDITS_BACK_RECT, "Wróć", selected=hovered, shortcut="Esc")
        self.screen.blit(self.vignette, (0, 0))

    def draw_new_game_confirmation(self):
        self.screen.blit(self.pause_shade, (0, 0))
        panel = NEW_GAME_CONFIRM_RECT
        draw_panel(self.screen, panel, (43, 28, 21), ACCENT, radius=18)
        title = self.outline_text("big", "NOWA GRA?", PAPER, 0)
        note = self.outline_text("small", "Bieżący postęp kampanii zostanie zastąpiony.", SECONDARY, 0)
        self.screen.blit(title, title.get_rect(midtop=(panel.centerx, panel.top + 36)))
        self.screen.blit(note, note.get_rect(midtop=(panel.centerx, panel.top + 112)))
        mouse = self.mouse_position()
        self.draw_ui_button(NEW_GAME_YES_RECT, "Rozpocznij grę", shortcut="Enter", primary=True,
                            selected=NEW_GAME_YES_RECT.collidepoint(mouse))
        self.draw_ui_button(NEW_GAME_NO_RECT, "Anuluj", shortcut="Esc",
                            selected=NEW_GAME_NO_RECT.collidepoint(mouse))

    def draw_options(self):
        mouse = self.mouse_position()
        difficulty = normalize_difficulty(self.save.get("difficulty"))
        self.screen.blit(self.menu_background, (0, 0))
        self.screen.blit(self.menu_shade, (0, 0))
        title = self.outline_text("big", "USTAWIENIA", PAPER, 0)
        self.screen.blit(title, title.get_rect(midtop=(WIDTH // 2, 51)))
        draw_panel(self.screen, OPTIONS_PANEL_RECT, (41, 28, 22), radius=17)

        settings = (
            ("Głośność główna", f"{int(round(self.sounds.volume * 100))}%"),
            ("Dźwięk", "Wyłączony" if self.sounds.muted else "Włączony"),
            ("Tryb obrazu", "Pełny ekran" if self.fullscreen else "Okno"),
            ("Drgania i błyski", "Ograniczone" if self.save.get("reduced_shake", False) else "Pełne"),
            ("Podpowiedzi w grze", "Włączone" if self.save.get("tutorials", True) else "Wyłączone"),
            ("Poziom trudności", DIFFICULTIES[difficulty].label),
        )
        for index, (rect, (label, value)) in enumerate(zip(OPTIONS_ROW_RECTS, settings)):
            selected = index == self.options_selected
            active = rect.collidepoint(mouse) or selected
            fill = (75, 50, 34) if active else (51, 35, 28)
            draw_panel(self.screen, rect, fill, ACCENT if active else BORDER, radius=9, shadow=False)
            name = self.outline_text("small", label, PAPER, 0)
            self.screen.blit(name, name.get_rect(midleft=(rect.left + 18, rect.centery)))
            color = ACCENT if active else PAPER

            if index == 0:
                value_text = self.outline_text("small", value, color, 0)
                self.screen.blit(value_text, value_text.get_rect(midright=(rect.right - 24, rect.centery)))
                track = OPTIONS_VOLUME_TRACK
                pygame.draw.rect(self.screen, (46, 30, 23), track, border_radius=4)
                fill_width = round(track.width * self.sounds.volume)
                if fill_width:
                    pygame.draw.rect(self.screen, ACCENT, (track.left, track.top, fill_width, track.height), border_radius=4)
                pygame.draw.circle(self.screen, PAPER, (track.left + fill_width, track.centery), 8)
            elif index == 5:
                for (key, rules), button in zip(DIFFICULTIES.items(), DIFFICULTY_BUTTON_RECTS):
                    chosen = key == difficulty
                    highlighted = chosen or button.collidepoint(mouse)
                    draw_panel(self.screen, button, (91, 58, 33) if chosen else (41, 28, 22),
                               ACCENT if highlighted else BORDER, radius=7, shadow=False)
                    caption = self.fitted_text("tiny", rules.label, ACCENT if chosen else PAPER, button.width - 12)
                    self.screen.blit(caption, caption.get_rect(center=button.center))
            else:
                pill = pygame.Rect(rect.right - 198, rect.centery - 17, 181, 34)
                draw_panel(self.screen, pill, (41, 28, 22), BORDER, radius=7, shadow=False)
                value_text = self.fitted_text("small", value, color, pill.width - 24)
                self.screen.blit(value_text, value_text.get_rect(center=pill.center))

        detail = self.outline_text("tiny", DIFFICULTIES[difficulty].summary, PAPER, 0)
        self.screen.blit(detail, detail.get_rect(midtop=(WIDTH // 2, OPTIONS_ROW_RECTS[-1].bottom + 5)))
        if self.options_return_state == "game":
            timing = self.outline_text("tiny", "Ustawienie zadziała przy następnym uruchomieniu planszy.", SECONDARY, 0)
            self.screen.blit(timing, timing.get_rect(midtop=(WIDTH // 2, OPTIONS_ROW_RECTS[-1].bottom + 24)))
        hint = self.outline_text("tiny", "W / S — wybór   ·   A / D — zmiana   ·   Enter — przełącz", SECONDARY, 0)
        self.screen.blit(hint, hint.get_rect(midtop=(WIDTH // 2, OPTIONS_PANEL_RECT.top + 17)))
        self.draw_ui_button(OPTIONS_BACK_RECT, "Wróć", shortcut="Esc",
                            selected=OPTIONS_BACK_RECT.collidepoint(mouse))

    def draw_gameover(self):
        self.screen.blit(self.assets.bg["bg_night"], (0, 0))
        self.screen.blit(self.pause_shade, (0, 0))
        panel = pygame.Rect(WIDTH // 2 - 284, 128, 568, 440)
        draw_panel(self.screen, panel, (43, 28, 23), BORDER, radius=18)
        title = self.outline_text("big", "KONIEC GRY", PAPER, 0)
        self.screen.blit(title, title.get_rect(midtop=(panel.centerx, panel.top + 35)))

        data = self.gameover_data or {}
        stage = LEVELS[data.get("level", 0)]["name"]
        location = self.fitted_text("small", stage, SECONDARY, panel.width - 46)
        self.screen.blit(location, location.get_rect(midtop=(panel.centerx, panel.top + 92)))

        strip = pygame.Rect(panel.left + 60, panel.top + 145, panel.width - 120, 100)
        draw_panel(self.screen, strip, (58, 39, 29), BORDER, radius=10, shadow=False)
        caption = "NOWY REKORD" if data.get("new_record") else "WYNIK"
        label = self.outline_text("tiny", caption, ACCENT, 0)
        score = self.fitted_text("ui", f"{data.get('score', 0)} pkt", PAPER, strip.width - 24)
        self.screen.blit(label, label.get_rect(midtop=(strip.centerx, strip.top + 17)))
        self.screen.blit(score, score.get_rect(midtop=(strip.centerx, strip.top + 43)))

        mouse = self.mouse_position()
        self.draw_ui_button(GAMEOVER_RETRY_RECT, "Powtórz poziom", shortcut="Enter", primary=True,
                            selected=GAMEOVER_RETRY_RECT.collidepoint(mouse))
        back = "Wybór poziomu" if self.replay_mode else "Menu główne"
        self.draw_ui_button(GAMEOVER_BACK_RECT, back, shortcut="Esc",
                            selected=GAMEOVER_BACK_RECT.collidepoint(mouse))

    def draw_ending(self):
        self.screen.blit(self.assets.bg["bg_duel"], (0, 0))
        self.screen.blit(self.pause_shade, (0, 0))
        panel = pygame.Rect(WIDTH // 2 - 342, 108, 684, 502)
        draw_panel(self.screen, panel, (43, 28, 21), ACCENT, radius=18)
        title = self.gradient_text("title", "ZWYCIĘSTWO!", outline_w=2)
        self.screen.blit(title, title.get_rect(midtop=(panel.centerx, panel.top + 27)))
        subtitle = self.outline_text("small", "Kampania ukończona", SECONDARY, 0)
        self.screen.blit(subtitle, subtitle.get_rect(midtop=(panel.centerx, panel.top + 117)))

        caption = "NOWY REKORD" if self.ending_new_record else "WYNIK KOŃCOWY"
        label = self.outline_text("tiny", caption, ACCENT, 0)
        score = self.fitted_text("ui", f"{self.ending_score} pkt", PAPER, panel.width - 80)
        self.screen.blit(label, label.get_rect(midtop=(panel.centerx, panel.top + 177)))
        self.screen.blit(score, score.get_rect(midtop=(panel.centerx, panel.top + 204)))

        medals = self.save.get("medals", {})
        medal_names = ("gold", "silver", "bronze")
        for i, medal in enumerate(medal_names):
            count = sum(medals.get(str(index)) == medal for index in range(len(LEVELS)))
            slot = pygame.Rect(panel.left + 36 + i * 208, panel.top + 270, 196, 96)
            draw_panel(self.screen, slot, (57, 38, 28), BORDER, radius=9, shadow=False)
            color = MEDAL_COLORS[medal]
            self.draw_star(self.screen, (slot.centerx, slot.top + 20), 8, color)
            name = self.outline_text("tiny", MEDAL_LABELS[medal], color, 0)
            value = self.outline_text("small", str(count), PAPER, 0)
            self.screen.blit(name, name.get_rect(midtop=(slot.centerx, slot.top + 35)))
            self.screen.blit(value, value.get_rect(midtop=(slot.centerx, slot.top + 58)))

        action = pygame.Rect(panel.centerx - 180, panel.bottom - 82, 360, 47)
        self.draw_ui_button(action, "Menu główne", shortcut="Enter", primary=True,
                            selected=action.collidepoint(self.mouse_position()))
