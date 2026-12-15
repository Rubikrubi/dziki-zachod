"""Warstwa atmosfery kadru: dynamiczne światło, promienie słońca i kinowe pasy.

Moduł jest czysto wizualny — nie wpływa na symulację ani na wynik gry.
Wszystkie kosztowne powierzchnie są budowane raz i trzymane w pamięci
podręcznej, więc w pętli gry zostają jedynie tanie operacje blit.
"""

from __future__ import annotations

import math
import random
import zlib

import pygame

from gamemath import clamp

# Liczba poziomów jasności poświaty. Powierzchnie BLEND_ADD nie uwzględniają
# kanału alfa, dlatego jasność kwantujemy i każdy poziom ma własny sprite.
GLOW_LEVELS = 8
# Kinowe pasy na górze i dole kadru przy wejściu na poziom i jego zakończeniu.
LETTERBOX_PX = 46
LETTERBOX_IN_MS = 1800
LETTERBOX_EASE_MS = 520
# Promienie słońca: krycie bazowe i amplituda powolnego „oddechu”.
RAYS_ALPHA = 78
RAYS_BREATH = 18

_glow_cache: dict[tuple[int, tuple[int, int, int], int], pygame.Surface] = {}
_rays_cache: dict[tuple[int, int], pygame.Surface] = {}
_bars_cache: dict[tuple[int, int], pygame.Surface] = {}
_grain_cache: dict[tuple[int, int], pygame.Surface] = {}
_grade_cache: dict[tuple, pygame.Surface] = {}
_foreground_cache: dict[tuple, pygame.Surface] = {}
_glint_cache: dict[tuple[int, int], pygame.Surface] = {}

# Ziarno filmowe: krycie (0-255) i co ile ms ziarno „przeskakuje”.
GRAIN_ALPHA = 13
GRAIN_STEP_MS = 42
GRAIN_TILE = 192
# Połysk znajdziek: długość cyklu i czas trwania błysku (ms).
GLINT_CYCLE_MS = 2600
GLINT_MS = 340
GLINT_KINDS = ("coin", "gem", "artifact")
# Pierwszy plan: sylwetki przy dolnej krawędzi przesuwane szybciej niż teren.
FOREGROUND_PARALLAX = 1.35
FOREGROUND_HEIGHT = 84
FOREGROUND_ALPHA = 210

# Korekcja barw lokacji: mnożnik RGB (lekko ociepla lub ochładza kadr)
# oraz addytywne „podniesienie cieni”, które nadaje obrazowi filmowy ton.
GRADES = {
    "desert": ((255, 244, 226), (10, 5, 0)),
    "night": ((214, 222, 255), (4, 6, 16)),
    "underground": ((246, 236, 220), (12, 7, 2)),
    "snow": ((232, 242, 255), (4, 8, 14)),
    "town": ((255, 240, 222), (8, 4, 0)),
}


