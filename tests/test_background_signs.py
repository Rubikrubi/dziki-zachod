"""Background signs must remain readable in the mirrored parallax half."""

import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from app import App
from graphics import BACKGROUND_SIGN_RECTS
from levels import LEVELS


class BackgroundSignTests(unittest.TestCase):
    def test_mirrored_backgrounds_keep_original_sign_lettering(self):
        app = App()
        try:
            for theme in ({"bg": "bg_town"}, LEVELS[5]["theme"]):
                with self.subTest(background=theme["bg"]):
                    self.check_background_signs(app, theme)
        finally:
            pygame.quit()

    def check_background_signs(self, app, theme):
        background = app.assets.background_for(theme)
        strip = app.assets.background_strip(theme)
        width = background.get_width()

        for x, y, sign_width, sign_height in BACKGROUND_SIGN_RECTS[theme["bg"]]:
            with self.subTest(sign=(x, y)):
                source = background.subsurface((x, y, sign_width, sign_height))
                reflected = strip.subsurface((
                    2 * width - x - sign_width, y, sign_width, sign_height,
                ))
                self.assertTrue(
                    pygame.image.tobytes(reflected, "RGB")
                    == pygame.image.tobytes(source, "RGB"),
                    "The sign in the mirrored background differs from the original",
                )

        # The mirrored panorama still joins without a vertical seam.
        self.assertEqual(strip.get_at((width - 1, 0)), strip.get_at((width, 0)))
        self.assertEqual(strip.get_at((0, 0)), strip.get_at((2 * width - 1, 0)))


if __name__ == "__main__":
    unittest.main()
