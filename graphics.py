# -*- coding: utf-8 -*-
"""Generowane grafiki pomocnicze: tła pastelowe, winiety, deski, cienie i pamięć grafik własnych obiektów."""

from __future__ import annotations

import math
import random

import pygame

from collections import OrderedDict
from gamemath import clamp
from levels import TILE
from config import ASSET_DIR, HEIGHT, WIDTH


# Każde tło zachowuje własny nastrój, ale dostaje wspólne, blade pastelowe
# wykończenie. Wartości są celowo zebrane tutaj, żeby łatwo stroić paletę.
PASTEL_BG_TINTS = {
    "bg_canyon": (255, 240, 225),
    "bg_town": (255, 238, 226),
    "bg_mine": (240, 234, 228),
    "bg_night": (229, 226, 246),
    "bg_gorge": (252, 235, 226),
    "bg_bank": (253, 239, 224),
    "bg_shaft": (230, 235, 241),
    "bg_prairie": (252, 243, 222),
    "bg_fortress": (248, 231, 225),
    "bg_duel": (251, 233, 224),
    "bg_scorpion_canyon": (255, 238, 220),

    # Nowe tła rozdziału II
    "bg2_dusk_canyon": (255, 238, 220),
    "bg2_coal_town": (238, 236, 240),
    "bg2_silver_mine": (238, 242, 246),
    "bg2_night_market": (226, 222, 244),
    "bg2_vulture_peaks": (252, 234, 222),
    "bg2_vault": (253, 242, 222),
    "bg2_deep_shaft": (228, 232, 242),
    "bg2_storm_prairie": (232, 238, 246),
    "bg2_fort_court": (250, 238, 224),
    "bg2_grizzly_valley": (224, 222, 244),
}
PASTEL_COLOR_ALPHA = 118
PASTEL_WASH_ALPHA = 62

# Położenie szyldów na tłach przeskalowanych do 1280 × 720.
TOWN_SIGN_RECTS = (
    (207, 194, 157, 56),   # SALOON
    (561, 286, 115, 53),   # GENERAL STORE
    (874, 325, 113, 48),   # BANK
)
BACKGROUND_SIGN_RECTS = {
    "bg_town": TOWN_SIGN_RECTS,
    "bg_bank": ((356, 146, 210, 75),),  # BANK
}
TERRAIN_TINTS = {
    "stone": (255, 228, 208),
    "dirt": (255, 232, 212),
    "sand": (255, 246, 232),
    "grass": (246, 240, 214),
}
TUFT_COLORS = {
    "sand": (176, 152, 84),
    "stone": (150, 140, 92),
    "dirt": (156, 134, 76),
    "grass": (118, 150, 64),
}
_EDGE_SHADOWS: list = []


def terrain_edge_shadows():
    """Pionowe gradienty cienia dla odsłoniętych boków bryły terenu."""
    if not _EDGE_SHADOWS:
        w = 12
        left = pygame.Surface((w, TILE), pygame.SRCALPHA)
        for x in range(w):
            alpha = int(70 * (1 - x / w) ** 1.6)
            pygame.draw.line(left, (30, 16, 8, alpha), (x, 0), (x, TILE - 1))
        # Kontur odsłoniętej ściany, ciągły z obrysem zaokrąglonego wierzchu.
        pygame.draw.rect(left, (52, 32, 22, 255), (0, 0, 3, TILE))
        _EDGE_SHADOWS.extend((left, pygame.transform.flip(left, True, False)))
    return _EDGE_SHADOWS[0], _EDGE_SHADOWS[1]


_DROP_SHADOWS: dict = {}


def drop_shadow_strip(height: int = 18, alpha: int = 70) -> pygame.Surface:
    """Miękki cień rzucany na tło pod platformą lub nawisem terenu."""
    key = (height, alpha)
    cached = _DROP_SHADOWS.get(key)
    if cached is None:
        cached = pygame.Surface((TILE, height), pygame.SRCALPHA)
        for y in range(height):
            a = int(alpha * (1 - y / height) ** 1.8)
            pygame.draw.line(cached, (28, 14, 6, a), (0, y), (TILE - 1, y))
        _DROP_SHADOWS[key] = cached
    return cached


def world_rect_to_screen(rect: pygame.Rect, cam_x: float, cam_y: float) -> pygame.Rect:
    return rect.move(-int(cam_x), -int(cam_y))


