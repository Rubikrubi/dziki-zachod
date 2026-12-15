"""Efekty wizualne świata gry: napisy, pierścienie, cząsteczki, kratery
i animacje pokonanych przeciwników. Nie wpływają na wynik symulacji
(poza kraterem, który jest też pułapką na wrogów)."""

from __future__ import annotations

import math
from dataclasses import dataclass

import pygame

from gamemath import clamp
from tuning import DEFEAT_GRAVITY, DEFEAT_KNOCK_LIFE, WHITE

# Animacja napisów nagród: krótkie „pop” przy pojawieniu i hamujące wznoszenie.
POPUP_RISE_PX = 26.0
POPUP_RISE_MS = 520
POPUP_POP_MS = 150
POPUP_POP_SCALE = 0.32


@dataclass
class Crater:
    x: float
    top: float
    created_at: int
    width: float = 112.0

    def catches(self, rect: pygame.Rect) -> bool:
        # Wróg musi rzeczywiście wejść środkiem nad otwór. Dzięki temu nie
        # wpada do niego tylko dlatego, że musnął krawędź szerokim sprite'em.
        safe_half = max(20.0, self.width * .5 - rect.width * .24)
        near_surface = self.top - 12 <= rect.bottom <= self.top + 18
        return near_surface and abs(rect.centerx - self.x) <= safe_half


@dataclass
class Popup:
    text: str
    x: float
    y: float
    until: int
    color: tuple = WHITE
    # Chwila pojawienia się napisu; 0 = napis statyczny (bez wejścia i wznoszenia).
    born: int = 0

    def motion(self, now: int) -> tuple[float, float]:
        """Zwraca (wzniesienie w px, skalę) dla animacji wejścia napisu.

        Napis „wyskakuje” lekko powiększony i płynnie unosi się w górę,
        hamując — dzięki temu seria nagród nie zlewa się w jedną plamę.
        """
        if not self.born:
            return 0.0, 1.0
        age = max(0, now - self.born)
        rise = POPUP_RISE_PX * (1.0 - (1.0 - clamp(age / POPUP_RISE_MS, 0.0, 1.0)) ** 3)
        pop = 1.0 - clamp(age / POPUP_POP_MS, 0.0, 1.0)
        return rise, 1.0 + POPUP_POP_SCALE * pop * pop


@dataclass
class Ring:
    """Rozszerzający się pierścień — feedback trafień, wybuchów, odbić."""
    x: float
    y: float
    r0: float
    r1: float
    life: float
    color: tuple
    width: int = 3
    age: float = 0.0

    def update(self, dt: float):
        self.age += dt

    @property
    def active(self) -> bool:
        return self.age < self.life

    def draw(self, surface, cam_x, cam_y):
        p = clamp(self.age / self.life, 0.0, 1.0)
        r = self.r0 + (self.r1 - self.r0) * (1.0 - (1.0 - p) ** 2)  # ease-out
        alpha = int(200 * (1.0 - p))
        w = max(1, int(self.width * (1.0 - p * 0.6)))
        ring = ring_surface(int(r), tuple(self.color[:3]), alpha, w)
        surface.blit(ring, (int(self.x - cam_x - ring.get_width() / 2),
                            int(self.y - cam_y - ring.get_height() / 2)))


_RING_SURFACES: dict[tuple, pygame.Surface] = {}


