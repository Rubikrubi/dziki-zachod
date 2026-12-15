"""Regresje dopracowania z gałęzi muse-improvements.

Każdy test odpowiada konkretnemu błędowi znalezionemu w audycie kodu:
coyote time po wymuszonym wybiciu, trafienie na drabinie, sufit wrogów,
sweep pocisku za plecy, bezpieczny fokus dialogów, zapis i efekty.
"""

import json
import os
from unittest import mock

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame
import pytest

import app as app_module
import atmosphere
from collision import sweep_fraction
from effects import Crater, Ring
from enemies import Enemy
from game_session import GameSession
from interface import wrap_lines
from player import NEVER, Player
from save_data import MAX_SAVE_BYTES, SaveFormat


@pytest.fixture(scope="module")
def app():
    with mock.patch.object(app_module, "write_save"):
        instance = app_module.App()
    instance.save["tutorials"] = True
    yield instance
    pygame.quit()


def key_event(key, **kwargs):
    return pygame.event.Event(pygame.KEYDOWN, key=key, **kwargs)


# ---- rozgrywka -----------------------------------------------------------

def test_leave_ground_clears_coyote_time():
    player = Player(100, 200, "A")
    player.grounded = True
    player.last_grounded_at = 1000
    player.leave_ground(-980)
    assert player.vel.y == -980
    assert not player.grounded
    assert player.last_grounded_at == NEVER


def test_damage_knocks_player_off_ladder(app):
    game = GameSession(app, 0)
    game.invuln_until = 0
    game.shield_charges = 0
    game.player.on_ladder = True
    hearts = game.hearts
    assert game.damage_player(game.player.rect.centerx + 50)
    assert game.hearts == hearts - 1
    assert not game.player.on_ladder
    assert game.player.vel.y == -320
    assert game.player.last_grounded_at == NEVER


def test_shield_block_also_knocks_player_back(app):
    game = GameSession(app, 0)
    game.invuln_until = 0
    game.shield_charges = 1
    game.player.on_ladder = True
    hearts = game.hearts
    assert not game.damage_player(game.player.rect.centerx + 50)
    assert game.hearts == hearts
    assert game.shield_charges == 0
    assert not game.player.on_ladder
    assert game.player.vel.x != 0


def test_enemy_hits_ceiling_instead_of_passing_through(app):
    game = GameSession(app, 0)
    enemy = Enemy("scorpion", 0, 0, 0)
    tile = next(
        t for t in game.world.tiles
        if not any(other.rect.colliderect(
            pygame.Rect(t.rect.centerx - 10, t.rect.bottom + 2, 20, enemy.rect.height))
            for other in game.world.tiles)
    )
    enemy.rect.centerx = tile.rect.centerx
    enemy.rect.top = tile.rect.bottom + 2
    enemy.pos.update(enemy.rect.x, enemy.rect.y)
    enemy.vy = -600
    game.move_enemy_vertical(enemy, 1 / 60)
    assert enemy.rect.top == tile.rect.bottom
    assert enemy.vy == 0


def test_sweep_ignores_target_behind_the_shot():
    start = pygame.Rect(100, 100, 10, 10)
    behind = pygame.Rect(85, 100, 20, 10)   # nakłada się, środek za startem
    ahead = pygame.Rect(102, 100, 20, 10)   # nakłada się, środek przed startem
    assert sweep_fraction(start, start.move(30, 0), behind) is None
    assert sweep_fraction(start, start.move(30, 0), ahead) == 0.0
    assert sweep_fraction(start, start.move(-30, 0), behind) == 0.0


def test_sidewinder_and_coyote_enemies_can_be_created():
    for etype in ("sidewinder", "coyote"):
        enemy = Enemy(etype, 200, 400, 0)
        assert enemy.rect.width > 0 and enemy.rect.height > 0


def test_ladder_keeps_facing_from_entry(app):
    game = GameSession(app, 0)
    player = game.player
    player.facing = -1
    player.on_ladder = True
    game.world.ladders.append(player.rect.copy())
    try:
        from player import PlayerInput
        controls = PlayerInput(up=True)
        player._climb(game, controls, 1 / 60, 1000)
        assert player.facing == -1
    finally:
        game.world.ladders.pop()


# ---- menu i dialogi -------------------------------------------------------

def test_new_game_dialog_enter_cancels_by_default(app):
    app.state = "title"
    app.new_game_confirmation = True
    app.new_game_focus = 1
    with mock.patch.object(app, "start_game") as start:
        app.handle_title_event(key_event(pygame.K_RETURN))
    start.assert_not_called()
    assert not app.new_game_confirmation


def test_new_game_dialog_arrows_move_focus_to_start(app):
    app.state = "title"
    app.new_game_confirmation = True
    app.new_game_focus = 1
    app.handle_title_event(key_event(pygame.K_LEFT))
    assert app.new_game_focus == 0
    with mock.patch.object(app, "start_game") as start:
        app.handle_title_event(key_event(pygame.K_RETURN))
    start.assert_called_once_with(fresh=True)
    app.new_game_confirmation = False


def test_exit_dialog_enter_stays_by_default(app):
    app.exit_confirmation = True
    app.exit_focus = 1
    app.running = True
    app.handle_exit_confirmation(key_event(pygame.K_RETURN))
    assert app.running
    assert not app.exit_confirmation


