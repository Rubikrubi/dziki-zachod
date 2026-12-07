"""Siedem nowych dróg od startu do mety, bez centralnej drabiny 152."""

import pygame
import pytest

from app import App
from levels import TILE
from night_run import run_route
from test_night_levels import WITNESSES
from test_adventure_33_39 import PlayerPad


@pytest.fixture(scope="module")
def style_app():
    app = App()
    app.save.update(difficulty="normal", tutorials=False)
    yield app
    pygame.quit()


class Route(PlayerPad):
    def step(self, *args, **kwargs):
        super().step(*args, **kwargs)
        assert not (self.player.on_ladder and 152 <= self.x / TILE <= 153)

    def leap(self, edge, row, goal, height):
        self.travel(edge, row)
        self.travel(goal, height, jump=True)

    def leap_series(self, *steps):
        for edge, row, goal, height in steps:
            self.leap(edge, row, goal, height)

    def board(self, edge, row, goal, axis, platform_row):
        self.travel(edge, row)
        platform = next(mp for mp in self.game.world.moving
                        if mp.axis == axis and abs(mp.base.x / TILE - goal) < .15
                        and mp.base.y == (platform_row + .5) * TILE)
        self.step(platform.rect.centerx / TILE, jump=True)
        for _ in range(300):
            if (self.player.grounded and platform.rect.left < self.x < platform.rect.right
                    and abs(self.bottom - platform.rect.top) <= 2):
                return
            self.step(platform.rect.centerx / TILE)
        pytest.fail(f"Gracz nie wszedł na ruchomy podest: {self.x, self.bottom}")

    def blast(self, x, retreat, row, wall):
        self.travel(x, row)
        assert self.game.dynamites
        self.step(dynamite=True)
        self.travel(retreat, row)
        self.advance_until(lambda: not any(
            t.kind == "destructible" and t.rect.x == wall * TILE
            for t in self.game.world.tiles), retreat)

    def spring(self, takeoff, row, spring, destination, height):
        self.travel(takeoff, row)
        self.travel(spring, jump=True)
        self.advance_until(lambda: self.player.vel.y < -950, spring)
        self.travel(destination, height)

    def rejoin(self, edge, row):
        # Droga krzyżuje x=152 powyżej końca drabiny albo na podeście.
        # Nie puszczamy sterowania w górę po opuszczeniu krótkich drabin bocznych.
        self.travel(edge, row)
        self.travel(155.5, jump=True)
        self.travel(161.5, 13)
        assert self.bottom == 13 * TILE and self.x > 159 * TILE
        assert not self.player.on_ladder


def forest(app):
    p = Route(app, 33, 84.6)
    p.climb(85.5, 24, edge=87.5)
    p.travel(93.5, 21.75, jump=True)
    p.leap_series(
        (94.4, 21.75, 98.4, 20.75), (100.3, 20.75, 106.3, 18.75),
        (109.3, 18.75, 114.3, 19.75), (119.3, 19.75, 124.3, 16.75),
        (128.3, 16.75, 133.3, 14.75), (136.3, 14.75, 141.3, 12.75),
        (143.3, 12.75, 148.3, 11.75),
    )
    p.rejoin(150.7, 11.75)
    return p


