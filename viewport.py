"""Present the game at its logical resolution on a resizable display."""

import sys

import pygame

WEB = sys.platform == "emscripten"


class Viewport:
    def __init__(self, size: tuple[int, int], fullscreen: bool) -> None:
        self.canvas = pygame.Surface(size)
        self.scaled: pygame.Surface | None = None
        self.windowed_size: tuple[int, int] | None = None
        self.set_mode(fullscreen)

    def set_mode(self, fullscreen: bool) -> None:
        if WEB:
            # Przeglądarka: płótno ma stały rozmiar, strona sama je skaluje.
            self.windowed_size = self.canvas.get_size()
            self.window = pygame.display.set_mode(self.windowed_size)
            return
        if fullscreen:
            previous = getattr(self, "window", None)
            windowed_size = previous.get_size() if previous is not None else None
            self.window = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
            if windowed_size and min(windowed_size) > 0:
                self.windowed_size = windowed_size
        else:
            if self.windowed_size is None:
                desktop_w, desktop_h = pygame.display.get_desktop_sizes()[0]
                width, height = self.canvas.get_size()
                scale = min(1.0, desktop_w / width * 0.94, desktop_h / height * 0.88)
                self.windowed_size = max(1, round(width * scale)), max(1, round(height * scale))
            self.window = pygame.display.set_mode(self.windowed_size, pygame.RESIZABLE)

    def destination(self) -> pygame.Rect:
        return self.canvas.get_rect().fit(self.window.get_rect())

    def to_game(self, pos: tuple[int, int]) -> tuple[int, int]:
        bounds = self.destination()
        if not bounds.collidepoint(pos):
            return -1, -1
        return (
            (pos[0] - bounds.x) * self.canvas.get_width() // bounds.width,
            (pos[1] - bounds.y) * self.canvas.get_height() // bounds.height,
        )

    def present(self) -> None:
        bounds = self.destination()
        if not bounds.width or not bounds.height:
            return
        if bounds.size == self.canvas.get_size():
            frame = self.canvas
        else:
            if self.scaled is None or self.scaled.get_size() != bounds.size:
                self.scaled = pygame.Surface(bounds.size, 0, self.canvas)
            pygame.transform.smoothscale(self.canvas, bounds.size, self.scaled)
            frame = self.scaled
        if bounds.size != self.window.get_size():
            self.window.fill((20, 13, 10))
        self.window.blit(frame, bounds)
        pygame.display.flip()
