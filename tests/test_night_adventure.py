"""Regresje przebudowanych odnóg w kampanii 33–60."""

import pygame
import pytest

from app import App
from checkpoint_compat import LADDER_LAYOUTS, SIDE_ROUTE_LAYOUTS, STYLE_LAYOUTS
from game_session import GameSession
from levels import LEVELS, TILE


@pytest.fixture(scope="module")
def adventure_app():
    app = App()
    app.save.update(difficulty="normal", tutorials=False)
    yield app
    pygame.quit()


@pytest.mark.parametrize("number", range(33, 61))
def test_exact_previous_revision_resumes_real_checkpoint_with_collected_treasure(adventure_app, number):
    index = number - 1
    definition = LEVELS[index]
    world = GameSession(adventure_app, index).world
    previous, current = LADDER_LAYOUTS[definition["id"]]
    original, after_side_routes = SIDE_ROUTE_LAYOUTS[definition["id"]]
    assert original != previous == after_side_routes
    newest = definition["layout_version"]
    assert previous != current != newest
    assert STYLE_LAYOUTS[definition["id"]] == (current, newest)
    versions = (original, previous, current)

    treasure = next(item for item in world.pickups
                    if (item.kind, int(item.x) // TILE, int(item.y) // TILE) == ("coin", 9, 28))
    for marker in world.checkpoints:
        saved = {
            "level": index, "layout_version": previous, "x": marker.x, "bottom": marker.bottom,
            "coins": 17, "elapsed_ms": 54321,
            "collected_pickups": [{"kind": "coin", "x": treasure.x, "y": treasure.y}],
        }
        for older in versions:
            loaded = GameSession(adventure_app, index, checkpoint=dict(saved, layout_version=older))
            assert loaded.coin_count == 17
            assert tuple(loaded.world.spawn) == (marker.x, marker.bottom)
            assert loaded.collectibles_collected == 1
            assert loaded.scene_started_at - loaded.level_started_at == 54321
            assert any(cp.active and cp.x == marker.x and cp.bottom == marker.bottom
                       for cp in loaded.world.checkpoints)

        # Nieznana wersja zawsze wraca na start, z monetami.
        unknown = GameSession(adventure_app, index, checkpoint=dict(saved, layout_version=0))
        assert unknown.world.spawn == world.spawn and unknown.coin_count == 17

    # Nawet rozpoznany numer układu nie autoryzuje losowego miejsca odrodzenia.
    saved.update(x=world.spawn.x + 5, bottom=world.spawn.y)
    loaded = GameSession(adventure_app, index, checkpoint=saved)
    assert loaded.world.spawn == world.spawn
    assert loaded.coin_count == 17 and loaded.collectibles_collected == 0


def test_keeps_only_directional_guidance_on_night_maps():
    for definition in LEVELS[32:60]:
        assert {hint["kind"] for hint in definition["route_hints"]} <= {"ladder", "landing"}


@pytest.mark.parametrize("number", range(33, 61))
def test_shops_when_present_stand_on_safe_ground(adventure_app, number):
    world = GameSession(adventure_app, number-1).world
    for shop in world.shops:
        assert world.checkpoint_position(shop.x, shop.bottom) == (shop.x, shop.bottom)
        assert not any(enemy.rect.colliderect(shop.rect) for enemy in world.enemies)
        assert not any(water.colliderect(shop.rect) for water in world.lava)
        assert shop.x < world.flag[0] - 4 * TILE


def test_night_shop_can_be_reached_and_paid_for_with_coins_from_the_route(adventure_app):
    from night_run import run_route
    from tuning import SHOP_DYNAMITE_PACK

    receipt = {}

    def buy(game, _frame, now):
        shop = game.active_shop
        if shop is None or not game.player.grounded:
            return False
        previous = game.dynamites
        balance = game.coin_count
        price = game.shop_items(shop)[2]["price"]
        game.draw(adventure_app.screen, now)
        game.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_3, mod=0, unicode="3"))
        receipt.update(previous=previous, count=game.dynamites, cost=balance-game.coin_count, price=price)
        return True

    game, *_ = run_route(adventure_app, 32, -15, 0, observe=buy)
    assert not game.dead and receipt
    assert receipt["cost"] == receipt["price"] > 0
    assert receipt["count"] == receipt["previous"] + SHOP_DYNAMITE_PACK
