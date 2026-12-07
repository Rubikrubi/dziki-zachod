"""Bezkolizyjne drogowskazy szlaku i chorągiewki bezpiecznych lądowań."""

from functools import lru_cache

import pygame

from bank_art import sign
from level_format import ROUTE_HINT_KINDS
from levels import TILE

_LABELS = {
    "ladder": ("SZLAK DO METY", "WEJDŹ PO DRABINIE"),
    "bonus": ("BOCZNA PÓŁKA", "WSKOCZ PO SKARB · OPCJONALNIE"),
    "moving_x": ("RUCHOMA KŁADKA", "PRZESUWA SIĘ W BOK"),
    "moving_y": ("PIONOWA KŁADKA", "WYBIERZ CHWILĘ SKOKU"),
    "spring": ("SPRĘŻYNA", "WEJDŹ NA NIĄ, BY SIĘ ODBIĆ"),
    "long_jump": ("DŁUGI SKOK", "CELUJ W JASNY PROPORCZYK"),
}
assert set(_LABELS) | {"landing"} == ROUTE_HINT_KINDS


@lru_cache(maxsize=len(ROUTE_HINT_KINDS))
def hint_art(kind: str) -> pygame.Surface:
    if kind == "landing":
        image = pygame.Surface((26, 47), pygame.SRCALPHA)
        pygame.draw.rect(image, (56, 35, 25), (9, 1, 6, 46), border_radius=2)
        pygame.draw.line(image, (195, 139, 77), (11, 3), (11, 45), 2)
        pygame.draw.polygon(image, (58, 35, 25), [(13, 3), (25, 10), (13, 19)])
        pygame.draw.polygon(image, (251, 216, 134), [(13, 5), (22, 10), (13, 16)])
        return image

    board = sign(*_LABELS[kind])
    width, height = board.get_size()
    post = 92 if kind == "long_jump" else 66
    image = pygame.Surface((width, height + post), pygame.SRCALPHA)
    for x in (width // 2 - 27, width // 2 + 19):
        pygame.draw.rect(image, (58, 37, 29), (x, height - 4, 8, post + 4), border_radius=2)
        pygame.draw.line(image, (157, 107, 62), (x + 2, height - 4), (x + 2, height + post - 4), 2)
    image.blit(board, (0, 0))
    return image


def draw_route_hints(surface: pygame.Surface, hints: list[dict], cam_x: int, cam_y: int) -> None:
    view = surface.get_rect()
    for hint in hints:
        x = hint["col"] * TILE + TILE // 2 - cam_x
        bottom = (hint["row"] + 1) * TILE - cam_y
        art = hint_art(hint["kind"])
        rect = art.get_rect(midbottom=(x, bottom))
        if view.colliderect(rect):
            surface.blit(art, rect)
