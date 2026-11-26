# -*- coding: utf-8 -*-
"""Proceduralne dekoracje w stylu malowanych teł.

Zastępują grafiki z atlasu Kenney: kamienie, krzaki szałwii, opuncje,
saguaro, płot, latarnię checkpointu i flagę mety. Każdy element ma
ciemnobrązowy kontur i stonowaną, ciepłą paletę teł.

Rysujemy w podwójnej rozdzielczości (płótno 256·skala) i zmniejszamy,
dzięki czemu skala z atlasu (`atlas(name, scale)`) daje podobny rozmiar.
"""

from __future__ import annotations

import math
import random

import pygame

from config import ASSET_DIR
from terrain_art import OUTLINE

OUT_W = 4  # grubość konturu na płótnie 2x


def _shade(color, f: float):
    return tuple(max(0, min(255, int(c * f))) for c in color)


def _finish(surf: pygame.Surface) -> pygame.Surface:
    """Przytnij do widocznej treści i zmniejsz z płótna 2x."""
    box = surf.get_bounding_rect()
    if box.w == 0 or box.h == 0:
        return pygame.Surface((1, 1), pygame.SRCALPHA)
    sub = surf.subsurface(box).copy()
    return pygame.transform.smoothscale(sub, (max(1, box.w // 2), max(1, box.h // 2)))


# ----------------------------------------------------------------- kamienie

def rock(u: int, variant: int = 0) -> pygame.Surface:
    rng = random.Random(f"rock:{variant}")
    surf = pygame.Surface((u, u), pygame.SRCALPHA)
    base = u - OUT_W - 1
    w, h = u * 0.82, u * rng.uniform(0.42, 0.55)
    x0 = (u - w) / 2
    pts = [(x0, base), (x0 + w * 0.06, base - h * 0.55), (x0 + w * 0.3, base - h * 0.95),
           (x0 + w * 0.6, base - h), (x0 + w * 0.88, base - h * 0.62), (x0 + w, base)]
    pts = [(x + rng.uniform(-2, 2), y + rng.uniform(-2, 1)) for x, y in pts]
    col = rng.choice(((178, 152, 126), (166, 146, 128), (186, 160, 128)))
    pygame.draw.polygon(surf, col, pts)
    # Cień po prawej stronie i jasna krawędź u góry z lewej.
    shadow = [(x0 + w * 0.55, base), pts[3], pts[4], pts[5]]
    pygame.draw.polygon(surf, _shade(col, 0.8), shadow)
    pygame.draw.lines(surf, _shade(col, 1.18), False,
                      [(x + 4, y + 5) for x, y in pts[1:4]], max(2, u // 40))
    if u > 60:
        cx = x0 + w * 0.45
        pygame.draw.lines(surf, _shade(col, 0.62), False,
                          [(cx, base - h * 0.75), (cx + w * 0.08, base - h * 0.45),
                           (cx + w * 0.04, base - h * 0.2)], 2)
    pygame.draw.polygon(surf, OUTLINE, pts, OUT_W)
    return _finish(surf)


# ------------------------------------------------------------------ rośliny

def sagebrush(u: int, variant: int = 0) -> pygame.Surface:
    """Kępa szałwii pustynnej: szarozielone kłęby na brązowych łodyżkach."""
    rng = random.Random(f"sage:{variant}")
    surf = pygame.Surface((u, u), pygame.SRCALPHA)
    base = u - OUT_W - 1
    puffs = []
    for i in range(7):
        x = u * (0.2 + 0.6 * i / 6) + rng.uniform(-u * 0.04, u * 0.04)
        top = 1.0 - abs(i - 3) / 3.5
        y = base - u * (0.16 + 0.2 * top) + rng.uniform(-u * 0.03, u * 0.03)
        puffs.append((x, y, u * rng.uniform(0.11, 0.15)))
    for x, y, r in puffs:
        pygame.draw.line(surf, OUTLINE, (x, y), (u / 2 + (x - u / 2) * 0.4, base), 6)
    for x, y, r in puffs:
        pygame.draw.circle(surf, OUTLINE, (x, y), r + OUT_W)
    dark, mid, light = (112, 118, 84), (146, 150, 108), (184, 184, 142)
    for x, y, r in puffs:
        pygame.draw.circle(surf, dark, (x, y), r)
    for x, y, r in puffs:
        pygame.draw.circle(surf, mid, (x - r * 0.15, y - r * 0.2), r * 0.78)
        pygame.draw.circle(surf, light, (x - r * 0.35, y - r * 0.4), r * 0.3)
    return _finish(surf)


def prickly_pear(u: int, variant: int = 0) -> pygame.Surface:
    """Opuncja z fioletowymi kwiatami (zastępuje „plantPurple” z atlasu)."""
    rng = random.Random(f"pear:{variant}")
    surf = pygame.Surface((u, u), pygame.SRCALPHA)
    base = u - OUT_W - 1
    green, dark = (130, 152, 94), (100, 122, 74)
    pads = [(u * 0.5, base - u * 0.2, u * 0.2, u * 0.26, 0),
            (u * 0.3, base - u * 0.38, u * 0.15, u * 0.2, 25),
            (u * 0.68, base - u * 0.42, u * 0.16, u * 0.21, -20)]
    for cx, cy, rx, ry, ang in pads:
        pad = pygame.Surface((int(rx * 2 + OUT_W * 2), int(ry * 2 + OUT_W * 2)), pygame.SRCALPHA)
        r = pad.get_rect()
        pygame.draw.ellipse(pad, OUTLINE, r)
        pygame.draw.ellipse(pad, green, r.inflate(-OUT_W * 2, -OUT_W * 2))
        pygame.draw.ellipse(pad, dark, r.inflate(-OUT_W * 2, -OUT_W * 2).move(3, 4), 3)
        for _ in range(4):
            px = rng.uniform(r.w * 0.3, r.w * 0.7)
            py = rng.uniform(r.h * 0.25, r.h * 0.75)
            pygame.draw.circle(pad, (226, 216, 170), (px, py), 1.5)
        pad = pygame.transform.rotate(pad, ang)
        surf.blit(pad, pad.get_rect(center=(cx, cy)))
    for cx, cy, rx, ry, ang in pads[1:]:
        fx, fy = cx + math.sin(math.radians(-ang)) * ry * 0.2, cy - ry - 2
        pygame.draw.circle(surf, OUTLINE, (fx, fy), u * 0.06 + 3)
        pygame.draw.circle(surf, (186, 96, 160), (fx, fy), u * 0.06)
        pygame.draw.circle(surf, (236, 190, 110), (fx, fy), u * 0.025)
    return _finish(surf)


def saguaro(u: int, variant: int = 0) -> pygame.Surface:
    """Kaktus saguaro w stonowanej zieleni teł."""
    surf = pygame.Surface((u, u), pygame.SRCALPHA)
    base = u - 1
    green, dark, light = (136, 152, 108), (108, 124, 84), (170, 184, 138)
    tw = u * 0.2
    parts = [
        pygame.Rect(u / 2 - tw / 2, u * 0.12, tw, base - u * 0.12),           # pień
        pygame.Rect(u * 0.18, u * 0.32, tw * 0.75, u * 0.3),                  # lewe ramię
        pygame.Rect(u * 0.66, u * 0.22, tw * 0.75, u * 0.3),                  # prawe ramię
    ]
    joints = [pygame.Rect(u * 0.18, u * 0.52, u * 0.3, tw * 0.7),
              pygame.Rect(u * 0.52, u * 0.42, u * 0.3, tw * 0.7)]
    for r in parts + joints:
        pygame.draw.rect(surf, OUTLINE, r.inflate(OUT_W * 2, OUT_W * 2), border_radius=int(r.w))
    for r in joints + parts:
        pygame.draw.rect(surf, green, r, border_radius=int(min(r.w, r.h) / 2))
    for r in parts:
        for k in (0.33, 0.66):
            x = r.left + r.w * k
            pygame.draw.line(surf, dark, (x, r.top + r.w * 0.5), (x, r.bottom - 4), 2)
        pygame.draw.line(surf, light, (r.left + 4, r.top + r.w * 0.5), (r.left + 4, r.bottom - 6), 2)
    return _finish(surf)


def fence(u: int, variant: int = 0) -> pygame.Surface:
    """Drewniany płot; żerdzie sięgają krawędzi, więc sąsiednie odcinki się łączą."""
    surf = pygame.Surface((u, u), pygame.SRCALPHA)
    base = u - 1
    wood, dark = (150, 104, 62), (112, 74, 42)
    rail_h = u * 0.1
    for y in (base - u * 0.42, base - u * 0.22):
        r = pygame.Rect(0, y, u, rail_h)
        pygame.draw.rect(surf, wood, r)
        pygame.draw.line(surf, dark, (0, r.bottom - 3), (u, r.bottom - 3), 3)
        pygame.draw.line(surf, OUTLINE, (0, r.top), (u, r.top), OUT_W)
        pygame.draw.line(surf, OUTLINE, (0, r.bottom), (u, r.bottom), OUT_W)
    for x in (u * 0.2, u * 0.72):
        r = pygame.Rect(x, base - u * 0.55, u * 0.1, u * 0.55)
        pygame.draw.rect(surf, wood, r, border_top_left_radius=4, border_top_right_radius=4)
        pygame.draw.line(surf, _shade(wood, 1.2), (r.left + 4, r.top + 6), (r.left + 4, r.bottom), 2)
        pygame.draw.rect(surf, OUTLINE, r, OUT_W, border_top_left_radius=4, border_top_right_radius=4)
    return _finish(surf)


# ---------------------------------------------------------- checkpoint i meta

POSTER_W, POSTER_H = 88, 128
POST_X = 44  # oś słupa na ekranie; grafika jest kotwiczona na niej
# Środek listu (na ekranie) — tam świeci poświata aktywnego checkpointu.
POSTER_CENTER = (44, 48)
POSTER_PORTRAIT = "bandit_walk1_v1.png"
_PORTRAIT: list = []


def _portrait(size: tuple[int, int]) -> pygame.Surface | None:
    """Głowa bandyty z grafiki wroga, w sepii jak stary druk."""
    if not _PORTRAIT:
        try:
            img = pygame.image.load(str(ASSET_DIR / POSTER_PORTRAIT))
            box = img.get_bounding_rect()
            head = img.subsurface(pygame.Rect(box.x, box.y, box.w, int(box.h * 0.5))).copy()
            gray = pygame.transform.grayscale(head)
            gray.fill((150, 112, 76, 255), special_flags=pygame.BLEND_RGBA_MULT)
            gray.fill((52, 30, 14, 0), special_flags=pygame.BLEND_RGBA_ADD)
            _PORTRAIT.append(gray)
        except (OSError, pygame.error):
            _PORTRAIT.append(None)
    src = _PORTRAIT[0]
    if src is None:
        return None
    k = min(size[0] / src.get_width(), size[1] / src.get_height())
    return pygame.transform.smoothscale(src, (int(src.get_width() * k), int(src.get_height() * k)))


def wanted_poster(caught: bool) -> pygame.Surface:
    """Słup z listem gończym. Aktywny checkpoint: czerwona pieczęć „ZŁAPANY”."""
    from fonts import load_game_font  # import lokalny: fonty wymagają pygame.init()

    s = 2
    w, h = POSTER_W * s, POSTER_H * s
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    px = POST_X * s
    wood = (140, 92, 54)
    # Kopczyk kamieni i słup.
    for cx, r in ((px - 16, 12), (px + 18, 11), (px + 1, 14)):
        pygame.draw.circle(surf, OUTLINE, (cx, h - r), r + 3)
        pygame.draw.circle(surf, (168, 146, 124), (cx, h - r), r)
    post = pygame.Rect(px - 8, 6, 16, h - 20)
    pygame.draw.rect(surf, wood, post, border_top_left_radius=4, border_top_right_radius=4)
    pygame.draw.line(surf, _shade(wood, 1.25), (post.left + 4, post.top + 6), (post.left + 4, post.bottom), 3)
    pygame.draw.rect(surf, OUTLINE, post, OUT_W, border_top_left_radius=4, border_top_right_radius=4)
    # Papier z poszarpanym brzegiem i lekkim przechyłem.
    pw, ph = 150, 170
    paper = pygame.Surface((pw + 12, ph + 12), pygame.SRCALPHA)
    rng = random.Random("wanted")
    edge = []
    for i in range(10):
        edge.append((6 + pw * i / 9, 6 + rng.uniform(0, 4)))
    for i in range(1, 12):
        edge.append((6 + pw - rng.uniform(0, 4), 6 + ph * i / 11))
    for i in range(1, 10):
        edge.append((6 + pw - pw * i / 9, 6 + ph - rng.uniform(0, 5)))
    for i in range(1, 11):
        edge.append((6 + rng.uniform(0, 4), 6 + ph - ph * i / 11))
    pygame.draw.polygon(paper, (234, 214, 168), edge)
    pygame.draw.polygon(paper, (214, 188, 138), [(x * 0.5 + (6 + pw / 2) * 0.5, y) for x, y in edge[-8:]])
    pygame.draw.polygon(paper, (120, 86, 52), edge, 3)
    ink = (70, 44, 26)
    title = load_game_font("sign", 42).render("WANTED", True, ink)
    paper.blit(title, title.get_rect(midtop=(6 + pw / 2, 10)))
    frame = pygame.Rect(6 + 26, 58, pw - 52, 66)
    pygame.draw.rect(paper, (222, 198, 150), frame)
    face = _portrait((frame.w - 8, frame.h - 4))
    if face is not None:
        paper.blit(face, face.get_rect(midbottom=(frame.centerx, frame.bottom)))
    pygame.draw.rect(paper, ink, frame, 3)
    reward = load_game_font("sign", 34).render("$500", True, ink)
    paper.blit(reward, reward.get_rect(midtop=(6 + pw / 2, frame.bottom + 4)))
    if caught:
        # Roboto Slab Bold ma pełne polskie znaki i jest czytelny w małym rozmiarze.
        red = (182, 34, 28)
        text = load_game_font("menu", 27).render("ZŁAPANY", True, red)
        stamp = pygame.Surface((text.get_width() + 20, text.get_height() + 8), pygame.SRCALPHA)
        stamp.blit(text, (10, 4))
        pygame.draw.rect(stamp, red, stamp.get_rect(), 5, border_radius=5)
        stamp = pygame.transform.rotate(stamp, 14)
        paper.blit(stamp, stamp.get_rect(center=(6 + pw / 2, 6 + ph * 0.55)))
    paper = pygame.transform.rotate(paper, -3)
    rect = paper.get_rect(center=(POSTER_CENTER[0] * s, POSTER_CENTER[1] * s))
    surf.blit(paper, rect)
    # Gwoździe w rogach.
    for nx, ny in ((rect.left + 14, rect.top + 14), (rect.right - 14, rect.top + 12)):
        pygame.draw.circle(surf, (70, 62, 56), (nx, ny), 4)
        pygame.draw.circle(surf, (176, 168, 158), (nx - 1, ny - 1), 1)
    return pygame.transform.smoothscale(surf, (POSTER_W, POSTER_H))


FLAG_W, FLAG_H = 84, 120
FLAG_POLE_X = 10


def _star(surf, center, r_out, r_in, color):
    cx, cy = center
    pts = []
    for i in range(10):
        r = r_out if i % 2 == 0 else r_in
        a = -math.pi / 2 + i * math.pi / 5
        pts.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
    pygame.draw.polygon(surf, color, pts)


def finish_flag(frame: int = 0) -> pygame.Surface:
    """Falująca flaga mety z motywem flagi bojowej Konfederacji."""
    s = 2
    w, h = FLAG_W * s, FLAG_H * s
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    px = FLAG_POLE_X * s
    # Podstawa z kamieni.
    for cx, r in ((px - 6, 12), (px + 20, 10), (px + 6, 14)):
        pygame.draw.circle(surf, OUTLINE, (cx, h - r), r + 3)
        pygame.draw.circle(surf, (168, 146, 124), (cx, h - r), r)
    pole = pygame.Rect(px - 5, 14, 10, h - 26)
    pygame.draw.rect(surf, (120, 82, 50), pole)
    pygame.draw.rect(surf, OUTLINE, pole, 3)
    pygame.draw.circle(surf, OUTLINE, (px, 12), 11)
    pygame.draw.circle(surf, (236, 186, 70), (px, 12), 8)
    pygame.draw.circle(surf, (255, 230, 150), (px - 2, 10), 3)
    phase = frame * math.pi / 2
    top_y, height, length = 26, 84, w - px - 10

    def cloth_point(u, v):
        wave = math.sin(u * 5 + phase) * 6 * u
        return px + 4 + u * length, top_y + wave + v * (height - 14 * u)

    # Krawędzie, ramiona krzyża i gwiazdy falują razem z tkaniną.
    steps = [i / 12 for i in range(13)]
    boundary = [cloth_point(u, 0) for u in steps]
    boundary.extend(cloth_point(u, 1) for u in reversed(steps))
    diagonals = ([cloth_point(u, u) for u in steps],
                 [cloth_point(u, 1 - u) for u in steps])

    cloth = pygame.Surface((w, h), pygame.SRCALPHA)
    cloth.fill((174, 47, 42))
    for color, width in (((240, 222, 194), 21), ((39, 61, 105), 15)):
        for diagonal in diagonals:
            pygame.draw.lines(cloth, color, False, diagonal, width)

    white = (255, 247, 225)
    for u in (0.12, 0.245, 0.37, 0.63, 0.755, 0.88):
        _star(cloth, cloth_point(u, u), 5.6, 2.4, white)
        _star(cloth, cloth_point(u, 1 - u), 5.6, 2.4, white)
    _star(cloth, cloth_point(0.5, 0.5), 5.6, 2.4, white)

    mask = pygame.Surface((w, h), pygame.SRCALPHA)
    pygame.draw.polygon(mask, (255, 255, 255, 255), boundary)
    cloth.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    surf.blit(cloth, (0, 0))
    pygame.draw.polygon(surf, OUTLINE, boundary, OUT_W)
    return pygame.transform.smoothscale(surf, (FLAG_W, FLAG_H))


# ------------------------------------------------------------------- serca

HEART_RED = (214, 62, 50)
HEART_EMPTY = (138, 104, 84)  # jaśniejsze, by było widać je na ciemnym HUD


def _heart_points(cx: float, cy: float, scale: float, steps: int = 72):
    """Klasyczna krzywa serca (parametryczna), środek w (cx, cy)."""
    pts = []
    for i in range(steps):
        t = math.tau * i / steps
        x = 16 * math.sin(t) ** 3
        y = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
        pts.append((cx + x * scale, cy - y * scale))
    return pts


def heart_icon(size: int, full: bool = True) -> pygame.Surface:
    """Serce z konturem, cieniem i połyskiem; puste serce jest ciemne i matowe."""
    s = 2
    w = size * s
    surf = pygame.Surface((w, w), pygame.SRCALPHA)
    ow = max(3, round(w * 0.07))
    scale = (w - ow * 2 - 2) / 34.0
    cx, cy = w / 2, w / 2 + scale * 1.5
    outer = _heart_points(cx, cy, scale)
    pygame.draw.polygon(surf, OUTLINE, outer)
    inner_scale = scale - ow / 17.0
    color = HEART_RED if full else HEART_EMPTY
    pygame.draw.polygon(surf, color, _heart_points(cx, cy, inner_scale))
    # Cień w prawej dolnej części.
    shade = pygame.Surface((w, w), pygame.SRCALPHA)
    pygame.draw.polygon(shade, (*_shade(color, 0.72), 255),
                        _heart_points(cx + scale * 2.2, cy + scale * 2.0, inner_scale * 0.9))
    mask = pygame.Surface((w, w), pygame.SRCALPHA)
    pygame.draw.polygon(mask, (255, 255, 255, 255), _heart_points(cx, cy, inner_scale))
    shade.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    base = pygame.Surface((w, w), pygame.SRCALPHA)
    pygame.draw.polygon(base, (*color, 255), _heart_points(cx, cy, inner_scale))
    base.blit(shade, (0, 0))
    # Wierzch serca jaśniejszy, jak na reszcie malowanych obiektów.
    pygame.draw.polygon(base, (*color, 255),
                        _heart_points(cx - scale * 1.2, cy - scale * 1.4, inner_scale * 0.82))
    base.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    surf.blit(base, (0, 0))
    if full:
        # Połysk: łuk i kropka w lewym górnym płacie.
        glint = (255, 214, 196)
        gx, gy = cx - scale * 8.5, cy - scale * 6.5
        pygame.draw.ellipse(surf, glint, (gx - scale * 3.2, gy - scale * 2.0, scale * 5.0, scale * 3.4))
        pygame.draw.circle(surf, glint, (gx + scale * 3.6, gy - scale * 2.4), max(1.5, scale * 1.0))
    else:
        pygame.draw.ellipse(surf, _shade(HEART_EMPTY, 1.25),
                            (cx - scale * 11, cy - scale * 8.5, scale * 5, scale * 3))
    return pygame.transform.smoothscale(surf, (size, size))


# --------------------------------------------------------------- rejestr nazw

# Nazwy dekoracji używane przez `Assets.decor`.
DECOR_BUILDERS = {
    "rock.png": rock,
    "bush.png": sagebrush,
    "plantPurple.png": prickly_pear,
    "cactus.png": saguaro,
    "fence.png": fence,
}
