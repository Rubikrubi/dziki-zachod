"""Niebezpieczny nurt nie może zasłaniać panoramy pasem do dołu okna."""

import pygame
import pytest

from app import App
from config import HEIGHT, WIDTH
from game_session import GameSession
from levels import LEVELS, TILE
from terrain_art import draw_rapid


def test_water_draws_crest_but_never_a_column_below_the_hazard():
    image = pygame.Surface((3 * TILE, HEIGHT))
    for y in range(HEIGHT):
        image.fill((169, y % 255, 61), (0, y, image.get_width(), 1))
    original = image.copy()
    hazard = pygame.Rect(TILE + 4, TILE + 8, TILE - 8, TILE - 26)
    clip = image.get_clip()
    draw_rapid(image, hazard, 0, 0, now=725)
    assert image.get_clip() == clip
    crest = pygame.Rect(TILE, hazard.top - 10, TILE, 20)
    assert pygame.image.tobytes(image.subsurface(crest), "RGB") != pygame.image.tobytes(
        original.subsurface(crest), "RGB"
    )
    below = pygame.Rect(TILE, 2 * TILE, TILE, HEIGHT - 2 * TILE)
    assert pygame.image.tobytes(image.subsurface(below), "RGB") == pygame.image.tobytes(
        original.subsurface(below), "RGB"
    )


def test_water_body_is_blue_and_opaque_against_distinct_backgrounds():
    a = pygame.Surface((3 * TILE, HEIGHT))
    b = a.copy()
    a.fill((233, 178, 101))
    b.fill((94, 58, 160))
    hazard = pygame.Rect(TILE + 4, TILE + 8, TILE - 8, TILE - 26)
    for surface in (a, b):
        draw_rapid(surface, hazard, 0, 0, now=725)
    for y in range(hazard.top + 10, 2 * TILE):
        for x in range(TILE, 2 * TILE):
            assert a.get_at((x, y)) == b.get_at((x, y))
            red, green, blue, _ = a.get_at((x, y))
            assert red < green < blue


def test_above_screen_water_does_not_cover_the_camera():
    image = pygame.Surface((3 * TILE, HEIGHT))
    image.fill((185, 142, 94))
    hazard = pygame.Rect(TILE + 4, TILE + 8, TILE - 8, TILE - 26)
    original = pygame.image.tobytes(image, "RGB")
    draw_rapid(image, hazard, 0, 2 * TILE + 5, now=725)
    assert pygame.image.tobytes(image, "RGB") == original


@pytest.fixture(scope="module")
def water_app():
    app = App()
    yield app
    pygame.quit()


@pytest.mark.parametrize("index", [i for i, level in enumerate(LEVELS) if any("^" in row for row in level["rows"])])
def test_game_keeps_panorama_below_water_on_each_affected_level(water_app, index):
    world = GameSession(water_app, index).world
    hazard = world.lava[0]
    cam_x = max(0, hazard.centerx - WIDTH // 2)
    cam_y = hazard.top - 100
    with_water = pygame.Surface((WIDTH, HEIGHT))
    without_water = pygame.Surface((WIDTH, HEIGHT))
    # Osobno rysujemy jedną pułapkę, aby inne legalnie widoczne nurty niżej
    # w tej samej kolumnie nie przesłoniły porównania.
    world.lava = [hazard]
    world.draw(with_water, water_app.assets, cam_x, cam_y, now=1500)
    world.lava.clear()
    world.draw(without_water, water_app.assets, cam_x, cam_y, now=1500)
    y = (hazard.top // TILE + 1) * TILE - cam_y
    area = pygame.Rect(0, y, WIDTH, HEIGHT - y)
    assert pygame.image.tobytes(with_water.subsurface(area), "RGB") == pygame.image.tobytes(
        without_water.subsurface(area), "RGB"
    )
