"""Czcionki gry i uzupełnianie polskich znaków, których brakuje w krojach ozdobnych."""

from __future__ import annotations

from pathlib import Path

import pygame


FONT_DIR = Path(__file__).resolve().parent / "assets" / "fonts"
WESTERN_FONT_FILE = FONT_DIR / "AlfaSlabOne-Regular.ttf"
# System typograficzny (menu/czcionka.txt):
#   Rye           — logo gry, nagłówki, nazwy lokacji
#   Roboto Slab   — menu, przyciski, HUD i napisy
#   Special Elite — dialogi, porady, listy i dokumenty (np. ekran twórców)
#   Smokum        — szyldy sklepów i plakaty WANTED
FONT_FILES = {
    "logo": FONT_DIR / "Rye-Regular.ttf",
    "menu": FONT_DIR / "RobotoSlab-Bold.ttf",
    "menu_regular": FONT_DIR / "RobotoSlab-Regular.ttf",
    "type": FONT_DIR / "SpecialElite-Regular.ttf",
    "sign": FONT_DIR / "Smokum-Regular.ttf",
}


def load_western_font(size: int) -> pygame.font.Font:
    """Wczytaj dołączony krój westernowy, z awaryjnym fontem systemowym."""
    try:
        return pygame.font.Font(str(WESTERN_FONT_FILE), size)
    except (FileNotFoundError, OSError, pygame.error):
        return pygame.font.SysFont("Rockwell Extra Bold", size, bold=True)


class PolishGlyphFont:
    """Nakładka na font, który nie ma części polskich liter (np. Rye).

    Brakujące ą ć ę ś ź ż (i wielkie) składamy z litery bazowej tego samego
    kroju oraz akcentu: kreskę bierzemy z „ó”/„Ó”, ogonek z odbitego
    przecinka, a kropkę rysujemy. Dzięki temu napisy zachowują styl kroju.
    """

    COMPOSE = {
        "ą": ("a", "ogonek"), "ę": ("e", "ogonek"), "ć": ("c", "acute"),
        "ś": ("s", "acute"), "ź": ("z", "acute"), "ż": ("z", "dot"),
        "Ą": ("A", "ogonek"), "Ę": ("E", "ogonek"), "Ć": ("C", "acute"),
        "Ś": ("S", "acute"), "Ź": ("Z", "acute"), "Ż": ("Z", "dot"),
    }

    def __init__(self, font: pygame.font.Font):
        self.font = font
        self._missing: dict[str, bool] = {}
        self._glyphs: dict[tuple, pygame.Surface] = {}

    def __getattr__(self, name):
        return getattr(self.font, name)

    def _is_missing(self, ch: str) -> bool:
        if ch not in self._missing:
            surf = self.font.render(ch, True, (255, 255, 255))
            self._missing[ch] = surf.get_bounding_rect().w == 0
        return self._missing[ch]

    def _needs_patch(self, text: str) -> bool:
        return any(ch in self.COMPOSE and self._is_missing(ch) for ch in text)

    def _glyph(self, ch: str, color) -> pygame.Surface:
        key = (ch, tuple(color))
        cached = self._glyphs.get(key)
        if cached is not None:
            return cached
        base_ch, accent = self.COMPOSE[ch]
        upper = ch.isupper()
        base = self.font.render(base_ch, True, color)
        w, h = base.get_size()
        out = pygame.Surface((w, h), pygame.SRCALPHA)
        out.blit(base, (0, 0))
        brect = base.get_bounding_rect()

        accented = self.font.render("Ó" if upper else "ó", True, color)
        plain_top = self.font.render("O" if upper else "o", True, color).get_bounding_rect().top
        acc_full = accented.get_bounding_rect()
        acc_h = max(1, plain_top - acc_full.top - 1)
        acc_strip = accented.subsurface(pygame.Rect(0, acc_full.top, accented.get_width(), acc_h))
        acc_box = acc_strip.get_bounding_rect()
        # Odstęp akcentu od litery bierzemy z „ó”, ale liczymy go od góry litery bazowej.
        gap = plain_top - (acc_full.top + acc_box.bottom)
        acc_bottom = brect.top - gap

        if accent == "acute" and acc_box.w:
            mark = acc_strip.subsurface(acc_box)
            out.blit(mark, (brect.centerx - acc_box.w // 2, acc_bottom - acc_box.h))
        elif accent == "dot":
            r = max(2, int(min(acc_box.h, acc_box.w or acc_box.h) * 0.42)) if acc_box.h else max(2, h // 14)
            pygame.draw.circle(out, color, (brect.centerx, acc_bottom - r), r)
        elif accent == "ogonek":
            comma = self.font.render(",", True, color)
            crect = comma.get_bounding_rect()
            if crect.w:
                hook = pygame.transform.flip(comma.subsurface(crect), True, False)
                scale = 0.8
                hook = pygame.transform.smoothscale(
                    hook, (max(1, int(crect.w * scale)), max(1, int(crect.h * scale))))
                x = brect.right - hook.get_width() - max(1, brect.w // 10)
                y = min(h - hook.get_height(), brect.bottom - hook.get_height() // 4)
                out.blit(hook, (x, y))
        self._glyphs[key] = out
        return out

    def _segments(self, text: str):
        run = ""
        for ch in text:
            if ch in self.COMPOSE and self._is_missing(ch):
                if run:
                    yield False, run
                    run = ""
                yield True, ch
            else:
                run += ch
        if run:
            yield False, run

    def size(self, text: str):
        if not self._needs_patch(text):
            return self.font.size(text)
        width = 0
        for patched, part in self._segments(text):
            width += self._glyph(part, (255, 255, 255)).get_width() if patched else self.font.size(part)[0]
        return width, self.font.get_height()

    def render(self, text, antialias, color, bgcolor=None, *args):
        if not self._needs_patch(text):
            if bgcolor is None:
                return self.font.render(text, antialias, color)
            return self.font.render(text, antialias, color, bgcolor, *args)
        parts = []
        for patched, part in self._segments(text):
            parts.append(self._glyph(part, color) if patched else self.font.render(part, antialias, color))
        width = sum(p.get_width() for p in parts)
        out = pygame.Surface((max(1, width), self.font.get_height()), pygame.SRCALPHA)
        if bgcolor is not None:
            out.fill(bgcolor)
        x = 0
        for p in parts:
            out.blit(p, (x, 0))
            x += p.get_width()
        return out


def load_game_font(role: str, size: int):
    """Wczytaj krój dla danej roli; brak pliku nie może zatrzymać gry."""
    path = FONT_FILES.get(role)
    if path is not None:
        try:
            return PolishGlyphFont(pygame.font.Font(str(path), size))
        except (FileNotFoundError, OSError, pygame.error):
            pass
    return load_western_font(size)