def make_pastel_background(image: pygame.Surface, tint: tuple[int, int, int]) -> pygame.Surface:
    """Zmiękcza nasycenie i kontrast tła, nie ruszając sprite'ów gry."""
    gray = pygame.transform.grayscale(image)

    color_layer = image.copy()
    color_layer.set_alpha(PASTEL_COLOR_ALPHA)
    pastel = gray.copy()
    pastel.blit(color_layer, (0, 0))

    wash = pygame.Surface(image.get_size())
    wash.fill(tint)
    wash.set_alpha(PASTEL_WASH_ALPHA)
    pastel.blit(wash, (0, 0))
    return pastel.convert()


def build_vignette(w: int, h: int) -> pygame.Surface:
    """Miękka winieta budowana raz — ciemniejsze, cieplejsze rogi ekranu."""
    small_w, small_h = max(64, w // 4), max(36, h // 4)
    small = pygame.Surface((small_w, small_h), pygame.SRCALPHA)
    cx, cy = small_w / 2, small_h / 2
    max_d = math.hypot(cx, cy)
    small.lock()
    for y in range(small_h):
        for x in range(small_w):
            d = math.hypot(x - cx, y - cy) / max_d
            t = clamp((d - 0.52) / 0.48, 0.0, 1.0)
            a = int((t ** 1.7) * 150)
            if a:
                small.set_at((x, y), (14, 8, 16, a))
    small.unlock()
    return pygame.transform.smoothscale(small, (w, h))


_DANGER_VIGNETTES: dict[tuple[int, int], pygame.Surface] = {}


def danger_vignette(w: int, h: int) -> pygame.Surface:
    """Czerwona winieta ostatniego serca — budowana raz, przy pierwszym użyciu.

    Sięga tylko brzegów kadru, więc środek sceny (postać, wrogowie, pociski)
    pozostaje w pełni czytelny. Siłę pulsu ustawia rysujący przez set_alpha.
    """
    cached = _DANGER_VIGNETTES.get((w, h))
    if cached is None:
        small_w, small_h = max(64, w // 8), max(36, h // 8)
        small = pygame.Surface((small_w, small_h), pygame.SRCALPHA)
        small.fill((150, 16, 12, 0))
        cx, cy = small_w / 2, small_h / 2
        small.lock()
        for y in range(small_h):
            for x in range(small_w):
                # Odległość „prostokątna”: winieta trzyma się krawędzi ekranu.
                d = max(abs(x - cx) / cx, abs(y - cy) / cy) * 0.72 \
                    + math.hypot((x - cx) / cx, (y - cy) / cy) * 0.28 / math.sqrt(2) * 1.4
                t = clamp((d - 0.62) / 0.38, 0.0, 1.0)
                a = int((t ** 2.0) * 120)
                if a:
                    small.set_at((x, y), (150, 16, 12, a))
        small.unlock()
        cached = _DANGER_VIGNETTES[(w, h)] = pygame.transform.smoothscale(small, (w, h))
    return cached


def build_menu_background(assets=None) -> pygame.Surface:
    """Rysunkowe miasteczko używane również jako tło poziomu."""
    background = assets.bg["bg_town"].copy() if assets is not None else None
    if background is None:
        try:
            source = pygame.image.load(str(ASSET_DIR / "bg_town.png"))
            source = pygame.transform.smoothscale(source, (WIDTH, HEIGHT))
            background = make_pastel_background(source, PASTEL_BG_TINTS["bg_town"])
        except (FileNotFoundError, OSError, pygame.error, ValueError):
            pass
    if background is None:
        background = pygame.Surface((WIDTH, HEIGHT))
        background.fill((120, 70, 40))
    try:
        background = background.convert()
    except pygame.error:
        pass

    # Ciepły, ciemniejszy pas z lewej strony — czytelność szyldu i desek.
    shade = pygame.Surface((WIDTH, 1), pygame.SRCALPHA)
    for x in range(WIDTH):
        t = clamp(1.0 - x / (WIDTH * 0.62), 0.0, 1.0)
        shade.set_at((x, 0), (34, 16, 8, int(150 * t ** 1.4)))
    background.blit(pygame.transform.scale(shade, (WIDTH, HEIGHT)), (0, 0))
    return background


def build_wood_plank(size: tuple[int, int], seed: int = 0, tone: float = 1.0,
                     boards: int = 1) -> pygame.Surface:
    """Proceduralna, postrzępiona deska z usłojeniem (rysowana raz i cache'owana)."""
    w, h = size
    rng = random.Random(seed)
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    board_h = h / boards
    for b in range(boards):
        top = int(b * board_h)
        bottom = int((b + 1) * board_h)
        base = tuple(int(c * tone * rng.uniform(0.9, 1.08)) for c in (112, 72, 40))
        # Nieregularny obrys deski: lekko wyszczerbione końce.
        inset_l = rng.randint(0, 6)
        inset_r = rng.randint(0, 6)
        points = [
            (inset_l, top + 2), (w * 0.3, top + rng.randint(0, 2)),
            (w * 0.7, top + rng.randint(0, 3)), (w - 1 - inset_r, top + 1),
            (w - 1 - rng.randint(0, 4), (top + bottom) // 2),
            (w - 1 - inset_r, bottom - 2), (w * 0.6, bottom - 1 - rng.randint(0, 2)),
            (w * 0.25, bottom - 1), (inset_l + rng.randint(0, 3), bottom - 3),
            (rng.randint(0, 4), (top + bottom) // 2),
        ]
        pygame.draw.polygon(surf, (*base, 255), points)
        # Usłojenie: faliste, ciemniejsze i jaśniejsze żyłki.
        for _ in range(max(4, int((bottom - top) / 4))):
            gy = rng.uniform(top + 4, bottom - 4)
            amp = rng.uniform(0.5, 2.2)
            freq = rng.uniform(0.008, 0.03)
            phase = rng.uniform(0, math.tau)
            dark = rng.random() < 0.65
            col = tuple(max(0, min(255, int(c * (0.72 if dark else 1.22)))) for c in base)
            alpha = rng.randint(70, 150)
            pts = [(x, gy + math.sin(x * freq + phase) * amp) for x in range(8, w - 8, 12)]
            if len(pts) > 1:
                pygame.draw.lines(surf, (*col, alpha), False, pts, 1)
        # Sęki.
        for _ in range(rng.randint(0, 2)):
            kx = rng.randint(30, max(31, w - 30))
            ky = rng.randint(top + 8, max(top + 9, bottom - 8))
            pygame.draw.ellipse(surf, (*tuple(int(c * 0.55) for c in base), 200),
                                (kx - 7, ky - 3, 14, 6))
        # Fazowanie: jasna górna krawędź, ciemna dolna.
        pygame.draw.line(surf, (*tuple(min(255, int(c * 1.45)) for c in base), 170),
                         (inset_l + 3, top + 3), (w - inset_r - 4, top + 3), 2)
        pygame.draw.line(surf, (24, 12, 6, 210), (inset_l + 2, bottom - 3),
                         (w - inset_r - 3, bottom - 3), 3)
    return surf


def build_warmth(w: int, h: int) -> pygame.Surface:
    """Delikatny, ciepły filtr świetlny nakładany na całą scenę."""
    warm = pygame.Surface((1, 1), pygame.SRCALPHA)
    warm.fill((255, 198, 132, 13))
    return pygame.transform.scale(warm, (w, h))


# --------------------------- zasoby ---------------------------


class CustomArtCache:
    """Keep imported artwork in a bounded, least-recently-used cache."""

    def __init__(self, pixel_limit=12_000_000):
        self.pixel_limit = pixel_limit
        self.pixels = 0
        self.surfaces: OrderedDict[tuple, pygame.Surface] = OrderedDict()

    def get(self, key):
        surface = self.surfaces.get(key)
        if surface is not None:
            self.surfaces.move_to_end(key)
        return surface

    def __setitem__(self, key, surface):
        area = surface.get_width() * surface.get_height()
        previous = self.surfaces.pop(key, None)
        if previous is not None:
            self.pixels -= previous.get_width() * previous.get_height()
        if area > self.pixel_limit:
            return
        while self.pixels + area > self.pixel_limit:
            _, evicted = self.surfaces.popitem(last=False)
            self.pixels -= evicted.get_width() * evicted.get_height()
        self.surfaces[key] = surface
        self.pixels += area


def limit_sprite_size(size: tuple[int, int]) -> tuple[int, int]:
    width, height = max(1, int(size[0])), max(1, int(size[1]))
    scale = min(1.0, WIDTH / max(width, height))
    return max(1, round(width * scale)), max(1, round(height * scale))
