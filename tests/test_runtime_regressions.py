import os
import random
from collections import defaultdict
from unittest.mock import patch

import pytest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from app import App
from collision import sweep_fraction
from enemies import Enemy
from entities import Checkpoint, Pickup, TileObj
from game_loop import FixedStep, STEP_SECONDS
from game_session import GameSession
from generator_losowy_poziomow import generuj_poziom
from generator_poziomow import Editor
from levels import LEVELS, TILE
from save_data import SaveFormat, write_json
from save_io import load_save
from tuning import JUMP_CUT_FACTOR, SHERIFF_STAR_MS, START_AMMO
from viewport import Viewport
from world import World


@pytest.fixture(scope="module")
def app():
    instance = App()
    instance.save["tutorials"] = False
    yield instance
    pygame.quit()


def arena(game):
    rows = ["." * 40] * 5 + ["#" * 40] + ["=" * 40] * 2
    game.world = World({"name": "Arena", "rows": rows, "theme": {"tile": "sand"}}, 0)
    game.player.teleport(640, 320)
    return game.player


def test_production_loop_keeps_symmetric_movement_across_render_rates(app):
    def travel(hz, key):
        game = GameSession(app)
        player = arena(game)
        app.game, app.state, app.paused = game, "game", False
        held = defaultdict(bool, {key: True})
        with patch.object(pygame.key, "get_pressed", return_value=held):
            for frame in range(1, hz + 1):
                app.advance_game(1 / hz, game.scene_started_at + round(frame * 1000 / hz))
        return player.rect.centerx - 640

    right = travel(30, pygame.K_d)
    assert 240 < right <= 270
    assert travel(144, pygame.K_d) == right
    assert travel(60, pygame.K_a) == -right


def test_step_budget_and_input_survival_during_hitstop(app):
    assert len(list(FixedStep().ticks(2.0, 2000))) == 12
    game = GameSession(app)
    app.game, app.state, app.paused = game, "game", False
    now = game.scene_started_at
    game.hitstop_until = now + 35
    game.dynamite_pressed = True
    with patch.object(game, "try_dynamite") as use:
        app.advance_game(0.004, now + 4)
        app.advance_game(0.016, now + 20)
        use.assert_not_called()
        app.advance_game(0.030, now + 50)
        use.assert_called_once()


def test_releasing_one_fire_source_leaves_the_other_active(app):
    game = GameSession(app)
    game.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_x))
    game.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_f))
    game.handle_event(pygame.event.Event(pygame.KEYUP, key=pygame.K_x))
    assert game.shoot_held
    game.handle_event(pygame.event.Event(pygame.KEYUP, key=pygame.K_f))
    assert not game.shoot_held


def test_jump_tap_between_simulation_steps_cuts_jump_height(app):
    game = GameSession(app)
    player = arena(game)
    player.grounded = True
    game.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE))
    game.handle_event(pygame.event.Event(pygame.KEYUP, key=pygame.K_SPACE))
    with patch.object(pygame.key, "get_pressed", return_value=defaultdict(bool)):
        game.update(STEP_SECONDS, game.scene_started_at + 20)
    assert game.jump_velocity * JUMP_CUT_FACTOR <= player.vel.y < 0


@pytest.mark.parametrize("held_steps", [0, 1])
def test_releasing_a_buffered_jump_before_landing_keeps_it_short(app, held_steps):
    game = GameSession(app)
    player = arena(game)
    player.teleport(640, 315)
    player.vel.y = 180
    now = game.scene_started_at
    held = defaultdict(bool, {pygame.K_SPACE: True})

    with patch.object(pygame.key, "get_pressed", return_value=held):
        game.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE))
        if held_steps:
            game.update(STEP_SECONDS, now + 8)
            game.reset_frame_inputs()
        game.handle_event(pygame.event.Event(pygame.KEYUP, key=pygame.K_SPACE))
        held[pygame.K_SPACE] = False
        for step in range(held_steps + 1, 9):
            game.update(STEP_SECONDS, now + round(step * 1000 * STEP_SECONDS))
            game.reset_frame_inputs()
            if player.vel.y < 0:
                break

    assert game.jump_velocity * JUMP_CUT_FACTOR <= player.vel.y < 0


