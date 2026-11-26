"""Small rendering primitives shared by the game and level editor."""

from functools import lru_cache

import pygame


PANEL = (38, 25, 19)
BORDER = (139, 98, 62)
ACCENT = (250, 195, 102)
PAPER = (253, 230, 190)
SECONDARY = (217, 185, 148)
MUTED = (177, 153, 132)


@lru_cache(maxsize=128)
def panel_surface(size, fill=PANEL, border=BORDER, radius=14):
    """Build a rounded panel with a restrained highlight at its top edge."""
    image = pygame.Surface(size, pygame.SRCALPHA)
    bounds = image.get_rect()
    pygame.draw.rect(image, fill, bounds, border_radius=radius)
    pygame.draw.rect(image, border, bounds, 1, border_radius=radius)
    highlight = tuple(min(255, channel + 19) for channel in fill[:3])
    pygame.draw.line(image, highlight, (radius, 1), (bounds.right - radius - 1, 1))
    return image


def draw_panel(surface, rect, fill=PANEL, border=BORDER, *, radius=14, shadow=True):
    if shadow:
        pygame.draw.rect(surface, (24, 14, 10), rect.move(0, 4), border_radius=radius)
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
    """Wrap at word boundaries, including explicit line breaks."""
    lines = []
    for paragraph in text.splitlines():
        line = ""
        for word in paragraph.split():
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

