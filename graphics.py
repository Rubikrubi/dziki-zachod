# -*- coding: utf-8 -*-
"""Grafiki pomocnicze: tła, winiety, cienie i pamięć grafik własnych obiektów."""

from __future__ import annotations

import math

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
    """Przygotuj ilustrację tytułową i strefy o wyższym kontraście pod menu."""
    try:
        source = pygame.image.load(str(ASSET_DIR / "title_canyon.png")).convert()
        source_area = pygame.Rect(0, 0, WIDTH, HEIGHT).fit(source.get_rect())
        source_area.center = source.get_rect().center
        scaled = pygame.transform.smoothscale(source.subsurface(source_area), (WIDTH, HEIGHT))
        background = make_pastel_background(scaled, PASTEL_BG_TINTS["bg_canyon"])
    except (OSError, pygame.error):
        if assets is not None:
            background = assets.bg["bg_town"].copy()
        else:
            background = pygame.Surface((WIDTH, HEIGHT))
            background.fill((72, 43, 39))

    left = pygame.Surface((WIDTH, 1), pygame.SRCALPHA)
    for x in range(WIDTH):
        dim = clamp((700 - x) / 550, 0.0, 1.0)
        left.set_at((x, 0), (22, 13, 20, round(174 * dim ** 1.3)))
    background.blit(pygame.transform.scale(left, (WIDTH, HEIGHT)), (0, 0))

    edges = pygame.Surface((1, HEIGHT), pygame.SRCALPHA)
    for y in range(HEIGHT):
        bottom = clamp((y - 385) / (HEIGHT - 385), 0.0, 1.0)
        top = clamp((115 - y) / 115, 0.0, 1.0)
        edges.set_at((0, y), (22, 13, 20, round(156 * bottom ** 1.2 + 57 * top)))
    background.blit(pygame.transform.scale(edges, (WIDTH, HEIGHT)), (0, 0))
    return background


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
