"""Camera behavior independent of the rendering frame rate."""

import unittest

import pygame

from camera import Camera


class CameraTests(unittest.TestCase):
    def test_same_tracking_after_equal_elapsed_time(self):
        player = pygame.Rect(1500, 560, 44, 72)
        one_step = Camera()
        many_steps = Camera()
        one_step.follow(player, 0, (3000, 1400), (1280, 720), 1.0)
        for _ in range(60):
            many_steps.follow(player, 0, (3000, 1400), (1280, 720), 1 / 60)
        self.assertAlmostEqual(one_step.x, many_steps.x, places=6)
        self.assertAlmostEqual(one_step.y, many_steps.y, places=6)

    def test_look_ahead_changes_direction_and_respects_world_edges(self):
        player = pygame.Rect(1800, 560, 44, 72)
        camera = Camera()
        for _ in range(90):
            camera.follow(player, 270, (2200, 1400), (1280, 720), 1 / 60)
        self.assertGreater(camera.look_ahead, 0)
        self.assertLessEqual(camera.x, 2200 - 1280)

        for _ in range(90):
            camera.follow(player, -270, (2200, 1400), (1280, 720), 1 / 60)
        self.assertLess(camera.look_ahead, 0)
        self.assertGreaterEqual(camera.x, 0)

        small_world = Camera()
        small_world.follow(player, 270, (900, 500), (1280, 720), 1.0)
        self.assertEqual((small_world.x, small_world.y), (0, 0))

    def test_looking_down_requires_a_deliberate_hold_while_stationary(self):
        world, view = (3200, 1700), (1280, 720)
        player = pygame.Rect(1500, 640, 44, 72)
        camera = Camera()
        camera.snap(player, world, view)
        resting_y = camera.y

        for _ in range(12):
            camera.follow(player, 0, world, view, 1 / 120, grounded=True, look_down=True)
        self.assertAlmostEqual(camera.y, resting_y)
        for _ in range(120):
            camera.follow(player, 0, world, view, 1 / 120, grounded=True, look_down=True)
        self.assertGreater(camera.y, resting_y + 130)

        for _ in range(180):
            camera.follow(player, 270, world, view, 1 / 120, grounded=True, look_down=True)
        self.assertAlmostEqual(camera.y, resting_y, delta=1)


if __name__ == "__main__":
    unittest.main()
