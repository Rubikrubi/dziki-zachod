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
            elif e.key == pygame.K_HOME:
                if self.level_select_index != 0:
                    self.level_select_index = 0
                    self.sounds.play("click")
            elif e.key == pygame.K_END:
                if self.level_select_index != len(LEVELS) - 1:
                    self.level_select_index = len(LEVELS) - 1
                    self.sounds.play("click")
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
        elif e.type == pygame.MOUSEWHEEL:
            # Akumulacja delty: touchpad wysyła wiele małych zdarzeń i bez
            # tego przeskakiwał kilka stron naraz. Zwykły notch myszy
            # (precise_y = ±1) nadal zmienia stronę od razu.
            delta = getattr(e, "precise_y", 0) or e.y
            accumulated = getattr(self, "_level_wheel_delta", 0.0) + delta
            while accumulated >= 1.0:
                self.change_level_page(-1)
                accumulated -= 1.0
            while accumulated <= -1.0:
                self.change_level_page(1)
                accumulated += 1.0
            self._level_wheel_delta = accumulated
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
        # Kafelek jest statyczny między klatkami (miniatura, panel z cieniem,
        # łamanie nazwy) — renderujemy go raz i cache'ujemy po stanie.
        # Ekran wyboru rysował 30 kafelków od zera 60×/s.
        cache = getattr(self, "_level_tile_cache", None)
        if cache is None:
            cache = self._level_tile_cache = {}
        key = (index, medal, unlocked, selected, rect.size)
        tile = cache.get(key)
        if tile is None:
            if len(cache) > 240:
                cache.clear()
            tile = self._render_level_tile(index, rect.size, medal, unlocked, selected)
            cache[key] = tile
        self.screen.blit(tile, rect.topleft)

    def _render_level_tile(self, index, size, medal, unlocked, selected):
        # +3 px na cień panelu, który wystaje pod kafelek.
        surface = pygame.Surface((size[0], size[1] + 3), pygame.SRCALPHA)
        rect = pygame.Rect((0, 0), size)
        fill = (76, 49, 32) if selected else (46, 31, 24) if unlocked else (40, 31, 28)
        draw_panel(surface, rect, fill, ACCENT if selected else BORDER, radius=10)
        if unlocked:
            art = self.level_thumbnail(LEVELS[index]["theme"], rect.inflate(-4, -4).size)
            surface.blit(art, rect.move(2, 2))
        if selected:
            pygame.draw.rect(surface, ACCENT, rect, 2, border_radius=10)

        number = self.outline_text("small", f"{index + 1:02d}", ACCENT if unlocked else UI_MUTED, 0)
        number_rect = number.get_rect(topleft=(rect.left + 11, rect.top + 6))
        if unlocked:
            draw_panel(surface, number_rect.inflate(8, 1), (35, 24, 25, 226),
                       (121, 81, 57), radius=4, shadow=False)
        surface.blit(number, number_rect)
        center = (rect.right - 17, rect.top + 17)
        if medal in MEDAL_COLORS and unlocked:
            self.draw_star(surface, center, 8, MEDAL_COLORS[medal])
        elif not unlocked:
            x, y = center
            pygame.draw.arc(surface, UI_MUTED, (x - 5, y - 9, 10, 12), 0, math.pi, 2)
            pygame.draw.rect(surface, UI_MUTED, (x - 7, y - 3, 14, 10), border_radius=2)
            pygame.draw.circle(surface, fill, (x, y + 2), 1)

        name = str(LEVELS[index].get("name", f"Poziom {index + 1}"))
        lines = wrap_lines(name, lambda s: self.font_tiny.size(s)[0], rect.width - 20)
        color = PAPER if unlocked else UI_MUTED
        if len(lines) > 3:
            lines = [*lines[:2], " ".join(lines[2:])]
        top, line_height = (33, 15) if len(lines) == 3 else (37, 18)
        for row, line in enumerate(lines):
            label = self.fitted_text("tiny", line, color, rect.width - 20)
            surface.blit(label, (rect.left + 10, rect.top + top + row * line_height))
        return surface

    def level_thumbnail(self, theme, size):
        key = ("level_thumbnail", self.assets.background_key(theme), size)
        cached = self.assets.custom_art.get(key)
        if cached is not None:
            return cached
        source = self.assets.background_for(theme)
        area = pygame.Rect((0, 0), size).fit(source.get_rect())
        area.center = source.get_rect().center
        preview = pygame.transform.smoothscale(source.subsurface(area), size).convert_alpha()
        shade = pygame.Surface(size, pygame.SRCALPHA)
        for y in range(size[1]):
            fade = clamp((y - 12) / 32, 0.0, 1.0)
            pygame.draw.line(shade, (40, 27, 27, round(55 + 198 * fade)),
                             (0, y), (size[0] - 1, y))
        preview.blit(shade, (0, 0))
        shade.fill((0, 0, 0, 0))
        pygame.draw.rect(shade, (255, 255, 255, 255), shade.get_rect(), border_radius=8)
        preview.blit(shade, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        self.assets.custom_art[key] = preview
        return preview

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
                if e.key in (pygame.K_LEFT, pygame.K_RIGHT, pygame.K_TAB):
                    self.new_game_focus = 1 - self.new_game_focus
                    self.sounds.play("click")
                elif e.key in (pygame.K_t, pygame.K_y):
                    self.start_game(fresh=True)
                elif e.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                    # Enter aktywuje fokus, który startuje na „Anuluj”.
                    if self.new_game_focus == 0:
                        self.start_game(fresh=True)
                    else:
                        self.cancel_new_game_confirmation()
                elif e.key in (pygame.K_ESCAPE, pygame.K_n):
                    self.cancel_new_game_confirmation()
            elif e.type == pygame.JOYHATMOTION and e.value[0]:
                self.new_game_focus = 1 - self.new_game_focus
                self.sounds.play("click")
            elif e.type == pygame.JOYBUTTONDOWN:
                if e.button == 0:
                    if self.new_game_focus == 0:
                        self.start_game(fresh=True)
                    else:
                        self.cancel_new_game_confirmation()
                elif e.button == 1:
                    self.cancel_new_game_confirmation()
            elif e.type == pygame.MOUSEMOTION:
                if NEW_GAME_YES_RECT.collidepoint(e.pos):
                    self.new_game_focus = 0
                elif NEW_GAME_NO_RECT.collidepoint(e.pos):
                    self.new_game_focus = 1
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
        if e.type == pygame.MOUSEMOTION:
            # Hover ustawia fokus (bez dźwięku), więc nie świecą dwa wiersze
            # naraz i Enter działa na wiersz pod kursorem.
            for index, rect in enumerate(OPTIONS_ROW_RECTS):
                if rect.collidepoint(e.pos):
                    self.options_selected = index
                    break
            return
        if (e.type == pygame.MOUSEBUTTONUP and e.button == 1) or e.type == pygame.WINDOWFOCUSLOST:
            if self.options_volume_dragging:
                # Zapis i klik dopiero po zakończeniu przeciągania suwaka.
                self.persist_save()
                if not self.sounds.muted:
                    self.sounds.play("click")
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

    def draw_menu_logo(self):
        rect = MENU_LOGO_RECT
        for word, size, y, top, bottom in (
            ("DZIKI", "title", rect.top, (255, 246, 221), (251, 209, 149)),
            ("ZACHÓD", "logo", rect.top + 58, (255, 228, 168), (235, 154, 70)),
        ):
            title = self.gradient_text(size, word, top, bottom, outline=(80, 40, 28),
                                       outline_w=1, rim=(27, 14, 20), rim_w=2, shadow=5)
            self.screen.blit(title, (rect.left, y), title.get_bounding_rect())
        line_color = (169, 111, 75)
        x, y = rect.left, rect.bottom + 5
        pygame.draw.line(self.screen, line_color, (x + 13, y), (MENU_BUTTON_RECTS[0].right, y))
        pygame.draw.polygon(self.screen, ACCENT, ((x, y), (x + 5, y - 4), (x + 10, y), (x + 5, y + 4)))

    def draw_menu_footer(self):
        rect = MENU_FOOTER_RECT
        pygame.draw.line(self.screen, BORDER, rect.topleft, (rect.right, rect.top))
        bindings = (("W / S", "Nawiguj"), ("Enter", "Wybierz"), ("Esc", "Wstecz"))
        for i, (key, label) in enumerate(bindings):
            x = rect.left + i * 140
            cap = self.outline_text("tiny", key, PAPER, 0)
            chip = cap.get_rect(midleft=(x + 7, rect.centery + 5)).inflate(14, 7)
            draw_panel(self.screen, chip, (49, 34, 33), BORDER, radius=4, shadow=False)
            self.screen.blit(cap, cap.get_rect(center=chip.center))
            hint = self.outline_text("tiny", label, SECONDARY, 0)
            self.screen.blit(hint, hint.get_rect(midleft=(chip.right + 8, chip.centery)))

    def draw_menu_heroes(self, now):
        first, last = MENU_HERO_RECTS
        title = self.outline_text("small", "Wybierz postać", PAPER, 1)
        title_rect = title.get_rect(bottomleft=(first.left, first.top - 13))
        self.screen.blit(title, title_rect)
        pygame.draw.line(self.screen, BORDER, (title_rect.right + 15, title_rect.centery),
                         (last.right, title_rect.centery))
        skin = self.save.get("skin", "A")
        mouse = self.mouse_position()
        for rect, value, key, label in zip(
            MENU_HERO_RECTS, ("A", "B"), ("cowboy_stand", "cowgirl_stand"), ("Kowboj", "Kowbojka"),
        ):
            active = skin == value
            focused = active or rect.collidepoint(mouse)
            fill = (76, 49, 36, 246) if active else (36, 27, 28, 240)
            draw_panel(self.screen, rect, fill, ACCENT if focused else BORDER, radius=9)
            portrait_area = pygame.Rect(rect.left + 8, rect.top + 8, 76, rect.height - 16)
            draw_panel(self.screen, portrait_area, (54, 34, 29), (112, 72, 49), radius=6, shadow=False)
            light = self.assets.glow(80, (242, 158, 82))
            self.screen.blit(light, light.get_rect(center=portrait_area.center))
            pygame.draw.ellipse(self.screen, (35, 22, 22),
                                (portrait_area.centerx - 23, portrait_area.bottom - 12, 46, 8))
            portrait = self.assets.image(key, 0.37)
            bob = round(2 * math.sin(now / 380)) if active else 0
            self.screen.blit(portrait, portrait.get_rect(midbottom=(portrait_area.centerx, portrait_area.bottom - 6 + bob)))
            name = self.fitted_text("small", label, PAPER, rect.right - portrait_area.right - 15)
            name_rect = name.get_rect(midleft=(portrait_area.right + 8, rect.centery - 10))
            self.screen.blit(name, name_rect)
            if active:
                x, y = name_rect.left + 5, rect.centery + 15
                pygame.draw.lines(self.screen, ACCENT, False, ((x - 5, y), (x - 1, y + 4), (x + 6, y - 4)), 2)
                marker = self.outline_text("tiny", "Wybrana", ACCENT, 0)
                self.screen.blit(marker, marker.get_rect(midleft=(x + 12, y)))

    def draw_menu_record(self):
        panel = pygame.Rect(MENU_HERO_RECTS[-1].right - 182, 39, 182, 65)
        draw_panel(self.screen, panel, (43, 28, 28, 235), (168, 110, 70), radius=8)
        star = self.assets.image("artifact", 0.12)
        self.screen.blit(star, star.get_rect(center=(panel.left + 30, panel.centery)))
        label = self.outline_text("tiny", "REKORD", SECONDARY, 0)
        record = self.fitted_text("small", f"{self.save.get('highscore', 0):,}".replace(",", " "),
                                  ACCENT, panel.width - 65)
        self.screen.blit(label, (panel.left + 57, panel.top + 9))
        self.screen.blit(record, (panel.left + 57, panel.top + 27))

    def draw_title(self):
        now = pygame.time.get_ticks()
        progress = self.resume_data()
        if not self.menu_item_enabled(MENU_ITEMS[self.menu_selected][0]):
            self.menu_selected = 0
        self.screen.blit(self.menu_background, (0, 0))
        pygame.draw.rect(self.screen, (125, 78, 62), (21, 21, WIDTH - 42, HEIGHT - 42), 1)
        self.draw_menu_record()
        self.draw_menu_logo()
        self.draw_menu_heroes(now)

        for index, (key, label) in enumerate(MENU_ITEMS):
            active = index == self.menu_selected
            shortcut = f"Poziom {progress['level'] + 1}" if key == "continue" and progress else None
            rect = MENU_BUTTON_RECTS[index]
            primary = active and key in ("new", "continue")
            self.draw_ui_button(rect, label, selected=active,
                                enabled=self.menu_item_enabled(key), primary=primary,
                                shortcut=shortcut, align_left=True)
            if active and not shortcut:
                chevron(self.screen, (rect.right - 20, rect.centery), 1, (36, 18, 13) if primary else ACCENT, 5)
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
        self.draw_ui_button(NEW_GAME_YES_RECT, "Rozpocznij grę", shortcut="T",
                            primary=self.new_game_focus == 0,
                            selected=self.new_game_focus == 0)
        self.draw_ui_button(NEW_GAME_NO_RECT, "Anuluj", shortcut="Esc",
                            primary=self.new_game_focus == 1,
                            selected=self.new_game_focus == 1)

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
            # Jeden fokus: hover myszą ustawia options_selected, więc
            # podświetlony jest zawsze tylko jeden wiersz.
            active = index == self.options_selected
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
                value_text = self.fitted_text("small", value, color, pill.width - 44)
                self.screen.blit(value_text, value_text.get_rect(center=pill.center))
                if active:
                    # Chevrony podpowiadają, że wartość zmienia się A/D.
                    chevron(self.screen, (pill.left + 14, pill.centery), -1, ACCENT, 5)
                    chevron(self.screen, (pill.right - 14, pill.centery), 1, ACCENT, 5)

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
