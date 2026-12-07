# -*- coding: utf-8 -*-
"""Graficzny generator poziomów do gry Dziki Zachód (pygame-ce)."""

from __future__ import annotations

import ctypes
from ctypes import wintypes
import re
import hashlib
import subprocess
import sys
import uuid
from copy import deepcopy
from pathlib import Path

import pygame

from level_format import (
    DEFAULT_HEIGHT, DEFAULT_WIDTH, MAX_HEIGHT, MAX_WIDTH, MIN_HEIGHT, MIN_WIDTH,
    CUSTOM_BASES, asset_path, level_number, level_text, read_level, slugify, valid_route_hint_anchor, validate_level,
)
from interface import draw_panel, shorten, wrap_lines
from save_data import save_lock, write_json


BASE = Path(__file__).resolve().parent
CUSTOM_LEVELS_DIR = BASE / "custom_levels"
CUSTOM_ASSETS_DIR = BASE / "assets" / "custom"
FONT_DIR = BASE / "assets" / "fonts"

MIN_CELL_SIZE, MAX_CELL_SIZE = 3, 64

MIN_WINDOW_SIZE = (1060, 680)
WINDOW_BG = (23, 28, 35)
PANEL_BG = (31, 38, 47)
GRID_A = (39, 47, 57)
GRID_B = (44, 53, 64)
TEXT = (248, 237, 218)
MUTED = (191, 201, 213)
GOLD = (247, 195, 101)
RED = (243, 145, 133)
GREEN = (141, 209, 159)
BLUE = (75, 133, 193)
BUTTON = (47, 57, 69)
BUTTON_HOVER = (62, 75, 90)
DIVIDER = (89, 100, 113)

EDITOR_TOOLS = (
    ("Pędzel", "brush", "B"),
    ("Linia", "line", "L"),
    ("Prostokąt", "rect", "R"),
    ("Wypełnienie", "fill", "G"),
)
EDITOR_SHORTCUTS = (
    "LPM / przeciąganie — rysuj",
    "PPM / przeciąganie — wymazuj",
    "Kółko — przewijaj pionowo   ·   Shift+kółko — poziomo",
    "Środkowy przycisk — przesuń widok   ·   Ctrl+kółko — zoom",
    "B / L / R / G — wybór narzędzia",
    "Ctrl+Z / Ctrl+Y — cofnij / ponów",
    "Alt+LPM — pobierz element   ·   F / Home — pokaż całość",
    "Ctrl+S — zapisz   ·   Ctrl+O — otwórz   ·   Ctrl+N — nowy poziom",
)


BACKGROUND_OPTIONS = [
    ("Kanion", "bg_canyon"), ("Miasteczko", "bg_town"),
    ("Kopalnia", "bg_mine"), ("Noc", "bg_night"),
    ("Wąwóz", "bg_gorge"), ("Bank", "bg_bank"),
    ("Szyb", "bg_shaft"), ("Preria", "bg_prairie"),
    ("Twierdza", "bg_fortress"), ("Pojedynek", "bg_duel"),
    ("Kanion skorpionów", "bg_scorpion_canyon"),
    ("Jednolite", "bg_none"),
]
BG_NAME_TO_KEY = dict(BACKGROUND_OPTIONS)
BG_KEY_TO_NAME = {key: name for name, key in BACKGROUND_OPTIONS}


# kategoria, znak, nazwa, skrót na kafelku, kolor, opis
BUILTIN_ITEMS = [
    ("Teren", ".", "Gumka", "X", (57, 64, 72), "Usuwa zawartość pola."),
    ("Teren", "#", "Górny blok podłoża", "ZIEM", (150, 92, 52), "Pełny blok z górną krawędzią."),
    ("Teren", "=", "Wnętrze podłoża", "ŚROD", (104, 63, 39), "Pełny blok pod powierzchnią."),
    ("Teren", "-", "Platforma stała", "—", (186, 139, 74), "Półprzepuszczalna platforma."),
    ("Teren", "M", "Ruchoma poziomo", "M-X", (184, 129, 62), "Platforma poruszająca się w poziomie."),
    ("Teren", "V", "Ruchoma pionowo", "M-Y", (184, 129, 62), "Platforma poruszająca się w pionie."),
    ("Teren", "!", "Skruszona ściana", "ŚCIANA", (177, 112, 54), "Pełny blok niszczony dynamitem; może skrywać skrót."),
    ("Teren", "^", "Woda / przepaść", "WODA", (35, 105, 170), "Zadaje obrażenia i odradza gracza."),
    ("Teren", "L", "Drabina", "H", (171, 119, 60), "Pozwala wspinać się pionowo."),
    ("Teren", "R", "Dach", "DACH", (146, 70, 50), "Pełny blok dachówki. Bandyci na dachu reagują na alarm."),

    ("Wrogowie", "s", "Bandyta", "B", (153, 57, 51), "Patrolujący bandyta."),
    ("Wrogowie", "f", "Sęp", "SĘP", (105, 87, 79), "Latający przeciwnik."),
    ("Wrogowie", "e", "Skorpion", "SK", (171, 79, 44), "Odporny na skok; ma 2 życia."),
    ("Wrogowie", "i", "Indianin", "IN", (159, 68, 56), "Szarżuje po zauważeniu gracza."),
    ("Wrogowie", "B", "Mini-boss bandytów", "BOSS", (116, 53, 45), "Trudniejszy bandyta z 3 życiami i strzałami."),
    ("Wrogowie", "G", "Boss Grizzly", "BOSS", (86, 51, 37), "Boss wymagający pocisków DUM-DUM."),
    ("Wrogowie", "J", "Grizzly finałowy", "FIN", (115, 58, 42), "Dwie fazy szarży. Wymaga pocisków DUM-DUM."),

    ("Skarby", "c", "Moneta", "$", (201, 158, 42), "Dodaje punkty."),
    ("Skarby", "g", "Klejnot", "DIAM", (222, 194, 54), "Duża premia punktowa."),
    ("Skarby", "h", "Serce", "SER", (200, 64, 76), "Odnawia życie."),
    ("Skarby", "a", "Amunicja", "AM", (192, 183, 153), "Uzupełnia naboje."),
    ("Skarby", "d", "Dynamit", "DY", (194, 78, 44), "Dodaje laskę dynamitu."),
    ("Skarby", "A", "Gwiazda Szeryfa", "GW", (212, 171, 45), "Ochrona przez 8 sekund i dodatkowe punkty."),
    ("Skarby", "T", "Skrzynia", "SKR", (128, 78, 40), "Losowa nagroda po dotknięciu."),
    ("Skarby", "K", "Skarbiec", "BANK", (194, 139, 65), "Dotknięcie daje stałą nagrodę i uruchamia alarm. Maksymalnie jeden na planszę."),
    ("Skarby", "?", "Skrzynka monet", "?", (183, 128, 44), "Trzy monety po uderzeniu od dołu."),

    ("Inne", "P", "Start gracza", "START", (48, 150, 90), "Wymagany dokładnie jeden."),
    ("Inne", "F", "Meta poziomu", "META", (62, 157, 89), "Wymagana dokładnie jedna."),
    ("Inne", "C", "Checkpoint", "CP", (204, 161, 48), "Punkt odrodzenia."),
    ("Inne", "j", "Sprężyna", "SPR", (83, 137, 187), "Wyrzuca gracza wysoko."),
    ("Inne", "S", "Sklep DUM-DUM", "SKL", (112, 78, 52), "Sprzedaje specjalne pociski."),
    ("Inne", "b", "Kaktus", "KAK", (58, 126, 67), "Dekoracja bez kolizji."),
    ("Inne", "m", "Płot", "PŁ", (126, 87, 50), "Dekoracja bez kolizji."),
    ("Inne", "r", "Kamień", "KAM", (107, 102, 98), "Dekoracja bez kolizji."),
]
ITEM_BY_VALUE = {
    value: {"category": category, "name": name, "label": label, "color": color, "help": help_text}
    for category, value, name, label, color, help_text in BUILTIN_ITEMS
}

CUSTOM_CATEGORIES = [
    ("Przeciwnik", "enemy", [
        ("Bandyta — patrol", "bandit"), ("Mini-boss bandytów", "outlaw"), ("Sęp — lot", "vulture"),
        ("Skorpion — 2 życia", "scorpion"), ("Indianin — szarża", "indian"),
        ("Boss — 3 życia", "boss"),
    ]),
    ("Skarb", "pickup", [
        ("Moneta", "coin"), ("Klejnot", "gem"), ("Serce", "heart"),
        ("Amunicja", "ammo"), ("Dynamit", "dynamite"),
        ("Gwiazda Szeryfa", "artifact"),
    ]),
    ("Platforma", "platform", [
        ("Pełny blok", "solid"), ("Półprzepuszczalna", "oneway"),
        ("Ruchoma poziomo", "moving_x"), ("Ruchoma pionowo", "moving_y"),
    ]),
    ("Dekoracja", "decoration", [("Bez mechaniki", "visual")]),
]


def custom_color(category: str) -> tuple[int, int, int]:
    return {
        "enemy": (148, 57, 95), "pickup": (174, 139, 42),
        "platform": (69, 117, 148), "decoration": (66, 124, 75),
    }.get(category, (100, 108, 118))


def choose_file(title: str, patterns: str, initial_dir: Path) -> Path | None:
    """Otwórz natywne okno wyboru pliku bez zależności od Tkintera."""
    if sys.platform != "win32":
        return None

    class OPENFILENAMEW(ctypes.Structure):
        _fields_ = [
            ("lStructSize", wintypes.DWORD), ("hwndOwner", wintypes.HWND),
            ("hInstance", wintypes.HINSTANCE), ("lpstrFilter", wintypes.LPCWSTR),
            ("lpstrCustomFilter", wintypes.LPWSTR), ("nMaxCustFilter", wintypes.DWORD),
            ("nFilterIndex", wintypes.DWORD), ("lpstrFile", wintypes.LPWSTR),
            ("nMaxFile", wintypes.DWORD), ("lpstrFileTitle", wintypes.LPWSTR),
            ("nMaxFileTitle", wintypes.DWORD), ("lpstrInitialDir", wintypes.LPCWSTR),
            ("lpstrTitle", wintypes.LPCWSTR), ("Flags", wintypes.DWORD),
            ("nFileOffset", wintypes.WORD), ("nFileExtension", wintypes.WORD),
            ("lpstrDefExt", wintypes.LPCWSTR), ("lCustData", wintypes.LPARAM),
            ("lpfnHook", ctypes.c_void_p), ("lpTemplateName", wintypes.LPCWSTR),
            ("pvReserved", ctypes.c_void_p), ("dwReserved", wintypes.DWORD),
            ("FlagsEx", wintypes.DWORD),
        ]

    buffer = ctypes.create_unicode_buffer(32768)
    file_filter = f"Obsługiwane pliki\0{patterns}\0Wszystkie pliki\0*.*\0\0"
    ofn = OPENFILENAMEW()
    ofn.lStructSize = ctypes.sizeof(OPENFILENAMEW)
    ofn.hwndOwner = pygame.display.get_wm_info().get("window", 0)
    ofn.lpstrFilter = file_filter
    ofn.nFilterIndex = 1
    ofn.lpstrFile = ctypes.cast(buffer, wintypes.LPWSTR)
    ofn.nMaxFile = len(buffer)
    ofn.lpstrInitialDir = str(initial_dir)
    ofn.lpstrTitle = title
    ofn.Flags = 0x00000800 | 0x00001000 | 0x00000008  # PATHMUSTEXIST | FILEMUSTEXIST | NOCHANGEDIR
    if ctypes.windll.comdlg32.GetOpenFileNameW(ctypes.byref(ofn)):
        return Path(buffer.value)
    return None