def test_key_repeat_only_for_menu_navigation(app):
    app.state = "levels"
    app.new_game_confirmation = False
    app.exit_confirmation = False
    assert app.allow_key_repeat(key_event(pygame.K_DOWN, repeat=True))
    assert not app.allow_key_repeat(key_event(pygame.K_RETURN, repeat=True))
    app.state = "game"
    assert not app.allow_key_repeat(key_event(pygame.K_DOWN, repeat=True))
    app.state = "title"


def test_level_wheel_accumulates_small_deltas(app):
    app.state = "levels"
    app.level_select_index = 30
    app._level_wheel_delta = 0.0
    wheel = pygame.event.Event(pygame.MOUSEWHEEL, y=0, precise_y=0.4)
    app.handle_level_select_event(wheel)
    app.handle_level_select_event(wheel)
    assert app.level_select_page() == 1
    app.handle_level_select_event(wheel)
    assert app.level_select_page() == 0


def test_level_home_end_keys(app):
    from levels import LEVELS
    app.state = "levels"
    app.level_select_index = 5
    app.handle_level_select_event(key_event(pygame.K_END))
    assert app.level_select_index == len(LEVELS) - 1
    app.handle_level_select_event(key_event(pygame.K_HOME))
    assert app.level_select_index == 0


def test_options_hover_sets_focus(app):
    from ui_layout import OPTIONS_ROW_RECTS
    app.state = "options"
    app.options_selected = 0
    pos = OPTIONS_ROW_RECTS[3].center
    app.handle_options_event(pygame.event.Event(pygame.MOUSEMOTION, pos=pos))
    assert app.options_selected == 3


def test_volume_drag_saves_only_on_release(app):
    app.state = "options"
    app.options_volume_dragging = True
    with mock.patch.object(app, "persist_save") as persist:
        app.set_volume_from_mouse(0)
        persist.assert_not_called()
        app.handle_options_event(
            pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=(0, 0)))
        persist.assert_called_once()
    assert not app.options_volume_dragging


# ---- zapis ----------------------------------------------------------------

@pytest.fixture()
def save_format():
    return SaveFormat(("campaign:1", "campaign:2"), (),
                      start_ammo=6, max_ammo=21, max_hearts=4)


def test_write_without_baseline_sanitizes(save_format, tmp_path):
    path = tmp_path / "save.json"
    assert save_format.write(path, {"volume": 5, "highscore": -3, "obce": 1})
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["volume"] == 1
    assert data["highscore"] == 0
    assert "obce" not in data


def test_empty_document_falls_back_to_backup(save_format, tmp_path):
    path = tmp_path / "save.json"
    assert save_format.write(path, {"highscore": 30})
    assert save_format.write(path, {"highscore": 40})
    path.write_text("{}", encoding="utf-8")
    result = save_format.load_result(path)
    assert result.data["highscore"] == 30
    assert result.notice


def test_oversized_save_falls_back_to_backup(save_format, tmp_path):
    path = tmp_path / "save.json"
    assert save_format.write(path, {"highscore": 30})
    assert save_format.write(path, {"highscore": 40})
    path.write_bytes(b" " * (MAX_SAVE_BYTES + 1))
    result = save_format.load_result(path)
    assert result.data["highscore"] == 30


def test_checkpoint_entries_are_capped(save_format):
    raw = {
        "level": 0, "x": 10, "bottom": 100,
        "collected_pickups": [
            {"x": i, "y": 1, "kind": "coin"} for i in range(50_000)
        ],
    }
    cleaned = save_format.sanitize_checkpoint(raw)
    assert len(cleaned["collected_pickups"]) <= 10_000


# ---- grafika / efekty -----------------------------------------------------

def test_wrap_lines_splits_overlong_word():
    lines = wrap_lines("bardzodlugieslowo koniec", lambda s: len(s) * 10, 50)
    assert all(len(line) * 10 <= 50 for line in lines)
    assert "".join(lines).replace(" ", "") == "bardzodlugieslowokoniec"


def test_ring_surface_is_cached():
    ring = Ring(100, 100, 4, 40, 0.4, (255, 200, 100), 3)
    surface = pygame.Surface((300, 300), pygame.SRCALPHA)
    ring.draw(surface, 0, 0)
    from effects import ring_surface
    assert ring_surface(20, (1, 2, 3), 100, 3) is ring_surface(20, (1, 2, 3), 100, 3)


def test_crater_opening_animation_renders(app):
    game = GameSession(app, 0)
    game.craters.append(Crater(500, 600, created_at=1000))
    surface = pygame.Surface((1280, 720))
    game.draw_craters(surface, 0, 0, now=1010)   # w trakcie otwierania
    game.draw_craters(surface, 0, 0, now=5000)   # otwarty
    game.draw_craters(surface, 100000, 0, now=5000)  # poza kadrem — culling


def test_foreground_strip_is_deterministic():
    atmosphere._foreground_cache.clear()
    first = pygame.image.tobytes(atmosphere.foreground_strip("desert"), "RGBA")
    atmosphere._foreground_cache.clear()
    second = pygame.image.tobytes(atmosphere.foreground_strip("desert"), "RGBA")
    assert first == second
