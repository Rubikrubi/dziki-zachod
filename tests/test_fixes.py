import copy
import os
import unittest
from unittest import mock

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

import app as app_module
from entities import Bullet, TileObj
from game_session import GameSession
from levels import LEVELS, TILE
from world import World


class FixesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with mock.patch.object(app_module, "write_save"):
            cls.app = app_module.App()

    @classmethod
    def tearDownClass(cls):
        pygame.quit()

    def setUp(self):
        self.saved = copy.deepcopy(self.app.save)

    def tearDown(self):
        self.app.save = self.saved
        self.app.test_level = None

    def test_level_test_from_editor_does_not_touch_campaign_save(self):
        self.app.save["continue"] = {"level": 3, "score": 10, "hearts": 3, "ammo": 6, "dynamites": 0}
        self.app.save["checkpoint"] = None
        self.app.save["highscore"] = 5
        self.app.save["medals"] = {}
        self.app.test_level = 2
        game = GameSession(self.app, 2)
        game.score = 99999
        with mock.patch.object(app_module, "write_save") as writer:
            self.app.save_checkpoint(game)
            game.show_context_tip("level_test_only", "Podpowiedź w teście.", pygame.time.get_ticks())
            self.assertNotIn("level_test_only", self.app.save["tips_seen"])
            game.complete_level(pygame.time.get_ticks())
            self.app.show_ending(game.score)
            self.assertFalse(self.app.update_highscore(game.score))
        writer.assert_not_called()
        self.assertEqual(self.app.save["continue"]["level"], 3)
        self.assertIsNone(self.app.save["checkpoint"])
        self.assertEqual(self.app.save["highscore"], 5)
        self.assertEqual(self.app.save["medals"], {})

    def test_test_mode_replays_same_level_and_ends_on_title(self):
        self.app.test_level = 1
        game = GameSession(self.app, 1)
        self.app.game = game
        with mock.patch.object(app_module, "write_save"):
            game.complete_level(0)
        game.transition_at = 0
        game.update(1 / 60)
        self.assertIsNot(self.app.game, game)
        self.assertEqual(self.app.game.level_index, 1)
        self.app.return_to_title()
        self.assertFalse(self.app.test_mode)

    def test_lava_during_invulnerability_respawns_without_extra_damage(self):
        game = GameSession(self.app, 0)
        game.hearts = 2
        game.invuln_until = pygame.time.get_ticks() + 5000
        game.player.teleport(game.world.spawn.x + 300, game.world.spawn.y - 50)
        self.assertFalse(game.damage_player(game.player.rect.centerx, respawn=True))
        self.assertEqual(game.hearts, 2)
        self.assertEqual(game.player.rect.centerx, int(game.world.spawn.x))

    def test_damage_player_reports_real_heart_loss(self):
        game = GameSession(self.app, 0)
        game.shield_charges = 0
        game.invuln_until = 0
        hearts = game.hearts
        self.assertTrue(game.damage_player(game.player.rect.centerx + 50))
        self.assertEqual(game.hearts, hearts - 1)
        self.assertFalse(game.damage_player(game.player.rect.centerx + 50))

    def test_bullet_knockback_does_not_push_enemy_into_wall(self):
        game = GameSession(self.app, 0)
        enemy = next((e for e in game.world.enemies if e.type != "boss"), None)
        if enemy is None:
            self.skipTest("brak przeciwnika")
        enemy.hp = 5
        wall = pygame.Rect(enemy.rect.right + 4, enemy.rect.top - 40, 64, 200)
        game.world.tiles.append(TileObj(wall, "", "solid"))
        bullet = Bullet(enemy.rect.left - 10, enemy.rect.centery, 1, False, 0)
        game.bullet_hit_enemy(bullet, enemy)
        self.assertFalse(enemy.rect.colliderect(wall))

    def test_level_four_outlaw_stands_on_ground_and_can_be_shot(self):
        game = GameSession(self.app, 3)
        outlaw = next(enemy for enemy in game.world.enemies if enemy.type == "outlaw")

        self.assertTrue(any(
            tile.rect.top == outlaw.rect.bottom
            and tile.rect.left <= outlaw.rect.centerx < tile.rect.right
            for tile in game.world.tiles
        ))
        self.assertFalse(any(outlaw.rect.colliderect(tile.rect) for tile in game.world.tiles))
        self.assertFalse(any(
            other is not outlaw and outlaw.rect.colliderect(other.rect)
            for other in game.world.enemies
        ))

        game.player.teleport(outlaw.rect.centerx - 180, outlaw.rect.bottom)
        game.player.facing = 1
        muzzle_x = game.player.rect.centerx + 30
        muzzle_y = game.player.rect.centery - 2
        self.assertIs(game.first_enemy_in_line(muzzle_x, muzzle_y, 1), outlaw)

    def test_level_four_boss_defeat_and_flag_advance_to_level_five(self):
        game = GameSession(self.app, 3)
        self.app.game = game
        self.app.state = "game"
        self.app.paused = False
        self.app.replay_level = None
        outlaw = next(enemy for enemy in game.world.enemies if enemy.type == "outlaw")
        game.kill_enemy(outlaw)
        game.hitstop_until = 0
        self.assertFalse(outlaw.active)

        flag_x, flag_bottom = game.world.flag
        game.player.teleport(flag_x, flag_bottom)
        with mock.patch.object(app_module, "write_save"):
            game.update(1 / 60)
            self.assertTrue(game.level_done)
            game.transition_at = 0
            game.update(1 / 60)
        self.assertEqual(self.app.game.level_index, 4)


if __name__ == "__main__":
    unittest.main()


class GraphicsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with mock.patch.object(app_module, "write_save"):
            cls.app = app_module.App()

    def test_ground_decor_never_uses_full_grass_tile(self):
        for index in range(len(LEVELS)):
            world = World(LEVELS[index], index)
            self.assertFalse(any(frame == "grass.png" for frame, *_ in world.ground_decor))

    def test_exposed_terrain_edges_use_rounded_tiles(self):
        world = World(LEVELS[0], 0)
        prefix = world.theme["tile"]
        cells = {(t.rect.x // TILE, t.rect.y // TILE): t for t in world.tiles}
        for (c, r), tile in cells.items():
            if (c, r - 1) in cells:
                self.assertEqual(tile.frame, f"{prefix}Center.png")
            elif (c - 1, r) not in cells and (c + 1, r) in cells:
                self.assertEqual(tile.frame, f"{prefix}Left.png")
            elif (c + 1, r) not in cells and (c - 1, r) in cells:
                self.assertEqual(tile.frame, f"{prefix}Right.png")

    def test_world_renders_for_every_level(self):
        for index in range(len(LEVELS)):
            game = GameSession(self.app, index)
            game.draw(self.app.screen)
