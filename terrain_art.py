# -*- coding: utf-8 -*-
"""Proceduralna grafika terenu i skrzyń w stylu malowanych teł.

Tła gry są kreskówkowymi ilustracjami z ciemnobrązowym obrysem, warstwami
skał i ciepłą paletą. Kafle z atlasu Kenney (płaski wektor) do nich nie
pasowały, więc teren, kładki i skrzynie z monetami rysujemy tutaj:

* warstwy piaskowca, ubita ziemia, kamienny mur i sucha preria — z obrysem,
* drewniane kładki zamiast półkafli z atlasu,
* drewniana skrzynia z wypalonym znakiem dolara zamiast żółtego bloku.

Wszystko powstaje w podwójnej rozdzielczości i jest wygładzane do rozmiaru
kafla, a wynik trafia do pamięci podręcznej `Assets`.
"""

from __future__ import annotations

import math
import random
import re
from dataclasses import dataclass
from functools import lru_cache

import pygame

from config import ASSET_DIR
from gamemath import shade as _shade
from levels import TILE


WATER_SHALLOW = (50, 117, 143)


@lru_cache(maxsize=32)
def _water_body(height: int) -> pygame.Surface:
    """Nieprzezroczysta głębia wody, kończąca się wraz z pułapką."""
    water = pygame.Surface((TILE, height))
    shallow = pygame.Color(*WATER_SHALLOW)
    deep = pygame.Color(16, 54, 91)
    for y in range(height):
        water.fill(shallow.lerp(deep, y / max(1, height - 1)), (0, y, TILE, 1))
    return water


