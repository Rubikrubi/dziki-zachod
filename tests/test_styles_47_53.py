"""Gameplay witnesses for the alternate movement routes in maps 47–53."""

import pygame
import pytest

from app import App
from game_loop import STEP_SECONDS as STEP
from levels import LEVELS, TILE
from night_run import axis_to, run_route
from test_adventure_47_53 import reward_claimed
from test_night_levels import WITNESSES


@pytest.fixture(scope="module")
def style_app():
    app = App()
    app.save.update(difficulty="normal", tutorials=False)
    yield app
    pygame.quit()


class Driver:
    """Supply normal pad inputs to one live session begun at the map start."""

    def __init__(self, app, number, approach):
        self.game, self.frame, *_ = run_route(
            app, number - 1, *WITNESSES.get(number, (0, 0)),
            observe=lambda g, *_: g.player.rect.centerx >= approach * TILE,
        )
        self.player = self.game.player

    @property
    def x(self):
        return self.player.rect.centerx / TILE

    @property
    def y(self):
        return self.player.rect.bottom / TILE

    def tick(self, goal=None, *, jump=False, vertical=0, detonator=False):
        g = self.game
        self.frame += 1
        g.reset_frame_inputs()
        g.pad_axis_x = 0 if goal is None else axis_to(goal * TILE - self.player.rect.centerx)
        g.pad_hat_y = vertical
        g.pad_jump_held = True
        g.jump_pressed = g.space_pressed = jump
        g.dynamite_pressed = detonator
        enemy = g.first_enemy_in_line(self.player.rect.centerx, self.player.rect.centery - 2, self.player.facing)
        if enemy is not None and abs(enemy.rect.centerx - self.player.rect.centerx) < 445:
            g.shoot_pressed = True
        g.update(STEP, g.scene_started_at + round(self.frame * STEP * 1000))
        assert not g.dead, (g.level_index + 1, self.frame, self.x, self.y)

    def wait(self, condition, input_goal, *, vertical=0, limit=450):
        for _ in range(limit):
            if condition():
                return
            self.tick(input_goal() if callable(input_goal) else input_goal,
                      vertical=vertical() if callable(vertical) else vertical)
        pytest.fail(f"{self.game.level_index+1}: odcinek nieukończony {self.x=:.2f} {self.y=:.2f} po {self.frame} krokach")

    def walk(self, x, bottom):
        self.wait(lambda: self.at(x, bottom) and abs(self.player.vel.x) < 72, x)

    def at(self, x, bottom):
        return self.player.grounded and abs(self.x-x) < .24 and abs(self.y-bottom) < .09

    def climb(self, col, exit_xy, crest):
        center = col + .5
        self.wait(lambda: self.player.on_ladder, center,
                  vertical=lambda: int(abs(self.x - center) < .29))
        self.wait(lambda: self.player.rect.bottom <= crest, center, vertical=1)
        self.walk(*exit_xy)

    def leap(self, start, target):
        self.walk(*start)
        self.tick(target[0], jump=True)
        self.walk(*target)

    def finish_gold(self):
        index = self.game.level_index
        offset, style = WITNESSES.get(index + 1, (0, 0))
        finished, _, trace, *_ = run_route(
            self.game.app, index, offset, style, fast_run=True, resume=(self.game, self.frame),
        )
        assert finished is self.game and finished.level_done and finished.level_medal == "gold", trace


def test_sequoia_canopy_crosses_to_upper_route_before_the_main_shaft(style_app):
    d = Driver(style_app, 47, 85.4)
    d.climb(87, (91.0, 21.75), 1340)
    for start, target in [
        ((94.8, 21.75), (99.1, 18.75)),
        ((106.7, 18.75), (111.1, 15.75)),
        ((118.7, 15.75), (123.2, 12.75)),
        ((132.7, 12.75), (137.0, 10.75)),
        ((144.7, 10.75), (149.0, 9.75)),
    ]:
        d.leap(start, target)
    d.wait(lambda: d.x > 155 and d.y <= 13, 157)
    assert d.game.world.checkpoints
    assert reward_claimed(d.game, 111, 15)
    d.finish_gold()


def test_second_cave_cache_uses_down_jump_after_blasting_the_gate(style_app):
    d = Driver(style_app, 48, 66.4)
    d.climb(68, (66.5, 22), 1340)
    d.walk(64.7, 22)
    assert d.game.dynamites
    d.tick(67.3, detonator=True)
    d.wait(lambda: not any(t.kind == "destructible" and t.rect.x == 63 * TILE
                           for t in d.game.world.tiles), 67.3)
    d.walk(63.9,22)
    d.leap((63.9,22),(60.7,21.75))
    assert reward_claimed(d.game, 61, 21)
    d.walk(60.4, 21.75)
    d.tick(60.4, jump=True, vertical=-1)
    d.wait(lambda: d.y > 22.4, 60.4)
    d.wait(lambda: reward_claimed(d.game, 58, 24), 58.55)
    assert d.y > 22


