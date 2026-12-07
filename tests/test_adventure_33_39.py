"""Nagrody na odnogach 33–39 osiągalne ze startu, zwykłym sterowaniem."""

import pygame
import pytest

from app import App
from game_loop import STEP_SECONDS as STEP
from levels import TILE
from night_run import axis_to, run_route
from test_night_levels import WITNESSES
from tuning import SHOP_DYNAMITE_PACK


@pytest.fixture(scope="module")
def side_app():
    app = App()
    app.save.update(difficulty="normal", tutorials=False)
    yield app
    pygame.quit()


class PlayerPad:
    """Podaje wejścia pada i przycisków; gra sama rozstrzyga kolizje i nagrody."""

    def __init__(self, app, number, entry):
        self.game, self.frame, *_ = run_route(
            app, number - 1, *WITNESSES.get(number, (0, 0)),
            observe=lambda g, *_: g.player.rect.centerx >= int(entry * TILE),
        )
        self.origin = self.game.scene_started_at
        assert self.x >= int(entry * TILE) and not self.game.dead

    @property
    def player(self):
        return self.game.player

    @property
    def x(self):
        return self.player.rect.centerx

    @property
    def bottom(self):
        return self.player.rect.bottom

    def step(self, col=None, *, up=0, jump=False, dynamite=False):
        self.frame += 1
        g = self.game
        g.reset_frame_inputs()
        g.pad_hat_y = up
        g.pad_jump_held = True
        g.pad_axis_x = axis_to(col * TILE - self.x) if col is not None else 0
        g.jump_pressed = g.space_pressed = jump
        g.dynamite_pressed = dynamite
        g.update(STEP, self.origin + round(self.frame * STEP * 1000))
        assert not g.dead

    def advance_until(self, condition, col=None, *, up=0):
        for _ in range(500):
            if condition():
                return
            self.step(col, up=up)
        pytest.fail(f"Sterowana próba nie osiągnęła celu: {(self.x, self.bottom)}")

    def travel(self, col, row=None, *, jump=False):
        self.step(col, jump=jump)
        self.advance_until(
            lambda: (abs(self.x - round(col * TILE)) <= 12 and abs(self.player.vel.x) < 80
                     and (row is None or self.player.grounded and abs(self.bottom - row * TILE) < 3)),
            col,
        )

    def climb(self, col, row, edge=None):
        self.advance_until(
            lambda: self.player.on_ladder and self.bottom <= row * TILE + 25,
            col,
            up=1,
        )
        if edge is not None:
            self.travel(edge, row - .25, jump=True)

    def has(self, col, row, kind):
        pickup = next(it for it in self.game.world.pickups
                      if int(it.x) // TILE == col and int(it.y) // TILE == row and it.kind == kind)
        return not pickup.active

    def stands_on_moving(self, axis):
        return self.player.grounded and any(
            mp.axis == axis and mp.rect.left < self.x < mp.rect.right
            and abs(self.bottom - mp.rect.top) <= 2
            for mp in self.game.world.moving
        )


@pytest.mark.parametrize("number", range(33, 40))
def test_off_route_reward_from_real_spawn(side_app, number):
    if number == 33:
        pad = PlayerPad(side_app, number, 84.6)
        pad.climb(85.5, 24, edge=87.5)
        pad.travel(93.5, 21.75, jump=True)
        assert pad.has(93, 21, "artifact")
    elif number == 34:
        pad = PlayerPad(side_app, number, 84.6)
        pad.climb(85.5, 22)
        pad.travel(88.5, 22, jump=True)
        assert pad.has(88, 21, "dynamite")
        pad.travel(90.5, 22)
        pad.step(dynamite=True)
        pad.travel(87.5, 22)
        pad.advance_until(lambda: not any(
            t.kind == "destructible" and t.rect.x == 92 * TILE for t in pad.game.world.tiles
        ), 87.5)
        pad.travel(94.5, 22)
        assert any(ch.opened and int(ch.x) // TILE == 94 for ch in pad.game.world.chests)
    elif number == 35:
        pad = PlayerPad(side_app, number, 71.6)
        pad.climb(72.5, 24, edge=74.5)
        pad.travel(79.4, jump=True)
        pad.advance_until(lambda: pad.stands_on_moving("x"), 79.4)
        pad.travel(85.5, 22.75, jump=True)
        assert pad.has(85, 22, "artifact")
    elif number == 36:
        pad = PlayerPad(side_app, number, 83.5)
        pad.climb(84.5, 24, edge=82)
        pad.travel(76.5, 22.75, jump=True)
        assert pad.has(76, 22, "gem")
    elif number == 37:
        pad = PlayerPad(side_app, number, 83.5)
        pad.climb(84.5, 24, edge=82)
        pad.travel(77.5, jump=True)
        pad.advance_until(lambda: pad.stands_on_moving("y"), 77.5)
        pad.travel(73.5, 21.75, jump=True)
        assert pad.has(73, 21, "artifact")
    elif number == 38:
        pad = PlayerPad(side_app, number, 85.6)
        pad.climb(86.5, 24, edge=88.5)
        pad.travel(90.5, jump=True)
        pad.advance_until(lambda: pad.player.vel.y < -950, 90.5)
        pad.travel(89.5, 16.75)
        assert pad.has(89, 16, "artifact")
    elif number == 39:
        pad = PlayerPad(side_app, number, 51.25)
        pad.climb(52.5, 24, edge=49.5)
        pad.travel(44.5, 21.75, jump=True)
        assert pad.has(44, 21, "gem")


def test_forest_spring_leads_to_high_cache(side_app):
    pad = PlayerPad(side_app, 33, 262.5)
    pad.advance_until(lambda: pad.player.grounded and abs(pad.x - 263 * TILE) < 42, 263.15)
    pad.travel(263.5, jump=True)
    pad.advance_until(lambda: pad.player.vel.y < -950, 263.5)
    pad.travel(261.5, 2.75)
    assert pad.has(261, 2, "artifact")


def test_short_forest_ladder_reaches_gem(side_app):
    pad = PlayerPad(side_app, 33, 237.5)
    pad.climb(238.5, 6)
    pad.travel(234.5, 4.75, jump=True)
    pad.travel(232.5, 4.75)
    assert pad.has(232, 4, "gem")


@pytest.mark.parametrize(("number", "col"), [(33, 161), (37, 160)])
def test_shop_before_upper_route_is_reachable_and_sells_by_keyboard(side_app, number, col):
    pad = PlayerPad(side_app, number, col - .5)
    game = pad.game
    pad.advance_until(lambda: game.active_shop and int(game.active_shop.x) // TILE == col, col + .5)
    dynamite, coins = game.dynamites, game.coin_count
    game.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_3, mod=0, unicode="3"))
    assert game.dynamites == dynamite + SHOP_DYNAMITE_PACK and game.coin_count == coins - 3