def draw_rapid(surface: pygame.Surface, hazard: pygame.Rect, cam_x: int, cam_y: int, now: int):
    """Rysuj falę i pełną wodę tylko w granicach pułapki."""
    world_x = hazard.centerx - TILE // 2
    x = world_x - cam_x
    y = hazard.top - cam_y - 4
    body_top = y + 7
    clip = surface.get_clip()
    bottom = (hazard.top // TILE + 1) * TILE - cam_y
    visible = clip.clip((x, y - 6, TILE, max(0, bottom - y + 6)))
    if not visible.width or not visible.height:
        return

    t = now * 0.001
    crest = []
    for offset in range(0, TILE + 1, 8):
        wx = world_x + offset
        wave = math.sin(wx * .055 - t * 6.8) * 2.6 + math.sin(wx * .027 + t * 3.2) * 1.7
        crest.append((x + offset, y + round(wave)))

    surface.set_clip(visible)
    pygame.draw.polygon(surface, WATER_SHALLOW, [*crest, (x + TILE, body_top), (x, body_top)])
    if body_top < bottom:
        surface.blit(_water_body(bottom - body_top), (x, body_top))
    pygame.draw.lines(surface, WATER_SHALLOW, False, [(px, py + 4) for px, py in crest], 3)
    pygame.draw.lines(surface, (137, 210, 222), False, crest, 2)
    for i, depth_px in enumerate((12, 17)):
        ripple_x = x + (world_x // 5 + i * 23 + int(t * (22 - i * 3))) % TILE
        width = 7 + (world_x // TILE * 3 + i * 7) % 14
        ripple_y = y + depth_px
        color = (119 - 14 * i, 198 - 22 * i, 216 - 19 * i)
        pygame.draw.line(surface, color, (ripple_x, ripple_y), (ripple_x + width, ripple_y))
    surface.set_clip(clip)

@dataclass(frozen=True)
class WaterBasin:
    rect: pygame.Rect
    left_bank: int
    right_bank: int


_ROCK = re.compile(r"[#=!R]+")
_FLOOR = re.compile(r"[#=!RL]+")
_GAP = re.compile(r"[^#=!R]+")


def water_basins(rows: list[str]) -> tuple[WaterBasin, ...] | None:
    """Znajdź obie posadzki i rzeczywiste ściany niecek, bez danych testowej trasy."""
    # Nad dolnym odcinkiem biegnie długa skalna posadzka; drabina może
    # robić w niej pojedynczy otwór. Ostatni rząd zamyka dolny odcinek.
    def floor_width(row: int) -> int:
        return max((len(run[0]) for run in _FLOOR.finditer(rows[row])
                    if _ROCK.search(run[0])), default=0)

    shelf = max(range(1, len(rows) - 1), key=floor_width)
    if floor_width(shelf) < len(rows[0]) // 3:
        return None

    basins = []
    for floor in (shelf, len(rows)):
        for gap in _GAP.finditer(rows[floor - 1]):
            left, right = gap.span()
            if left == 0 or right == len(rows[0]):
                continue
            if floor < len(rows) and (
                not _FLOOR.fullmatch(rows[floor][left:right])
                or not _ROCK.search(rows[floor][left:right])
            ):
                continue

            def bank_height(col: int) -> int:
                row = floor - 1
                while row and _ROCK.fullmatch(rows[row - 1][col]):
                    row -= 1
                return row * TILE

            left_bank, right_bank = bank_height(left - 1), bank_height(right)
            top = min(left_bank, right_bank) + 8
            bounds = pygame.Rect(left * TILE, top, (right - left) * TILE, floor * TILE - top)
            basins.append(WaterBasin(bounds, left_bank, right_bank))
    return tuple(basins) or None


def draw_basin(surface: pygame.Surface, water: WaterBasin, cam_x: int, cam_y: int, now: int):
    """Jedna ciągła fala i nieprzezroczysta głębia w obrysie niecki."""
    basin = water.rect
    left, top = basin.x - cam_x, basin.y - cam_y
    bottom = basin.bottom - cam_y
    clip = surface.get_clip()
    visible = clip.clip((left, top - 5, basin.width, basin.height + 5))
    if not visible.width or not visible.height:
        return
    t = now * 0.001
    crest = []
    for dx in range(0, basin.width + 1, 8):
        wx = basin.x + dx
        wave = math.sin(wx * .055 - t * 6.8) * 2.6 + math.sin(wx * .027 + t * 3.2) * 1.7
        crest.append((left + dx, top + round(wave)))

    surface.set_clip(visible)
    body_top = top + 5
    body = _water_body(bottom - body_top)
    pygame.draw.polygon(surface, WATER_SHALLOW,
                        [*crest, (left + basin.width, body_top), (left, body_top)])
    for dx in range(0, basin.width, TILE):
        surface.blit(body, (left + dx, body_top))
    pygame.draw.lines(surface, (126, 198, 219), False, crest, 2)
    for depth in (17, 26, 40, 63, 96, 142, 205, 288, 390, 510):
        if depth >= basin.height - 2:
            break
        shade = 0.55 + 0.45 * (1 - depth / basin.height)
        color = tuple(int(c * shade) for c in (78, 145, 180))
        for dx in range((depth * 31 + int(now / 170) + basin.x // TILE) % 42,
                        basin.width, 56):
            length = 11 + (dx + depth * 3) % 21
            pygame.draw.line(surface, color, (left + dx, top + depth),
                             (left + dx + length, top + depth))
    # Na niższym brzegu woda z wyższej strony przechodzi w kaskadę,
    # zamiast pozostawiać przezroczystą górną połowę przepaści.
    spill_y = max(water.left_bank, water.right_bank) - cam_y
    if spill_y > top + 8:
        low_is_left = water.left_bank > water.right_bank
        edge = left if low_is_left else left + basin.width - 1
        inward = 1 if low_is_left else -1
        pygame.draw.polygon(surface, (63, 135, 167), [
            (edge, top + 3), (edge + inward * 15, top + 6),
            (edge + inward * 9, spill_y - 10), (edge + inward * 20, spill_y),
            (edge, spill_y + 3),
        ])
        for i in range(3):
            x = edge + inward * (3 + i * 4)
            drop = 14 + i * 4
            y = top + 5 + (now // (10 + i * 4) + i * 23) % (spill_y - top - 4)
            pygame.draw.line(surface, (105 - 9 * i, 170 - 7 * i, 198 - 4 * i),
                             (x, y), (x, min(spill_y, y + drop)), 2)
        pygame.draw.line(surface, (113, 181, 202), (edge, spill_y),
                         (edge + inward * 12, spill_y), 2)
    surface.set_clip(clip)


S = 2                # nadpróbkowanie (rysujemy w 2x, skalujemy do TILE)
W = TILE * S         # 128
OUTLINE = (52, 32, 22)
OUTLINE_PX = 5       # w przestrzeni 2x, czyli ~2,5 px na ekranie
CORNER_R = 20
TERRAIN_VARIANTS = 7
PLANK_H = 24         # wysokość grafiki kładki na ekranie (collider ma 22 px)

PALETTES = {
    "sand": {
        "body": (212, 146, 94), "light": (228, 170, 114), "dark": (186, 120, 76),
        "line": (150, 92, 58), "cap": (238, 200, 142), "cap_hi": (252, 226, 178),
        "cap_dark": (200, 150, 98), "speck": (166, 104, 66),
    },
    "dirt": {
        "body": (160, 108, 70), "light": (176, 124, 82), "dark": (138, 90, 58),
        "line": (112, 72, 46), "cap": (198, 152, 100), "cap_hi": (220, 180, 128),
        "cap_dark": (160, 116, 74), "speck": (118, 80, 54),
    },
    "stone": {
        "body": (150, 136, 122), "light": (170, 156, 140), "dark": (128, 114, 102),
        "line": (92, 80, 70), "cap": (184, 170, 150), "cap_hi": (208, 196, 176),
        "cap_dark": (146, 132, 116), "speck": (110, 98, 88),
    },
    "grass": {
        "body": (150, 104, 68), "light": (168, 120, 80), "dark": (128, 88, 58),
        "line": (104, 70, 46), "cap": (178, 168, 84), "cap_hi": (206, 196, 112),
        "cap_dark": (134, 128, 62), "speck": (112, 78, 52),
    },
}


def _pal(prefix: str) -> dict:
    return PALETTES.get(prefix, PALETTES["sand"])


def _wave(x: float, n: int, phase: float, amp: float) -> float:
    """Fala o okresie będącym podzielnikiem szerokości kafla — bez szwów."""
    return math.sin(x / W * math.tau * n + phase) * amp


# ---------------------------------------------------------------- ciało bryły

def _body_layers(surf, pal, rng):
    """Suche osady z lokalnymi, spękanymi płaszczyznami i aproksymacją ziaren."""
    surf.fill(pal["body"])
    base = pygame.Color(*pal["body"])
    light = base.lerp(pal["light"], 0.70)
    dark = base.lerp(pal["dark"], 0.55)
    for y in (19, 51, 83, 106):
        x = rng.randint(3, 46)
        y += rng.randint(-8, 8)
        length = rng.randint(32, min(81, W - x - 3))
        ridge = [(x, y + 3), (x + length // 4, y - 3), (x + length * 2 // 3, y + 1),
                 (x + length, y - 4)]
        foot = [(x + length * 3 // 4, y + 8), (x + length // 3, y + rng.randint(9, 14))]
        pygame.draw.polygon(surf, rng.choice((light, dark)), ridge + foot)
        pygame.draw.lines(surf, dark, False, ridge[1:], 2)
    _specks(surf, pal, rng, 6)


def _specks(surf, pal, rng, count=5):
    """Kamyki i rysy trzymane z dala od krawędzi, by kafle łączyły się bez szwów."""
    for _ in range(count):
        x, y = rng.randint(14, W - 18), rng.randint(14, W - 16)
        w, h = rng.randint(6, 13), rng.randint(4, 8)
        pygame.draw.polygon(surf, pal["speck"], (
            (x, y + h - 2), (x + w // 3, y), (x + w, y + 1), (x + w - 3, y + h),
        ))
        pygame.draw.line(surf, pal["light"], (x + w // 3, y), (x + w - 2, y + 1))
    if rng.random() < 0.7:
        x, y = rng.randint(19, W - 48), rng.randint(29, W - 36)
        pts = [(x, y), (x + 9, y + 6), (x + 24, y + 6), (x + 35, y + 12)]
        pygame.draw.lines(surf, _shade(pal["body"], 0.84), False, pts, 2)
    for _ in range(26):
        x, y = rng.randint(5, W - 6), rng.randint(8, W - 9)
        color = _shade(surf.get_at((x, y))[:3], rng.choice((0.90, 1.09)))
        pygame.draw.line(surf, color, (x, y), (x + rng.randint(1, 4), y))


def _body_stone(surf, pal, rng):
    """Kamienny mur z łupanymi krawędziami i podświetlonymi powierzchniami."""
    surf.fill(pal["line"])
    row_h = W // 2
    tones = (pal["body"], pal["light"], pal["dark"])
    for row in range(2):
        cuts = (0, rng.randint(47, 79), W) if row == 0 else (-32, 32, 96, 160)
        for left, right in zip(cuts, cuts[1:]):
            crosses_edge = left < 0 or right > W
            stone_rng = random.Random(24) if crosses_edge else rng
            color = stone_rng.choice(tones)
            x, y, end, bottom = left + 2, row * row_h + 2, right - 2, (row + 1) * row_h - 2
            corner = stone_rng.randint(7, 15)
            outline = [(x + corner, y), (end - 10, y + 1), (end, y + 12),
                       (end - 1, bottom - corner), (end - corner, bottom),
                       (x + 9, bottom - 2), (x, bottom - 12), (x + 2, y + corner)]
            face = [(px + (4 if px < (x + end) / 2 else -5),
                     py + (4 if py < (y + bottom) / 2 else -7)) for px, py in outline]
            pygame.draw.polygon(surf, _shade(color, 0.76), outline)
            pygame.draw.polygon(surf, color, face)
            pygame.draw.lines(surf, _shade(color, 1.13), False, [face[-1], *face[:2]], 2)
            if not crosses_edge:
                mark_x = (x + end) // 2
                pygame.draw.lines(surf, _shade(color, 0.88), False,
                                  ((mark_x - 7, y + 15), (mark_x, y + 23), (mark_x + 9, y + 23)), 2)


def _body(surf, prefix, rng):
    pal = _pal(prefix)
    if prefix == "stone":
        _body_stone(surf, pal, rng)
    else:
        _body_layers(surf, pal, rng)
        if prefix in ("dirt", "grass"):
            _specks(surf, pal, rng, 3)


# ------------------------------------------------------------- wierzchnia warstwa

def _cap(surf, prefix):
    pal = _pal(prefix)
    if prefix == "grass":
        depth = 26
        pts = [(0, 0), (W, 0)]
        for x in range(W, -1, -8):
            tooth = 8 if (x // 8) % 2 == 0 else 0
            pts.append((x, depth + tooth + _wave(x, 1, 0.7, 3)))
        pygame.draw.polygon(surf, pal["cap"], pts)
        pygame.draw.lines(surf, pal["cap_dark"], False, pts[2:], 3)
        for x in range(6, W, 11):
            h = 8 + (x * 7) % 9
            pygame.draw.line(surf, pal["cap_hi"], (x, OUTLINE_PX + 2), (x + 3, OUTLINE_PX + 2 + h), 2)
    else:
        depth = 22 if prefix != "stone" else 26
        n = 1 if prefix == "stone" else 2
        amp = 1.5 if prefix == "stone" else 4
        edge = [(x, depth + _wave(x, n, 0.9, amp)) for x in range(0, W + 1, 4)]
        pygame.draw.polygon(surf, pal["cap"], [(0, 0), (W, 0)] + edge[::-1])
        pygame.draw.lines(surf, pal["cap_dark"], False, edge, 4)
        pygame.draw.line(surf, pal["cap_hi"], (0, OUTLINE_PX + 3), (W, OUTLINE_PX + 3), 4)
        if prefix == "stone":
            for x in (W // 2, 0):
                pygame.draw.line(surf, pal["cap_dark"], (x, OUTLINE_PX), (x, depth), 3)
    pygame.draw.rect(surf, OUTLINE, (0, 0, W, OUTLINE_PX))


def _round_sides(surf, left_open: bool, right_open: bool, top_open: bool):
    """Zaokrąglone narożniki i obrys na odsłoniętych bokach bryły."""
    if not (left_open or right_open):
        return
    tl = CORNER_R if (left_open and top_open) else 0
    tr = CORNER_R if (right_open and top_open) else 0
    mask = pygame.Surface((W, W), pygame.SRCALPHA)
    pygame.draw.rect(mask, (255, 255, 255, 255), (0, 0, W, W + CORNER_R),
                     border_top_left_radius=tl, border_top_right_radius=tr)
    surf.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    # Obrys: prostokąt wydłużony poza kafel tam, gdzie bryła ciągnie się dalej.
    x0 = 0 if left_open else -OUTLINE_PX * 3
    x1 = W if right_open else W + OUTLINE_PX * 3
    y0 = 0 if top_open else -OUTLINE_PX * 3
    pygame.draw.rect(surf, OUTLINE, (x0, y0, x1 - x0, W + CORNER_R * 2), OUTLINE_PX,
                     border_top_left_radius=tl, border_top_right_radius=tr)


# --------------------------------------------------------------------- kładki

def _plank(left_end: bool, right_end: bool, seed: int) -> pygame.Surface:
    h = PLANK_H * S
    surf = pygame.Surface((W, h), pygame.SRCALPHA)
    rng = random.Random(seed)
    wood, beam = (156, 102, 58), (104, 66, 38)
    board_h = 32
    # Belka nośna pod deskami, cofnięta od końców kładki.
    bx0 = 14 if left_end else 0
    bx1 = W - 14 if right_end else W
    pygame.draw.rect(surf, beam, (bx0, board_h - 4, bx1 - bx0, h - board_h))
    pygame.draw.rect(surf, OUTLINE, (bx0, board_h - 4, bx1 - bx0, h - board_h + 4), 4)
    # Deska z usłojeniem okresowym względem kafla.
    r = pygame.Rect(0, 0, W, board_h)
    radius = 8
    pygame.draw.rect(surf, wood, r, border_top_left_radius=radius if left_end else 0,
                     border_bottom_left_radius=radius if left_end else 0,
                     border_top_right_radius=radius if right_end else 0,
                     border_bottom_right_radius=radius if right_end else 0)
    for gy, n, ph, col in ((10, 1, 0.3, (132, 84, 46)), (18, 2, 1.9, (176, 120, 72)),
                           (24, 1, 3.1, (132, 84, 46))):
        pygame.draw.lines(surf, col, False,
                          [(x, gy + _wave(x, n, ph, 2)) for x in range(4, W - 3, 6)], 2)
    if rng.random() < 0.7:
        kx = rng.randint(34, W - 40)
        pygame.draw.ellipse(surf, (110, 68, 38), (kx, 12, 14, 7))
    pygame.draw.line(surf, (196, 142, 92), (6, OUTLINE_PX + 2), (W - 6, OUTLINE_PX + 2), 3)
    # Styk desek na granicy kafla i gwoździe.
    pygame.draw.line(surf, OUTLINE, (0, 0), (0, board_h), 3)
    for nx in (12, W - 14):
        pygame.draw.circle(surf, (70, 62, 56), (nx, board_h // 2 + 1), 4)
        pygame.draw.circle(surf, (170, 160, 150), (nx - 1, board_h // 2), 1)
    outline = pygame.Rect(0 if left_end else -12, 0, W + (12 if not left_end else 0)
                          + (12 if not right_end else 0), board_h)
    pygame.draw.rect(surf, OUTLINE, outline, 4,
                     border_top_left_radius=radius if left_end else 0,
                     border_bottom_left_radius=radius if left_end else 0,
                     border_top_right_radius=radius if right_end else 0,
                     border_bottom_right_radius=radius if right_end else 0)
    return pygame.transform.smoothscale(surf, (TILE, PLANK_H))


# ------------------------------------------------------------------ interfejs

def _split(name: str) -> tuple[str, str]:
    base = name.removesuffix(".png")
    for prefix in PALETTES:
        if base.startswith(prefix):
            return prefix, base[len(prefix):]
    return "sand", base


def build_terrain(name: str, variant: int = 0) -> pygame.Surface:
    """Rysuje kafel terenu dla podanego motywu i kształtu."""
    prefix, part = _split(name)
    if part.startswith("Half"):
        ends = {"Half": (True, True), "Half_left": (True, False),
                "Half_right": (False, True), "Half_mid": (False, False)}[part]
        return _plank(*ends, seed=variant * 31 + len(part))
    sides = {"": (True, True, True), "Left": (True, False, True),
             "Right": (False, True, True), "Mid": (False, False, True),
             "Center": (False, False, False)}[part]
    left_open, right_open, top_open = sides
    rng = random.Random(f"{prefix}:{variant % TERRAIN_VARIANTS}")
    surf = pygame.Surface((W, W), pygame.SRCALPHA)
    _body(surf, prefix, rng)
    if top_open:
        _cap(surf, prefix)
    _round_sides(surf, left_open, right_open, top_open)
    return pygame.transform.smoothscale(surf, (TILE, TILE))


COIN_FILE = "coin_dollar_v1.png"   # ta sama grafika co monety w grze
CRATE_COIN_SIZE = 58               # średnica monety na płótnie 2x (~29 px na ekranie)
_COIN_ART: list = []


def _coin_art() -> pygame.Surface | None:
    """Moneta z assets/ przycięta do treści; None, gdy pliku brak."""
    if not _COIN_ART:
        try:
            img = pygame.image.load(str(ASSET_DIR / COIN_FILE))
            img = img.convert_alpha() if pygame.display.get_surface() else img
            img = img.subsurface(img.get_bounding_rect()).copy()
            _COIN_ART.append(pygame.transform.smoothscale(img, (CRATE_COIN_SIZE, CRATE_COIN_SIZE)))
        except (OSError, pygame.error):
            _COIN_ART.append(None)
    return _COIN_ART[0]


def build_crate(full: bool) -> pygame.Surface:
    """Skrzynia z monetami: rama, deski, okucia i wypalony znak dolara.

    Pusta skrzynia jest ciemniejsza, a w miejscu znaku zostaje wypalony ślad.
    """
    surf = pygame.Surface((W, W), pygame.SRCALPHA)
    tone = 1.0 if full else 0.72
    wood = _shade((176, 116, 64), tone)
    frame = _shade((138, 86, 46), tone)
    gap = _shade((92, 56, 30), tone)
    body = pygame.Rect(2, 2, W - 4, W - 4)
    pygame.draw.rect(surf, wood, body, border_radius=10)
    # Deski wewnątrz ramy.
    for y in (46, 82):
        pygame.draw.line(surf, gap, (20, y), (W - 20, y), 3)
    for y, ph in ((32, 0.4), (64, 2.0), (98, 3.3)):
        pygame.draw.lines(surf, _shade(wood, 0.86), False,
                          [(x, y + math.sin(x * 0.09 + ph) * 2) for x in range(24, W - 23, 6)], 2)
    # Rama.
    pygame.draw.rect(surf, frame, body, 16, border_radius=10)
    pygame.draw.rect(surf, _shade(frame, 1.2), body.inflate(-6, -6), 2, border_radius=8)
    pygame.draw.rect(surf, gap, body.inflate(-32, -32), 3, border_radius=3)
    # Żelazne okucia w narożnikach.
    iron, rivet = (78, 72, 68), (176, 168, 158)
    for cx, cy in ((10, 10), (W - 10, 10), (10, W - 10), (W - 10, W - 10)):
        sx = 1 if cx < W / 2 else -1
        sy = 1 if cy < W / 2 else -1
        pts = [(cx - sx * 6, cy - sy * 6), (cx + sx * 24, cy - sy * 6), (cx + sx * 24, cy + sy * 4),
               (cx + sx * 4, cy + sy * 4), (cx + sx * 4, cy + sy * 24), (cx - sx * 6, cy + sy * 24)]
        pygame.draw.polygon(surf, iron, pts)
        pygame.draw.circle(surf, rivet, (cx + sx * 1, cy + sy * 1), 3)
    # Moneta taka jak w grze; w pustej skrzyni zostaje po niej wypalony ślad.
    center = (W // 2, W // 2)
    coin = _coin_art()
    if coin is not None:
        rect = coin.get_rect(center=center)
        if full:
            # Ciemna obwódka odcina monetę od drewna, jak kontur reszty grafik.
            pygame.draw.circle(surf, OUTLINE, center, CRATE_COIN_SIZE // 2 + 2)
            surf.blit(coin, rect)
        else:
            burn = coin.copy()
            burn.fill((*_shade(gap, 0.75), 150), special_flags=pygame.BLEND_RGBA_MULT)
            surf.blit(burn, rect)
    else:
        pygame.draw.circle(surf, (226, 170, 44) if full else _shade(gap, 0.9), center, 25)
        pygame.draw.circle(surf, OUTLINE, center, 25, 4)
    pygame.draw.rect(surf, OUTLINE, body, OUTLINE_PX, border_radius=10)
    return pygame.transform.smoothscale(surf, (TILE, TILE))


def build_edge_outline(height: int = TILE) -> tuple[pygame.Surface, pygame.Surface]:
    """Pionowy obrys odsłoniętego boku bryły (lewy, prawy)."""
    left = pygame.Surface((3, height), pygame.SRCALPHA)
    left.fill((*OUTLINE, 255))
    return left, left.copy()


# ------------------------------------------------------------ drabiny i sprężyny

LADDER_W = 44
SPRING_W, SPRING_H = 56, 32


def build_ladder(top: bool) -> pygame.Surface:
    """Odcinek drewnianej drabiny (64 px wysokości, szczeble co 16 px).

    Szczeble leżą w tych samych miejscach w każdym odcinku, więc drabina
    z kilku kafli wygląda na jeden ciągły element.
    """
    w, h = LADDER_W * S, TILE * S
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    rail, rail_hi, rung, rung_dark = (150, 98, 56), (186, 132, 84), (168, 114, 66), (120, 78, 44)
    rail_w = 12
    # Szczeble pod poręczami.
    for y in range(16, h, 32):
        r = pygame.Rect(rail_w - 2, y - 6, w - 2 * rail_w + 4, 12)
        pygame.draw.rect(surf, rung, r)
        pygame.draw.line(surf, rung_dark, (r.left, r.bottom - 3), (r.right, r.bottom - 3), 3)
        pygame.draw.rect(surf, OUTLINE, r, 3)
    # Poręcze: u góry drabiny zaokrąglone końce, niżej ciągłe.
    for x in (0, w - rail_w - 4):
        r = pygame.Rect(x + 2, 4 if top else -12, rail_w, h + (12 if not top else 8))
        pygame.draw.rect(surf, rail, r, border_radius=6 if top else 0)
        pygame.draw.line(surf, rail_hi, (r.left + 4, r.top + 6), (r.left + 4, h), 3)
        pygame.draw.rect(surf, OUTLINE, r, 4, border_radius=6 if top else 0)
        # Gwoździe na końcach szczebli.
        for y in range(16, h, 32):
            pygame.draw.circle(surf, (70, 62, 56), (r.centerx, y), 3)
            pygame.draw.circle(surf, (176, 168, 158), (r.centerx - 1, y - 1), 1)
    return pygame.transform.smoothscale(surf, (LADDER_W, TILE))


def build_spring(squeeze: float = 0.0) -> pygame.Surface:
    """Resor z drewnianą deską na żelaznej podstawie.

    squeeze (0–1) ściska tylko zwoje — deska i podstawa zachowują kształt.
    """
    w = SPRING_W * S
    h_full = SPRING_H * S
    base_h, board_h = 12, 14
    coil_h = int((h_full - base_h - board_h) * (1.0 - 0.75 * squeeze))
    h = base_h + coil_h + board_h
    surf = pygame.Surface((w, h_full), pygame.SRCALPHA)
    y0 = h_full - h
    # Podstawa z żelaza.
    base = pygame.Rect(14, h_full - base_h, w - 28, base_h)
    pygame.draw.rect(surf, (88, 80, 74), base, border_radius=4)
    pygame.draw.rect(surf, OUTLINE, base, 3, border_radius=4)
    # Zwoje: dwie zygzakowate sprężyny, ciemny cień i jasny połysk.
    loops = 4
    for cx in (w * 0.3, w * 0.7):
        pts = []
        for i in range(loops * 2 + 1):
            yy = h_full - base_h - coil_h * i / (loops * 2)
            xx = cx + (-14 if i % 2 else 14) * (0 if i in (0, loops * 2) else 1)
            pts.append((xx, yy))
        pygame.draw.lines(surf, OUTLINE, False, pts, 9)
        pygame.draw.lines(surf, (150, 146, 140), False, pts, 5)
        pygame.draw.lines(surf, (210, 206, 198), False, [(x - 1, y - 1) for x, y in pts], 2)
    # Deska na górze.
    board = pygame.Rect(2, y0, w - 4, board_h)
    pygame.draw.rect(surf, (164, 108, 60), board, border_radius=5)
    pygame.draw.line(surf, (200, 146, 96), (8, y0 + 4), (w - 8, y0 + 4), 3)
    pygame.draw.rect(surf, OUTLINE, board, 4, border_radius=5)
    for nx in (12, w - 14):
        pygame.draw.circle(surf, (70, 62, 56), (nx, y0 + board_h // 2), 3)
    return pygame.transform.smoothscale(surf, (SPRING_W, SPRING_H))
