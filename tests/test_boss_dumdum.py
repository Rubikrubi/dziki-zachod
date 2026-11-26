import os
import unittest
from unittest import mock

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

import app as app_module
from enemies import Enemy
from entities import Shop
from game_session import GameSession
from levels import LEVELS
from tuning import (
    DUMDUM_PACK_SIZE, GRIZZLY_ROAR_MS, GRIZZLY_STRIDE_PX, MOVE_SPEED, WALK_FRAME_COUNT,
)


class BossDumDumTests(unittest.TestCase):
    """Strzał w grizzly używa DUM-DUM i nie zużywa zwykłych nabojów."""

    @classmethod
    def setUpClass(cls):
        cls.save_patch = mock.patch.object(app_module, "write_save")
        cls.save_patch.start()
        cls.app = app_module.App()

    @classmethod
    def tearDownClass(cls):
        cls.save_patch.stop()
        pygame.quit()

    def make_game(self, enemy_type, ammo=10, dumdum=3):
        game = GameSession(self.app, 0, 0, 3, ammo, 0, dumdum)
        game.player.facing = 1
        enemy = Enemy("bandit", 0, 0, 0)
        enemy.type = enemy_type
        enemy.rect.midleft = (game.player.rect.right + 80, game.player.rect.centery)
        game.world.enemies[:] = [enemy]
        game.world.solid_entries = lambda: []
        return game

    def test_shot_at_boss_uses_dumdum_and_keeps_ammo(self):
        game = self.make_game("boss")
        game.try_shoot(100000)
        self.assertEqual(game.ammo, 10)
        self.assertEqual(game.dumdum, 2)
        self.assertTrue(game.bullets[-1].dumdum)

    def test_shot_at_boss_without_dumdum_wastes_nothing(self):
        game = self.make_game("boss", dumdum=0)
        game.try_shoot(100000)
        self.assertEqual(game.ammo, 10)
        self.assertEqual(game.bullets, [])

    def test_shot_at_normal_enemy_uses_regular_ammo(self):
        game = self.make_game("bandit")
        game.try_shoot(100000)
        self.assertEqual(game.ammo, 9)
        self.assertEqual(game.dumdum, 3)
        self.assertFalse(game.bullets[-1].dumdum)

    def test_final_grizzly_commits_to_its_telegraphed_charge(self):
        index = next(i for i, level in enumerate(LEVELS) if level.get("id") == "31_ostatni_bastion")
        game = GameSession(self.app, index)
        boss = next(enemy for enemy in game.world.enemies if enemy.finale)
        game.player.teleport(boss.rect.centerx - 350, boss.rect.bottom)
        self.assertEqual(boss.final_boss_speed(game, 1000), 0)
        self.assertEqual(boss.aim_dir, -1)
        warning = boss.attack_warning_until
        game.player.teleport(boss.rect.centerx + 160, boss.rect.bottom)
        self.assertEqual(boss.final_boss_speed(game, warning - 1), 0)
        self.assertGreater(boss.final_boss_speed(game, warning), MOVE_SPEED)
        self.assertEqual(boss.dir, -1)
        self.assertLess(boss.final_boss_speed(game, boss.charge_until), MOVE_SPEED)
        boss.hp = 2
        before = boss.next_attack
        self.assertEqual(boss.final_boss_speed(game, before), 0)
        self.assertLess(boss.attack_warning_until - before, warning - 1000)

    def test_boss_shop_has_emergency_ammo_without_allowing_stockpiling(self):
        game = self.make_game("boss", ammo=0, dumdum=0)
        game.ammo = 0
        shop = Shop(200, 576)
        self.assertEqual(game.shop_items(shop)[1]["price"], 0)
        game.shop_purchase(shop, 1, 1000)
        self.assertEqual(game.dumdum, DUMDUM_PACK_SIZE)
        self.assertGreater(game.shop_items(shop)[1]["price"], 0)
        game.shop_purchase(shop, 1, 2000)
        self.assertEqual(game.dumdum, DUMDUM_PACK_SIZE)
        self.assertIsNone(game.choose_ammo_for_shot())

    def test_grizzly_paws_touch_ground_in_idle_walk_and_roar(self):
        enemy = Enemy("boss", 140, 220, 0)
        surface = pygame.Surface((280, 260), pygame.SRCALPHA)
        for walk_dist, roaring in ((0, False), (8, False), (8.5, False),
                                   (17, False), (26, False), (34, False), (0, True)):
            enemy.moving = bool(walk_dist)
            enemy.walk_dist = walk_dist
            enemy.walk_frame = (walk_dist / (2 * GRIZZLY_STRIDE_PX) % 1) * WALK_FRAME_COUNT
            enemy.roaring_until = 1000 + GRIZZLY_ROAR_MS // 2 if roaring else 0
            with mock.patch.object(enemy, "_blit_with_flash") as blit:
                enemy._draw_grizzly(surface, self.app.assets, 0, 0, 1000)
            img, pos, _flash = blit.call_args.args[-3:]
            self.assertEqual(pos[1] + img.get_bounding_rect().bottom, enemy.rect.bottom)

    def test_grizzly_roar_has_its_own_sound(self):
        self.assertIn("roar", self.app.sounds.sounds)
        self.assertGreater(self.app.sounds.sounds["roar"].get_length(), 0.7)
        with mock.patch.object(self.app.sounds, "play") as play:
            self.app.sounds.roar()
        play.assert_called_once_with("roar")


if __name__ == "__main__":
    unittest.main()
