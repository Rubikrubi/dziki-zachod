"""Regresje nocnych plansz: format, pełne przejście SDL i wybór poziomu."""

from collections import Counter
import hashlib
from pathlib import Path
import random
import re

import pygame
import pytest

from app import App
from game_loop import STEP_SECONDS
from game_session import GameSession
from level_format import read_level
from levels import BASE, LEVELS
from main import command_line_start_level
from night_run import run_route
from ui_layout import LEVEL_PAGE_NEXT_RECT, LEVEL_PLAY_RECT

NEW = range(33, 61)

# Udane, deterministyczne ustawienia wciskania zwykłych przycisków.
# Format: przesunięcie wybicia (px), wariant chwili strzału/uników.
WITNESSES = {33: (-15, 0), 40: (-14, 1), 44: (-14, 1), 45: (-14, 1), 51: (-15, 0), 52: (-15, 0), 53: (0, 1), 54: (-15, 0)}
GOLD_WITNESSES = {40: (-14, 1), 44: (-14, 1), 45: (-14, 1), 51: (-10, 0), 52: (0, 0), 53: (0, 0), 54: (0, 0)}

@pytest.fixture(scope="module")
def night_app():
    app = App()
    app.save.update(difficulty="normal", tutorials=False)
    yield app
    pygame.quit()


@pytest.fixture(autouse=True)
def preserve_random():
    state = random.getstate()
    yield
    random.setstate(state)


def test_night_pack_numbering_names_and_backgrounds():
    assert len(LEVELS) == 60
    assert len({level["name"].casefold() for level in LEVELS}) == 60
    selected = LEVELS[32:]
    assert [int(level["id"].partition("_")[0]) for level in selected] == list(NEW)
    assert len({level["night"]["recipe"] for level in selected}) == 28
    themes = [level["night"]["motif"] for level in selected]
    assert max(Counter(themes).values()) <= 3
    assert all(len(set(themes[i:i+3])) > 1 for i in range(len(themes)-2))
    digests = {hashlib.sha256((BASE / level["theme"]["bg_file"]).read_bytes()).digest()
               for level in selected}
    assert len(digests) == 28


@pytest.mark.parametrize("number", NEW)
def test_night_painted_background_loads_and_scrolls_without_seams(night_app, number):
    theme = LEVELS[number - 1]["theme"]
    filename = BASE / theme["bg_file"]
    assert filename.name == f"{number}.jpg"
    original = pygame.image.load(filename).convert()
    assert original.get_size() == (1376, 768)
    background = night_app.assets.background_for(theme)
    width, height = background.get_size()
    expected = pygame.transform.smoothscale(original, (width, height))
    assert pygame.image.tobytes(background, "RGB") == pygame.image.tobytes(expected, "RGB")
    strip = night_app.assets.background_strip(theme)
    assert strip.get_size() == (2 * width, height)

    def column(x):
        return pygame.image.tobytes(strip.subsurface((x, 0, 1, height)), "RGB")

    # Oba łączenia: środek panoramy i powrót z końca na początek.
    assert column(width - 1) == column(width)
    assert column(2 * width - 1) == column(0)


@pytest.mark.parametrize("number", NEW)
def test_night_layout_and_route(night_app, number):
    i = number-1
    level = LEVELS[i]
    checked = read_level(Path(level["_source_file"]), BASE)
    assert checked["id"] == level["id"] and checked["rows"] == level["rows"]
    grid = checked["rows"]
    static = sum(len(re.findall(r"-+", row)) for row in grid)
    ground = sum(len(re.findall(r"#+", row)) for row in grid)
    prop_counts = Counter("".join(grid))
    assert static + ground + prop_counts["M"] + prop_counts["V"] + prop_counts["j"] >= 12
    assert sum(bool(count) for count in (ground, static, prop_counts["M"], prop_counts["V"], prop_counts["j"])) >= 3
    assert prop_counts["c"] + prop_counts["g"] + prop_counts["A"] + prop_counts["T"] >= 3
    night_app.test_level = i
    world = GameSession(night_app, i).world
    assert len({enemy.type for enemy in world.enemies}) >= 2
    assert world.flag and world.checkpoints
    assert world.spawn.x < world.world_w * 0.1 and world.flag[0] > world.world_w * 0.9
    assert GameSession(night_app, i).player.facing == 1
    for x, bottom in (world.spawn, world.flag, *((cp.x, cp.bottom) for cp in world.checkpoints)):
        assert world.checkpoint_position(x, bottom) == (x, bottom)
    for enemy in world.enemies:
        if enemy.type != "vulture":
            assert not world.solid_near(enemy.rect)
            assert world.solid_near(enemy.rect.move(0, 3))
    assert night_app.assets.background_for(world.theme).get_size() == night_app.screen.get_size()
    offset, tactics = WITNESSES.get(number, (0, 0))
    finished, frames, trace, bonus, _ = run_route(night_app, i, offset, tactics, draw=True)
    assert finished.level_done and not finished.dead, (finished.player.rect.midbottom, trace[-8:])
    # 120 kroków/s; regularnie odrysowujemy grę podczas tej samej sesji SDL.
    assert 60 <= frames * STEP_SECONDS <= 180
    assert bonus, "Nie zebrano żadnego dodatkowego skarbu z wysokiej półki."
    assert any(cp.active for cp in finished.world.checkpoints)
    # Te plakaty leżały pod półką, a zwykłe przejście mijało je górą.
    moved_cols = {40: {229, 260}, 54: {263}}.get(number, set())
    assert moved_cols <= {int(cp.x) // 64 for cp in finished.world.checkpoints if cp.active}


@pytest.mark.parametrize("number", NEW)
def test_night_gold_is_possible_without_changing_medal_rules(night_app, number):
    offset, tactics = GOLD_WITNESSES.get(number, WITNESSES.get(number, (0, 0)))
    finished, _, trace, _, _ = run_route(night_app, number-1, offset, tactics, fast_run=True)
    assert finished.level_done and finished.level_medal == "gold", (finished.player.rect.midbottom, trace)


def test_old_checkpoint_starts_new_layout_without_losing_coins(night_app):
    index = 32
    night_app.test_level = index
    fresh = GameSession(night_app, index)
    saved = GameSession(night_app, index, checkpoint={
        "level": index, "x": 992, "bottom": 1856, "coins": 17, "layout_version": 0,
    })
    assert saved.world.spawn == fresh.world.spawn
    assert saved.coin_count == 17


def test_night_menu_and_command_line(night_app):
    assert [command_line_start_level(["--level", str(number)]) for number in range(1, 61)] == list(range(60))
    night_app.test_level = None
    night_app.replay_level = None
    night_app.save.update(medals={}, checkpoint=None, **{"continue": None})
    night_app.open_level_select()
    assert night_app.level_unlocked(0) and not night_app.level_unlocked(59)
    night_app.handle_level_select_event(pygame.event.Event(
        pygame.MOUSEBUTTONDOWN, button=1, pos=LEVEL_PAGE_NEXT_RECT.center,
    ))
    assert night_app.level_select_page() == 1
    # Sprawdzamy wybór 60 na tymczasowym profilu, nie zapis gracza.
    night_app.save["medals"] = {"58": "bronze"}
    night_app.level_select_index = 59
    night_app.draw_level_select()
    night_app.handle_level_select_event(pygame.event.Event(
        pygame.MOUSEBUTTONDOWN, button=1, pos=LEVEL_PLAY_RECT.center,
    ))
    assert night_app.state == "game" and night_app.game.level_index == 59
