"""Odnogi 47–53: wejścia pada od startu, bez przestawiania gracza i fizyki."""

import pygame
import pytest

from app import App
from game_loop import STEP_SECONDS as STEP
from levels import TILE
from night_run import axis_to, run_route
from test_night_levels import WITNESSES

# Drabina, wysokość zejścia [px], bezpieczna półka, pozycja skarbu.
ROUTES = {
    47: (87, 1340, 84.5, (74, 17)),
    48: (68, 1340, 66.5, (61, 21)),
    49: (86, 1405, 89.5, (101, 23)),
    50: (84, 1405, 87.5, (97, 22)),
    51: (86, 1340, 83.8, (76, 20)),
    52: (86, 1385, 88.3, (96, 16)),
    53: (72, 1415, 75.5, (83, 18)),
}
SHOPS = {48: (64, 28), 50: (81, 27), 51: (80, 27), 53: (79, 28)}


@pytest.fixture(scope="module")
def adventure_app():
    app = App()
    app.save.update(difficulty="normal", tutorials=False)
    yield app
    pygame.quit()


def reward_claimed(game, col, row):
    for pickup in game.world.pickups:
        if pickup.kind in ("artifact", "gem") and (int(pickup.x) // TILE, int(pickup.y) // TILE) == (col, row):
            return not pickup.active
    for chest in game.world.chests:
        if (int(chest.x) // TILE, int(chest.bottom) // TILE) == (col, row):
            return chest.opened
    pytest.fail(f"Brak przewidzianej nagrody: {col}, {row}")


@pytest.mark.parametrize("number", ROUTES)
def test_optional_route_reward_from_start(adventure_app, number):
    ladder, crest, ledge, prize = ROUTES[number]
    game, start, *_ = run_route(
        adventure_app, number - 1, *WITNESSES.get(number, (0, 0)),
        observe=lambda g, *_: g.player.rect.centerx >= (ladder - 1.6) * TILE,
    )
    player = game.player
    phase, last_jump, boarded_at = "center", -1000, 0
    used_spring = used_mover = False

    def steer(target):
        game.pad_axis_x = axis_to(target * TILE - player.rect.centerx)

    def jump():
        nonlocal last_jump
        if frame - last_jump > 28:
            game.jump_pressed = game.space_pressed = True
            last_jump = frame

    for frame in range(start + 1, start + 2800):
        x, y = (v / TILE for v in player.rect.midbottom)
        game.reset_frame_inputs()
        game.pad_jump_held = True
        game.pad_axis_x = game.pad_hat_y = 0

        if phase in ("center", "climb"):
            steer(ladder + .5)
            if abs(x - ladder - .5) < .29 or phase == "climb":
                game.pad_hat_y = 1
            if player.on_ladder:
                phase = "exit" if player.rect.bottom <= crest else "climb"
        elif phase == "exit":
            steer(ledge)
            if player.grounded and abs(x - ledge) < .3:
                phase = "work"
        elif number == 47:
            if phase == "work":
                steer(84.3)
                if abs(x - 84.3) < .18 and abs(player.vel.x) < 65:
                    jump()
                    phase = "middle"
            elif phase == "middle":
                steer(78.65)
                if player.grounded and y < 21 and x < 79.5 and abs(player.vel.x) < 80:
                    jump()
                    phase = "top"
            else:
                steer(74.5)
        elif number == 48:
            if phase == "work":
                steer(64.7)
                if abs(x - 64.7) < .22 and game.dynamites:
                    game.dynamite_pressed = True
                    phase = "fuse"
            elif phase == "fuse":
                steer(67.3)
                if not any(t.kind == "destructible" and t.rect.x == 63 * TILE for t in game.world.tiles):
                    phase = "chest"
            else:
                steer(61.5)
        elif number == 49:
            if phase == "work":
                steer(89.5)
                if abs(x - 89.5) < .28 and abs(player.vel.x) < 80:
                    jump()
                    phase = "middle"
            elif phase == "middle":
                steer(95.5)
                if player.grounded and abs(x - 95.5) < .35 and abs(player.vel.x) < 90 and 21 < y < 22:
                    jump()
                    phase = "chest"
            else:
                steer(101.5)
        elif number == 50:
            wagon = next(m for m in game.world.moving if (int(m.base.x) // TILE, int(m.base.y) // TILE) == (90, 23))
            if phase == "work":
                steer(87.5)
                if abs(x - 87.5) < .26 and abs(player.vel.x) < 80:
                    jump()
                    phase = "wagon"
            elif phase in ("wagon", "ride"):
                steer(wagon.rect.centerx / TILE)
                if (phase == "wagon" and player.grounded and abs(player.rect.bottom - wagon.rect.top) <= 2
                        and wagon.rect.left <= player.rect.centerx <= wagon.rect.right):
                    used_mover = True
                    boarded_at, phase = frame, "ride"
                if phase == "ride" and frame - boarded_at > 25 and wagon.rect.centerx / TILE > 90.66:
                    jump()
                    phase = "chest"
            else:
                steer(97.1)
        elif number == 51:
            if phase == "work":
                steer(84.3)
                if abs(x - 84.3) < .25 and abs(player.vel.x) < 80:
                    jump()
                    phase = "roof"
            else:
                steer(76.5)
                if x > 78.7 and 19.8 < y <= 21 and player.grounded:
                    jump()
        elif number == 52:
            if phase == "work":
                steer(90.5)
                if abs(x - 88.5) < .6 and player.grounded:
                    jump()
                if player.vel.y < -820:
                    used_spring = True
                    phase = "bounce"
            else:
                steer(96.5)
        elif number == 53:
            if phase == "work":
                steer(75.5)
                if abs(x - 75.5) < .35 and abs(player.vel.x) < 90:
                    jump()
                    phase = "second_ladder"
            elif phase == "second_ladder":
                steer(81.5)
                if abs(x - 81.5) < .29:
                    game.pad_hat_y = 1
                if player.rect.bottom <= 19 * TILE - 31 and player.on_ladder:
                    phase = "gallery"
            else:
                steer(83.5)

        enemy = game.first_enemy_in_line(player.rect.centerx, player.rect.centery - 2, player.facing)
        if enemy is not None and abs(enemy.rect.centerx - player.rect.centerx) < 445:
            game.shoot_pressed = True
        game.update(STEP, game.scene_started_at + round(frame * STEP * 1000))
        assert not game.dead, (number, phase, frame, player.rect.midbottom)
        if reward_claimed(game, *prize):
            break
    else:
        pytest.fail(f"Nie zdobyto nagrody na poziomie {number}; faza {phase}, pozycja {player.rect.midbottom}.")

    if number == 48:
        assert not any(t.kind == "destructible" and t.rect.x == 63 * TILE for t in game.world.tiles)
    if number == 50:
        assert used_mover
    if number == 52:
        assert used_spring


@pytest.mark.parametrize("number", SHOPS)
def test_new_shop_reachable_and_accepts_coins(adventure_app, number):
    game, *_ = run_route(
        adventure_app, number - 1, *WITNESSES.get(number, (0, 0)),
        observe=lambda g, *_: g.active_shop is not None,
    )
    shop = game.active_shop
    assert shop is not None
    assert (int(shop.x) // TILE, int(shop.bottom) // TILE - 1) == SHOPS[number]
    product = "dynamite" if number == 48 else "ammo"
    field = "dynamites" if number == 48 else "ammo"
    pos, item = next((i, it) for i, it in enumerate(game.shop_items(shop)) if it["key"] == product)
    coins, supply = game.coin_count, getattr(game, field)
    key = (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4, pygame.K_5)[pos]
    game._handle_keydown(pygame.event.Event(pygame.KEYDOWN, key=key))
    assert game.coin_count == coins - item["price"]
    assert getattr(game, field) > supply
