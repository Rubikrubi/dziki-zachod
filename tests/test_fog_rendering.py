"""Mgła dotyczy tylko panoramy nowych plansz; nie przykrywa terenu."""

import pygame
import pytest

from app import App
from config import HEIGHT, WIDTH
from game_session import GameSession
from graphics import PASTEL_BG_TINTS, make_pastel_background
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


def pixels(surface, rect=None):
    if rect is not None:
        surface = surface.subsurface(rect)
    return pygame.image.tobytes(surface, "RGB")


@pytest.mark.parametrize("number", range(33, 61))
def test_fog_uses_the_same_pastel_filter_on_every_panorama(fog_app, number):
    theme = LEVELS[number - 1]["theme"]
    assets = fog_app.assets
    raw = assets.background_for(theme)
    expected = make_pastel_background(raw, PASTEL_BG_TINTS[theme["bg"]])
    clear = {**theme, "fog": False}
    half = pygame.Rect(0, 0, WIDTH, HEIGHT)

    # In the strip cache, filtered and unfiltered copies must not collide.
    assert pixels(assets.background_strip(clear), half) == pixels(raw)
    assert pixels(assets.background_strip(theme), half) == pixels(expected)
    assert assets.terrain_tint_for(theme) == assets.terrain_tint_for(clear)


def test_fog_does_not_double_filter_pre_tinted_backgrounds(fog_app):
    assets = fog_app.assets
    for theme in (LEVELS[0]["theme"], {**LEVELS[32]["theme"], "bg_tint": [211, 224, 240]}):
        assert assets.background_strip({**theme, "fog": True}) is assets.background_strip(
            {**theme, "fog": False}
        )


@pytest.mark.parametrize("number", range(33, 61))
def test_fog_changes_background_pixels_not_opaque_tiles(fog_app, number):
    game = GameSession(fog_app, number - 1)
    now = game.scene_started_at + 1900
    world = game.world
    world.theme = dict(world.theme)
    foggy = pygame.Surface((WIDTH, HEIGHT))
    clear = pygame.Surface((WIDTH, HEIGHT))
    game.draw(foggy, now=now)
    world.theme["fog"] = False
    game.draw(clear, now=now)

    # Normalna kamera przy starcie i pełna klatka gry, z terenem i postacią.
    panorama = pygame.Rect(128, 132, 700, 380)
    terrain = pygame.Rect(20, HEIGHT - 25, 30, 12)
    assert pixels(foggy, panorama) != pixels(clear, panorama)
    assert pixels(foggy, terrain) == pixels(clear, terrain)
