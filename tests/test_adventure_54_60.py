"""Proof that the new high routes are reachable with the retail player inputs."""

import random

import pygame
import pytest

from app import App
from game_loop import STEP_SECONDS
from game_session import GameSession
from levels import TILE
from night_run import axis_to


@pytest.fixture(scope="module")
def side_app():
    app = App()
    app.save.update(difficulty="normal", tutorials=False)
    yield app
    pygame.quit()


@pytest.mark.parametrize(("number", "trigger", "shelf", "artifact", "actions"), [
    (55, 12, 17, (23, 20), [("jump", 17, 26), ("ladder", 19, 21), ("jump", 23, 21)]),
    (58, 10, 14, (23, 18), [("jump", 14, 26), ("spring", 16, 19)]),
])
def test_high_artifact_from_spawn_without_a_position_change(
    side_app, number, trigger, shelf, artifact, actions,
):
    index = number - 1
    state = random.getstate()
    try:
        random.seed(621 + index)
        side_app.test_level = index
        game = GameSession(side_app, index)
        initial_ticks = game.scene_started_at
        pickup = next(p for p in game.world.pickups
                      if (int(p.x) // TILE, int(p.y) // TILE) == artifact)
        assert shelf == actions[0][1] and pickup.active and pickup.kind == "artifact"
        action_index = -1
        jumped = bounced = False
        for frame in range(1, 1500):
            x, bottom = game.player.rect.midbottom
            game.reset_frame_inputs()
            game.pad_jump_held = True
            game.pad_hat_y = 0
            if action_index == -1 and x >= trigger * TILE:
                action_index = 0
            if action_index < 0:
                game.pad_axis_x = 1.0
            else:
                cmd, col, row = actions[min(action_index, len(actions) - 1)]
                error = (col + .5) * TILE - x
                if cmd == "spring" and game.player.vel.y < -790:
                    bounced = True
                if cmd == "spring" and bounced:
                    error = (artifact[0] + .5) * TILE - x
                game.pad_axis_x = axis_to(error)
                if cmd == "ladder":
                    if abs(error) < 24:
                        game.pad_hat_y = 1
                    if bottom <= row * TILE + 22:
                        action_index += 1
                        jumped = False
                elif jumped and game.player.grounded and abs(error) < 32 and bottom <= (row + .15) * TILE:
                    action_index += 1
                    jumped = False
                elif not jumped and (game.player.grounded or game.player.on_ladder):
                    game.jump_pressed = game.space_pressed = True
                    jumped = True
            game.update(STEP_SECONDS, initial_ticks + round(frame * STEP_SECONDS * 1000))
            assert not game.dead
            if not pickup.active:
                assert number != 58 or bounced, "The ice stash must require the spring."
                break
        assert not pickup.active, (number, action_index, game.player.rect.midbottom)
    finally:
        random.setstate(state)
