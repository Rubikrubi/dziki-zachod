"""The late campaign's distinct passages work from real campaign starts."""

import random

import pygame
import pytest

from app import App
from game_loop import STEP_SECONDS
from levels import LEVELS, TILE
from night_run import axis_to, run_route
from test_night_levels import WITNESSES


# Stop a regular campaign input replay immediately before the point of choice.
# Each leg after that still uses the real controls, physics and enemy AI.
PLANS = {
    54: (81, 24, 29, [("ladder", 84, 24), ("jump", 87, 24), ("jump", 93, 22), ("jump", 101, 24)]),
    55: (12, 24, 29, [("jump", 17, 26), ("ladder", 19, 21), ("jump", 23, 21),
                      ("jump", 29, 19), ("jump", 35, 20), ("jump", 42, 17),
                      ("jump", 46, 22), ("jump", 52, 23), ("jump", 57, 26)]),
    56: (188, 8, 13, [("jump", 192, 9), ("motion", 197, 6), ("jump", 203, 5), ("jump", 208, 7),
                       ("walk", 211, 7), ("jump", 215, 8)]),
    57: (149, 24, 29, [("walk", 153, 29), ("jump", 157, 29), ("jump", 164, 28),
                        ("motion", 169, 28), ("jump", 175, 27), ("ladder", 178, 14),
                        ("jump", 181, 15)]),
    58: (10, 24, 29, [("jump", 14, 26), ("spring", 16, 23), ("jump", 27, 21),
                       ("jump", 35, 22), ("jump", 42, 21), ("jump", 50, 22),
                       ("jump", 56, 23), ("jump", 61, 25)]),
    59: (225, 7, 9, [("jump", 229, 6), ("jump", 234, 5), ("jump", 240, 4),
                     ("fight", 240, 4), ("walk", 245, 4)]),
    60: (214, 8, 12, [("walk", 217, 12), ("ladder_jump", 220, 8), ("jump", 223, 8), ("jump", 229, 6),
                       ("motion", 234, 6), ("jump", 240, 6), ("jump", 245, 6), ("walk", 250, 6),
                       ("motion", 253, 7), ("jump", 258, 6), ("walk", 261, 6),
                       ("jump", 266, 5), ("motion", 270, 6), ("jump", 275, 5),
                       ("walk", 277, 5), ("jump", 282, 6), ("walk", 284, 6),
                       ("jump", 289, 7), ("walk", 292, 7), ("jump", 297, 10),
                       ("finish", 302, 10)]),
}
CHESTS = {55: (42, 16), 56: (203, 4), 57: (176, 26), 59: (245, 3), 60: (239, 5)}


@pytest.fixture(scope="module")
def late_app():
    app = App()
    app.save.update(difficulty="normal", tutorials=False)
    yield app
    pygame.quit()


@pytest.mark.parametrize("number", range(54, 61))
def test_late_route_action_with_live_world(late_app, number):
    index = number - 1
    entry, high, low, legs = PLANS[number]
    initial = random.getstate()
    try:
        # The existing witness approaches this branch without teleportation.
        found = False

        def stop_at_choice(game, _frame, _now):
            nonlocal found
            x, y = game.player.rect.midbottom
            found = entry <= x / TILE <= entry + 4 and high <= y / TILE <= low and game.player.grounded
            return found

        game, frame, *_ = run_route(late_app, index, *WITNESSES.get(number, (0, 0)), observe=stop_at_choice)
        assert found, (number, game.player.rect.midbottom)
        assert len(game.world.water_basins) == 14
        assert game.world.theme.get("fog")
        enemy = next((e for e in game.world.enemies if number == 59 and e.type == "outlaw"
                      and int(e.base_x) // TILE == 242), None)
        if number == 59:
            assert enemy is not None

        for action, col, row in legs:
            launched = bounced = False
            moving = next((m for m in game.world.moving if int(m.base.x) // TILE == col
                           and int(m.base.y) // TILE == row), None) if action == "motion" else None
            if action == "motion":
                assert moving is not None
            for _ in range(1100):
                p = game.player
                x, y = p.rect.midbottom
                if action == "finish" and game.level_done:
                    break
                if action == "fight" and enemy is not None and not enemy.active:
                    break
                target = moving.rect.centerx if moving is not None else (col + .5) * TILE
                if action == "spring" and p.vel.y < -790:
                    bounced = True
                if action == "spring" and bounced:
                    target = (row + .5) * TILE
                error = target - x
                if action in ("ladder", "ladder_jump") and y <= row * TILE + 22:
                    break
                if action == "walk" and abs(error) < 16 and p.grounded and y <= (row + .125) * TILE:
                    break
                if action in ("jump", "motion", "spring") and p.grounded and abs(error) < 30:
                    if moving and abs(y - moving.rect.top) <= 3:
                        break
                    if action == "jump" and launched and y <= row * TILE + 16:
                        break
                    if action == "spring" and bounced and y <= 19 * TILE + 12:
                        break
                game.reset_frame_inputs()
                game.pad_hat_y = int(action in ("ladder", "ladder_jump") and abs(error) < 28)
                game.pad_jump_held = True
                game.pad_axis_x = axis_to(error)
                if action in ("jump", "motion", "spring", "ladder_jump") and not launched and (p.grounded or p.on_ladder):
                    launched = True
                    game.jump_pressed = game.space_pressed = True
                # Fight with ordinary fire; no enemy damage or inventory is manually set.
                target_enemy = game.first_enemy_in_line(x, p.rect.centery - 2, p.facing)
                if target_enemy is not None and abs(target_enemy.rect.centerx - x) <= 450:
                    game.shoot_pressed = True
                if action == "fight" and enemy is not None:
                    game.pad_axis_x = axis_to((col + .5) * TILE - x)
                    if abs(error) <= 15 and (enemy.rect.centerx - x) * p.facing < 0:
                        game.pad_axis_x = .32 if enemy.rect.centerx > x else -.32
                frame += 1
                game.update(STEP_SECONDS, game.scene_started_at + round(frame * STEP_SECONDS * 1000))
                assert not game.dead, (number, action, col, p.rect.midbottom)
            else:
                pytest.fail(f"{number}: {action} {col, row} from {p.rect.midbottom} after {frame} steps")
        if number in CHESTS:
            c, r = CHESTS[number]
            assert any(k.opened and int(k.x) // TILE == c and int(k.bottom) // TILE == r
                       for k in game.world.chests)
        if number == 57:
            assert game.player.rect.centerx > 180 * TILE
            assert game.player.rect.bottom < 16 * TILE
        if number == 60:
            assert game.level_done
    finally:
        random.setstate(initial)


def test_late_gate_keeps_the_duel_optional():
    rows = LEVELS[58]["rows"]
    assert rows[3][242] == "B"
    assert not any("G" in row or "J" in row for row in rows)