def test_saltillo_spring_tower_gives_alternate_way_to_upper_ground(style_app):
    d = Driver(style_app, 49, 138)
    d.walk(141.7, 24.75)
    d.walk(142.8, 24.75)
    d.tick(146.5, jump=True)
    d.wait(lambda: d.player.vel.y < -900, 146.5)
    d.walk(148.2, 15.75)
    d.leap((149.5, 15.75), (154, 11.75))
    d.wait(lambda: d.x > 155 and d.y <= 13, 157)
    assert reward_claimed(d.game, 148, 15)
    d.finish_gold()


def test_northern_viaduct_has_two_working_transfers(style_app):
    d = Driver(style_app, 50, 82.4)
    d.climb(84, (87.35, 22.75), 1405)
    wagon = next(m for m in d.game.world.moving if (int(m.base.x)//64, int(m.base.y)//64) == (90, 23))
    d.tick(wagon.rect.centerx/64, jump=True)
    d.wait(lambda: d.player.grounded and abs(d.player.rect.bottom-wagon.rect.top) <= 2
             and wagon.rect.left <= d.player.rect.centerx <= wagon.rect.right,
           lambda: wagon.rect.centerx/64)
    d.wait(lambda: wagon.rect.centerx/64 > 90.66, lambda: wagon.rect.centerx/64)
    d.tick(97.1, jump=True)
    d.walk(97.1, 22.75)
    d.leap((98.7, 22.75), (103.0, 19.75))
    d.leap((109.7, 19.75), (114.85, 16.75))
    lift = next(m for m in d.game.world.moving if (int(m.base.x)//64, int(m.base.y)//64) == (126, 15))
    d.walk(121.7, 16.75)
    d.tick(126.5, jump=True)
    d.wait(lambda: d.player.grounded and abs(d.player.rect.bottom-lift.rect.top) <= 2
             and lift.rect.left <= d.player.rect.centerx <= lift.rect.right, 126.5)
    d.tick(130.4, jump=True)
    d.walk(130.4, 13.75)
    d.leap((139.7, 13.75), (144.0, 11.75))
    d.leap((150.9, 11.75), (156.2, 13))
    d.finish_gold()


def test_wolf_hour_silent_flank_bypasses_the_strong_roof_guard(style_app):
    d = Driver(style_app, 51, 84.4)
    d.climb(86, (84.3, 21.75), 1340)
    d.leap((84.3, 21.75), (80.25, 21))
    # Clear the chimney and take the higher planks instead of approaching the guard head-on.
    d.leap((80.25, 21), (76.6, 21))
    guard = next(e for e in d.game.world.enemies if e.type == "outlaw" and abs(e.base_x/64-71.5) < .1)
    d.leap((76.1, 21), (72.15, 16.75))
    d.walk(67.5, 16.75)
    d.tick(67.5, jump=True, vertical=-1)
    d.wait(lambda: reward_claimed(d.game, 67, 20), 67.55)
    assert guard.active


def test_forge_spring_leads_into_optional_high_route(style_app):
    d = Driver(style_app, 52, 84.4)
    d.climb(86, (88.3, 23), 1385)
    d.tick(90.5, jump=True)
    d.wait(lambda: d.player.vel.y < -900, 90.5)
    d.walk(96.3, 16.75)
    for start, target in [
        ((97.7, 16.75), (102.1, 15.75)),
        ((108.7, 15.75), (112.95, 13.75)),
        ((117.7, 13.75), (123.8, 11.75)),
        ((127.7, 11.75), (133.9, 10.75)),
        ((138.7, 10.75), (143.0, 9.75)),
    ]:
        d.leap(start, target)
    d.wait(lambda: d.x > 155 and d.y <= 13, 157)
    assert reward_claimed(d.game, 145, 9)
    d.finish_gold()


def test_watchtower_patrol_over_open_water_before_the_high_cache(style_app):
    d = Driver(style_app, 53, 70.4)
    d.climb(72, (75.5, 23.75), 1415)
    d.leap((75.5, 23.75), (80.0, 21.75))
    d.climb(81, (83.5, 18.75), 19*TILE-31)
    guard = next(e for e in d.game.world.enemies if e.type == "scorpion" and abs(e.base_x/64-91.5) < .1)
    d.walk(85.1, 18.75)
    d.tick(89.7, jump=True)
    d.walk(89.7, 20)
    d.tick(90.05)
    d.wait(lambda: not guard.active, 89.95)
    d.wait(lambda: reward_claimed(d.game, 94, 19), 94.55)


@pytest.mark.parametrize("number", range(47, 54))
def test_extra_paths_leave_fourteen_basins_and_safe_original_checkpoints(style_app, number):
    data = LEVELS[number-1]
    from world import World

    world = World(data, number-1)
    assert len(world.water_basins) == 14
    for cp in world.checkpoints:
        assert world.checkpoint_position(cp.x, cp.bottom) == (cp.x, cp.bottom)
