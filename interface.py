"""Small rendering primitives shared by the game and level editor."""

from functools import lru_cache

import pygame


PANEL = (32, 23, 23)
BORDER = (135, 94, 67)
ACCENT = (255, 201, 118)
PAPER = (255, 237, 208)
SECONDARY = (218, 189, 161)
MUTED = (177, 157, 148)


@lru_cache(maxsize=128)
def panel_surface(size, fill=PANEL, border=BORDER, radius=14):
    """Build a bevelled panel with a subtle vertical gradient."""
    image = pygame.Surface(size, pygame.SRCALPHA)
    bounds = image.get_rect()
    alpha = fill[3] if len(fill) == 4 else 255
    for y in range(bounds.height):
        light = 1.17 - 0.26 * y / max(1, bounds.height - 1)
        color = tuple(min(255, round(channel * light)) for channel in fill[:3])
        pygame.draw.line(image, (*color, alpha), (0, y), (bounds.width - 1, y))
    if radius:
        mask = pygame.Surface(size, pygame.SRCALPHA)
        pygame.draw.rect(mask, (255, 255, 255, 255), bounds, border_radius=radius)
        image.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    pygame.draw.rect(image, border, bounds, 1, border_radius=radius)
    if bounds.width > 2 * radius + 2 and bounds.height > 3:
        highlight = tuple(min(255, channel + 24) for channel in fill[:3])
        inset = max(2, radius)
        pygame.draw.line(image, (*highlight, alpha), (inset, 1), (bounds.right - inset - 1, 1))
    return image


def draw_panel(surface, rect, fill=PANEL, border=BORDER, *, radius=14, shadow=True):
    if shadow:
        pygame.draw.rect(surface, (19, 11, 13), rect.move(0, 3), border_radius=radius)
    surface.blit(panel_surface(rect.size, fill, border, radius), rect)


def shorten(text, measure, width):
    """Keep a label legible at its original font size and mark omitted text."""
    if measure(text) <= width:
        return text
    if measure("…") > width:
        return ""

    low, high = 0, len(text)
    while low < high:
        middle = (low + high + 1) // 2
        if measure(text[:middle].rstrip() + "…") <= width:
            low = middle
        else:
            high = middle - 1
    return text[:low].rstrip() + "…"


def wrap_lines(text, measure, width):
    """Wrap at word boundaries, including explicit line breaks.

    A single word wider than the line is hard-split so it cannot spill
    outside its card/panel.
    """
    lines = []
    for paragraph in text.splitlines():
        line = ""
        for word in paragraph.split():
            while measure(word) > width and len(word) > 1:
                if line:
                    lines.append(line)
                    line = ""
                cut = len(word)
                while cut > 1 and measure(word[:cut]) > width:
                    cut -= 1
                lines.append(word[:cut])
                word = word[cut:]
            candidate = f"{line} {word}" if line else word
            if line and measure(candidate) > width:
                lines.append(line)
                line = word
            else:
                line = candidate
        lines.append(line)
    return lines


def chevron(surface, center, direction, color, size=6):
    x, y = center
    pygame.draw.lines(surface, color, False, (
        (x - direction * size // 2, y - size),
        (x + direction * size // 2, y),
        (x - direction * size // 2, y + size),
    ), 2)

