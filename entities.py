"""Obiekty świata gry: kafle, znajdźki, skrzynie, checkpointy, sklepy,
ruchome platformy i pociski gracza.

Proste kontenery stanu bez zależności od sesji gry.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import pygame

from gamemath import clamp
from tuning import BULLET_SPEED, DYNAMITE_FUSE_MS


@dataclass
class TileObj:
    rect: pygame.Rect
    frame: str
    kind: str = "solid"
    data: object = None
    # Głębokość warstwy terenu (0 = powierzchnia) — steruje cieniowaniem.
    depth: int = 0
    # Maska odsłoniętych boków: 1 = lewy, 2 = prawy (ciemniejszy brzeg).
    edges: int = 0


@dataclass
class Pickup:
    kind: str
    x: float
    y: float
    active: bool = True
    phase: float = 0.0
    custom_sprite: str | None = None
    custom_scale: float = 1.0

    @property
    def rect(self):
        return pygame.Rect(int(self.x - 18), int(self.y - 18), 36, 36)


@dataclass
class Chest:
    x: float
    bottom: float
    opened: bool = False

    @property
    def rect(self):
        return pygame.Rect(int(self.x - 28), int(self.bottom - 48), 56, 48)


@dataclass
class Checkpoint:
    x: float
    bottom: float
    active: bool = False

    @property
    def rect(self):
        return pygame.Rect(int(self.x - 32), int(self.bottom - 128), 64, 128)


@dataclass
class Shop:
    x: float
    bottom: float
    offer: str = "dumdum"
    purchased: bool = False
    next_try_at: int = 0

    @property
    def rect(self):
        return pygame.Rect(int(self.x - 64), int(self.bottom - 128), 128, 128)


class MovingPlatform:
    def __init__(self, x, y, axis, custom_sprite: str | None = None, custom_scale: float = 1.0):
        self.base = pygame.Vector2(x, y)
        # Kolizja zaczyna się dokładnie na górnej krawędzi grafiki platformy.
        # x/y to środek komórki 64x64, więc lewy-górny róg grafiki to -32/-32.
        self.rect = pygame.Rect(int(x - 32), int(y - 32), 64, 24)
        self.axis = axis
        self.custom_sprite = custom_sprite
        self.custom_scale = clamp(float(custom_scale), 0.03, 4.0)
        self.t = 0.0
        self.prev = self.rect.copy()

    def update(self, dt):
        self.t += dt
        self.prev = self.rect.copy()
        if self.axis == "x":
            off = math.sin(self.t * math.pi / 1.8) * 52
            self.rect.x = int(self.base.x - 32 + off)
            self.rect.y = int(self.base.y - 32)
        else:
            off = math.sin(self.t * math.pi / 2.0) * 44
            self.rect.x = int(self.base.x - 32)
            self.rect.y = int(self.base.y - 32 + off)


class CoinBox:
    def __init__(self, rect):
        self.rect = rect
        self.coins = 3


class Bullet:
    def __init__(self, x, y, direction, dumdum, now, damage=1):
        self.rect = pygame.Rect(int(x - 8), int(y - 4), 16, 8)
        self.x = float(self.rect.x)
        self.dir = direction
        self.dumdum = dumdum
        self.damage = max(1, int(damage))
        self.born = now
        self.active = True

    def destination(self, dt):
        self.x += self.dir * BULLET_SPEED * dt
        proposed = self.rect.copy()
        proposed.x = round(self.x)
        return proposed


class DynamiteStick:
    def __init__(self, x, bottom, now):
        self.x = x
        self.bottom = bottom
        self.explode_at = now + DYNAMITE_FUSE_MS
        self.active = True