def test_near_wall_blocks_muzzle_and_fast_projectiles(app):
    game = GameSession(app)
    player = arena(game)
    wall = pygame.Rect(player.rect.right + 1, player.rect.top, 2, 72)
    game.world.tiles.append(TileObj(wall, "", "solid"))
    enemy = Enemy("bandit", wall.right + 28, player.rect.bottom, 0)
    game.world.enemies = [enemy]
    game.try_shoot(game.scene_started_at)
    assert enemy.active and not game.bullets
    assert game.ammo == START_AMMO - 1

    start = pygame.Rect(10, 10, 8, 8)
    end = start.move(60, 30)
    assert sweep_fraction(start, end, pygame.Rect(40, 24, 2, 12)) == pytest.approx(22 / 60)
    assert sweep_fraction(start, end, pygame.Rect(40, 0, 2, 12)) is None


def test_checkpoint_restores_elapsed_time_world_and_inventory(app):
    game = GameSession(app, 6, upgrades={"shield": 1})
    enemy = game.world.enemies[0]
    enemy.active = False
    wall = next(tile for tile in game.world.tiles if tile.kind == "destructible")
    game.world.tiles.remove(wall)
    game.ammo = 1
    game.damage_taken = True
    game.shield_charges = 0
    with patch.object(game, "now", return_value=game.level_started_at + 14000):
        app.save_checkpoint(game)
    checkpoint = load_save()["checkpoint"]
    restored = GameSession(app, 6, ammo=checkpoint["ammo"],
                                upgrades=checkpoint["upgrades"], checkpoint=checkpoint)
    assert restored.scene_started_at - restored.level_started_at == 14000
    assert restored.damage_taken and restored.shield_charges == 0 and restored.ammo == 1
    assert not restored.world.enemies[0].active
    assert not restored.world.solid_near(wall.rect)


def test_checkpoint_over_a_pit_does_not_replace_a_safe_spawn(app):
    game = GameSession(app, 0)
    original = tuple(game.world.spawn)
    # Pierwsza rozpadlina planszy 1 (brak gruntu w wierszu 9).
    pit_col = next(c for c, ch in enumerate(LEVELS[0]["rows"][9]) if ch == ".")
    pit = Checkpoint((pit_col + 0.5) * TILE, 9 * TILE)
    game.activate_checkpoint(pit)
    assert not pit.active
    assert tuple(game.world.spawn) == original

    old_checkpoint = {"level": 0, "x": pit.x, "bottom": pit.bottom, "coins": 4}
    restored = GameSession(app, 0, checkpoint=old_checkpoint)
    assert tuple(restored.world.spawn) == original
    assert restored.coin_count == 4


def test_sheriff_star_expires_and_restores_remaining_time(app):
    game = GameSession(app, 0)
    with patch.object(game, "now", return_value=1000):
        game.collect(Pickup("artifact", 100, 100))
        assert game.star_active(1000)
        assert not game.damage_player(50)
    assert game.star_remaining(4000) == SHERIFF_STAR_MS - 3000
    with patch.object(game, "now", return_value=4000):
        app.save_checkpoint(game)
    restored = GameSession(app, 0, checkpoint=load_save()["checkpoint"])
    assert restored.star_remaining(restored.scene_started_at) == SHERIFF_STAR_MS - 3000
    restored.shift_pause_timers(2500)
    assert restored.star_remaining(restored.scene_started_at) == SHERIFF_STAR_MS - 3000
    with patch.object(game, "now", return_value=1000 + SHERIFF_STAR_MS):
        assert game.damage_player(50)


def test_records_follow_level_ids_when_custom_order_changes(tmp_path):
    path = tmp_path / "save.json"
    settings = dict(start_ammo=6, max_ammo=21, max_hearts=4)
    before = SaveFormat(("campaign:1", "custom:b"), (), **settings)
    after = SaveFormat(("campaign:1", "custom:a", "custom:b"), (), **settings)
    assert before.write(path, {"medals": {"1": "silver"}, "continue": {"level": 1}})
    data = after.load(path)
    assert data["medals"] == {"2": "silver"} and data["continue"]["level"] == 2


def test_viewport_corrects_clicks_for_bars_and_scaling():
    viewport = Viewport.__new__(Viewport)
    viewport.canvas = pygame.Surface((1280, 720))
    viewport.window = pygame.Surface((1024, 768))
    assert viewport.destination() == pygame.Rect(0, 96, 1024, 576)
    assert viewport.to_game((512, 384)) == (640, 360)
    assert viewport.to_game((512, 40)) == (-1, -1)


