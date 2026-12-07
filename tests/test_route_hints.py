"""Drogowskazy nocne są widoczne i nie unieważniają zapisów."""

from pathlib import Path

import pygame
import pytest

from app import App
from config import WIDTH, HEIGHT
from game_session import GameSession
from level_format import valid_route_hint_anchor, validate_route_hints
from levels import LEVELS, TILE, layout_fingerprint
from route_hints import hint_art


@pytest.fixture(scope="module")
def route_app():
    app = App()
    app.save.update(difficulty="normal", tutorials=False)
    yield app
    pygame.quit()


def test_no_route_hints_on_original_levels():
    assert not any(level.get("route_hints") for level in LEVELS[:32])


def test_route_hints_require_ground_and_known_kind():
    rows = [".....", "##.##"]
    for raw in (
        [{"col": 2, "row": 0, "kind": "ladder"}],
        [{"col": 0, "row": 0, "kind": ["ladder"]}],
        [{"col": 1, "row": 1, "kind": "landing"}],
        [{"col": 1, "row": 0, "kind": "landing"}] * 2,
    ):
        with pytest.raises(ValueError):
            validate_route_hints(raw, rows, set())
    with pytest.raises(ValueError):
        validate_route_hints([{"col": 0, "row": 0, "kind": "ladder"}], rows, {(0, 0)})


# Wersje układu z night-build-60-poziomow przed przesunięciem punktów.
MOVED_CHECKPOINTS = {40: (1436562069, 254, 12), 54: (1713471762, 256, 13)}


@pytest.mark.parametrize("number", range(33, 61))
def test_ladder_board_and_old_checkpoint_on_every_polished_level(route_app, number):
    index = number - 1
    definition = LEVELS[index]
    world = GameSession(route_app, index).world
    hints = definition["route_hints"]
    board, = [h for h in hints if h["kind"] == "ladder"]
    assert board["row"] == 28 and 1 <= definition["night"]["upper_ladder"] - board["col"] <= 4

    previous = {key: value for key, value in definition.items() if key != "route_hints"}
    prior_version = layout_fingerprint(previous)
    assert world.level["layout_version"] == prior_version  # oznaczenia są tylko wizualne
    checkpoint = max(world.checkpoints, key=lambda cp: cp.x)
    if number in MOVED_CHECKPOINTS:
        old_hash, old_col, old_row = MOVED_CHECKPOINTS[number]
        assert old_hash != prior_version
        old_x, old_bottom = (old_col + 0.5) * TILE, old_row * TILE
        expected = tuple(world.spawn)
    else:
        old_hash = prior_version
        old_x, old_bottom = checkpoint.x, checkpoint.bottom
        expected = (old_x, old_bottom)
    resumed = GameSession(route_app, index, checkpoint={
        "level": index, "layout_version": old_hash, "x": old_x,
        "bottom": old_bottom, "coins": 17,
    })
    assert resumed.player.rect.midbottom == expected
    assert resumed.coin_count == 17
    assert any(cp.active for cp in resumed.world.checkpoints) == (number not in MOVED_CHECKPOINTS)
    if number in MOVED_CHECKPOINTS:
        updated = GameSession(route_app, index, checkpoint={
            "level": index, "layout_version": prior_version, "x": checkpoint.x,
            "bottom": checkpoint.bottom, "coins": 17,
        })
        assert updated.player.rect.midbottom == (checkpoint.x, checkpoint.bottom)
        assert any(cp.active and cp.x == checkpoint.x for cp in updated.world.checkpoints)

    # Real world blit at the lower approach: the sign sits before the ladder
    # and does not go into the water or change pixels outside its own rectangle.
    world.level = dict(definition)
    x = board["col"] * TILE + TILE // 2
    bottom = (board["row"] + 1) * TILE
    cam_x, cam_y = x - WIDTH // 2, world.world_h - HEIGHT
    with_sign = pygame.Surface((WIDTH, HEIGHT))
    without_sign = with_sign.copy()
    world.draw(with_sign, route_app.assets, cam_x, cam_y, now=1900)
    world.level["route_hints"] = [hint for hint in hints if hint is not board]
    world.draw(without_sign, route_app.assets, cam_x, cam_y, now=1900)
    area = hint_art("ladder").get_rect(midbottom=(x - cam_x, bottom - cam_y))
    head = pygame.Rect(area.x, area.y, area.width, 54)
    assert pygame.image.tobytes(with_sign.subsurface(head), "RGB") != pygame.image.tobytes(
        without_sign.subsurface(head), "RGB")
    without_sign.blit(with_sign, area, area)
    assert pygame.image.tobytes(with_sign, "RGB") == pygame.image.tobytes(without_sign, "RGB")


@pytest.mark.parametrize("number", range(33, 61))
def test_landing_markers_point_to_stable_high_or_wide_crossings(number):
    data = LEVELS[number - 1]
    expected = [(far, dst) for edge, far, src, dst, _ in data["night"]["crossings"]
                if far - edge >= 5 or src - dst >= 2]
    actual = [h for h in data["route_hints"] if h["kind"] == "landing"]
    for far, row in expected:
        assert any(far <= marker["col"] < far + 4 and marker["row"] + 1 == row
                   for marker in actual), (number, far, row)
    # Alternatywne podejście może mieć własne oznaczenie lądowania.
    for marker in actual:
        assert valid_route_hint_anchor(data["rows"], marker["col"], marker["row"])


def test_editor_retains_route_hints_on_read():
    from generator_poziomow import Editor

    data = LEVELS[32]
    state = Editor.read_document(Path(data["_source_file"]))
    assert state["route_hints"] == data["route_hints"]
