"""Replays of the tactical alternate routes, from an ordinary level start."""

import random

import pygame
import pytest

from app import App
from levels import TILE
from night_run import run_route
from test_adventure_40_46 import Play, X, ledge


def ride(p, col, row):
    moving = next(m for m in p.game.world.moving
                  if m.base.x == X(col) and m.base.y == X(row))
    p.step(moving.rect.centerx, jump=True)
    for _ in range(25):
        p.step(moving.rect.centerx)
    p.until(lambda: p.p.grounded and abs(p.xy[1] - moving.rect.top) <= 3
            and abs(p.xy[0] - moving.rect.centerx) < 30,
            lambda: moving.rect.centerx)


def upper_road(p):
    p.stand(X(155))
    assert p.xy[1] == 13 * TILE
    assert not p.p.on_ladder
    assert any(int(cp.x) // TILE == 155 and cp.active for cp in p.game.world.checkpoints)


def clouds(p):
    p.route(X(97))
    p.stand(X(103))
    p.jump(X(103), ledge(26))
    for edge, target, row in ((105, 108, 23), (111, 115, 20),
                              (117, 121, 17), (123, 127, 14),
                              (129, 133, 12), (136, 141, 12),
                              (144, 149, 12)):
        p.stand(X(edge))
        p.jump(X(target), ledge(row))
    for c, r in ((109, 22), (115, 19), (121, 16), (127, 13), (142, 11)):
        assert not p.pickup(c, r).active
    p.jump(X(155), 13 * TILE)
    upper_road(p)


def blast(p, plant, retreat, col):
    p.stand(X(plant))
    p.step(X(retreat), dynamite=True)
    p.stand(X(retreat))
    coords = {(col * TILE, r * TILE) for r in (21, 22, 23)}
    p.until(lambda: not coords.intersection(t.rect.topleft for t in p.game.world.tiles
                                           if t.kind == "destructible"), X(retreat))


def vault(p):
    p.route(X(22))
    p.stand(X(26))
    p.climb(X(26), ledge(24) - 28)
    p.off_ladder(X(28), ledge(24))
    assert p.game.dynamites == 1
    blast(p, 29, 27, 31)
    p.stand(X(36))
    assert p.chest(36, 23).opened
    assert p.game.dynamites >= 1
    blast(p, 36, 33, 38)
    p.stand(X(37))
    p.jump(X(41), ledge(24))
    assert p.chest(41, 23).opened
    p.stand(X(43))
    p.jump(X(48), ledge(26))
    p.stand(X(53))
    assert p.xy[1] == 28 * TILE
    assert not any(shop.purchased for shop in p.game.world.shops)


def factory(p):
    p.route(X(136))
    p.stand(X(138))
    ride(p, 138, 26)
    ride(p, 141, 23)
    p.jump(X(144), ledge(21))
    p.stand(X(145))
    ride(p, 147, 18)
    p.jump(X(149), ledge(15))
    p.jump(X(151), ledge(12))
    assert not p.pickup(149, 14).active
    p.jump(X(155), ledge(10))
    p.stand(X(160))
    upper_road(p)


def swamp(p):
    p.route(X(83))
    p.stand(X(84))
    ride(p, 86, 29)
    p.jump(X(91), 29 * TILE)
    assert not p.pickup(91, 28).active


def ice(p):
    p.route(X(137))
    p.stand(X(140))
    if p.xy[1] > ledge(26):
        p.jump(X(140), ledge(26))
    p.step(X(142), jump=True)
    p.until(lambda: p.p.vel.y < -790, X(142))
    p.until(lambda: p.p.grounded and abs(p.xy[1] - ledge(19)) <= 3, X(146))
    p.jump(X(144), ledge(16))
    p.jump(X(148), ledge(14))
    p.jump(X(151), ledge(12))
    assert not p.pickup(146, 18).active and not p.pickup(144, 15).active
    p.jump(X(155), 13 * TILE)
    upper_road(p)


def castle(p):
    p.route(X(147))
    p.stand(X(152))
    p.climb(X(152), 13 * TILE - 208)
    p.stand(X(157))
    p.route(X(174), upper=True)
    p.stand(X(175))
    p.climb(X(175), 6 * TILE - 28)
    p.off_ladder(X(178), 6 * TILE)
    p.stand(X(184))
    assert p.chest(183, 5).opened
    assert not any(e.active and e.type == "outlaw" and e.rect.top < 6 * TILE
                   and X(174) < e.rect.centerx < X(188) for e in p.game.world.enemies)
    ride(p, 188, 6)
    ride(p, 193, 6)
    p.jump(X(198), ledge(6))
    p.stand(X(199))
    ride(p, 204, 6)
    p.jump(X(210), ledge(6))
    assert not p.pickup(198, 5).active and not p.pickup(210, 5).active
    p.stand(X(214))


def postal(p):
    p.route(X(81))
    p.stand(X(84))
    p.climb(X(84), ledge(22) - 30)
    p.off_ladder(X(88), ledge(22))
    p.stand(X(90))
    ride(p, 92, 22)
    p.jump(X(96), ledge(22))
    p.stand(X(98))
    p.jump(X(102), ledge(23))
    p.stand(X(104))
    ride(p, 107, 23)
    p.jump(X(112), ledge(24))
    p.stand(X(113))
    p.jump(X(118), ledge(26))
    assert not p.pickup(112, 23).active
    p.stand(X(122))
    assert p.xy[1] == 29 * TILE


ROUTES = {40: clouds, 41: vault, 42: factory, 43: swamp,
          44: ice, 45: castle, 46: postal}


@pytest.fixture(scope="module")
def styles_app():
    app = App()
    app.save.update(difficulty="normal", tutorials=False)
    yield app
    pygame.quit()


@pytest.mark.parametrize("number", ROUTES)
def test_tactical_alternate_route_from_start(styles_app, number):
    rng = random.getstate()
    try:
        witness = Play(styles_app, number)
        ROUTES[number](witness)
        world = witness.game.world
        assert not witness.game.dead
        assert len(world.water_basins) == 14
        assert all(w.rect.top == max(w.left_bank, w.right_bank) + 8
                   and w.rect.bottom in (20 * TILE, world.world_h) for w in world.water_basins)
        assert all(world.checkpoint_position(cp.x, cp.bottom) == (cp.x, cp.bottom)
                   for cp in world.checkpoints)
        alternate_to_finish = {40: (-14, 1), 42: (0, 0), 44: (-15, 0), 45: (0, 0)}
        if number in alternate_to_finish:
            off, style = alternate_to_finish[number]
            finished, _, _, _, _ = run_route(
                styles_app, number - 1, off, style,
                resume=(witness.game, witness.frame),
            )
            assert finished is witness.game
            assert finished.level_done and not finished.dead
    finally:
        random.setstate(rng)
