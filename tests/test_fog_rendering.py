"""Mgła dotyczy tylko panoramy nowych plansz; nie przykrywa terenu."""

import pygame
import pytest

from app import App
from config import HEIGHT, WIDTH
from game_session import GameSession
from level_format import read_theme
from levels import LEVELS


def test_fog_enabled_on_exactly_levels_33_through_60():
    assert [i for i, level in enumerate(LEVELS, 1) if level["theme"].get("fog")] == list(range(33, 61))
    with pytest.raises(ValueError, match="mgły"):
        read_theme({"tile": "sand", "fog": "false"})


@pytest.fixture(scope="module")
def fog_app():
    app = App()
    yield app
    pygame.quit()


@pytest.mark.parametrize("number", range(33, 61))
def test_fog_changes_background_pixels_not_opaque_tiles(fog_app, number):
    world = GameSession(fog_app, number - 1).world
    world.theme = dict(world.theme)
    y = world.world_h - HEIGHT
    foggy = pygame.Surface((WIDTH, HEIGHT))
    clear = pygame.Surface((WIDTH, HEIGHT))
    world.draw(foggy, fog_app.assets, 0, y, now=1900)
    world.theme["fog"] = False
    world.draw(clear, fog_app.assets, 0, y, now=1900)

    # Above the ground there must be a visible difference; the first bottom
    # terrain tile still covers the fog, so its interior pixels must match.
    panorama = pygame.Rect(128, 132, 700, 380)
    terrain = pygame.Rect(20, HEIGHT - 25, 30, 12)
    pixels = lambda surface, rect: pygame.image.tobytes(surface.subsurface(rect), "RGB")
    assert pixels(foggy, panorama) != pixels(clear, panorama)
    assert pixels(foggy, terrain) == pixels(clear, terrain)
