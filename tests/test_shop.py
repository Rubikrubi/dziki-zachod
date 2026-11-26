import os
import unittest
from unittest import mock

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

import app as app_module
from entities import Pickup, Shop
from game_session import GameSession
from tuning import (
    DUMDUM_PACK_SIZE, DUMDUM_PRICE_COINS, GEM_COINS, SHOP_AMMO_PACK, SHOP_DYNAMITE_PACK,
    UPGRADE_DEFS,
)
from ui_layout import SHOP_ROW_RECTS


class ShopAndGemTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Testy nie mogą nadpisywać prawdziwego save.json gracza.
        cls.save_patch = mock.patch.object(app_module, "write_save")
        cls.save_patch.start()
        cls.app = app_module.App()
        cls.app.save["tutorials"] = True

    @classmethod
    def tearDownClass(cls):
        cls.save_patch.stop()
        pygame.quit()

    def make_game(self):
        game = GameSession(self.app, 0)
        shop = Shop(game.player.rect.centerx, game.player.rect.bottom, "magazine")
        game.world.shops.append(shop)
        return game, shop

    def test_gem_adds_20_coins(self):
        game, _ = self.make_game()
        before = game.coin_count
        game.collect(Pickup("gem", 100.0, 100.0))
        self.assertEqual(game.coin_count, before + GEM_COINS)
        self.assertEqual(GEM_COINS, 20)

    def test_shop_sells_ammo_dumdum_and_equipment(self):
        game, shop = self.make_game()
        game.coin_count = 40
        game.ammo = 0
        game.dynamites = 0
        with mock.patch.object(app_module, "write_save"):
            game.shop_purchase(shop, 0, 10_000)
            game.shop_purchase(shop, 1, 20_000)
            game.shop_purchase(shop, 2, 30_000)
            game.shop_purchase(shop, 4, 40_000)
            game.shop_purchase(shop, 4, 50_000)  # wyposażenie tylko raz
        self.assertEqual(game.ammo, min(game.max_ammo, SHOP_AMMO_PACK))
        self.assertEqual(game.dumdum, DUMDUM_PACK_SIZE)
        self.assertEqual(game.dynamites, SHOP_DYNAMITE_PACK)
        self.assertEqual(game.upgrades.get("magazine"), 1)
        self.assertTrue(shop.purchased)
        spent = 2 + DUMDUM_PRICE_COINS + 3 + UPGRADE_DEFS["magazine"]["price"]
        self.assertEqual(game.coin_count, 40 - spent)
        # Ammo i DUM-DUM można dokupować wielokrotnie.
        with mock.patch.object(app_module, "write_save"):
            game.shop_purchase(shop, 1, 60_000)
        self.assertEqual(game.dumdum, 2 * DUMDUM_PACK_SIZE)

    def test_shop_refuses_without_coins(self):
        game, shop = self.make_game()
        game.coin_count = 1
        dumdum = game.dumdum
        game.shop_purchase(shop, 1, 10_000)
        self.assertEqual(game.dumdum, dumdum)
        self.assertEqual(game.coin_count, 1)

    def test_clicking_a_shop_item_buys_without_firing(self):
        game, shop = self.make_game()
        game.active_shop = shop
        game.coin_count = 10
        game.handle_event(pygame.event.Event(
            pygame.MOUSEBUTTONDOWN, button=1, pos=SHOP_ROW_RECTS[1].center,
        ))
        self.assertEqual(game.dumdum, DUMDUM_PACK_SIZE)
        self.assertEqual(game.coin_count, 10 - DUMDUM_PRICE_COINS)
        self.assertFalse(game.shoot_pressed)
        self.assertFalse(game.shoot_held)

    def test_shop_menu_renders_and_keys_buy(self):
        game, shop = self.make_game()
        game.coin_count = 10
        game.update(1 / 60)  # gracz stoi w sklepie → active_shop
        self.assertIs(game.active_shop, shop)
        game.draw(self.app.screen)
        dumdum = game.dumdum
        with mock.patch.object(app_module, "write_save"):
            game.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_2, mod=0, unicode="2"))
        self.assertEqual(game.dumdum, dumdum + DUMDUM_PACK_SIZE)


if __name__ == "__main__":
    unittest.main()