def grotto(app):
    p = Route(app, 34, 84.6)
    p.climb(85.5, 22)
    p.travel(88.5, 22, jump=True)
    p.blast(90.5, 87.5, 22, 92)
    p.travel(94.5, 22)
    assert any(ch.opened and int(ch.x) // TILE == 94 for ch in p.game.world.chests)
    p.travel(95.45, 22)
    p.blast(95.45, 91.3, 22, 96)
    p.board(101.3, 22, 103.5, "y", 20)
    p.travel(107.3, 17.75, jump=True)
    p.leap_series(
        (110.3, 17.75, 114.5, 15.75), (117.3, 15.75, 121.5, 16.75),
        (124.3, 16.75, 129.5, 13.75), (132.3, 13.75, 137.5, 11.75),
        (140.3, 11.75, 145.5, 12.75),
    )
    p.rejoin(150.7, 12.75)
    return p


def dunes(app):
    p = Route(app, 35, 71.6)
    p.climb(72.5, 24, edge=74.5)
    p.board(74.5, 23.75, 79.4, "x", 24)
    p.travel(85.5, 22.75, jump=True)
    p.leap_series((86.4, 22.75, 90.5, 21.75), (93.4, 21.75, 98.5, 20.75))
    p.board(100.3, 20.75, 103.5, "x", 20)
    p.travel(107.5, 19.75, jump=True)
    p.leap_series((111.4, 19.75, 116.5, 16.75), (120.3, 16.75, 125.5, 14.75))
    p.board(128.3, 14.75, 131.5, "x", 15)
    p.travel(136.3, 12.75, jump=True)
    p.leap(141.4, 12.75, 146.5, 11.75)
    p.rejoin(150.7, 11.75)
    return p


def snowy(app):
    p = Route(app, 36, 118)
    p.travel(119.4, 28)
    p.travel(122.5, 24.75, jump=True)
    p.leap_series((124.3, 24.75, 128.5, 22.75), (130.3, 22.75, 131.5, 22))
    p.travel(138.7, 22)
    assert p.has(136, 21, "gem")
    p.leap_series((139.4, 22, 142.5, 18.75), (145.3, 18.75, 147.75, 15.75),
                  (148.6, 15.75, 150.25, 12.75))
    p.travel(150.25, 12.75)
    p.travel(155.5, jump=True)
    p.travel(156.5, 10.75)
    p.step(156.5, up=-1, jump=True)
    p.travel(161.5, 13)
    return p


def tram(app):
    p = Route(app, 37, 83.5)
    p.climb(84.5, 24, edge=82)
    p.board(82, 23.75, 77.5, "y", 23)
    p.travel(73.5, 21.75, jump=True)
    p.leap_series((73.5, 21.75, 70.5, 19.75), (71.4, 19.75, 74.4, 16.75),
                  (76.3, 16.75, 80.5, 15.75))
    p.board(88.3, 15.75, 92.5, "x", 16)
    p.travel(97.5, 15.75, jump=True)
    p.board(104.3, 15.75, 107.5, "y", 15)
    p.travel(111.5, 12.75, jump=True)
    p.board(119.4, 12.75, 124.5, "x", 13)
    p.travel(129.5, 11.75, jump=True)
    p.leap(139.4, 11.75, 144.5, 10.75)
    p.rejoin(150.7, 10.75)
    return p


def vents(app):
    p = Route(app, 38, 85.6)
    p.climb(86.5, 24, edge=88.5)
    p.spring(88.5, 23.75, 90.5, 89.5, 16.75)
    p.leap(91.4, 16.75, 95.5, 16)
    p.spring(96.3, 16, 97.5, 102.4, 8.75)
    p.leap_series((104.3, 8.75, 109.5, 9.75), (115.3, 9.75, 120.5, 12))
    p.spring(121.3, 12, 122.5, 129.5, 4.75)
    p.leap_series((131.3, 4.75, 136.5, 6.75), (141.3, 6.75, 146.5, 7.75))
    p.rejoin(150.7, 7.75)
    return p


def clocks(app):
    p = Route(app, 39, 118)
    p.travel(119.4, 28)
    p.travel(122.5, 24.75, jump=True)
    p.board(123.3, 24.75, 127.5, "y", 24)
    p.travel(131.5, 21.75, jump=True)
    p.board(134.3, 21.75, 137.5, "x", 20)
    p.travel(141.5, 18.75, jump=True)
    p.board(143.3, 18.75, 145.5, "y", 17)
    p.travel(148.2, 14.75, jump=True)
    p.leap(149.3, 14.75, 150.4, 11.75)
    p.rejoin(150.7, 11.75)
    return p


@pytest.mark.parametrize(("number", "route"), list(enumerate(
    (forest, grotto, dunes, snowy, tram, vents, clocks), 33)),
    ids=["33", "34", "35", "36", "37", "38", "39"],
)
def test_distinct_path_reaches_flag_without_central_ladder(style_app, number, route):
    pad = route(style_app)
    finished, *_ = run_route(
        style_app, number - 1, *WITNESSES.get(number, (0, 0)),
        fast_run=True, resume=(pad.game, pad.frame),
    )
    assert finished is pad.game and finished.level_done and not finished.dead


def test_new_ravine_platform_splits_low_forest_drop(style_app):
    p = Route(style_app, 33, 167.3)
    p.travel(169.5, 13)
    # Zejście na kładkę nad wodą nie wymaga dalekiego skoku.
    p.travel(171.5, 13.75)
    p.travel(174.5, 14, jump=True)


def test_new_ravine_platform_splits_high_snow_jump(style_app):
    p = Route(style_app, 36, 231.5)
    p.travel(232.5, 14)
    # Dwa krótsze skoki zamiast wchodzenia na wysoki brzeg na raz.
    p.travel(234.5, 12.75, jump=True)
    p.travel(236.5, 12, jump=True)