def ring_surface(radius: int, color: tuple, alpha: int, width: int) -> pygame.Surface:
    """Pierścień z cache (promień co 2 px, alfa kwantowana do 16 stopni).

    Bez cache każdy pierścień alokował nową powierzchnię w każdej klatce.
    """
    radius = max(1, radius // 2 * 2)
    level = clamp(int(alpha) >> 4, 0, 15)
    key = (radius, color, level, width)
    ring = _RING_SURFACES.get(key)
    if ring is None:
        if len(_RING_SURFACES) > 600:
            _RING_SURFACES.clear()
        ring = pygame.Surface((radius * 2 + 4, radius * 2 + 4), pygame.SRCALPHA)
        pygame.draw.circle(ring, (*color, level * 17), ring.get_rect().center, radius, width)
        _RING_SURFACES[key] = ring
    return ring


@dataclass
class Particle:
    x: float
    y: float
    vx: float
    vy: float
    color: tuple
    size: float
    life: float
    age: float = 0.0

    def update(self, dt: float):
        self.age += dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.vy += 360 * dt
        self.vx *= max(0.0, 1.0 - dt * 1.8)

    @property
    def active(self) -> bool:
        return self.age < self.life

    def draw(self, surface, cam_x, cam_y):
        progress = clamp(self.age / self.life, 0.0, 1.0)
        radius = max(1, int(self.size * (1.0 - progress * 0.65)))
        alpha = int(255 * (1.0 - progress))
        dot = particle_dot(radius, self.color, alpha)
        surface.blit(dot, (int(self.x - cam_x - radius - 1), int(self.y - cam_y - radius - 1)))


_PARTICLE_DOTS: dict[tuple, pygame.Surface] = {}


def particle_dot(radius: int, color: tuple, alpha: int) -> pygame.Surface:
    """Kropka cząsteczki z pamięci podręcznej.

    Wybuch to kilkadziesiąt cząstek rysowanych co klatkę; bez cache każda
    tworzyła nową powierzchnię. Alfa jest kwantowana do 16 stopni, więc
    liczba wariantów pozostaje mała.
    """
    level = clamp(int(alpha) >> 4, 0, 15)
    key = (radius, tuple(color[:3]), level)
    dot = _PARTICLE_DOTS.get(key)
    if dot is None:
        if len(_PARTICLE_DOTS) > 2000:
            _PARTICLE_DOTS.clear()
        dot = pygame.Surface((radius * 2 + 2, radius * 2 + 2), pygame.SRCALPHA)
        pygame.draw.circle(dot, (*key[1], level * 17), (radius + 1, radius + 1), radius)
        _PARTICLE_DOTS[key] = dot
    return dot


@dataclass
class Puff:
    """Miękki kłąb kurzu: rozpływa się na boki, rośnie i blednie.

    W odróżnieniu od `Particle` nie spada — szybko wytraca pęd i lekko się
    unosi, więc czyta się jak pył wzbity butami, a nie jak odłamki.
    """
    x: float
    y: float
    vx: float
    vy: float
    color: tuple
    size: float          # promień początkowy
    grow: float          # o ile promień urośnie w ciągu życia
    life: float
    alpha: int = 170
    age: float = 0.0

    def update(self, dt: float):
        self.age += dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        damping = max(0.0, 1.0 - dt * 4.5)
        self.vx *= damping
        self.vy = self.vy * damping - 16.0 * dt

    @property
    def active(self) -> bool:
        return self.age < self.life

    def draw(self, surface, cam_x, cam_y):
        progress = clamp(self.age / self.life, 0.0, 1.0)
        radius = max(2, int(self.size + self.grow * (1.0 - (1.0 - progress) ** 2)))
        alpha = int(self.alpha * (1.0 - progress) ** 1.5)
        dot = puff_dot(radius, self.color, alpha)
        half = dot.get_width() // 2
        surface.blit(dot, (int(self.x - cam_x) - half, int(self.y - cam_y) - half))


_PUFF_DOTS: dict[tuple, pygame.Surface] = {}


def puff_dot(radius: int, color: tuple, alpha: int) -> pygame.Surface:
    """Kłąb o miękkiej krawędzi: trzy współśrodkowe koła o rosnącym kryciu."""
    level = clamp(int(alpha) >> 3, 0, 31)
    key = (radius, tuple(color[:3]), level)
    dot = _PUFF_DOTS.get(key)
    if dot is None:
        if len(_PUFF_DOTS) > 3000:
            _PUFF_DOTS.clear()
        size = radius * 2 + 2
        dot = pygame.Surface((size, size), pygame.SRCALPHA)
        center = (radius + 1, radius + 1)
        peak = level * 8
        for scale, strength in ((1.0, 0.34), (0.74, 0.66), (0.46, 1.0)):
            pygame.draw.circle(dot, (*key[1], int(peak * strength)), center,
                               max(1, int(radius * scale)))
        _PUFF_DOTS[key] = dot
    return dot


@dataclass
class PickupFx:
    """Zebrany przedmiot: wyskakuje w górę, obraca się i znika.

    Sam przedmiot znika z planszy natychmiast (logika gry), a ten efekt
    domyka gest zbierania — nagroda nie „wyparowuje” w pół klatki.
    """
    image: pygame.Surface
    x: float              # środek obrazu w świecie
    y: float
    spin: bool = False    # moneta wiruje wokół osi pionowej
    rise: float = 46.0
    life: float = 0.42
    age: float = 0.0

    def update(self, dt: float):
        self.age += dt

    @property
    def active(self) -> bool:
        return self.age < self.life

    def draw(self, surface, cam_x, cam_y):
        progress = clamp(self.age / self.life, 0.0, 1.0)
        lift = self.rise * (1.0 - (1.0 - progress) ** 3)
        scale = 1.0 + 0.3 * (1.0 - progress) * min(1.0, progress * 8.0)
        width, height = self.image.get_size()
        w = width * scale
        if self.spin:
            # Trzy szybkie półobroty zwalniające ku końcowi.
            turn = (1.0 - (1.0 - progress) ** 2) * 3.0 * math.pi
            w *= max(0.14, abs(math.cos(turn)))
        img = pygame.transform.scale(self.image, (max(2, int(w)), max(2, int(height * scale))))
        if progress > 0.45:
            img.set_alpha(int(255 * (1.0 - (progress - 0.45) / 0.55)))
        surface.blit(img, (int(self.x - cam_x - img.get_width() / 2),
                           int(self.y - lift - cam_y - img.get_height() / 2)))


@dataclass
class DefeatFx:
    """Animacja pokonanego przeciwnika, niezależna od logiki gry.

    Zastrzelony wróg odlatuje z obrotem i spada poza kadr; nadepnięty zostaje
    spłaszczony w miejscu. Obraz to „klatka” wroga z chwili pokonania.
    """
    image: pygame.Surface
    x: float          # środek obrazu w świecie
    y: float
    vx: float = 0.0
    vy: float = 0.0
    spin: float = 0.0  # stopnie na sekundę
    squash: bool = False
    life: float = DEFEAT_KNOCK_LIFE
    age: float = 0.0
    angle: float = 0.0

    def update(self, dt: float):
        self.age += dt
        if self.squash:
            return
        self.vy += DEFEAT_GRAVITY * dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.angle += self.spin * dt

    @property
    def active(self) -> bool:
        return self.age < self.life

    def draw(self, surface, cam_x, cam_y):
        width, height = self.image.get_size()
        if self.squash:
            # Spłaszczenie zakotwiczone w stopach: dół obrazu nie odrywa się
            # od podłoża.
            k = clamp(self.age / 0.09, 0.0, 1.0)
            w = max(1, int(width * (1.0 + 0.32 * k)))
            h = max(1, int(height * (1.0 - 0.72 * k)))
            img = pygame.transform.scale(self.image, (w, h))
            left = self.x - w / 2
            top = self.y + height / 2 - h
        else:
            img = pygame.transform.rotate(self.image, self.angle)
            left = self.x - img.get_width() / 2
            top = self.y - img.get_height() / 2
        progress = clamp(self.age / self.life, 0.0, 1.0)
        fade_from = 0.55
        if progress > fade_from:
            img.set_alpha(int(255 * (1.0 - (progress - fade_from) / (1.0 - fade_from))))
        surface.blit(img, (int(left - cam_x), int(top - cam_y)))
