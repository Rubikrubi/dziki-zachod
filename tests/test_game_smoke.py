import os
import random
import unittest
from unittest import mock


os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

import app as app_module
from config import FPS, HEIGHT, WIDTH
from effects import Popup
from enemies import Enemy
from entities import DynamiteStick
from game_session import GameSession
from levels import LEVELS, TILE
from save_io import sanitize_checkpoint
from tuning import DESTRUCTIBLE_WALL_SCORE, FIRE_COOLDOWN_MS, GOLD, MAX_AMMO, START_AMMO, WHITE
from world import World


class GameSmokeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = app_module.App()
        cls.app.save["tutorials"] = True

    @classmethod
    def tearDownClass(cls):
        pygame.quit()

    def test_main_screens_render(self):
        self.app.draw_title()
        self.app.state = "options"
        self.app.draw_options()
        self.assertEqual(self.app.screen.get_size(), (WIDTH, HEIGHT))

    def test_mini_boss_uses_its_own_sprite(self):
        surface = pygame.Surface((320, 220), pygame.SRCALPHA)
        bandit = Enemy("bandit", 160, 190, 0)
        outlaw = Enemy("outlaw", 160, 190, 0)
        with mock.patch.object(self.app.assets, "character_pose", wraps=self.app.assets.character_pose) as pose,                 mock.patch.object(self.app.assets, "bandit_pose", wraps=self.app.assets.bandit_pose) as rig:
            bandit.draw(surface, self.app.assets, 0, 0, 100000)
            outlaw.draw(surface, self.app.assets, 0, 0, 100000)
        # Bandyta i kapitan mają szkielet nóg, każdy na własnym sprite'cie.
        self.assertEqual([call.args[0] for call in rig.call_args_list],
                         ["bandit_walk1", "outlaw_captain"])
        self.assertEqual(pose.call_args_list, [])
        self.assertEqual(self.app.assets.images["outlaw_captain"].get_size(), (256, 256))
        self.assertLess(outlaw.visual_top, outlaw.rect.top)

    def test_tutorial_advances_after_each_required_action(self):
        game = GameSession(self.app, 0)
        game.tutorial_step_started_at = 0

        game.player.rect.centerx += 64
        game.update_tutorial(1000)
        self.assertEqual(game.tutorial_step, 1)

        game.jump_pressed = True
        game.update(1 / FPS, 2000)
        self.assertEqual(game.tutorial_step, 1)
        game.player.grounded = True
        game.update(1 / FPS, 2010)
        self.assertEqual(game.tutorial_step, 2)

        game.reset_frame_inputs()
        game.ammo = 0
        game.shoot_pressed = True
        game.update(1 / FPS, 3000)
        self.assertEqual(game.tutorial_step, 2)
        game.ammo = 1
        game.update(1 / FPS, 3000 + game.fire_cooldown_ms)
        self.assertEqual(game.tutorial_step, 3)
        self.assertGreater(game.tutorial_complete_until, 3000)

        game.update_tutorial(game.tutorial_complete_until + 1)
        self.assertEqual(game.tutorial_step, -1)

    def test_tutorial_only_appears_on_first_level_when_enabled(self):
        self.assertEqual(GameSession(self.app, 1).tutorial_step, -1)
        self.app.save["tutorials"] = False
        try:
            self.assertEqual(GameSession(self.app, 0).tutorial_step, -1)
        finally:
            self.app.save["tutorials"] = True

    def test_shoot_input_stays_held_until_release(self):
        game = GameSession(self.app, 0)

        game.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_x))
        self.assertTrue(game.shoot_pressed)
        self.assertTrue(game.shoot_held)

        game.reset_frame_inputs()
        self.assertFalse(game.shoot_pressed)
        self.assertTrue(game.shoot_held)

        game.handle_event(pygame.event.Event(pygame.KEYUP, key=pygame.K_x))
        self.assertFalse(game.shoot_held)

    def test_pause_does_not_freeze_death_or_level_transition(self):
        game = GameSession(self.app, 0)
        self.app.paused = False

        game.dead = True
        game.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE))
        self.assertFalse(self.app.paused)

        game.dead = False
        game.level_done = True
        game.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_p))
        self.assertFalse(self.app.paused)

        game.level_done = False
        game.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE))
        self.assertTrue(self.app.paused)
        self.app.paused = False

    def test_pause_time_is_excluded_from_level_timer(self):
        game = GameSession(self.app, 0)
        self.app.paused = False
        started_at = game.level_started_at

        with mock.patch.object(pygame.time, "get_ticks", side_effect=(1000, 4600)):
            game.toggle_pause()
            game.toggle_pause()

        self.assertEqual(game.level_started_at, started_at + 3600)
        self.assertIsNone(game.pause_started_at)

    def test_resume_button_excludes_pause_time_from_level_timer(self):
        game = GameSession(self.app, 0)
        self.app.paused = False
        started_at = game.level_started_at

        with mock.patch.object(pygame.time, "get_ticks", side_effect=(1000, 4600)):
            game.toggle_pause()
            game.activate_pause_action(0)

        self.assertFalse(self.app.paused)
        self.assertEqual(game.level_started_at, started_at + 3600)
        self.assertIsNone(game.pause_started_at)

    def test_pause_shifts_active_world_timers(self):
        game = GameSession(self.app, 0)
        game.sticks = [DynamiteStick(100, 100, 1000)]
        game.world.enemies[0].next_attack = 6000
        game.popups = [Popup("test", 100, 100, 7000, WHITE)]

        with mock.patch.object(pygame.time, "get_ticks", side_effect=(2000, 5000)):
            game.toggle_pause()
            game.toggle_pause()

        self.assertEqual(game.sticks[0].explode_at, 5500)
        self.assertEqual(game.world.enemies[0].next_attack, 9000)
        self.assertEqual(game.popups[0].until, 10000)

    def test_custom_asset_validation_rejects_missing_and_external_files(self):
        import levels

        self.assertTrue(levels._custom_asset_exists("assets/bg_canyon.png"))
        self.assertFalse(levels._custom_asset_exists("assets/no-such-file.png"))
        self.assertFalse(levels._custom_asset_exists("../main.py"))

    def test_focus_loss_releases_device_inputs(self):
        game = GameSession(self.app, 0)
        game.shoot_held = True
        game.pad_jump_held = True
        game.pad_axis_x = 1.0
        game.pad_axis_y = -1.0
        game.pad_hat_x = 1
        game.pad_hat_y = -1

        game.release_held_inputs()

        self.assertFalse(game.shoot_held)
        self.assertFalse(game.pad_jump_held)
        self.assertEqual(game.pad_axis_x, 0.0)
        self.assertEqual(game.pad_axis_y, 0.0)
        self.assertEqual(game.pad_hat_x, 0)
        self.assertEqual(game.pad_hat_y, 0)

    def test_combat_feedback_adds_hitstop_without_changing_game_state(self):
        game = GameSession(self.app, 0)
        # Plansza 1 nie ma już Indianina; hitstop musi zatrzymać każdego wroga.
        enemy = next(e for e in game.world.enemies if e.type != "boss")
        old_x = enemy.rect.x
        old_player_x = game.player.rect.x

        game.combat_feedback(enemy.rect.centerx, enemy.rect.centery)

        self.assertGreater(game.hitstop_until, pygame.time.get_ticks())
        game.update(1 / FPS)
        self.assertEqual(enemy.rect.x, old_x)
        self.assertEqual(game.player.rect.x, old_player_x)
        self.assertGreater(game.combat_flash_until, pygame.time.get_ticks())

    def test_upgrades_change_weapon_and_survive_checkpoint_save(self):
        game = GameSession(
            self.app,
            0,
            ammo=12,
            upgrades={"magazine": 1, "rapid_fire": 1, "power": 1, "high_jump": 1, "shield": 1},
        )
        self.assertEqual(game.max_ammo, MAX_AMMO + 3)
        self.assertEqual(game.fire_cooldown_ms, FIRE_COOLDOWN_MS - 45)
        self.assertEqual(game.bullet_damage, 2)
        self.assertEqual(game.shield_charges, 1)

        checkpoint = game.world.checkpoints[0]
        game.coin_count = 4
        with mock.patch.object(app_module, "write_save"):
            game.activate_checkpoint(checkpoint)
        saved = self.app.save["checkpoint"]
        self.assertEqual(saved["level"], 0)
        self.assertEqual(saved["upgrades"]["rapid_fire"], 1)
        self.assertEqual(saved["coins"], 4)

        restored = GameSession(
            self.app,
            saved["level"],
            saved["score"],
            saved["hearts"],
            saved["ammo"],
            saved["dynamites"],
            saved["dumdum"],
            saved["upgrades"],
            saved,
            saved["coins"],
            saved["collectibles"],
        )
        self.assertEqual(restored.world.spawn.x, checkpoint.x)
        self.assertEqual(restored.coin_count, 4)
        self.assertEqual(restored.shield_charges, 1)

    def test_checkpoint_restores_consumed_world_items(self):
        old_checkpoint = self.app.save.get("checkpoint")
        try:
            game = GameSession(self.app, 0)
            pickup = next(item for item in game.world.pickups if item.kind == "coin")
            pickup.active = False
            box = game.world.coin_boxes[0]
            box.coins = 1
            chest = game.world.chests[0]
            game.coin_count = 7
            game.collectibles_collected = 3
            with mock.patch.object(random, "random", return_value=0.9):
                game.open_chest(chest)
            self.assertEqual(game.collectibles_collected, 4)

            with mock.patch.object(app_module, "write_save"):
                self.app.save_checkpoint(game)
            saved = sanitize_checkpoint(self.app.save["checkpoint"])
            restored = GameSession(self.app, 0, checkpoint=saved)

            restored_pickup = next(
                item for item in restored.world.pickups
                if item.kind == pickup.kind and item.x == pickup.x and item.y == pickup.y
            )
            self.assertFalse(restored_pickup.active)
            self.assertEqual(restored.world.coin_boxes[0].coins, 1)
            self.assertTrue(restored.world.chests[0].opened)
            self.assertEqual(restored.coin_count, 7)
            self.assertEqual(restored.collectibles_collected, game.collectibles_collected)
        finally:
            self.app.save["checkpoint"] = old_checkpoint

    def test_enemy_attack_spawns_projectile_and_easy_mode_is_gentler(self):
        old_difficulty = self.app.save.get("difficulty")
        try:
            self.app.save["difficulty"] = "normal"
            normal = GameSession(self.app, 0)
            bandit = next(enemy for enemy in normal.world.enemies if enemy.type == "bandit")
            normal.enemy_attack(bandit)
            self.assertEqual(len(normal.enemy_projectiles), 1)
            self.assertEqual(normal.enemy_projectiles[0].kind, "bullet")

            self.app.save["difficulty"] = "easy"
            easy = GameSession(self.app, 0)
            self.assertEqual(easy.max_hearts, 4)
            self.assertGreaterEqual(easy.ammo, START_AMMO + 2)
            self.assertLess(
                next(enemy for enemy in easy.world.enemies if enemy.type == "bandit").speed,
                bandit.speed,
            )
        finally:
            self.app.save["difficulty"] = old_difficulty

    def test_enemy_shot_has_a_readable_telegraph(self):
        game = GameSession(self.app, 0)
        bandit = next(enemy for enemy in game.world.enemies if enemy.type == "bandit")
        bandit.rect.centerx = game.player.rect.centerx + 180
        bandit.rect.centery = game.player.rect.centery
        bandit.pos.update(bandit.rect.x, bandit.rect.y)
        bandit.next_attack = 0

        now = pygame.time.get_ticks()
        bandit.update(game, 1 / FPS, now)

        self.assertGreater(bandit.attack_warning_until, now)
        self.assertEqual(game.enemy_projectiles, [])

        bandit.attack_warning_until = pygame.time.get_ticks() - 1
        bandit.update(game, 1 / FPS, pygame.time.get_ticks())
        self.assertEqual(len(game.enemy_projectiles), 1)
        self.assertGreater(bandit.next_attack, now)

    def test_dynamite_breaks_destructible_wall(self):
        game = GameSession(self.app, 6)
        wall = next(tile for tile in game.world.tiles if tile.kind == "destructible")
        before = game.score
        walls_before = sum(tile.kind == "destructible" for tile in game.world.tiles)
        game.explode(DynamiteStick(wall.rect.centerx, wall.rect.bottom, pygame.time.get_ticks()))
        self.assertNotIn(wall, game.world.tiles)
        # Ściana może mieć kilka bloczków; każdy zburzony daje punkty.
        destroyed = walls_before - sum(tile.kind == "destructible" for tile in game.world.tiles)
        self.assertGreaterEqual(destroyed, 1)
        self.assertEqual(game.score, before + destroyed * DESTRUCTIBLE_WALL_SCORE)

    def test_mid_campaign_levels_have_mini_bosses(self):
        for level_index in (3, 6):
            world = World(LEVELS[level_index], level_index)
            mini_bosses = [enemy for enemy in world.enemies if enemy.type == "outlaw"]
            self.assertEqual(len(mini_bosses), 1)
            self.assertEqual(mini_bosses[0].max_hp, 3)

    def test_level_completion_records_medal_and_collection_percent(self):
        old_medals = dict(self.app.save.get("medals", {}))
        old_completion = dict(self.app.save.get("completion", {}))
        try:
            game = GameSession(self.app, 0)
            game.level_started_at = pygame.time.get_ticks() - 1000
            with mock.patch.object(app_module, "write_save"):
                game.complete_level(pygame.time.get_ticks())
            self.assertTrue(game.level_done)
            self.assertEqual(game.level_medal, "gold")
            self.assertEqual(game.level_completion_percent, 0)
            self.assertEqual(self.app.save["medals"]["0"], "gold")
        finally:
            self.app.save["medals"] = old_medals
            self.app.save["completion"] = old_completion

    def test_level_result_card_renders_after_completion(self):
        old_medals = dict(self.app.save.get("medals", {}))
        old_completion = dict(self.app.save.get("completion", {}))
        try:
            game = GameSession(self.app, 0)
            now = pygame.time.get_ticks()
            game.level_started_at = now - 1000
            with mock.patch.object(app_module, "write_save"):
                game.complete_level(now)
            game.draw(self.app.screen)
            self.assertGreater(game.level_completion_bonus, 0)
        finally:
            self.app.save["medals"] = old_medals
            self.app.save["completion"] = old_completion

    def test_game_render_shows_offscreen_goal_hint(self):
        game = GameSession(self.app, 0)
        game.tutorial_step = -1
        game.scene_started_at = pygame.time.get_ticks() - 1000
        game.banner_until = 0

        game.draw(self.app.screen)
        self.assertEqual(self.app.screen.get_size(), (WIDTH, HEIGHT))

    def test_goal_hint_points_down_when_goal_is_below_the_view(self):
        game = GameSession(self.app, 0)
        game.world.flag = (WIDTH // 2, HEIGHT + TILE * 3)
        with mock.patch.object(pygame.draw, "polygon", wraps=pygame.draw.polygon) as polygon:
            game.draw_goal_hint(self.app.screen, 0, 0, game.scene_started_at)

        _surface, color, (tip, back_left, back_right) = polygon.call_args.args
        self.assertEqual(color, GOLD)
        self.assertGreater(tip.y, max(back_left.y, back_right.y))

    def test_ground_decor_is_only_placed_on_exposed_edges(self):
        world = World(LEVELS[0], 0)
        solid_cells = {(tile.rect.x // TILE, tile.rect.y // TILE) for tile in world.tiles}

        for _frame, x, bottom, _scale in world.ground_decor:
            col = int(x // TILE)
            row = int((bottom - 3) // TILE)
            self.assertNotIn((col, row - 1), solid_cells)

    def test_dumdum_survives_level_transition_and_campaign_save(self):
        game = GameSession(self.app, 0, ammo=4, dynamites=2, dumdum=7)
        self.assertEqual(game.dumdum, 7)
        self.assertEqual(game.level_start_dumdum, 7)

        game.level_done = True
        game.transition_at = 0
        game.update(0)
        self.assertIsNotNone(self.app.game)
        self.assertEqual(self.app.game.dumdum, 7)

        with mock.patch.object(app_module, "write_save"):
            self.app.show_gameover(game)
            self.app.retry_level()
        self.assertEqual(self.app.game.dumdum, 7)

        old_continue = self.app.save.get("continue")
        try:
            with mock.patch.object(app_module, "write_save"):
                self.app.save_campaign_progress(1, 250, 3, 8, 1, 7)
            self.assertEqual(self.app.save["continue"]["dumdum"], 7)
        finally:
            self.app.save["continue"] = old_continue


if __name__ == "__main__":
    unittest.main()
