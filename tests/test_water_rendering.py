"""Niebezpieczny nurt nie może zasłaniać panoramy pasem do dołu okna."""

import pygame
import pytest

from app import App
from config import HEIGHT, WIDTH
from game_session import GameSession
from levels import LEVELS, TILE
from terrain_art import draw_basin, draw_rapid
from world import World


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


@pytest.mark.parametrize("index", [i for i, level in enumerate(LEVELS) if i < 32 and any("^" in row for row in level["rows"])])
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

@pytest.mark.parametrize("index", range(32, 60), ids=range(33, 61))
def test_every_night_gap_is_filled_between_both_banks_to_its_floor(water_app, index):
    world = GameSession(water_app, index).world
    assert world.water_basins is not None
    route = world.level["night"]
    spans = route["crossings"] + route["lower_crossings"]
    assert len(world.water_basins) == len(spans) == 14

    for n, (water, gap) in enumerate(zip(world.water_basins, spans)):
        basin = water.rect
        a, b, near_row, far_row, *_ = gap
        assert basin.left == min(a, b) * TILE
        assert basin.right == max(a, b) * TILE
        assert (water.left_bank, water.right_bank) == (near_row * TILE, far_row * TILE)
        assert basin.top == max(near_row, far_row) * TILE + 8
        if n < len(route["crossings"]):
            assert basin.bottom == 20 * TILE
            assert set(world.rows[20][min(a, b):max(a, b)]) <= {"#", "L"}
        else:
            assert basin.bottom == world.world_h
        # Testuj od wysokości wyższego brzegu, a nie od początku
        # rysowania wody: tak wykrywamy obraz wody wiszącej w powietrzu.
        blank = (234, 19, 186)
        higher_bank = min(water.left_bank, water.right_bank)
        lower_bank = max(water.left_bank, water.right_bank)
        target = pygame.Surface((basin.width + 2, basin.bottom - higher_bank + 1))
        target.fill(blank)
        draw_basin(target, water, basin.left - 1, higher_bank, now=725)
        dry = target.subsurface((0, 0, target.get_width(), lower_bank - higher_bank + 1))
        assert pygame.image.tobytes(dry, "RGB") == bytes(blank) * (dry.get_width() * dry.get_height())
        for y in range(basin.top - higher_bank + 5, basin.bottom - higher_bank):
            assert target.get_at((0, y))[:3] == blank
            assert target.get_at((basin.width + 1, y))[:3] == blank
            for x in (1, 1 + basin.width // 2, basin.width):
                red, green, blue, _ = target.get_at((x, y))
                assert red < green < blue
        assert target.get_at((basin.width // 2, basin.bottom - higher_bank))[:3] == blank

    assert all(any(water.rect.collidepoint(hazard.center) for water in world.water_basins)
               for hazard in world.lava)


@pytest.mark.parametrize("index", range(32, 60), ids=range(33, 61))
def test_world_draws_contiguous_water_inside_the_gap_only(water_app, index):
    world = GameSession(water_app, index).world
    water = next(w for w in world.water_basins if w.rect.bottom < world.world_h
                 and "L" in world.rows[w.rect.bottom // TILE][w.rect.left // TILE:w.rect.right // TILE])
    basin = water.rect
    cam_x = basin.centerx - WIDTH // 2
    cam_y = basin.bottom - HEIGHT // 2
    active = pygame.Surface((WIDTH, HEIGHT))
    clear = pygame.Surface((WIDTH, HEIGHT))
    world.water_basins = (water,)
    world.draw(active, water_app.assets, cam_x, cam_y, now=1500)
    world.water_basins = ()
    world.draw(clear, water_app.assets, cam_x, cam_y, now=1500)
    x = basin.centerx - cam_x
    y = basin.bottom - cam_y
    water = pygame.Rect(x - basin.width // 4, y - 65, basin.width // 2, 45)
    assert pygame.image.tobytes(active.subsurface(water), "RGB") != pygame.image.tobytes(
        clear.subsurface(water), "RGB"
    )
    col = world.rows[basin.bottom // TILE].index("L", basin.left // TILE)
    assert active.get_at((col * TILE - cam_x + 2, y + 4)) != clear.get_at(
        (col * TILE - cam_x + 2, y + 4)
    )
    below = pygame.Rect(0, y + 12, WIDTH, HEIGHT - y - 12)
    assert pygame.image.tobytes(active.subsurface(below), "RGB") == pygame.image.tobytes(
        clear.subsurface(below), "RGB"
    )

@pytest.mark.parametrize("low_side", ["left", "right"])
def test_waves_stop_below_the_lower_bank_even_without_route_metadata(low_side):
    data = dict(LEVELS[32])
    data.pop("night")
    world = World(data, 32)
    if low_side == "right":
        water = next(w for w in world.water_basins if w.rect.left == 108 * TILE)
        assert (water.left_bank, water.right_bank) == (28 * TILE, 29 * TILE)
    else:
        water = next(w for w in world.water_basins if w.left_bank > w.right_bank)
    higher_bank = min(water.left_bank, water.right_bank)
    lower_bank = max(water.left_bank, water.right_bank)
    assert water.rect.top == lower_bank + 8

    for background in ((226, 146, 70), (124, 54, 133)):
        canvas = pygame.Surface((water.rect.width + 2, water.rect.bottom - higher_bank))
        for now in range(0, 4500, 130):
            canvas.fill(background)
            draw_basin(canvas, water, water.rect.x - 1, higher_bank, now)
            # Falowanie nie przykrywa powietrza powyżej niższej krawędzi.
            dry = canvas.subsurface((0, 0, canvas.get_width(), lower_bank - higher_bank + 1))
            assert pygame.image.tobytes(dry, "RGB") == bytes(background) * (dry.get_width() * dry.get_height())
            # Nieprzezroczysta woda tuż pod taflą, również przy obu ścianach.
            y = lower_bank - higher_bank + 13
            for x in range(1, water.rect.width + 1):
                red, green, blue, _ = canvas.get_at((x, y))
                assert red < green < blue
            assert canvas.get_at((0, y))[:3] == background
            assert canvas.get_at((water.rect.width + 1, y))[:3] == background