def glow_sprite(radius: int, color: tuple, level: int = GLOW_LEVELS) -> pygame.Surface:
    """Miękka, addytywna kula światła (rysowana z BLEND_ADD)."""
    radius = max(2, int(radius))
    level = int(clamp(level, 1, GLOW_LEVELS))
    key = (radius, tuple(color[:3]), level)
    surf = _glow_cache.get(key)
    if surf is not None:
        return surf
    if len(_glow_cache) > 256:
        _glow_cache.clear()
    size = radius * 2
    surf = pygame.Surface((size, size))
    surf.fill((0, 0, 0))
    strength = level / GLOW_LEVELS
    steps = max(6, min(28, radius // 2))
    for i in range(steps, 0, -1):
        t = i / steps
        # Spadek zbliżony do kwadratowego: jasny rdzeń, długi miękki ogon.
        k = (1.0 - t) ** 2 * strength
        col = tuple(int(c * k) for c in color[:3])
        pygame.draw.circle(surf, col, (radius, radius), max(1, int(radius * t)))
    _glow_cache[key] = surf
    return surf


def add_light(surface, x: float, y: float, radius: float, color: tuple, intensity: float = 1.0):
    """Dodaj punktowe światło w pozycji ekranowej (x, y)."""
    if intensity <= 0.02:
        return
    level = int(round(clamp(intensity, 0.0, 1.0) * GLOW_LEVELS))
    if level <= 0:
        return
    glow = glow_sprite(int(radius), color, level)
    r = glow.get_width() // 2
    surface.blit(glow, (int(x) - r, int(y) - r), special_flags=pygame.BLEND_ADD)


def sun_rays(width: int, height: int) -> pygame.Surface:
    """Ukośne smugi światła padające z lewego górnego rogu."""
    key = (width, height)
    surf = _rays_cache.get(key)
    if surf is not None:
        return surf
    # Malujemy w ćwiartce rozdzielczości i powiększamy wygładzająco:
    # krawędzie smug same się rozmywają, a budowa trwa ułamek sekundy.
    sw, sh = max(8, width // 4), max(8, height // 4)
    small = pygame.Surface((sw, sh), pygame.SRCALPHA)
    beams = ((0.10, 0.07, 255), (0.28, 0.045, 190), (0.43, 0.09, 230),
             (0.62, 0.05, 160), (0.80, 0.075, 140))
    slant = sh * 0.75
    for start, thickness, strength in beams:
        x0 = start * sw
        w = thickness * sw
        for layer in range(4):
            grow = w * (1.0 + layer * 0.7)
            a = int(strength * (0.32 - layer * 0.07))
            if a <= 0:
                continue
            poly = [(x0 - grow * .5, 0), (x0 + grow * .5, 0),
                    (x0 + grow * 1.6 + slant, sh), (x0 - grow * .2 + slant, sh)]
            layer_surf = pygame.Surface((sw, sh), pygame.SRCALPHA)
            pygame.draw.polygon(layer_surf, (255, 226, 160, a), poly)
            small.blit(layer_surf, (0, 0))
    # Wygaszenie ku dołowi: światło gaśnie w kurzu nad ziemią.
    fade = pygame.Surface((sw, sh), pygame.SRCALPHA)
    for y in range(sh):
        keep = 1.0 - (y / sh) ** 1.4
        fade.fill((255, 255, 255, int(255 * keep)), (0, y, sw, 1))
    small.blit(fade, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    surf = pygame.transform.smoothscale(small, (width, height))
    _rays_cache[key] = surf
    return surf


def _bar(width: int, height: int) -> pygame.Surface:
    key = (width, height)
    surf = _bars_cache.get(key)
    if surf is None:
        surf = pygame.Surface((width, max(1, height)))
        surf.fill((6, 4, 3))
        _bars_cache[key] = surf
    return surf


def ease_out(t: float) -> float:
    t = clamp(t, 0.0, 1.0)
    return 1.0 - (1.0 - t) ** 3


def letterbox_amount(scene_age: int | None, done_elapsed: int | None) -> float:
    """Wysunięcie kinowych pasów (0..1) dla wieku sceny i końca poziomu."""
    amount = 0.0
    if scene_age is not None and scene_age < LETTERBOX_IN_MS:
        # Pasy są w kadrze od startu i chowają się po zniknięciu planszy tytułowej.
        hide_from = LETTERBOX_IN_MS - LETTERBOX_EASE_MS
        amount = 1.0 if scene_age < hide_from else 1.0 - ease_out((scene_age - hide_from) / LETTERBOX_EASE_MS)
    if done_elapsed is not None:
        amount = max(amount, ease_out(done_elapsed / LETTERBOX_EASE_MS))
    return clamp(amount, 0.0, 1.0)


def draw_letterbox(surface, amount: float, caption: pygame.Surface | None = None):
    """Kinowe pasy; `caption` (np. nazwa rozdziału) pojawia się w dolnym pasie."""
    if amount <= 0.01:
        return
    h = int(LETTERBOX_PX * amount)
    if h <= 0:
        return
    w, full_h = surface.get_size()
    bar = _bar(w, h)
    surface.blit(bar, (0, 0))
    surface.blit(bar, (0, full_h - h))
    # Cienka złota linia na wewnętrznej krawędzi pasów.
    line_col = (int(150 * amount), int(112 * amount), int(52 * amount))
    pygame.draw.line(surface, line_col, (0, h), (w, h))
    pygame.draw.line(surface, line_col, (0, full_h - h - 1), (w, full_h - h - 1))
    if caption is not None and amount > 0.6:
        cap = caption.copy()
        cap.set_alpha(int(255 * clamp((amount - 0.6) / 0.4, 0.0, 1.0)))
        surface.blit(cap, (w // 2 - cap.get_width() // 2, full_h - h + (h - cap.get_height()) // 2))


class Atmosphere:
    """Stan atmosfery jednej sceny: wybór efektów zależny od lokacji."""

    def __init__(self, world):
        theme = getattr(world, "theme", {}) or {}
        bg = str(theme.get("bg", "")).casefold()
        tile = str(theme.get("tile", ""))
        weather = getattr(world, "weather", "clear")
        underground = tile == "stone" or "mine" in bg or "shaft" in bg or "cave" in bg or "jaskin" in bg
        self.night = "night" in bg or "storm" in bg or weather == "rain"
        self.rays = weather == "clear" and not underground and not self.night
        # W ciemnych lokacjach światła dynamiczne świecą mocniej.
        self.dark = self.night or underground
        if self.night:
            self.grade = "night"
        elif underground:
            self.grade = "underground"
        elif weather == "snow":
            self.grade = "snow"
        elif tile == "dirt":
            self.grade = "town"
        else:
            self.grade = "desert"

    def draw_foreground(self, surface, cam_x: float, cam_y: float, world_h: float):
        """Sylwetki pierwszego planu przy dolnej krawędzi kadru.

        Przesuwają się w poziomie szybciej niż teren, co
        buduje głębię sceny bez zasłaniania postaci.
        """
        w, h = surface.get_size()
        strip = foreground_strip(self.grade)
        bob = 0  # pionowa paralaksa dawała skoki przy zawijaniu
        y = int(h - strip.get_height() + 20 + bob)
        sw = strip.get_width()
        ox = int(cam_x * FOREGROUND_PARALLAX) % sw
        surface.blit(strip, (-ox, y))
        if sw - ox < w:
            surface.blit(strip, (sw - ox, y))

    def draw_glints(self, world, surface, cam_x: float, cam_y: float, now: int):
        """Przelotne błyski na monetach, klejnotach i artefaktach."""
        w, h = surface.get_size()
        for it in world.pickups:
            if not it.active or it.kind not in GLINT_KINDS:
                continue
            sx, sy = it.x - cam_x, it.y - cam_y
            if not (-30 < sx < w + 30 and -30 < sy < h + 30):
                continue
            t = (now + int(it.phase * 1000)) % GLINT_CYCLE_MS
            if t >= GLINT_MS:
                continue
            k = math.sin(math.pi * t / GLINT_MS)
            bob = math.sin(now / 500 + it.phase) * 6
            size = 13 if it.kind == "coin" else 17
            draw_glint(surface, sx + 6, sy + bob - 7, size, k)

    def draw_grade(self, surface):
        mult, lift = grade_surfaces(surface.get_size(), self.grade)
        surface.blit(mult, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
        surface.blit(lift, (0, 0), special_flags=pygame.BLEND_RGB_ADD)

    def draw_world_lights(self, session, surface, cam_x: float, cam_y: float, now: int):
        """Addytywne światła dynamiczne: pociski, wystrzały, lonty, wybuchy."""
        dark_boost = 1.35 if self.dark else 1.0
        for b in session.bullets:
            col = (255, 200, 90) if getattr(b, "dumdum", False) else (255, 170, 80)
            add_light(surface, b.rect.centerx - cam_x, b.rect.centery - cam_y, 30, col, 0.55 * dark_boost)
        for projectile in session.enemy_projectiles:
            if getattr(projectile, "active", True) and getattr(projectile, "kind", "") == "bullet":
                add_light(surface, projectile.x - cam_x, projectile.y - cam_y, 26, (255, 120, 70), 0.5 * dark_boost)
        if now < session.muzzle_until:
            k = clamp((session.muzzle_until - now) / 80, 0.0, 1.0)
            add_light(surface, session.muzzle_pos[0] - cam_x, session.muzzle_pos[1] - cam_y,
                      70 + 40 * k, (255, 170, 70), k * dark_boost)
        for s in session.sticks:
            flicker = 0.55 + 0.25 * math.sin(now * 0.05 + s.x) + 0.2 * math.sin(now * 0.031)
            add_light(surface, s.x - cam_x, s.bottom - cam_y - 34, 44, (255, 110, 40), flicker * dark_boost)
        for ring in session.rings:
            if ring.r1 < 60:
                continue
            p = clamp(ring.age / max(.001, ring.life), 0.0, 1.0)
            add_light(surface, ring.x - cam_x, ring.y - cam_y, ring.r1 * 1.4,
                      (255, 150, 60), (1.0 - p) ** 1.5 * dark_boost)

    def draw_sky_light(self, surface, now: int, reduced: bool):
        if not self.rays:
            return
        w, h = surface.get_size()
        rays = sun_rays(w, h)
        breath = 0.0 if reduced else math.sin(now * 0.0007) * RAYS_BREATH
        rays.set_alpha(int(clamp(RAYS_ALPHA + breath, 0, 255)))
        surface.blit(rays, (0, 0))


def film_grain(width: int, height: int) -> pygame.Surface:
    """Pełnoekranowe ziarno (z zapasem na przesunięcie), budowane raz."""
    key = (width, height)
    surf = _grain_cache.get(key)
    if surf is not None:
        return surf
    rng = random.Random(1873)
    tile = pygame.Surface((GRAIN_TILE, GRAIN_TILE), pygame.SRCALPHA)
    pixels = pygame.PixelArray(tile)
    for x in range(GRAIN_TILE):
        for y in range(GRAIN_TILE):
            v = rng.randint(0, 255)
            a = rng.randint(0, 255)
            pixels[x, y] = tile.map_rgb((v, v, v, a))
    del pixels
    surf = pygame.Surface((width + GRAIN_TILE, height + GRAIN_TILE), pygame.SRCALPHA)
    for x in range(0, surf.get_width(), GRAIN_TILE):
        for y in range(0, surf.get_height(), GRAIN_TILE):
            surf.blit(tile, (x, y))
    surf.set_alpha(GRAIN_ALPHA)
    _grain_cache[key] = surf
    return surf


def draw_grain(surface, now: int, animated: bool = True):
    w, h = surface.get_size()
    grain = film_grain(w, h)
    frame = (now // GRAIN_STEP_MS) if animated else 0
    rng = random.Random(frame)
    surface.blit(grain, (-rng.randrange(GRAIN_TILE), -rng.randrange(GRAIN_TILE)))


def grade_surfaces(size: tuple[int, int], grade: str) -> tuple[pygame.Surface, pygame.Surface]:
    key = (size, grade)
    pair = _grade_cache.get(key)
    if pair is None:
        mult, lift = GRADES[grade]
        m = pygame.Surface(size)
        m.fill(mult)
        a = pygame.Surface(size)
        a.fill(lift)
        pair = (m, a)
        _grade_cache[key] = pair
    return pair


def draw_glint(surface, x: float, y: float, size: float, k: float):
    """Czteroramienna gwiazdka połysku (k = 0..1 jasność), z cache."""
    if k <= 0.02:
        return
    r = max(2, int(size * k))
    level = clamp(int(k * 16), 1, 16)
    spark = _glint_cache.get((r, level))
    if spark is None:
        if len(_glint_cache) > 300:
            _glint_cache.clear()
        brightness = level / 16
        col = (int(255 * brightness), int(246 * brightness), int(200 * brightness))
        rect = pygame.Rect(0, 0, r * 2 + 4, r * 2 + 4)
        spark = pygame.Surface(rect.size)
        spark.fill((0, 0, 0))
        c = rect.center
        pygame.draw.line(spark, col, (c[0] - r, c[1]), (c[0] + r, c[1]), 2)
        pygame.draw.line(spark, col, (c[0], c[1] - r), (c[0], c[1] + r), 2)
        d = int(r * 0.45)
        pygame.draw.line(spark, col, (c[0] - d, c[1] - d), (c[0] + d, c[1] + d), 1)
        pygame.draw.line(spark, col, (c[0] - d, c[1] + d), (c[0] + d, c[1] - d), 1)
        pygame.draw.circle(spark, col, c, max(1, r // 4))
        _glint_cache[(r, level)] = spark
    c = spark.get_rect().center
    surface.blit(spark, (int(x) - c[0], int(y) - c[1]), special_flags=pygame.BLEND_ADD)


def foreground_strip(kind: str, height: int = FOREGROUND_HEIGHT) -> pygame.Surface:
    """Pasek sylwetek pierwszego planu (kamienie, trawa, kaktusy, stalagmity)."""
    key = (kind, height)
    surf = _foreground_cache.get(key)
    if surf is not None:
        return surf
    width = 1600
    # Stały seed per rodzaj: hash() zmienia się między uruchomieniami
    # (PYTHONHASHSEED), więc układ sylwetek losował się co start gry.
    rng = random.Random(zlib.crc32(kind.encode("utf-8")) & 0xFFFF)
    surf = pygame.Surface((width, height), pygame.SRCALPHA)
    col = {"night": (10, 10, 24), "underground": (18, 12, 8), "snow": (34, 40, 52)}.get(kind, (36, 20, 12))
    x = rng.randint(30, 120)
    while x < width - 60:
        choice = rng.random()
        base = height
        if kind == "underground" and choice < 0.45:
            w = rng.randint(18, 34)
            h = rng.randint(34, height - 8)
            pygame.draw.polygon(surf, col, [(x - w, base), (x - 2, base - h), (x + 2, base - h), (x + w, base)])
        elif kind in ("desert", "night") and choice < 0.28:
            h = rng.randint(46, height - 6)
            w = rng.randint(12, 17)
            pygame.draw.rect(surf, col, (x - w // 2, base - h, w, h), border_radius=w // 2)
            for side in (-1, 1):
                if rng.random() < 0.8:
                    ay = base - rng.randint(int(h * .35), int(h * .7))
                    ah = rng.randint(12, 22)
                    ax = x + side * (w // 2 + 9)
                    pygame.draw.rect(surf, col, (min(x, ax) - (w // 2 if side < 0 else -w // 2 + 4), ay, 14, 9))
                    pygame.draw.rect(surf, col, (ax - 5, ay - ah, 10, ah + 6), border_radius=5)
        elif choice < 0.65:
            w = rng.randint(40, 90)
            h = rng.randint(18, 42)
            pygame.draw.ellipse(surf, col, (x - w // 2, base - h, w, h * 2))
        else:
            for _ in range(rng.randint(5, 9)):
                gx = x + rng.randint(-18, 18)
                gh = rng.randint(14, 34)
                pygame.draw.line(surf, col, (gx, base), (gx + rng.randint(-10, 10), base - gh), 3)
        x += rng.randint(140, 320)
    # Miękkie przyciemnienie od dołu spaja sylwetki z krawędzią kadru.
    shade = pygame.Surface((width, height), pygame.SRCALPHA)
    for y in range(height):
        a = int(110 * (y / height) ** 2)
        shade.fill((*col, a), (0, y, width, 1))
    surf.blit(shade, (0, 0))
    surf.set_alpha(FOREGROUND_ALPHA)
    _foreground_cache[key] = surf
    return surf
