"""Regression tests for broad-phase collision and jump grace periods."""

import os
import random
import unittest
from types import SimpleNamespace
from unittest import mock

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from app import App
from game_session import GameSession
from levels import LEVELS
from world import World


class CollisionIndexTests(unittest.TestCase):
    def test_nearby_colliders_match_full_scan_across_campaign(self):
        rng = random.Random(17)
        for level_index, level in enumerate(LEVELS):
            world = World(level, level_index)
            entries = world.solid_entries()
            for _ in range(30):
                area = pygame.Rect(
                    rng.randrange(-64, world.world_w + 64),
                    rng.randrange(-64, world.world_h + 64),
                    rng.randrange(8, 100),
                    rng.randrange(8, 100),
                )
                expected = [entry for entry in entries if area.colliderect(entry[0])]
                self.assertEqual(world.solid_near(area), expected)

    def test_destroyed_wall_disappears_from_index(self):
        world = World(LEVELS[6], 6)
        wall = next(tile for tile in world.tiles if tile.kind == "destructible")
        self.assertTrue(any(entry[2] is wall for entry in world.solid_near(wall.rect)))

        world.tiles.remove(wall)

        self.assertFalse(any(entry[2] is wall for entry in world.solid_near(wall.rect)))

        world.tiles.append(wall)
        self.assertTrue(any(entry[2] is wall for entry in world.solid_near(wall.rect)))

    def test_shadow_search_matches_full_scan(self):
        world = World(LEVELS[6], 6)
        session = SimpleNamespace(world=world)
        supports = (
            [tile.rect for tile in world.tiles]
            + [platform.rect for platform in world.platforms]
            + [box.rect for box in world.coin_boxes]
            + [platform.rect for platform in world.moving]
        )
        rng = random.Random(31)
        for _ in range(50):
            x = rng.uniform(0, world.world_w)
            feet = rng.uniform(0, world.world_h)
            expected = min((
                rect.top for rect in supports
                if rect.left - 4 <= x <= rect.right + 4
                and feet - 4 <= rect.top <= feet + 560
            ), default=None)
            self.assertEqual(
                GameSession.shadow_top_for(session, x, feet), expected,
            )

    def test_coyote_time_cannot_produce_a_second_jump(self):
        app = App()
        try:
            game = GameSession(app, 0)
            player = game.player
            player.grounded = True
            game.jump_pressed = True
            with mock.patch.object(game, "move_player"):
                player.update(game, 0.0, 1000)
                first_velocity = player.vel.y
                self.assertEqual(first_velocity, game.jump_velocity)
                self.assertEqual(player.last_grounded_at, -9999)

                game.jump_pressed = True
                player.update(game, 0.0, 1020)
                self.assertEqual(player.vel.y, first_velocity)
        finally:
            pygame.quit()

    def test_jump_press_survives_a_skipped_hitstop_frame(self):
        app = App()
        try:
            game = GameSession(app, 0)
            with mock.patch.object(pygame.time, "get_ticks", return_value=1000):
                game.handle_event(pygame.event.Event(
                    pygame.KEYDOWN, key=pygame.K_SPACE, repeat=False,
                ))
            game.reset_frame_inputs()  # hitstop skipped Player.update
            self.assertEqual(game.player.jump_pressed_at, 1000)
            game.player.grounded = True
            with mock.patch.object(game, "move_player"):
                game.player.update(game, 0.0, 1050)
            self.assertEqual(game.player.vel.y, game.jump_velocity)
        finally:
            pygame.quit()

    def test_each_campaign_level_renders_at_spawn(self):
        app = App()
        try:
            for level_index in range(len(LEVELS)):
                with self.subTest(level_index=level_index):
                    game = GameSession(app, level_index)
                    game.draw(app.screen)
        finally:
            pygame.quit()


if __name__ == "__main__":
    unittest.main()
