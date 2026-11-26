import pygame
import pytest

from app import App
from entities import DynamiteStick
from game_loop import STEP_SECONDS
from game_session import GameSession
from levels import TILE
from save_io import sanitize_checkpoint


@pytest.fixture(scope="module")
def app():
    game_app = App()
    game_app.save["tutorials"] = False
    yield game_app
    pygame.quit()


def start(app, number, **kwargs):
    app.test_level = number - 1
    game = GameSession(app, number - 1, **kwargs)
    game.world.enemies.clear()
    return game


def play(game, frames, *, right=False, jump=0, until=None, start_frame=0):
    for frame in range(start_frame + 1, start_frame + frames + 1):
        game.reset_frame_inputs()
        game.pad_axis_x = float(right)
        game.pad_jump_held = frame <= start_frame + jump
        if jump and frame == start_frame + 1:
            game.jump_pressed = game.space_pressed = True
        game.update(STEP_SECONDS, game.scene_started_at + round(frame * STEP_SECONDS * 1000))
        if until is not None and until():
            break
    return frame


def resume(app, game, checkpoint):
    game.activate_checkpoint(checkpoint)
    saved = sanitize_checkpoint(dict(
        game.level_start_world_state, level=game.level_index, x=checkpoint.x,
        bottom=checkpoint.bottom, score=game.level_start_score,
        hearts=game.level_start_hearts, ammo=game.level_start_ammo,
    ))
    return start(app, game.level_index + 1, checkpoint=saved, score=saved["score"])


def test_mine_crank_opens_a_rideable_lift(app):
    game = start(app, 7)
    story = game.world.story
    crank, _ = story.goals[0]
    lift = story.lift
    assert lift not in game.world.moving

    bottom = 16 * TILE
    game.player.teleport(44 * TILE + TILE // 2, bottom)
    frame = play(game, 140, right=True)
    assert crank.active and game.player.rect.right <= 45 * TILE

    game.player.teleport(41 * TILE, bottom)
    game.explode(DynamiteStick(45 * TILE - 20, bottom, game.now()))
    game.player.teleport(45 * TILE - 46, bottom)
    frame = play(game, 160, right=True, until=lambda: story.opened, start_frame=frame)
    assert not crank.active and lift in game.world.moving

    game.player.teleport(lift.rect.centerx, bottom)
    frame = play(game, 550, until=lambda: game.player.rect.bottom == 9 * TILE, start_frame=frame)
    assert game.player.rect.bottom == lift.rect.top == 9 * TILE
    exit_checkpoint = max(game.world.checkpoints, key=lambda cp: cp.x)
    frame = play(game, 110, right=True, until=lambda: exit_checkpoint.active, start_frame=frame)
    assert exit_checkpoint.active
    resumed = resume(app, game, exit_checkpoint)
    assert resumed.world.story.lift in resumed.world.moving
    play(game, 470, right=True, jump=180, until=lambda: game.level_done, start_frame=frame)
    assert game.level_done and game.hearts == game.max_hearts


@pytest.mark.parametrize("number, ledge_y", [(9, 5 * TILE), (14, 4 * TILE - TILE // 4)])
def test_gallery_and_telegraph_unlock_walkable_shortcuts(app, number, ledge_y):
    game = start(app, number)
    story = game.world.story
    goal, _ = story.goals[0]
    assert all(plank not in game.world.platforms for plank in story.bridge)

    game.player.teleport(goal.x - 56, ledge_y)
    frame = play(game, 110, right=True, until=lambda: story.opened)
    assert story.opened and not goal.active
    assert all(plank in game.world.platforms for plank in story.bridge)
    end = story.bridge[-1].rect
    frame = play(game, 900, right=True, until=lambda: game.player.rect.centerx >= end.centerx, start_frame=frame)
    assert game.player.rect.centerx >= end.centerx
    assert game.player.rect.bottom == end.top

    if number == 9:
        frame = play(game, 250, right=True, until=lambda: game.player.rect.centerx >= 104.5 * TILE,
                     start_frame=frame)
    play(game, 600, right=True, jump=150 if number == 9 else 0,
         until=lambda: game.level_done, start_frame=frame)
    assert game.level_done and game.hearts == game.max_hearts
    assert game.world.checkpoints[-1].active

    resumed = resume(app, game, game.world.checkpoints[-1])
    assert resumed.world.story.opened
    score, coins = resumed.score, resumed.coin_count
    resumed.collect(resumed.world.story.goals[0][0])
    assert (resumed.score, resumed.coin_count) == (score, coins)


def test_rodeo_springs_reach_both_pennants_and_resume_partial_progress(app):
    game = start(app, 15)
    story = game.world.story
    first, second = (p for p, _ in story.goals)
    left_spring, right_spring = game.world.springs
    game.player.teleport(left_spring.centerx, 9 * TILE)
    frame = play(game, 8)
    play(game, 200, jump=7, until=lambda: not first.active, start_frame=frame)
    assert not first.active and second.active and not story.opened

    game = resume(app, game, game.world.checkpoints[0])
    story = game.world.story
    first, second = (p for p, _ in story.goals)
    assert not first.active and second.active and not story.opened
    game.player.teleport(right_spring.centerx, 9 * TILE)
    frame = play(game, 8)
    frame = play(game, 200, jump=7, until=lambda: not second.active, start_frame=frame)
    assert not second.active and story.opened
    play(game, 550, right=True, until=lambda: game.level_done, start_frame=frame)
    assert game.level_done and game.hearts == game.max_hearts
    assert game.world.checkpoints[-1].active