def test_generated_pits_fit_running_jump_and_editor_schema(tmp_path):
    original = random.getstate()
    path = tmp_path / "generated.json"
    try:
        for width, height in ((20, 8), (64, 12), (160, 30)):
            for seed in range(25):
                random.seed(seed)
                level = generuj_poziom(50, "Test trasy", width=width, height=height)
                write_json(path, level)
                assert Editor.read_document(path)["width"] == width
                row = level["rows"][-3]
                assert "...." not in row
                route = level["rows"][-4]
                assert all(row[route.index(marker)] == "#" for marker in "PF")
    finally:
        random.setstate(original)


def test_player_can_clear_a_three_tile_pit_using_fixed_steps(app):
    game = GameSession(app)
    player = arena(game)
    for tile in game.world.tiles.copy():
        if 768 <= tile.rect.x < 960:
            game.world.tiles.remove(tile)
    held = defaultdict(bool, {pygame.K_d: True})
    with patch.object(pygame.key, "get_pressed", return_value=held):
        for frame in range(170):
            game.reset_frame_inputs()
            if not held[pygame.K_SPACE] and player.rect.centerx >= 745:
                held[pygame.K_SPACE] = True
                game.jump_pressed = True
            game.update(STEP_SECONDS, game.scene_started_at + round(frame * 1000 * STEP_SECONDS))
    assert player.rect.centerx > 960
    assert player.rect.bottom <= 320 and game.hearts == 3


def ladder_intersection(game):
    rows = ["." * 40 for _ in range(10)]
    rows[3] = "." * 10 + "L" + "." * 29
    rows[4] = "." * 9 + "---" + "." * 28
    rows[5] = "." * 10 + "L" + "." * 29
    rows[8] = "#" * 40
    game.world = World({"name": "Drabina", "rows": rows, "theme": {"tile": "sand"}}, 0)
    platform = next(iter(game.world.one_way_near(pygame.Rect(620, 150, 100, 145), 70)))
    game.player.teleport(10 * TILE + TILE // 2, platform.top)
    game.player.grounded = True


@pytest.mark.parametrize("controller", ["key", "pad"])
@pytest.mark.parametrize("direction", ["up", "down"])
def test_explicit_hop_overrides_new_ladder_grip(app, controller, direction):
    game = GameSession(app)
    ladder_intersection(game)
    player = game.player
    assert player.rect.collidelist(game.world.ladders) != -1
    assert player._stands_on_ledge(game)
    if controller == "pad":
        game.pad_hat_y = 1 if direction == "up" else -1
        held = defaultdict(bool)
        event = pygame.event.Event(pygame.JOYBUTTONDOWN, button=0)
    else:
        key = pygame.K_UP if direction == "up" else pygame.K_DOWN
        held = defaultdict(bool, {key: True, pygame.K_SPACE: True})
        event = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE)
    now = max(1000, game.scene_started_at)
    game.handle_event(event)
    with patch.object(pygame.key, "get_pressed", return_value=held):
        game.update(STEP_SECONDS, now)
        game.reset_frame_inputs()
        # Kierunek wciąż trzymany; nie może przejąć ruchu w następnym kroku.
        for step in range(1, 13):
            game.update(STEP_SECONDS, now + round(1000 * step * STEP_SECONDS))
            assert not player.on_ladder
    if direction == "up":
        assert player.vel.y < -350 and not player.grounded
    else:
        assert player.drop_through_until > now and player.vel.y > 0


def test_releasing_pad_jump_cuts_ascent_even_when_aiming_up(app):
    game = GameSession(app)
    player = arena(game)
    player.grounded = True
    now = max(1000, game.scene_started_at)
    game.pad_axis_y = -0.85
    with patch.object(pygame.key, "get_pressed", return_value=defaultdict(bool)):
        game.handle_event(pygame.event.Event(pygame.JOYBUTTONDOWN, button=0))
        game.update(STEP_SECONDS, now)
        full_rise = player.vel.y
        game.reset_frame_inputs()
        game.handle_event(pygame.event.Event(pygame.JOYBUTTONUP, button=0))
        game.update(STEP_SECONDS, now + 8)
    assert full_rise < game.jump_velocity * 0.9
    assert full_rise * JUMP_CUT_FACTOR <= player.vel.y < 0


