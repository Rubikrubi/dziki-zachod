# -*- coding: utf-8 -*-
"""Stały układ ekranów (menu, wybór poziomu, opcje, pauza, sklep) i formatowanie wartości."""

from __future__ import annotations

import pygame

from difficulty import DIFFICULTIES
from levels import LEVELS, TILE
from tuning import MOVE_SPEED, SHOP_STOCK
from config import HEIGHT, WIDTH


# Menu główne i wybór postaci na tle ilustracji.
MENU_ITEMS = (
    ("new", "Nowa gra"),
    ("continue", "Kontynuuj"),
    ("levels", "Poziomy"),
    ("hero", "Zmień postać"),
    ("options", "Ustawienia"),
    ("credits", "Twórcy"),
    ("quit", "Wyjście"),
)
MENU_LOGO_RECT = pygame.Rect(66, 54, 420, 161)
MENU_BUTTON_RECTS = tuple(
    pygame.Rect(66, 241 + index * 52, 408, 43)
    for index in range(len(MENU_ITEMS))
)
# Ekran wyboru poziomu: siatka desek z medalem, rekordem czasu i zbiorami.
LEVEL_SELECT_COLS = 6
LEVEL_SELECT_ROWS = 5
LEVEL_SELECT_PER_PAGE = LEVEL_SELECT_COLS * LEVEL_SELECT_ROWS
LEVEL_CELL_W, LEVEL_CELL_H = 126, 82
LEVEL_CELL_GAP_X, LEVEL_CELL_GAP_Y = 10, 12
LEVEL_GRID_LEFT, LEVEL_GRID_TOP = 48, 118
LEVEL_SELECT_BACK_RECT = pygame.Rect(48, 628, 170, 48)
LEVEL_PAGE_PREV_RECT = pygame.Rect(618, 628, 46, 48)
LEVEL_PAGE_NEXT_RECT = pygame.Rect(808, 628, 46, 48)
LEVEL_DETAILS_RECT = pygame.Rect(882, 118, 350, 558)
LEVEL_PLAY_RECT = pygame.Rect(906, 604, 302, 48)
MEDAL_COLORS = {
    "gold": (255, 215, 0),
    "silver": (214, 220, 224),
    "bronze": (214, 139, 78),
}
# Karta wyniku zostaje na ekranie dłużej, żeby dało się ją przeczytać;
# po krótkiej chwili można ją pominąć skokiem / Enterem.
RESULT_CARD_MS = 4200
RESULT_SKIP_AFTER_MS = 500


def level_cell_rect(slot: int) -> pygame.Rect:
    """Prostokąt deski na bieżącej stronie ekranu wyboru poziomu."""
    col = slot % LEVEL_SELECT_COLS
    row = slot // LEVEL_SELECT_COLS
    return pygame.Rect(
        LEVEL_GRID_LEFT + col * (LEVEL_CELL_W + LEVEL_CELL_GAP_X),
        LEVEL_GRID_TOP + row * (LEVEL_CELL_H + LEVEL_CELL_GAP_Y),
        LEVEL_CELL_W,
        LEVEL_CELL_H,
    )


def gold_time_limit_ms(world_w: float) -> int:
    """Limit czasu na złoty medal — zależy od szerokości planszy."""
    return max(15000, int(world_w / MOVE_SPEED * 1000 * 1.35))


def level_gold_limit_ms(level_index: int) -> int:
    """Złoty limit planszy policzony bez budowania całego świata."""
    try:
        rows = LEVELS[level_index]["rows"]
        return gold_time_limit_ms(max(len(row) for row in rows) * TILE)
    except (IndexError, KeyError, TypeError, ValueError):
        return 0


def format_level_time(ms: int) -> str:
    """Czas poziomu w formie 0:42.3 (minuty pojawiają się dopiero od 60 s)."""
    tenths = (max(0, int(ms)) + 50) // 100
    minutes, remainder = divmod(tenths, 600)
    seconds, fraction = divmod(remainder, 10)
    return f"{minutes}:{seconds:02d}.{fraction}" if minutes else f"{seconds}.{fraction} s"


def format_coins(amount: int) -> str:
    if amount == 1:
        suffix = "moneta"
    elif 2 <= amount % 10 <= 4 and not 12 <= amount % 100 <= 14:
        suffix = "monety"
    else:
        suffix = "monet"
    return f"{amount} {suffix}"


MENU_FOOTER_RECT = pygame.Rect(66, 641, 408, 38)
MENU_HERO_RECTS = (pygame.Rect(798, 531, 200, 113), pygame.Rect(1012, 531, 200, 113))
CREDITS_PANEL_RECT = pygame.Rect(WIDTH // 2 - 420, 52, 840, 616)
CREDITS_BACK_RECT = pygame.Rect(WIDTH // 2 - 150, 592, 300, 52)
OPTIONS_PANEL_RECT = pygame.Rect(WIDTH // 2 - 360, 142, 720, 486)
OPTIONS_ROW_RECTS = tuple(
    pygame.Rect(OPTIONS_PANEL_RECT.left + 42, 194 + index * 67, OPTIONS_PANEL_RECT.width - 84, 52)
    for index in range(6)
)
OPTIONS_BACK_RECT = pygame.Rect(WIDTH // 2 - 150, 638, 300, 52)
OPTIONS_VOLUME_TRACK = pygame.Rect(OPTIONS_ROW_RECTS[0].right - 272, OPTIONS_ROW_RECTS[0].centery - 4, 184, 8)
DIFFICULTY_BUTTON_RECTS = tuple(
    pygame.Rect(OPTIONS_ROW_RECTS[5].right - 324 + index * 104, OPTIONS_ROW_RECTS[5].centery - 17, 98, 34)
    for index in range(len(DIFFICULTIES))
)
GAMEOVER_RETRY_RECT = pygame.Rect(WIDTH // 2 - 224, 404, 448, 52)
GAMEOVER_BACK_RECT = pygame.Rect(WIDTH // 2 - 224, 470, 448, 52)
PAUSE_PANEL_RECT = pygame.Rect(WIDTH // 2 - 320, 91, 640, 538)
PAUSE_BUTTON_RECTS = tuple(
    pygame.Rect(WIDTH // 2 - 237, 229 + index * 58, 474, 47)
    for index in range(4)
)
SHOP_PANEL_RECT = pygame.Rect(WIDTH - 444, 142, 424, 385)
SHOP_ROW_RECTS = tuple(
    pygame.Rect(SHOP_PANEL_RECT.left + 12, SHOP_PANEL_RECT.top + 54 + index * 56, 400, 51)
    for index in range(len(SHOP_STOCK) + 1)
)
NEW_GAME_CONFIRM_RECT = pygame.Rect(WIDTH // 2 - 330, HEIGHT // 2 - 150, 660, 300)
NEW_GAME_YES_RECT = pygame.Rect(WIDTH // 2 - 280, HEIGHT // 2 + 48, 260, 58)
NEW_GAME_NO_RECT = pygame.Rect(WIDTH // 2 + 20, HEIGHT // 2 + 48, 260, 58)