class Editor:
    def __init__(self):
        pygame.init()
        pygame.display.set_caption("Generator poziomów — Dziki Zachód")
        self.screen = pygame.display.set_mode((1500, 900), pygame.RESIZABLE)
        self.clock = pygame.time.Clock()
        self.running = True
        self.test_process: subprocess.Popen | None = None
        self.font = self.load_font(18)
        self.font_small = self.load_font(14)
        self.font_tiny = self.load_font(13, bold=False)
        self.font_big = self.load_font(25)

        self.width, self.height = DEFAULT_WIDTH, DEFAULT_HEIGHT
        self.grid: list[list[str]] = []
        self.level_name = "Nowa przygoda"
        self.level_id: str | None = None
        self.current_path: Path | None = None
        self.current_file_bytes: bytes | None = None
        self.story: dict | None = None
        self.route_hints: list[dict] = []
        self.tile_theme = "sand"
        self.background_name = BACKGROUND_OPTIONS[0][0]
        self.custom_background_source: str | None = None
        self.custom_background_asset: str | None = None
        self.background_tint: list[int] | None = None
        self.background_fog = False
        self.custom_definitions: dict[str, dict] = {}
        self.enemy_speed = 1.0
        self.enemy_speeds: dict[tuple[int, int], float] = {}

        self.selected = "P"
        self.category = "Inne"
        self.cell_size = 42
        self.camera_x = 0.0
        self.camera_y = 0.0
        self.palette_scroll = 0
        self.undo_stack: list[tuple[list[list[str]], dict[tuple[int, int], float]]] = []
        self.redo_stack: list[tuple[list[list[str]], dict[tuple[int, int], float]]] = []
        self.stroke_seen: set[tuple[int, int]] = set()
        self._redo_before_stroke = None
        self.painting: str | None = None
        self.last_paint_cell: tuple[int, int] | None = None
        self.tool = "brush"
        self.shape_start: tuple[int, int] | None = None
        self.shape_end: tuple[int, int] | None = None
        self.shape_value = "."
        self.active_text: str | None = None
        self.hover_cell: tuple[int, int] | None = None
        self.dirty = False
        self.status = "Gotowy — wybierz element z palety i maluj po siatce."
        self.click_regions: list[tuple[pygame.Rect, object, str]] = []
        self.name_rect = pygame.Rect(0, 0, 0, 0)
        self.canvas_rect = pygame.Rect(0, 0, 0, 0)
        self.palette_rect = pygame.Rect(0, 0, 0, 0)
        self.right_rect = pygame.Rect(0, 0, 0, 0)
        self.minimap_rect = pygame.Rect(0, 0, 0, 0)
        self.minimap_content_rect = pygame.Rect(0, 0, 0, 0)

        self.create_default_grid()
        self.draw()
        pygame.display.flip()

    def load_font(self, size: int, *, bold=True) -> pygame.font.Font:
        weight = "Bold" if bold else "Regular"
        try:
            return pygame.font.Font(str(FONT_DIR / f"RobotoSlab-{weight}.ttf"), size)
        except (OSError, pygame.error):
            return pygame.font.SysFont("Segoe UI", size, bold=bold)

    # --------------------------- podstawowe UI ---------------------------

    def text(self, surface, value, pos, color=TEXT, font=None, anchor="topleft"):
        image = (font or self.font).render(str(value), True, color)
        rect = image.get_rect()
        setattr(rect, anchor, pos)
        surface.blit(image, rect)
        return rect

    def wrap_text(self, value: str, width: int, font=None) -> list[str]:
        font = font or self.font_small
        measure = lambda text: font.size(text)[0]
        return [shorten(line, measure, width) for line in wrap_lines(str(value), measure, width)]

    def button(self, rect, label, action, *, selected=False, color=None, hint="", primary=False, badge=None, font=None):
        font = font or self.font_small
        hover = rect.collidepoint(pygame.mouse.get_pos())
        fill = GOLD if primary else BUTTON_HOVER if hover or selected else BUTTON
        edge = GOLD if selected or hover or primary else DIVIDER
        draw_panel(self.screen, rect, fill, edge, radius=7, shadow=False)
        if selected:
            pygame.draw.rect(self.screen, edge, rect, 2, border_radius=7)
        fg = (42, 31, 23) if primary else TEXT
        padding = 8 if badge and not color else 10
        left = rect.left + padding
        right = rect.right - padding
        if color:
            swatch = pygame.Rect(left, rect.centery - 11, 47, 22)
            pygame.draw.rect(self.screen, color, swatch, border_radius=5)
            if badge:
                luminance = 0.2126 * color[0] + 0.7152 * color[1] + 0.0722 * color[2]
                ink = (25, 28, 33) if luminance >= 150 else TEXT
                marker = shorten(badge, lambda value: self.font_tiny.size(value)[0], swatch.width - 4)
                self.text(self.screen, marker, swatch.center, ink, self.font_tiny, "center")
            left = swatch.right + 9
        elif badge:
            key = self.font_tiny.render(badge, True, GOLD)
            key_rect = key.get_rect(midright=(right, rect.centery))
            self.screen.blit(key, key_rect)
            right = key_rect.left - 4

        shown = shorten(label, lambda text: font.size(text)[0], right - left + (4 if not (color or badge) else 0))
        if color or badge:
            self.text(self.screen, shown, (left, rect.centery), fg, font, "midleft")
        else:
            self.text(self.screen, shown, rect.center, fg, font, "center")

        visible = rect.clip(self.screen.get_clip())
        if visible.width and visible.height:
            self.click_regions.append((visible, action, hint or label))

    def field(self, rect, value, active=False):
        fill = (62, 70, 79) if active else (48, 55, 63)
        pygame.draw.rect(self.screen, fill, rect, border_radius=6)
        pygame.draw.rect(self.screen, GOLD if active else (98, 108, 119), rect, 2, border_radius=6)
        shown = value
        while shown and self.font_small.size(shown)[0] > rect.w - 16:
            shown = shown[1:]
        self.text(self.screen, shown, (rect.x + 8, rect.centery), TEXT, self.font_small, "midleft")
        if active and (pygame.time.get_ticks() // 500) % 2 == 0:
            x = rect.x + 8 + self.font_small.size(shown)[0] + 1
            pygame.draw.line(self.screen, GOLD, (x, rect.y + 8), (x, rect.bottom - 8), 2)

    def handle_button_click(self, pos) -> bool:
        for rect, action, _hint in reversed(self.click_regions):
            if rect.collidepoint(pos):
                action()
                return True
        return False

    def show_shortcuts(self):
        self.show_message("Skróty edytora", "\n".join(EDITOR_SHORTCUTS))

    def show_message(self, title: str, message: str, error=False):
        while self.running:
            self.draw()
            overlay = pygame.Surface(self.screen.get_size(), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, 150))
            self.screen.blit(overlay, (0, 0))
            width = min(690, self.screen.get_width() - 60)
            lines = self.wrap_text(message, width - 66, self.font_small)
            max_lines = max(1, (self.screen.get_height() - 190) // 25)
            if len(lines) > max_lines:
                lines = lines[:max_lines - 1] + ["…"]
            panel = pygame.Rect(0, 0, width, max(200, 153 + 25 * len(lines)))
            panel.center = self.screen.get_rect().center
            draw_panel(self.screen, panel, PANEL_BG, RED if error else GOLD, radius=16)
            heading = shorten(title, lambda text: self.font_big.size(text)[0], panel.width - 60)
            self.text(self.screen, heading, (panel.centerx, panel.y + 24), RED if error else GOLD, self.font_big, "midtop")
            for index, line in enumerate(lines):
                self.text(self.screen, line, (panel.left + 33, panel.top + 76 + 25 * index), TEXT, self.font_small)
            ok = pygame.Rect(panel.centerx - 70, panel.bottom - 58, 140, 38)
            draw_panel(self.screen, ok, GOLD, GOLD, radius=8, shadow=False)
            self.text(self.screen, "OK", ok.center, (42, 31, 23), self.font, "center")
            pygame.display.flip()
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.running = False
                    return
                if event.type == pygame.KEYDOWN and event.key in (pygame.K_RETURN, pygame.K_ESCAPE, pygame.K_SPACE):
                    return
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and ok.collidepoint(event.pos):
                    return
            self.clock.tick(60)

    def confirm(self, title: str, message: str) -> bool:
        while self.running:
            self.draw()
            overlay = pygame.Surface(self.screen.get_size(), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, 150))
            self.screen.blit(overlay, (0, 0))
            panel = pygame.Rect(0, 0, min(680, self.screen.get_width() - 60), 300)
            panel.center = self.screen.get_rect().center
            pygame.draw.rect(self.screen, PANEL_BG, panel, border_radius=16)
            pygame.draw.rect(self.screen, GOLD, panel, 3, border_radius=16)
            self.text(self.screen, title, (panel.centerx, panel.y + 36), GOLD, self.font_big, "midtop")
            y = panel.y + 95
            for line in self.wrap_text(message, panel.w - 70, self.font):
                self.text(self.screen, line, (panel.centerx, y), TEXT, self.font, "midtop")
                y += 28
            yes = pygame.Rect(panel.centerx - 155, panel.bottom - 66, 140, 42)
            no = pygame.Rect(panel.centerx + 15, panel.bottom - 66, 140, 42)
            pygame.draw.rect(self.screen, GREEN, yes, border_radius=8)
            pygame.draw.rect(self.screen, BUTTON, no, border_radius=8)
            self.text(self.screen, "TAK", yes.center, TEXT, self.font, "center")
            self.text(self.screen, "NIE", no.center, TEXT, self.font, "center")
            pygame.display.flip()
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.running = False
                    return False
                if event.type == pygame.KEYDOWN:
                    if event.key in (pygame.K_RETURN, pygame.K_y):
                        return True
                    if event.key in (pygame.K_ESCAPE, pygame.K_n):
                        return False
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    if yes.collidepoint(event.pos):
                        return True
                    if no.collidepoint(event.pos):
                        return False
            self.clock.tick(60)

    # --------------------------- rysowanie głównego okna ---------------------------

    def layout(self):
        w, h = self.screen.get_size()
        left_w = 264
        right_w = 288 if w >= 1180 else 250
        top_h, footer_h = 116, 33
        content_h = h - top_h - footer_h - 8
        self.palette_rect = pygame.Rect(10, top_h, left_w - 16, content_h)
        self.right_rect = pygame.Rect(w - right_w + 6, top_h, right_w - 16, content_h)
        self.canvas_rect = pygame.Rect(left_w, top_h, w - left_w - right_w, content_h)

    def draw(self):
        self.layout()
        self.click_regions = []
        self.screen.fill(WINDOW_BG)
        self.draw_toolbar()
        self.draw_palette()
        self.draw_canvas()
        self.draw_right_panel()
        width, height = self.screen.get_size()
        footer = pygame.Rect(0, height - 33, width, 33)
        pygame.draw.rect(self.screen, PANEL_BG, footer)
        pygame.draw.line(self.screen, DIVIDER, footer.topleft, footer.topright)
        mouse = pygame.mouse.get_pos()
        hover_hint = next(
            (hint for rect, _action, hint in reversed(self.click_regions) if hint and rect.collidepoint(mouse)),
            "",
        )
        if self.dirty:
            state, color = "Niezapisane zmiany", GOLD
        elif self.current_path:
            state, color = "Zapisano", GREEN
        else:
            state, color = "Nowa plansza", MUTED
        state_image = self.font_tiny.render(state, True, color)
        self.screen.blit(state_image, state_image.get_rect(midright=(width - 14, footer.centery)))
        status = shorten(hover_hint or self.status, lambda text: self.font_tiny.size(text)[0],
                         width - state_image.get_width() - 48)
        self.text(self.screen, status, (14, footer.centery), MUTED, self.font_tiny, "midleft")

    def draw_toolbar(self):
        w = self.screen.get_width()
        pygame.draw.rect(self.screen, PANEL_BG, (0, 0, w, 104))
        pygame.draw.line(self.screen, DIVIDER, (0, 104), (w, 104))
        x = 12
        actions = (
            ("Nowy", self.new_level, 66), ("Otwórz", self.open_level, 72),
            ("Zapisz", self.save_level, 72), ("Zapisz i testuj", self.save_and_test, 137),
            ("Cofnij", self.undo, 68), ("Ponów", self.redo, 68),
            ("Podłoże", self.add_floor, 81), ("Rozmiar", self.resize_dialog, 80),
            ("Dopasuj", self.fit_to_view, 80),
            ("−", lambda: self.zoom(-6), 35), ("+", lambda: self.zoom(6), 35),
        )
        for label, action, width in actions:
            self.button(pygame.Rect(x, 10, width, 36), label, action, primary=action == self.save_and_test)
            x += width + 6
        self.button(pygame.Rect(w - 124, 10, 112, 36), "Skróty", self.show_shortcuts, badge="F1")

        self.text(self.screen, "Nazwa", (14, 75), MUTED, self.font_tiny, "midleft")
        self.name_rect = pygame.Rect(68, 57, 214, 35)
        self.field(self.name_rect, self.level_name, self.active_text == "name")
        self.text(self.screen, "Teren", (296, 75), MUTED, self.font_tiny, "midleft")
        terrain_name = {"sand": "Piasek", "dirt": "Ziemia", "stone": "Kamień", "grass": "Trawa"}[self.tile_theme]
        self.button(pygame.Rect(346, 57, 84, 35), terrain_name, self.cycle_theme)
        self.text(self.screen, "Tło", (446, 75), MUTED, self.font_tiny, "midleft")
        self.button(pygame.Rect(474, 57, 152, 35), self.background_name, self.cycle_background)
        self.button(pygame.Rect(633, 57, 116, 35), "Importuj tło", self.import_background)
        tint_label = "Filtr wł." if self.background_tint is not None else "Filtr wył."
        self.button(pygame.Rect(756, 57, 82, 35), tint_label, self.toggle_tint)
        dimensions = f"{self.width} × {self.height} pól   ·   {self.cell_size} px"
        self.text(self.screen, dimensions, (w - 14, 75), MUTED, self.font_tiny, "midright")

    def draw_palette(self):
        draw_panel(self.screen, self.palette_rect, PANEL_BG, DIVIDER, radius=10, shadow=False)
        x = self.palette_rect.left + 9
        tool_y = self.palette_rect.top + 34
        tool_w = (self.palette_rect.width - 18) // 2
        self.text(self.screen, "NARZĘDZIA", (x, self.palette_rect.top + 10), MUTED, self.font_tiny)
        tool_hints = {
            "brush": "Pędzel (B) — maluj swobodnie przeciągając po planszy",
            "line": "Linia (L) — przeciągnij między początkiem i końcem",
            "rect": "Prostokąt (R) — przeciągnij, aby wypełnić cały obszar",
            "fill": "Wypełnienie (G) — zamień spójny obszar jednym kliknięciem",
        }
        for index, (label, tool, shortcut) in enumerate(EDITOR_TOOLS):
            row, col = divmod(index, 2)
            rect = pygame.Rect(x + col * tool_w, tool_y + row * 34, tool_w - 4, 30)
            self.button(
                rect,
                label,
                lambda value=tool: self.set_tool(value),
                selected=self.tool == tool,
                hint=tool_hints[tool],
                badge=shortcut,
                font=self.font_tiny,
            )

        tab_y = tool_y + 90
        self.text(self.screen, "PALETA", (x, tab_y - 22), MUTED, self.font_tiny)
        categories = ["Teren", "Wrogowie", "Skarby", "Inne", "Własne"]
        tab_widths = (66, 91, 65)
        for index, category in enumerate(categories):
            row, col = divmod(index, 3)
            left = x + sum(tab_widths[:col]) + col * 4
            rect = pygame.Rect(left, tab_y + row * 31, tab_widths[col], 28)
            self.button(rect, category, lambda c=category: self.set_category(c),
                        selected=self.category == category, hint=category.upper(), font=self.font_tiny)
        list_top = tab_y + 68
        clip = pygame.Rect(self.palette_rect.x + 7, list_top, self.palette_rect.w - 14, self.palette_rect.bottom - list_top - 8)
        old_clip = self.screen.get_clip()
        self.screen.set_clip(clip)

        items = [item for item in BUILTIN_ITEMS if item[0] == self.category]
        custom_items = list(self.custom_definitions.items()) if self.category == "Własne" else []
        y = list_top - self.palette_scroll
        if self.category == "Własne":
            rect = pygame.Rect(clip.x, y, clip.w, 42)
            self.button(rect, "Importuj własny element", self.import_custom_object, color=BLUE, badge="+")
            y += 48
            if not custom_items:
                for line in self.wrap_text("Własne grafiki przeciwników, skarbów, platform i dekoracji pojawią się tutaj.", clip.w - 12):
                    self.text(self.screen, line, (clip.x + 6, y), MUTED, self.font_small)
                    y += 21
            for custom_id, definition in custom_items:
                rect = pygame.Rect(clip.x, y, clip.w, 44)
                self.button(
                    rect, definition["name"],
                    lambda value=custom_id: self.select(value),
                    selected=self.selected == custom_id,
                    color=custom_color(definition["category"]), badge="W",
                    hint="WŁASNY  " + definition["name"],
                )
                y += 49
            if custom_items:
                rect = pygame.Rect(clip.x, y + 6, clip.w, 38)
                self.button(rect, "USUŃ NIEUŻYWANE", self.remove_unused_custom)
                y += 50
        else:
            for _category, value, name, label, color, _help in items:
                rect = pygame.Rect(clip.x, y, clip.w, 43)
                self.button(
                    rect, name, lambda v=value: self.select(v),
                    selected=self.selected == value, color=color, badge=label, hint=_help,
                )
                y += 48
        self.screen.set_clip(old_clip)
        content_height = max(0, y + self.palette_scroll - list_top)
        self.palette_scroll = max(0, min(self.palette_scroll, max(0, content_height - clip.h)))
        if content_height > clip.h:
            thumb_h = max(18, round(clip.h * clip.h / content_height))
            thumb_y = clip.top + round((clip.h - thumb_h) * self.palette_scroll / (content_height - clip.h))
            pygame.draw.rect(self.screen, DIVIDER, (self.palette_rect.right - 5, thumb_y, 3, thumb_h), border_radius=2)

    def draw_canvas(self):
        pygame.draw.rect(self.screen, (24, 29, 34), self.canvas_rect)
        old_clip = self.screen.get_clip()
        self.screen.set_clip(self.canvas_rect)
        size = self.cell_size
        start_col = max(0, int(self.camera_x // size))
        start_row = max(0, int(self.camera_y // size))
        end_col = min(self.width, start_col + self.canvas_rect.w // size + 2)
        end_row = min(self.height, start_row + self.canvas_rect.h // size + 2)
        ox, oy = self.grid_origin()

        for row in range(start_row, end_row):
            for col in range(start_col, end_col):
                value = self.grid[row][col]
                if value.startswith("custom:"):
                    definition = self.custom_definitions.get(value, {})
                    fill = custom_color(definition.get("category", ""))
                    label = "W:" + definition.get("name", "?")[:3].upper()
                else:
                    item = ITEM_BY_VALUE.get(value, ITEM_BY_VALUE["."])
                    fill = item["color"] if value != "." else (GRID_A if (row + col) % 2 else GRID_B)
                    label = item["label"] if value != "." else ""
                rect = pygame.Rect(ox + col * size, oy + row * size, size, size)
                pygame.draw.rect(self.screen, fill, rect)
                if size >= 8:
                    pygame.draw.rect(self.screen, (73, 82, 92), rect, 1)
                if label and value not in {"#", "="} and size >= 14:
                    font = self.font_tiny if size < 38 else self.font_small
                    shown = label if font.size(label)[0] <= size - 4 else ("W" if value.startswith("custom:") else value.upper())
                    if font.size(shown)[0] <= size - 3:
                        self.text(self.screen, shown, rect.center, TEXT, font, "center")
                speed = self.enemy_speeds.get((col, row), 1.0)
                if size >= 34 and self.is_enemy_value(value) and abs(speed - 1.0) > 0.001:
                    badge = f"{speed:.2g}×"
                    badge_rect = pygame.Rect(rect.right - 31, rect.bottom - 15, 29, 13)
                    pygame.draw.rect(self.screen, (24, 28, 33), badge_rect, border_radius=3)
                    self.text(self.screen, badge, badge_rect.center, GOLD, self.font_tiny, "center")

        if self.painting == "shape" and self.shape_start is not None and self.shape_end is not None:
            preview = pygame.Surface(self.canvas_rect.size, pygame.SRCALPHA)
            if self.shape_value.startswith("custom:"):
                preview_color = custom_color(self.custom_definitions.get(self.shape_value, {}).get("category", ""))
            else:
                preview_color = ITEM_BY_VALUE.get(self.shape_value, ITEM_BY_VALUE["."])["color"]
            for col, row in self.shape_cells(self.shape_start, self.shape_end, self.tool):
                rect = pygame.Rect(
                    ox + col * size - self.canvas_rect.x,
                    oy + row * size - self.canvas_rect.y,
                    size,
                    size,
                )
                pygame.draw.rect(preview, (*preview_color, 125), rect)
                if size >= 8:
                    pygame.draw.rect(preview, (*GOLD, 220), rect, 2)
            self.screen.blit(preview, self.canvas_rect.topleft)

        if (
            self.hover_cell is not None
            and 0 <= self.hover_cell[0] < self.width
            and 0 <= self.hover_cell[1] < self.height
        ):
            col, row = self.hover_cell
            hover_rect = pygame.Rect(ox + col * size, oy + row * size, size, size)
            pygame.draw.rect(self.screen, GOLD, hover_rect, 2 if size >= 8 else 1)
            value = self.grid[row][col]
            info = f"Kolumna {col + 1}, wiersz {row + 1} — {self.value_name(value)}"
            info_image = self.font_tiny.render(info, True, TEXT)
            info_rect = pygame.Rect(
                self.canvas_rect.x + 10,
                self.canvas_rect.y + 10,
                info_image.get_width() + 18,
                info_image.get_height() + 10,
            )
            pygame.draw.rect(self.screen, (24, 29, 34), info_rect, border_radius=5)
            pygame.draw.rect(self.screen, GOLD, info_rect, 1, border_radius=5)
            self.screen.blit(info_image, (info_rect.x + 9, info_rect.y + 5))
        self.screen.set_clip(old_clip)
        pygame.draw.rect(self.screen, (87, 98, 109), self.canvas_rect, 2)

    def draw_right_panel(self):
        panel = self.right_rect
        draw_panel(self.screen, panel, PANEL_BG, DIVIDER, radius=10, shadow=False)
        x, width = panel.left + 13, panel.width - 26
        y = panel.top + 12
        self.text(self.screen, "WYBRANY ELEMENT", (x, y), GOLD, self.font_tiny)
        y += 24
        if self.selected.startswith("custom:"):
            definition = self.custom_definitions.get(self.selected, {})
            name = definition.get("name", "Własny element")
            description = f"Mechanika {definition.get('base', '—')} · skala {definition.get('scale', 1):g}"
        else:
            item = ITEM_BY_VALUE.get(self.selected, ITEM_BY_VALUE["."])
            name, description = item["name"], item["help"]
        name = shorten(name, lambda text: self.font.size(text)[0], width)
        self.text(self.screen, name, (x, y), TEXT, self.font)
        y += 30
        for line in self.wrap_text(description, width, self.font_tiny):
            self.text(self.screen, line, (x, y), MUTED, self.font_tiny)
            y += 19

        if self.is_enemy_value(self.selected):
            y += 8
            self.text(self.screen, "Szybkość przy malowaniu", (x, y), MUTED, self.font_tiny)
            y += 22
            self.button(pygame.Rect(x, y, 37, 31), "−", lambda: self.adjust_enemy_speed(-0.25))
            self.button(pygame.Rect(x + 43, y, width - 86, 31), f"{self.enemy_speed:.2f}×", self.reset_enemy_speed)
            self.button(pygame.Rect(x + width - 37, y, 37, 31), "+", lambda: self.adjust_enemy_speed(0.25))
            y += 41

        y += 10
        pygame.draw.line(self.screen, DIVIDER, (x, y), (x + width, y))
        y += 12
        self.text(self.screen, "SPRAWDZENIE PLANSZY", (x, y), GOLD, self.font_tiny)
        y += 24
        errors = self.validation_errors()
        warnings = [] if errors else self.validation_warnings()
        if errors or warnings:
            count = len(errors or warnings)
            notice = ("Błędy" if errors else "Uwagi") + f"  ·  {count}"
            flags = errors or warnings
            self.button(pygame.Rect(x, y, width, 34), notice,
                        lambda: self.show_message("Sprawdzenie planszy", "\n".join(flags), bool(errors)),
                        badge="+")
            y += 40
            color = RED if errors else GOLD
            for line in self.wrap_text(flags[0], width, self.font_tiny)[:2]:
                self.text(self.screen, line, (x, y), color, self.font_tiny)
                y += 18
        else:
            self.text(self.screen, "Gotowa do zapisu", (x, y), GREEN, self.font_small)
            y += 22

        flat = [value for row in self.grid for value in row]
        counts = (
            ("Wrogowie", sum(self.is_enemy_value(value) for value in flat)),
            ("Skarby", sum(value in {"c", "g", "h", "a", "d", "A", "T", "?", "K"} for value in flat)),
            ("Własne elementy", sum(value.startswith("custom:") for value in flat)),
        )
        fit_height = round(width * self.height / self.width) + 16
        map_height = max(76, min(150, panel.height // 4, fit_height))
        self.minimap_rect = pygame.Rect(x, panel.bottom - map_height - 12, width, map_height)
        map_top = self.minimap_rect.top - 25
        for i, (label, value) in enumerate(counts):
            row_y = y + 12 + i * 21
            if row_y + 22 >= map_top:
                break
            self.text(self.screen, label, (x, row_y), MUTED, self.font_tiny)
            self.text(self.screen, str(value), (x + width, row_y), TEXT, self.font_tiny, "topright")
        self.text(self.screen, "MINIMAPA", (x, map_top), GOLD, self.font_tiny)
        self.text(self.screen, "Kliknij, by przejść", (x + width, map_top), MUTED, self.font_tiny, "topright")
        self.draw_minimap()

    def draw_minimap(self):
        """Narysuj pełny poziom i aktualny kadr w dolnej części panelu bocznego."""
        pygame.draw.rect(self.screen, (22, 27, 32), self.minimap_rect, border_radius=5)
        inner = self.minimap_rect.inflate(-8, -8)
        scale = min(inner.w / max(1, self.width), inner.h / max(1, self.height))
        map_w = max(1, int(self.width * scale))
        map_h = max(1, int(self.height * scale))
        content = pygame.Rect(0, 0, map_w, map_h)
        content.center = inner.center
        self.minimap_content_rect = content
        pygame.draw.rect(self.screen, (31, 37, 43), content)

        for row in range(self.height):
            y0 = content.y + int(row * map_h / self.height)
            y1 = content.y + int((row + 1) * map_h / self.height)
            for col in range(self.width):
                value = self.grid[row][col]
                if value == ".":
                    continue
                if value.startswith("custom:"):
                    fill = custom_color(self.custom_definitions.get(value, {}).get("category", ""))
                else:
                    fill = ITEM_BY_VALUE.get(value, ITEM_BY_VALUE["."])["color"]
                x0 = content.x + int(col * map_w / self.width)
                x1 = content.x + int((col + 1) * map_w / self.width)
                pygame.draw.rect(self.screen, fill, (x0, y0, max(1, x1 - x0), max(1, y1 - y0)))

        world_w = max(1, self.width * self.cell_size)
        world_h = max(1, self.height * self.cell_size)
        visible_w = min(world_w, self.canvas_rect.w)
        visible_h = min(world_h, self.canvas_rect.h)
        viewport = pygame.Rect(
            content.x + int(self.camera_x / world_w * map_w),
            content.y + int(self.camera_y / world_h * map_h),
            max(2, int(visible_w / world_w * map_w)),
            max(2, int(visible_h / world_h * map_h)),
        )
        viewport.clamp_ip(content)
        pygame.draw.rect(self.screen, TEXT, viewport, 2)
        pygame.draw.rect(self.screen, (103, 114, 124), self.minimap_rect, 1, border_radius=5)

    # --------------------------- interakcja z planszą ---------------------------

    def create_default_grid(self):
        self.grid = [["." for _ in range(self.width)] for _ in range(self.height)]
        self.enemy_speeds = {}
        self.paint_default_floor()
        actor_row = self.height - 4
        self.grid[actor_row][2] = "P"
        self.grid[actor_row][self.width - 3] = "F"
        self.undo_stack.clear()
        self.redo_stack.clear()
        self._redo_before_stroke = None
        self.camera_x = self.camera_y = 0
        self.hover_cell = None

    def paint_default_floor(self):
        for col in range(self.width):
            self.grid[self.height - 3][col] = "#"
            self.grid[self.height - 2][col] = "="
            self.grid[self.height - 1][col] = "="

    def grid_origin(self) -> tuple[int, int]:
        """Pozycja siatki na ekranie; małe plansze są wyśrodkowane na płótnie."""
        world_w = self.width * self.cell_size
        world_h = self.height * self.cell_size
        pad_x = max(0, (self.canvas_rect.w - world_w) // 2)
        pad_y = max(0, (self.canvas_rect.h - world_h) // 2)
        return (
            self.canvas_rect.x + pad_x - int(self.camera_x),
            self.canvas_rect.y + pad_y - int(self.camera_y),
        )

    def value_name(self, value: str) -> str:
        if value.startswith("custom:"):
            return self.custom_definitions.get(value, {}).get("name", "Własny element")
        return ITEM_BY_VALUE.get(value, ITEM_BY_VALUE["."])["name"]

    def canvas_cell(self, pos) -> tuple[int, int] | None:
        if not self.canvas_rect.collidepoint(pos):
            return None
        ox, oy = self.grid_origin()
        col = int((pos[0] - ox) // self.cell_size)
        row = int((pos[1] - oy) // self.cell_size)
        return (col, row) if 0 <= col < self.width and 0 <= row < self.height else None

    def begin_stroke(self, value: str, pos, tool: str | None = None):
        cell = self.canvas_cell(pos)
        if cell is None:
            return
        active_tool = tool or self.tool
        if value in {"P", "F"} and active_tool != "brush":
            active_tool = "brush"
            self.status = "START i META są unikalne — umieszczono pojedynczy element."

        self._redo_before_stroke = self.redo_stack.copy()
        self.push_undo()
        self.stroke_seen.clear()
        if active_tool == "fill":
            if not self.flood_fill(cell, value):
                self.discard_unchanged_stroke()
            else:
                self._redo_before_stroke = None
            return
        if active_tool in {"line", "rect"}:
            self.painting = "shape"
            self.shape_start = self.shape_end = cell
            self.shape_value = value
            return

        self.painting = value
        self.last_paint_cell = None
        self.paint_at(pos)

    def paint_at(self, pos):
        cell = self.canvas_cell(pos)
        if cell is None or self.painting in (None, "pan", "minimap", "shape"):
            return
        value = self.painting
        cells = self.line_cells(self.last_paint_cell or cell, cell)
        changed = False
        for col, row in cells:
            changed |= self.paint_cell(col, row, value)
        self.last_paint_cell = cell
        if changed:
            self.mark_dirty()

    @staticmethod
    def line_cells(start: tuple[int, int], end: tuple[int, int]) -> list[tuple[int, int]]:
        """Wszystkie komórki pomiędzy punktami — szybki ruch myszy nie zostawia dziur."""
        x0, y0 = start
        x1, y1 = end
        dx, dy = abs(x1 - x0), -abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        error = dx + dy
        result = []
        while True:
            result.append((x0, y0))
            if x0 == x1 and y0 == y1:
                return result
            twice = 2 * error
            if twice >= dy:
                error += dy
                x0 += sx
            if twice <= dx:
                error += dx
                y0 += sy

    def shape_cells(
        self,
        start: tuple[int, int],
        end: tuple[int, int],
        tool: str,
    ) -> list[tuple[int, int]]:
        if tool == "line":
            return self.line_cells(start, end)
        left, right = sorted((start[0], end[0]))
        top, bottom = sorted((start[1], end[1]))
        return [
            (col, row)
            for row in range(top, bottom + 1)
            for col in range(left, right + 1)
        ]

    def update_shape_preview(self, pos):
        cell = self.canvas_cell(pos)
        if self.painting == "shape" and cell is not None:
            self.shape_end = cell

    def finish_shape(self):
        if self.shape_start is None or self.shape_end is None:
            self.cancel_shape()
            return
        changed = False
        for col, row in self.shape_cells(self.shape_start, self.shape_end, self.tool):
            changed |= self.paint_cell(col, row, self.shape_value)
        if changed:
            self.mark_dirty()
            names = {"line": "linię", "rect": "prostokąt"}
            self.status = f"Narysowano {names.get(self.tool, 'kształt')}."
        else:
            self.discard_unchanged_stroke()
        self.painting = None
        self.shape_start = self.shape_end = None
        self.stroke_seen.clear()
        self._redo_before_stroke = None

    def cancel_shape(self):
        if self.painting == "shape":
            self.discard_unchanged_stroke()
        self.painting = None
        self.shape_start = self.shape_end = None
        self.stroke_seen.clear()
        self.status = "Anulowano rysowanie kształtu."

    def flood_fill(self, start: tuple[int, int], value: str) -> bool:
        """Wypełnij spójny obszar jednym elementem i zapisz operację jako jeden krok."""
        target = self.grid[start[1]][start[0]]
        stack = [start]
        region = []
        visited = set()
        while stack:
            col, row = stack.pop()
            cell = (col, row)
            if cell in visited or self.grid[row][col] != target:
                continue
            visited.add(cell)
            region.append(cell)
            if col > 0:
                stack.append((col - 1, row))
            if col + 1 < self.width:
                stack.append((col + 1, row))
            if row > 0:
                stack.append((col, row - 1))
            if row + 1 < self.height:
                stack.append((col, row + 1))

        changed = False
        for col, row in region:
            changed |= self.paint_cell(col, row, value)
        if changed:
            self.mark_dirty()
            self.status = f"Wypełniono {len(region)} pól: {self.value_name(value)}."
        self.painting = None
        self.stroke_seen.clear()
        return changed

    def paint_cell(self, col: int, row: int, value: str) -> bool:
        cell = (col, row)
        if cell in self.stroke_seen:
            return False
        old_value = self.grid[row][col]
        assigning_enemy = self.is_enemy_value(value)
        old_speed = self.enemy_speeds.get(cell, 1.0)
        if old_value == value and (not assigning_enemy or abs(old_speed - self.enemy_speed) < 0.001):
            return False
        if value in {"P", "F"}:
            for r in range(self.height):
                for c in range(self.width):
                    if self.grid[r][c] == value:
                        self.grid[r][c] = "."
        self.grid[row][col] = value
        if assigning_enemy:
            self.enemy_speeds[cell] = self.enemy_speed
            self.status = f"Ustawiono szybkość przeciwnika: {self.enemy_speed:.2f}×."
        else:
            self.enemy_speeds.pop(cell, None)
        self.stroke_seen.add(cell)
        return True

    def end_stroke(self):
        if self.painting == "shape":
            self.finish_shape()
            return
        if self.painting not in (None, "pan", "minimap") and not self.stroke_seen:
            self.discard_unchanged_stroke()
        self.painting = None
        self.last_paint_cell = None
        self.stroke_seen.clear()
        self._redo_before_stroke = None

    def discard_unchanged_stroke(self):
        """Anulowanie i puste kliknięcie nie mogą kasować historii ponawiania."""
        if self.undo_stack:
            self.undo_stack.pop()
        if self._redo_before_stroke is not None:
            self.redo_stack = self._redo_before_stroke
        self._redo_before_stroke = None

    def clamp_camera(self):
        max_x = max(0, self.width * self.cell_size - self.canvas_rect.w)
        max_y = max(0, self.height * self.cell_size - self.canvas_rect.h)
        self.camera_x = max(0, min(self.camera_x, max_x))
        self.camera_y = max(0, min(self.camera_y, max_y))

    def navigate_minimap(self, pos):
        if not self.minimap_content_rect.w or not self.minimap_content_rect.h:
            return
        rel_x = max(0.0, min(1.0, (pos[0] - self.minimap_content_rect.x) / self.minimap_content_rect.w))
        rel_y = max(0.0, min(1.0, (pos[1] - self.minimap_content_rect.y) / self.minimap_content_rect.h))
        self.camera_x = rel_x * self.width * self.cell_size - self.canvas_rect.w / 2
        self.camera_y = rel_y * self.height * self.cell_size - self.canvas_rect.h / 2
        self.clamp_camera()
        self.status = "Przesunięto widok za pomocą minimapy."

    def pick_at(self, pos):
        cell = self.canvas_cell(pos)
        if cell is None:
            return
        col, row = cell
        value = self.grid[row][col]
        self.selected = value
        if value.startswith("custom:"):
            self.category = "Własne"
        else:
            self.category = ITEM_BY_VALUE.get(value, ITEM_BY_VALUE["."])["category"]
        if self.is_enemy_value(value):
            self.enemy_speed = self.enemy_speeds.get(cell, 1.0)
        self.palette_scroll = 0
        self.status = f"Pobrano z pola {col + 1}, {row + 1}: {self.value_name(value)}."

    def set_tool(self, tool: str):
        if tool not in {item[1] for item in EDITOR_TOOLS}:
            return
        if self.painting == "shape":
            self.cancel_shape()
        self.tool = tool
        names = {"brush": "Pędzel", "line": "Linia", "rect": "Prostokąt", "fill": "Wypełnienie"}
        self.status = f"Narzędzie: {names[tool]}."

    def select(self, value: str):
        self.selected = value

    def is_enemy_value(self, value: str) -> bool:
        if value in {"s", "B", "f", "e", "i", "G", "J"}:
            return True
        return value.startswith("custom:") and self.custom_definitions.get(value, {}).get("category") == "enemy"

    def adjust_enemy_speed(self, amount: float):
        self.enemy_speed = max(0.25, min(3.0, round(self.enemy_speed + amount, 2)))
        self.status = f"Szybkość nowych lub przemalowanych przeciwników: {self.enemy_speed:.2f}×."

    def reset_enemy_speed(self):
        self.enemy_speed = 1.0
        self.status = "Przywrócono standardową szybkość przeciwnika: 1.00×."

    def set_category(self, category: str):
        self.category = category
        self.palette_scroll = 0

    def push_undo(self):
        self.undo_stack.append((deepcopy(self.grid), self.enemy_speeds.copy()))
        self.undo_stack = self.undo_stack[-60:]
        self.redo_stack.clear()

    def undo(self):
        if not self.undo_stack:
            self.status = "Nie ma już czego cofnąć."
            return
        self.redo_stack.append((deepcopy(self.grid), self.enemy_speeds.copy()))
        self.grid, self.enemy_speeds = self.undo_stack.pop()
        self.width, self.height = len(self.grid[0]), len(self.grid)
        self.mark_dirty()

    def redo(self):
        if not self.redo_stack:
            self.status = "Nie ma już czego ponowić."
            return
        self.undo_stack.append((deepcopy(self.grid), self.enemy_speeds.copy()))
        self.grid, self.enemy_speeds = self.redo_stack.pop()
        self.width, self.height = len(self.grid[0]), len(self.grid)
        self.mark_dirty()

    def add_floor(self):
        self.push_undo()
        self.paint_default_floor()
        self.mark_dirty()
        self.status = "Dodano trzy dolne warstwy podłoża."

    def zoom(self, amount: int, anchor=None):
        old_size = self.cell_size
        new_size = max(MIN_CELL_SIZE, min(MAX_CELL_SIZE, old_size + amount))
        if new_size == old_size:
            return
        if anchor is None:
            anchor = self.canvas_rect.center

        old_world_w, old_world_h = self.width * old_size, self.height * old_size
        old_pad_x = max(0, (self.canvas_rect.w - old_world_w) / 2)
        old_pad_y = max(0, (self.canvas_rect.h - old_world_h) / 2)
        world_x = (anchor[0] - self.canvas_rect.x - old_pad_x + self.camera_x) / old_size
        world_y = (anchor[1] - self.canvas_rect.y - old_pad_y + self.camera_y) / old_size

        self.cell_size = new_size
        new_world_w, new_world_h = self.width * new_size, self.height * new_size
        new_pad_x = max(0, (self.canvas_rect.w - new_world_w) / 2)
        new_pad_y = max(0, (self.canvas_rect.h - new_world_h) / 2)
        self.camera_x = world_x * new_size - (anchor[0] - self.canvas_rect.x - new_pad_x)
        self.camera_y = world_y * new_size - (anchor[1] - self.canvas_rect.y - new_pad_y)
        self.clamp_camera()

    def fit_to_view(self):
        """Pokaż całą planszę, dobierając największy mieszczący się rozmiar pola."""
        self.layout()
        fit_x = max(1, (self.canvas_rect.w - 6) // max(1, self.width))
        fit_y = max(1, (self.canvas_rect.h - 6) // max(1, self.height))
        self.cell_size = max(MIN_CELL_SIZE, min(MAX_CELL_SIZE, fit_x, fit_y))
        self.camera_x = self.camera_y = 0
        self.status = f"Dopasowano całą planszę — zoom {self.cell_size}px."

    def cycle_theme(self):
        options = ["sand", "dirt", "stone", "grass"]
        self.tile_theme = options[(options.index(self.tile_theme) + 1) % len(options)]
        self.mark_dirty()

    def cycle_background(self):
        names = [name for name, _key in BACKGROUND_OPTIONS]
        current = names.index(self.background_name) if self.background_name in names else -1
        self.background_name = names[(current + 1) % len(names)]
        self.custom_background_source = None
        self.custom_background_asset = None
        self.mark_dirty()

    def toggle_tint(self):
        self.background_tint = None if self.background_tint is not None else [255, 240, 225]
        self.mark_dirty()

    # --------------------------- okna formularzy ---------------------------

    def resize_dialog(self):
        width_text, height_text = str(self.width), str(self.height)
        active = 0
        while self.running:
            self.draw()
            overlay = pygame.Surface(self.screen.get_size(), pygame.SRCALPHA); overlay.fill((0, 0, 0, 150)); self.screen.blit(overlay, (0, 0))
            panel = pygame.Rect(0, 0, 540, 350); panel.center = self.screen.get_rect().center
            pygame.draw.rect(self.screen, PANEL_BG, panel, border_radius=15); pygame.draw.rect(self.screen, GOLD, panel, 3, border_radius=15)
            self.text(self.screen, "ZMIEŃ ROZMIAR PLANSZY", (panel.centerx, panel.y + 28), GOLD, self.font_big, "midtop")
            fields = [pygame.Rect(panel.x + 210, panel.y + 102, 170, 42), pygame.Rect(panel.x + 210, panel.y + 165, 170, 42)]
            self.text(self.screen, "Szerokość:", (panel.x + 72, fields[0].centery), TEXT, self.font, "midleft")
            self.text(self.screen, "Wysokość:", (panel.x + 72, fields[1].centery), TEXT, self.font, "midleft")
            self.field(fields[0], width_text, active == 0); self.field(fields[1], height_text, active == 1)
            self.text(self.screen, f"Zakres: {MIN_WIDTH}–{MAX_WIDTH} × {MIN_HEIGHT}–{MAX_HEIGHT}", (panel.centerx, panel.y + 225), MUTED, self.font_small, "midtop")
            ok = pygame.Rect(panel.centerx - 145, panel.bottom - 64, 130, 40); cancel = pygame.Rect(panel.centerx + 15, panel.bottom - 64, 130, 40)
            pygame.draw.rect(self.screen, GREEN, ok, border_radius=7); pygame.draw.rect(self.screen, BUTTON, cancel, border_radius=7)
            self.text(self.screen, "ZASTOSUJ", ok.center, TEXT, self.font_small, "center"); self.text(self.screen, "ANULUJ", cancel.center, TEXT, self.font_small, "center")
            pygame.display.flip()
            for event in pygame.event.get():
                if event.type == pygame.QUIT: self.running = False; return
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    if fields[0].collidepoint(event.pos): active = 0
                    elif fields[1].collidepoint(event.pos): active = 1
                    elif cancel.collidepoint(event.pos): return
                    elif ok.collidepoint(event.pos):
                        if self.apply_resize(width_text, height_text): return
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE: return
                    if event.key == pygame.K_TAB: active = 1 - active
                    elif event.key == pygame.K_RETURN:
                        if self.apply_resize(width_text, height_text): return
                    elif event.key == pygame.K_BACKSPACE:
                        if active == 0: width_text = width_text[:-1]
                        else: height_text = height_text[:-1]
                    elif event.unicode.isdigit():
                        if active == 0: width_text = (width_text + event.unicode)[-3:]
                        else: height_text = (height_text + event.unicode)[-2:]
            self.clock.tick(60)

    def apply_resize(self, width_text, height_text) -> bool:
        try:
            new_w, new_h = int(width_text), int(height_text)
        except ValueError:
            self.status = "Rozmiar musi być liczbą."
            return False
        if not (MIN_WIDTH <= new_w <= MAX_WIDTH and MIN_HEIGHT <= new_h <= MAX_HEIGHT):
            self.status = "Rozmiar wychodzi poza dozwolony zakres."
            return False
        if (new_w < self.width or new_h < self.height) and not self.confirm("PRZYCIĄĆ POZIOM?", "Elementy poza nową granicą zostaną usunięte."):
            return False
        self.push_undo()
        new_grid = [["." for _ in range(new_w)] for _ in range(new_h)]
        for row in range(min(self.height, new_h)):
            for col in range(min(self.width, new_w)):
                new_grid[row][col] = self.grid[row][col]
        self.width, self.height, self.grid = new_w, new_h, new_grid
        self.enemy_speeds = {
            (col, row): speed
            for (col, row), speed in self.enemy_speeds.items()
            if 0 <= col < new_w and 0 <= row < new_h
        }
        self.hover_cell = None
        self.clamp_camera(); self.mark_dirty()
        return True

    def custom_object_dialog(self, source: Path) -> dict | None:
        name = source.stem.replace("_", " ").title()[:40]
        category_index = behavior_index = 0
        scale = 0.5
        active_name = False
        while self.running:
            self.draw()
            overlay = pygame.Surface(self.screen.get_size(), pygame.SRCALPHA); overlay.fill((0, 0, 0, 160)); self.screen.blit(overlay, (0, 0))
            panel = pygame.Rect(0, 0, 720, 510); panel.center = self.screen.get_rect().center
            pygame.draw.rect(self.screen, PANEL_BG, panel, border_radius=16); pygame.draw.rect(self.screen, GOLD, panel, 3, border_radius=16)
            self.text(self.screen, "WŁASNY ELEMENT", (panel.centerx, panel.y + 24), GOLD, self.font_big, "midtop")
            self.text(self.screen, source.name, (panel.centerx, panel.y + 63), MUTED, self.font_small, "midtop")
            labels_x, controls_x = panel.x + 58, panel.x + 248
            name_rect = pygame.Rect(controls_x, panel.y + 102, 410, 40)
            category_rect = pygame.Rect(controls_x, panel.y + 166, 410, 40)
            behavior_rect = pygame.Rect(controls_x, panel.y + 230, 410, 40)
            minus_rect = pygame.Rect(controls_x, panel.y + 294, 54, 40)
            plus_rect = pygame.Rect(controls_x + 174, panel.y + 294, 54, 40)
            self.text(self.screen, "Nazwa:", (labels_x, name_rect.centery), TEXT, self.font, "midleft")
            self.text(self.screen, "Rodzaj:", (labels_x, category_rect.centery), TEXT, self.font, "midleft")
            self.text(self.screen, "Mechanika:", (labels_x, behavior_rect.centery), TEXT, self.font, "midleft")
            self.text(self.screen, "Skala:", (labels_x, minus_rect.centery), TEXT, self.font, "midleft")
            self.field(name_rect, name, active_name)
            category_name, category_key, behaviors = CUSTOM_CATEGORIES[category_index]
            behavior_index %= len(behaviors)
            pygame.draw.rect(self.screen, BUTTON, category_rect, border_radius=7); self.text(self.screen, "<  " + category_name + "  >", category_rect.center, TEXT, self.font, "center")
            pygame.draw.rect(self.screen, BUTTON, behavior_rect, border_radius=7); self.text(self.screen, "<  " + behaviors[behavior_index][0] + "  >", behavior_rect.center, TEXT, self.font_small, "center")
            pygame.draw.rect(self.screen, BUTTON, minus_rect, border_radius=7); pygame.draw.rect(self.screen, BUTTON, plus_rect, border_radius=7)
            self.text(self.screen, "−", minus_rect.center, TEXT, self.font_big, "center"); self.text(self.screen, "+", plus_rect.center, TEXT, self.font_big, "center")
            self.text(self.screen, f"{scale:.2f}", (controls_x + 114, minus_rect.centery), TEXT, self.font, "center")
            y = panel.y + 365
            for line in self.wrap_text("Grafika zmienia wygląd, a wybrana mechanika zapewnia gotową fizykę, kolizje i nagrody.", panel.w - 100):
                self.text(self.screen, line, (panel.centerx, y), MUTED, self.font_small, "midtop"); y += 20
            accept = pygame.Rect(panel.centerx - 170, panel.bottom - 62, 155, 40); cancel = pygame.Rect(panel.centerx + 15, panel.bottom - 62, 155, 40)
            pygame.draw.rect(self.screen, GREEN, accept, border_radius=7); pygame.draw.rect(self.screen, BUTTON, cancel, border_radius=7)
            self.text(self.screen, "DODAJ DO PALETY", accept.center, TEXT, self.font_small, "center"); self.text(self.screen, "ANULUJ", cancel.center, TEXT, self.font_small, "center")
            pygame.display.flip()
            for event in pygame.event.get():
                if event.type == pygame.QUIT: self.running = False; return None
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE: return None
                    if active_name:
                        if event.key == pygame.K_BACKSPACE: name = name[:-1]
                        elif event.key == pygame.K_RETURN: active_name = False
                        elif event.unicode and event.unicode.isprintable() and len(name) < 40: name += event.unicode
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    if name_rect.collidepoint(event.pos): active_name = True
                    elif category_rect.collidepoint(event.pos):
                        category_index = (category_index + (1 if event.pos[0] > category_rect.centerx else -1)) % len(CUSTOM_CATEGORIES); behavior_index = 0; active_name = False
                    elif behavior_rect.collidepoint(event.pos):
                        behavior_index = (behavior_index + (1 if event.pos[0] > behavior_rect.centerx else -1)) % len(behaviors); active_name = False
                    elif minus_rect.collidepoint(event.pos): scale = max(0.05, round(scale - 0.05, 2))
                    elif plus_rect.collidepoint(event.pos): scale = min(4.0, round(scale + 0.05, 2))
                    elif cancel.collidepoint(event.pos): return None
                    elif accept.collidepoint(event.pos):
                        if name.strip():
                            return {"id": "custom:" + uuid.uuid4().hex[:10], "name": name.strip(), "category": category_key, "base": behaviors[behavior_index][1], "source": str(source.resolve()), "sprite": "", "scale": scale}
            self.clock.tick(60)

    # --------------------------- zasoby i walidacja ---------------------------

    def import_background(self):
        source = choose_file("Wybierz własne tło", "*.png;*.jpg;*.jpeg;*.webp;*.bmp", BASE / "assets")
        if source:
            self.custom_background_source = str(source.resolve())
            self.custom_background_asset = None
            self.background_name = "Własne: " + source.name
            self.mark_dirty(); self.status = f"Wybrano tło {source.name}."

    def import_custom_object(self):
        source = choose_file("Wybierz grafikę elementu", "*.png;*.jpg;*.jpeg;*.webp;*.gif", BASE / "assets")
        if not source:
            return
        definition = self.custom_object_dialog(source)
        if definition:
            self.custom_definitions[definition["id"]] = definition
            self.selected = definition["id"]
            self.category = "Własne"
            self.mark_dirty(); self.status = f"Dodano do palety: {definition['name']}."

    def remove_unused_custom(self):
        used = {cell for row in self.grid for cell in row if cell.startswith("custom:")}
        unused = [key for key in self.custom_definitions if key not in used]
        if not unused:
            self.status = "Wszystkie własne elementy są używane."
            return
        for key in unused: del self.custom_definitions[key]
        if self.selected in unused: self.selected = "."
        self.mark_dirty(); self.status = f"Usunięto z palety: {len(unused)} nieużywanych elementów."

    def validation_errors(self) -> list[str]:
        flat = [cell for row in self.grid for cell in row]
        errors = []
        if flat.count("P") != 1: errors.append(f"START: wymagany 1, znaleziono {flat.count('P')}.")
        if flat.count("F") != 1: errors.append(f"META: wymagana 1, znaleziono {flat.count('F')}.")
        if not self.level_name.strip(): errors.append("Poziom nie ma nazwy.")
        if not any(v in {"#", "=", "!", "-", "M", "V"} or (v.startswith("custom:") and self.custom_definitions.get(v, {}).get("category") == "platform") for v in flat):
            errors.append("Brak podłoża lub platform.")
        if self.custom_background_source and not Path(self.custom_background_source).is_file(): errors.append("Nie znaleziono własnego tła.")
        for custom_id in {v for v in flat if v.startswith("custom:")}:
            definition = self.custom_definitions.get(custom_id)
            if not definition: errors.append(f"Brak definicji {custom_id}.")
            elif not Path(definition.get("source", "")).is_file(): errors.append(f"Brak grafiki: {definition.get('name', custom_id)}.")
        return errors

    def validation_warnings(self) -> list[str]:
        """Miękkie ostrzeżenia projektowe, które nie blokują zapisu poziomu."""
        flat = [cell for row in self.grid for cell in row]
        custom_bosses = {
            custom_id
            for custom_id, definition in self.custom_definitions.items()
            if definition.get("category") == "enemy" and definition.get("base") == "boss"
        }
        has_boss = "G" in flat or "J" in flat or any(value in custom_bosses for value in flat)
        warnings = []
        for marker, label in (("P", "START"), ("F", "META")):
            marker_pos = next(
                ((col, row) for row in range(self.height) for col in range(self.width) if self.grid[row][col] == marker),
                None,
            )
            if marker_pos is not None:
                col, row = marker_pos
                below = self.grid[row + 1][col] if row + 1 < self.height else "."
                custom_support = below.startswith("custom:") and self.custom_definitions.get(below, {}).get("category") == "platform"
                if below not in {"#", "=", "!", "-", "M", "V"} and not custom_support:
                    warnings.append(f"{label} nie ma pod sobą podłoża ani platformy.")
        for row, values in enumerate(self.grid):
            for col, value in enumerate(values):
                if value != "C":
                    continue
                below = self.grid[row + 1][col] if row + 1 < self.height else "."
                support = self.custom_definitions.get(below, {})
                static = support.get("category") == "platform" and support.get("base") in {"solid", "oneway"}
                if below not in {"#", "=", "-"} and not static:
                    warnings.append(f"Checkpoint w kolumnie {col + 1} wymaga stałego podłoża.")
        if has_boss and "S" not in flat:
            warnings.append("Boss bez sklepu DUM-DUM może zablokować ukończenie poziomu.")
        elif has_boss:
            custom_coins = sum(
                value.startswith("custom:")
                and self.custom_definitions.get(value, {}).get("category") == "pickup"
                and self.custom_definitions.get(value, {}).get("base") == "coin"
                for value in flat
            )
            guaranteed_coins = flat.count("c") + flat.count("?") * 3 + custom_coins
            if guaranteed_coins < 3:
                warnings.append("Przed sklepem może brakować 3 gwarantowanych monet na pociski DUM-DUM.")
        if self.width >= 80 and "C" not in flat:
            warnings.append("Długa plansza nie ma checkpointu.")
        return warnings

    # --------------------------- zapis i odczyt ---------------------------

    @staticmethod
    def export_image(source: Path, folder: Path, name: str) -> str:
        """Keep images referenced by the previous JSON intact until the new save commits."""
        contents = source.read_bytes()
        digest = hashlib.sha256(contents).hexdigest()[:16]
        filename = f"{name}_{digest}{source.suffix.lower() or '.png'}"
        destination = folder / filename
        if not destination.exists():
            temporary = folder / f".{uuid.uuid4().hex}.tmp"
            try:
                temporary.write_bytes(contents)
                temporary.replace(destination)
            finally:
                temporary.unlink(missing_ok=True)
        return destination.relative_to(BASE).as_posix()

    @staticmethod
    def asset_source(relative_path: str) -> Path:
        """Wczytuj wyłącznie istniejące grafiki z katalogu gry."""
        return asset_path(BASE, relative_path)

    @classmethod
    def read_document(cls, path: Path) -> dict:
        """Sprawdź cały plik przed zmianą otwartej planszy."""
        data = read_level(path, BASE, default_id=slugify(path.stem))
        rows = data["rows"]
        width, height = len(rows[0]), len(rows)
        grid = [list(row) for row in rows]
        theme = data["theme"]
        background_asset = theme.get("bg_file")
        background_source = cls.asset_source(background_asset) if background_asset else None

        editor_data = data.get("editor", {})
        if not isinstance(editor_data, dict):
            raise ValueError("Nieprawidłowe dane edytora.")
        definitions = editor_data.get("custom_definitions", [])
        if not isinstance(definitions, list):
            raise ValueError("Nieprawidłowe definicje własnych elementów.")
        custom_definitions = {}
        for definition in definitions:
            if not isinstance(definition, dict):
                raise ValueError("Nieprawidłowa definicja własnego elementu.")
            custom_id = definition.get("id")
            category = definition.get("category")
            base = definition.get("base")
            if (not isinstance(custom_id, str) or not re.fullmatch(r"custom:[a-z0-9_]+", custom_id)
                    or custom_id in custom_definitions):
                raise ValueError("Nieprawidłowy lub powtórzony identyfikator własnego elementu.")
            if not isinstance(category, str) or not isinstance(base, str) or base not in CUSTOM_BASES.get(category, ()):
                raise ValueError(f"Nieprawidłowa mechanika własnego elementu: {custom_id}.")
            sprite = definition.get("sprite")
            source = cls.asset_source(sprite)
            scale = level_number(definition.get("scale", 1.0), "skala grafiki", 0.03, 4.0)
            custom_definitions[custom_id] = {
                "id": custom_id, "name": level_text(str(definition.get("name", custom_id)), "nazwa obiektu"),
                "category": category, "base": base, "sprite": sprite,
                "source": str(source), "scale": scale,
            }

        enemy_speeds = {}
        for item in data["custom_objects"]:
            custom_id = item.get("definition_id")
            identity = tuple(item[key] for key in ("category", "base", "sprite", "scale"))
            match = custom_definitions.get(custom_id) if isinstance(custom_id, str) else None
            if match is None or tuple(match[key] for key in ("category", "base", "sprite", "scale")) != identity:
                # Older standalone maps may have runtime objects without editor definitions.
                digest = hashlib.sha256(repr(identity).encode("utf-8")).hexdigest()[:12]
                custom_id = f"custom:import_{digest}"
                if custom_id not in custom_definitions:
                    custom_definitions[custom_id] = {
                        "id": custom_id, "name": str(item.get("name", item["base"])),
                        "category": item["category"], "base": item["base"], "sprite": item["sprite"],
                        "source": str(cls.asset_source(item["sprite"])), "scale": item["scale"],
                    }
            col, row = item["col"], item["row"]
            grid[row][col] = custom_id
            if item["category"] == "enemy":
                enemy_speeds[col, row] = item.get("speed", 1.0)
        for setting in data["enemy_settings"]:
            enemy_speeds[setting["col"], setting["row"]] = setting["speed"]

        level_id = str(data.get("id") or slugify(path.stem)).strip().lower()
        if not re.fullmatch(r"[a-z0-9_]+", level_id):
            raise ValueError("Nieprawidłowy identyfikator poziomu.")
        return {
            "grid": grid, "width": width, "height": height,
            "level_name": str(data.get("name", path.stem)), "level_id": level_id,
            "tile_theme": theme["tile"], "background_asset": background_asset,
            "background_source": str(background_source) if background_source else None,
            "background_name": "Własne: " + Path(background_asset).name if background_asset else BG_KEY_TO_NAME.get(theme.get("bg"), "Kanion"),
            "background_tint": theme.get("bg_tint"),
            "background_fog": theme.get("fog", False),
            "story": data.get("story"),
            "route_hints": data.get("route_hints", []),
            "custom_definitions": custom_definitions, "enemy_speeds": enemy_speeds,
        }

    def build_document(self, level_id: str) -> dict:
        asset_dir = CUSTOM_ASSETS_DIR / level_id
        asset_dir.mkdir(parents=True, exist_ok=True)
        theme = {"tile": self.tile_theme}
        if self.background_fog:
            theme["fog"] = True
        if self.custom_background_source:
            source = Path(self.custom_background_source)
            relative = self.export_image(source, asset_dir, "background")
            theme.update({"bg": "bg_canyon", "bg_file": relative})
            if self.background_tint is not None: theme["bg_tint"] = self.background_tint
        else:
            theme["bg"] = BG_NAME_TO_KEY.get(self.background_name, "bg_canyon")

        definitions, exported = [], {}
        for custom_id, definition in self.custom_definitions.items():
            source = Path(definition["source"])
            relative = self.export_image(source, asset_dir, custom_id.split(":", 1)[-1])
            item = {"id": custom_id, "name": definition["name"], "category": definition["category"], "base": definition["base"], "sprite": relative, "scale": float(definition["scale"])}
            definitions.append(item); exported[custom_id] = item

        rows, custom_objects = [], []
        for row_index, row in enumerate(self.grid):
            native = []
            for col_index, value in enumerate(row):
                if value.startswith("custom:"):
                    native.append(".")
                    definition = exported.get(value)
                    if definition:
                        custom_objects.append({"definition_id": value, "category": definition["category"], "base": definition["base"], "col": col_index, "row": row_index, "sprite": definition["sprite"], "scale": definition["scale"], "speed": self.enemy_speeds.get((col_index, row_index), 1.0), "name": definition["name"]})
                else: native.append(value)
            rows.append("".join(native))
        enemy_settings = [
            {"col": col, "row": row, "speed": round(float(speed), 2)}
            for (col, row), speed in sorted(self.enemy_speeds.items(), key=lambda item: (item[0][1], item[0][0]))
            if 0 <= row < self.height and 0 <= col < self.width and self.is_enemy_value(self.grid[row][col])
        ]
        document = {"format": 1, "id": level_id, "name": self.level_name.strip(), "theme": theme, "rows": rows, "custom_objects": custom_objects, "enemy_settings": enemy_settings, "editor": {"custom_definitions": definitions, "generator": "generator_poziomow.py"}}
        if self.story is not None:
            document["story"] = self.story
        # Zachowaj oznakowanie, chyba że przy edycji usunięto grunt lub
        # zajęto jego pole. Drogowskazy nie są elementem kolizji.
        if self.route_hints:
            document["route_hints"] = [
                h for h in self.route_hints
                if valid_route_hint_anchor(self.grid, h["col"], h["row"])
            ]
        return document

    @staticmethod
    def available_level_id(path: Path, level_id: str) -> str:
        used = set()
        for other in CUSTOM_LEVELS_DIR.glob("*.json"):
            if other.resolve() == path.resolve():
                continue
            try:
                existing = read_level(other, BASE)
            except (OSError, ValueError, RuntimeError):
                continue
            used.add(existing["id"])
        if level_id not in used:
            return level_id
        suffix = 2
        while f"{level_id}_{suffix}" in used:
            suffix += 1
        return f"{level_id}_{suffix}"

    def save_level(self) -> Path | None:
        errors = self.validation_errors()
        if errors:
            self.show_message("NIE MOŻNA ZAPISAĆ", "  •  ".join(errors), True)
            return None

        try:
            CUSTOM_LEVELS_DIR.mkdir(parents=True, exist_ok=True)
            level_id = self.level_id
            path = self.current_path
            expected = self.current_file_bytes
            if not level_id or path is None:
                base_id = slugify(self.level_name)
                level_id = base_id
                path = CUSTOM_LEVELS_DIR / f"{level_id}.json"
                expected = path.read_bytes() if path.exists() else None
                if expected is not None and not self.confirm("ZASTĄPIĆ POZIOM?", f"{path.name} już istnieje. Czy go zastąpić?"):
                    suffix = 2
                    while (CUSTOM_LEVELS_DIR / f"{base_id}_{suffix}.json").exists():
                        suffix += 1
                    level_id = f"{base_id}_{suffix}"
                    path = CUSTOM_LEVELS_DIR / f"{level_id}.json"
                    expected = None

            with save_lock(path):
                current = path.read_bytes() if path.exists() else None
                if current != expected:
                    raise ValueError("Plik zmienił się w innej sesji. Otwórz jego najnowszą wersję przed zapisaniem.")
                level_id = self.available_level_id(path, level_id)
                document = self.build_document(level_id)
                validate_level(document, path, BASE)
                self.current_file_bytes = write_json(path, document)
        except (OSError, ValueError, TypeError, RuntimeError) as exc:
            self.show_message("BŁĄD ZAPISU", str(exc), True)
            return None

        self.level_id = level_id
        self.current_path = path
        self.dirty = False
        self.status = f"Zapisano i automatycznie dodano do gry: {path.name}."
        self.update_caption()
        return path

    def open_level(self):
        if self.dirty and not self.confirm("NIEZAPISANE ZMIANY", "Otworzyć inny poziom i porzucić bieżące zmiany?"): return
        initial_dir = CUSTOM_LEVELS_DIR if CUSTOM_LEVELS_DIR.is_dir() else BASE
        path = choose_file("Otwórz poziom", "*.json", initial_dir)
        if not path:
            return
        try:
            original = path.read_bytes()
            state = self.read_document(path)
            if path.read_bytes() != original:
                raise ValueError("Plansza zmieniła się podczas odczytu. Otwórz ją ponownie.")
        except (OSError, ValueError, TypeError, KeyError, RuntimeError) as exc:
            self.show_message("BŁĄD ODCZYTU", str(exc), True)
        else:
            self.grid = state["grid"]
            self.width, self.height = state["width"], state["height"]
            self.level_name = state["level_name"]
            self.tile_theme = state["tile_theme"]
            self.custom_background_asset = state["background_asset"]
            self.custom_background_source = state["background_source"]
            self.background_name = state["background_name"]
            self.background_tint = state["background_tint"]
            self.background_fog = state["background_fog"]
            self.story = state["story"]
            self.route_hints = state["route_hints"]
            self.custom_definitions = state["custom_definitions"]
            self.enemy_speeds = state["enemy_speeds"]
            if path.resolve().parent == CUSTOM_LEVELS_DIR.resolve():
                self.level_id, self.current_path = state["level_id"], path
                self.current_file_bytes = original
                self.status = f"Otwarto {path.name}."
            else:
                self.level_id = self.current_path = self.current_file_bytes = None
                self.status = f"Zaimportowano {path.name}; zapis utworzy poziom w custom_levels."
            self.undo_stack.clear(); self.redo_stack.clear()
            self._redo_before_stroke = None
            self.painting = None; self.shape_start = self.shape_end = None
            self.stroke_seen.clear(); self.last_paint_cell = None; self.active_text = None
            self.camera_x = self.camera_y = 0; self.hover_cell = None
            self.dirty = self.current_path is None; self.category = "Inne"; self.selected = "P"
            self.enemy_speed = 1.0; self.palette_scroll = 0
            self.clamp_camera(); self.update_caption()

    def save_and_test(self):
        path = self.save_level()
        if not path: return
        try:
            self.test_process = subprocess.Popen(
                [sys.executable, str(BASE / "main.py"), "--level-file", str(path.resolve())], cwd=BASE,
            )
            self.status = "Uruchomiono test zapisanej planszy."
        except OSError as exc:
            self.show_message("NIE UDAŁO SIĘ URUCHOMIĆ GRY", f"Poziom zapisano, ale test nie wystartował: {exc}", True)

    def new_level(self):
        if self.dirty and not self.confirm("NIEZAPISANE ZMIANY", "Utworzyć nową planszę i porzucić bieżące zmiany?"): return
        self.width, self.height = DEFAULT_WIDTH, DEFAULT_HEIGHT; self.level_name = "Nowa przygoda"; self.level_id = None; self.current_path = None
        self.tile_theme = "sand"; self.background_name = "Kanion"; self.custom_background_source = self.custom_background_asset = None; self.background_tint = None
        self.background_fog = False
        self.current_file_bytes = None
        self.story = None
        self.route_hints = []
        self.custom_definitions.clear(); self.create_default_grid(); self.category = "Inne"; self.selected = "P"; self.enemy_speed = 1.0; self.palette_scroll = 0
        self.painting = None; self.shape_start = self.shape_end = None; self.active_text = None
        self.dirty = False; self.status = "Utworzono nową planszę."; self.update_caption()

    def mark_dirty(self):
        self.dirty = True; self.update_caption()

    def update_caption(self):
        name = self.current_path.name if self.current_path else "nowy poziom"
        pygame.display.set_caption(f"Generator poziomów — Dziki Zachód — {name}{' *' if self.dirty else ''}")

    # --------------------------- pętla ---------------------------

    def handle_event(self, event):
        if event.type == pygame.QUIT:
            if not self.dirty or self.confirm("NIEZAPISANE ZMIANY", "Zamknąć generator i porzucić zmiany?"): self.running = False
            return
        if event.type == pygame.VIDEORESIZE:
            width, height = MIN_WINDOW_SIZE
            self.screen = pygame.display.set_mode((max(width, event.w), max(height, event.h)), pygame.RESIZABLE)
            self.layout()
            self.clamp_camera()
            return
        if event.type == pygame.KEYDOWN:
            mods = pygame.key.get_mods()
            if mods & pygame.KMOD_CTRL:
                if event.key == pygame.K_s: self.save_level()
                elif event.key == pygame.K_z: self.undo()
                elif event.key == pygame.K_y: self.redo()
                elif event.key == pygame.K_o: self.open_level()
                elif event.key == pygame.K_n: self.new_level()
                return
            if self.active_text == "name":
                if event.key == pygame.K_RETURN: self.active_text = None
                elif event.key == pygame.K_ESCAPE: self.active_text = None
                elif event.key == pygame.K_BACKSPACE: self.level_name = self.level_name[:-1]; self.mark_dirty()
                elif event.unicode and event.unicode.isprintable() and len(self.level_name) < 48: self.level_name += event.unicode; self.mark_dirty()
                return
            if event.key == pygame.K_F1:
                self.show_shortcuts()
            elif event.key == pygame.K_ESCAPE and self.painting == "shape":
                self.cancel_shape()
            elif event.key == pygame.K_b:
                self.set_tool("brush")
            elif event.key == pygame.K_l:
                self.set_tool("line")
            elif event.key == pygame.K_r:
                self.set_tool("rect")
            elif event.key == pygame.K_g:
                self.set_tool("fill")
            elif event.key in (pygame.K_f, pygame.K_HOME):
                self.fit_to_view()
            elif event.key in (pygame.K_PLUS, pygame.K_EQUALS, pygame.K_KP_PLUS):
                self.zoom(6)
            elif event.key in (pygame.K_MINUS, pygame.K_KP_MINUS):
                self.zoom(-6)
        if event.type == pygame.MOUSEBUTTONDOWN:
            if event.button == 1:
                if self.name_rect.collidepoint(event.pos): self.active_text = "name"; return
                self.active_text = None
                if self.minimap_content_rect.collidepoint(event.pos):
                    self.painting = "minimap"; self.stroke_seen = {event.pos}; self.navigate_minimap(event.pos); return
                if self.handle_button_click(event.pos): return
                if self.canvas_rect.collidepoint(event.pos):
                    if pygame.key.get_mods() & pygame.KMOD_ALT: self.pick_at(event.pos)
                    else: self.begin_stroke(self.selected, event.pos)
            elif event.button == 3 and self.canvas_rect.collidepoint(event.pos): self.begin_stroke(".", event.pos, "brush")
            elif event.button == 2 and self.canvas_rect.collidepoint(event.pos): self.painting = "pan"; self.stroke_seen = {event.pos}
        elif event.type == pygame.MOUSEBUTTONUP:
            if event.button in (1, 2, 3): self.end_stroke()
        elif event.type == pygame.MOUSEMOTION:
            self.hover_cell = self.canvas_cell(event.pos)
            if self.painting == "pan" and event.buttons[1]:
                self.camera_x -= event.rel[0]; self.camera_y -= event.rel[1]; self.clamp_camera()
            elif self.painting == "minimap" and event.buttons[0]:
                self.navigate_minimap(event.pos)
            elif self.painting == "shape" and event.buttons[0]:
                self.update_shape_preview(event.pos)
            elif self.painting is not None: self.paint_at(event.pos)
        elif event.type == pygame.MOUSEWHEEL:
            mouse = pygame.mouse.get_pos(); mods = pygame.key.get_mods()
            if self.palette_rect.collidepoint(mouse): self.palette_scroll = max(0, self.palette_scroll - event.y * 50)
            elif self.canvas_rect.collidepoint(mouse):
                if mods & pygame.KMOD_CTRL: self.zoom(event.y * 4, mouse)
                elif mods & pygame.KMOD_SHIFT: self.camera_x -= event.y * self.cell_size * 2
                else: self.camera_y -= event.y * self.cell_size * 2
                self.clamp_camera()

    def run(self) -> int:
        while self.running:
            for event in pygame.event.get():
                self.handle_event(event)
            if self.test_process is not None:
                result = self.test_process.poll()
                if result is not None:
                    self.test_process = None
                    if result:
                        self.status = f"Test planszy zakończył się błędem (kod {result})."
            self.draw()
            pygame.display.flip()
            self.clock.tick(60)
        pygame.quit()
        return 0


if __name__ == "__main__":
    raise SystemExit(Editor().run())