def test_pad_tap_survives_hitstop_and_is_only_consumed_once(app):
    game = GameSession(app)
    player = arena(game)
    player.grounded = True
    app.game, app.state, app.paused = game, "game", False
    now = max(1000, game.scene_started_at)
    game.hitstop_until = now + 32
    game.handle_event(pygame.event.Event(pygame.JOYBUTTONDOWN, button=0))
    game.handle_event(pygame.event.Event(pygame.JOYBUTTONUP, button=0))
    with patch.object(pygame.key, "get_pressed", return_value=defaultdict(bool)):
        app.advance_game(0.004, now + 4)
        app.advance_game(0.016, now + 20)
        assert player.vel.y == 0 and game.jump_pressed
        app.advance_game(0.032, now + 52)
    assert game.jump_velocity * JUMP_CUT_FACTOR < player.vel.y < 0
    assert not game.jump_pressed and player.jump_pressed_at < 0


def fatal_attempt(app, now):
    game = GameSession(app, 0, score=37, hearts=2, ammo=5, coins=4)
    app.game, app.state, app.paused = game, "game", False
    game.hearts = 1
    game.score += 10
    game.invuln_until = 0
    with patch.object(pygame.time, "get_ticks", return_value=now):
        assert game.damage_player(game.player.rect.centerx + 50)
    assert game.dead
    return game


@pytest.mark.parametrize("event_type,button", [
    (pygame.KEYDOWN, pygame.K_SPACE),
    (pygame.KEYDOWN, pygame.K_RETURN),
    (pygame.JOYBUTTONDOWN, 0),
])
def test_death_accepts_a_new_retry_after_200_ms_without_leaking_jump(app, event_type, button):
    now = max(1000, pygame.time.get_ticks())
    game = fatal_attempt(app, now)
    data = {"key": button} if event_type == pygame.KEYDOWN else {"button": button}
    event = pygame.event.Event(event_type, **data)
    with patch.object(app, "persist_save"), patch.object(pygame.time, "get_ticks", return_value=now + 199):
        game.handle_event(event)
    assert app.game is game and app.state == "game"
    with patch.object(app, "persist_save"), patch.object(pygame.time, "get_ticks", return_value=now + 200):
        game.handle_event(event)
    retry = app.game
    assert retry is not game and app.state == "game" and not retry.dead
    assert retry.hearts == 2 and retry.score == 37 and retry.coin_count == 4
    assert retry.player.rect.midbottom == game.level_start_spawn
    assert not retry.jump_pressed and not retry.pad_jump_held
    start_x = retry.player.rect.centerx
    retry.pad_axis_x = 1.0
    app.advance_game(0.025, now + 225)
    assert retry.player.rect.centerx > start_x


def test_repeated_key_does_not_skip_death_and_screen_arrives_under_one_second(app):
    now = max(1000, pygame.time.get_ticks())
    game = fatal_attempt(app, now)
    with patch.object(app, "persist_save"), patch.object(pygame.time, "get_ticks", return_value=now + 201):
        game.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE, repeat=True))
        assert app.game is game and app.state == "game"
        app.advance_game(STEP_SECONDS, now + 819)
        assert app.state == "game"
        app.advance_game(STEP_SECONDS, now + 820)
        assert app.state == "gameover"


@pytest.mark.parametrize("restart_action", ["quick_retry", "menu_restart"])
def test_repeat_attempt_renders_playfield_without_intro_cover(app, restart_action):
    now = max(1000, pygame.time.get_ticks())
    with patch.object(pygame.time, "get_ticks", return_value=now), patch.dict(
        app.save, {"reduced_shake": False}
    ):
        initial = GameSession(app)
        with patch("session_draw.draw_letterbox") as letterbox:
            initial.draw(app.screen, now)
            letterbox.assert_called_once()
        if restart_action == "quick_retry":
            dead = fatal_attempt(app, now)
            with patch.object(app, "persist_save"), patch.object(
                pygame.time, "get_ticks", return_value=now + 200
            ):
                dead.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
        else:
            app.game = initial
            app.restart_level()
        attempt = app.game
        assert attempt is not initial and not attempt.show_intro
        with patch("session_draw.draw_letterbox") as letterbox:
            attempt.draw(app.screen, attempt.scene_started_at)
            letterbox.assert_not_called()
        assert attempt.banner_until == attempt.scene_started_at
        # A normal new scene at age 0 is covered by the black fade; retry is not.
        assert any(pygame.transform.scale(app.screen, (4, 4)).get_at((1, 1))[:3])


def test_reduced_effects_skip_cinematic_bars(app):
    with patch.dict(app.save, {"reduced_shake": True}):
        game = GameSession(app)
        with patch("session_draw.draw_letterbox") as letterbox:
            game.draw(app.screen, game.scene_started_at + 500)
            letterbox.assert_not_called()
