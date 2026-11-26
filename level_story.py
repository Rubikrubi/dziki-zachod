"""Opcjonalne cele fabularne i przejścia odblokowywane na planszy."""

from __future__ import annotations

import pygame

from bank_art import sign
from entities import MovingPlatform, Pickup, TileObj
from gamemath import clamp
from levels import TILE


WOOD_EDGE = (54, 31, 23)
WOOD = (139, 83, 44)
WOOD_LIGHT = (208, 145, 77)
BRASS = (242, 190, 94)
SIGNAL = (104, 208, 164)


class MineLift(MovingPlatform):
    """Winda zatrzymuje się na obu przystankach, żeby można było wsiąść."""

    def __init__(self, x: int, bottom: int, top: int):
        super().__init__(x, bottom + TILE // 2, "y")
        self.travel = bottom - top
        self.travel_seconds = self.travel / 165

    def update(self, dt: float):
        self.t += dt
        self.prev = self.rect.copy()
        wait = 1.6
        leg = wait + self.travel_seconds
        phase = self.t % (2 * leg)
        up = (phase - wait) / self.travel_seconds
        down = (2 * leg - phase) / self.travel_seconds
        fraction = clamp(min(up, down), 0, 1)
        self.rect.y = round(self.base.y - TILE // 2 - self.travel * fraction)


class LevelStory:
    def __init__(self, definition: dict, rows: list[str]):
        self.definition = definition
        self.goals = []
        for item in definition["objectives"]:
            x = item["col"] * TILE + TILE // 2
            y = item["row"] * TILE + TILE // 2
            self.goals.append((Pickup("story", x, y), item))

        self.shortcut = route = definition["shortcut"]
        self.opened = False
        self.bridge = []
        self.lift = None
        x, y = route["col"] * TILE, route["row"] * TILE
        if route["kind"] == "bridge":
            col, row = route["col"], route["row"]
            deck_y = y if rows[row][col - 1:col] in ("#", "=", "R") else y - TILE // 4
            for col in range(route["col"], route["end"]["col"] + 1):
                rect = pygame.Rect(col * TILE, deck_y, TILE, 22)
                self.bridge.append(TileObj(rect, "", "story_bridge"))
        else:
            self.lift = MineLift(x + TILE // 2, y + TILE, route["end"]["row"] * TILE)

    def open_shortcut(self, world) -> bool:
        """Odtwórz przejście także po wczytaniu stanu z checkpointu."""
        if self.opened or any(goal.active for goal, _ in self.goals):
            return False
        self.opened = True
        world.platforms.extend(self.bridge)
        if self.lift is not None:
            world.moving.append(self.lift)
        return True

    @staticmethod
    def draw_sign(surface, view, x, y, title, detail, alert=False):
        if view.inflate(520, 116).collidepoint(x, y):
            board = sign(title, detail, alert)
            surface.blit(board, board.get_rect(midbottom=(x - view.x, y - view.y)))

    def draw(self, surface, cam_x: int, cam_y: int):
        view = surface.get_rect().move(cam_x, cam_y)
        for notice in self.definition["signs"]:
            x = notice["col"] * TILE + TILE // 2
            y = notice["row"] * TILE - 18
            self.draw_sign(surface, view, x, y, notice["title"], notice["detail"])

        if self.lift is not None:
            x, y = self.draw_lift(surface, view)
        else:
            x, y = self.draw_bridge(surface, view)
        route = self.shortcut
        self.draw_sign(surface, view, x, y, route["title"],
                       route["ready"] if self.opened else route["locked"], not self.opened)

        for index, (goal, item) in enumerate(self.goals, 1):
            if not view.inflate(TILE, TILE).collidepoint(goal.x, goal.y):
                continue
            x, y = round(goal.x - view.x), round(goal.y - view.y)
            draw_objective(surface, x, y, item["kind"], goal.active, index)

    def draw_lift(self, surface, view):
        lift = self.lift
        x, bottom = round(lift.base.x), round(lift.base.y) - TILE // 2
        top = bottom - lift.travel
        cabin = lift.rect.move(-view.x, -view.y)
        for rail in (x - 25, x + 25):
            pygame.draw.line(surface, WOOD_EDGE, (rail - view.x, top - 14 - view.y),
                             (rail - view.x, bottom + 10 - view.y), 7)
            pygame.draw.line(surface, WOOD_LIGHT, (rail - 1 - view.x, top - 14 - view.y),
                             (rail - 1 - view.x, bottom + 10 - view.y), 2)
        pygame.draw.line(surface, WOOD_EDGE, (cabin.centerx, top - view.y),
                         (cabin.centerx, cabin.top - 20), 3)
        pygame.draw.rect(surface, WOOD_EDGE, (cabin.left, cabin.top, cabin.width, 15), border_radius=3)
        pygame.draw.rect(surface, WOOD if self.opened else (99, 70, 48),
                         (cabin.left + 2, cabin.top + 2, cabin.width - 4, 9), border_radius=2)
        pygame.draw.lines(surface, WOOD_LIGHT, False,
                          [(cabin.left + 4, cabin.top), (cabin.left + 16, cabin.top - 20),
                           (cabin.right - 16, cabin.top - 20), (cabin.right - 4, cabin.top)], 3)
        pygame.draw.circle(surface, SIGNAL if self.opened else BRASS,
                           (cabin.left + 16, cabin.top - 20), 4)
        return x + 100, bottom - 112

    def draw_bridge(self, surface, view):
        start = self.bridge[0].rect
        if self.opened:
            for plank in self.bridge:
                if not view.inflate(TILE, TILE).colliderect(plank.rect):
                    continue
                x, y = plank.rect.x - view.x, plank.rect.y - view.y
                pygame.draw.line(surface, WOOD, (x, y - 25), (x + TILE, y - 25), 4)
                pygame.draw.line(surface, WOOD_EDGE, (x + 5, y - 29), (x + 5, y + 16), 6)
                pygame.draw.rect(surface, WOOD_EDGE, (x, y, TILE, 17))
                pygame.draw.rect(surface, WOOD, (x + 1, y + 2, TILE - 2, 12))
                pygame.draw.line(surface, WOOD_LIGHT, (x + 1, y + 2), (x + TILE - 2, y + 2), 2)
        x, y = start.x - view.x, start.y - view.y
        for post in (x - 5, x + TILE - 3):
            pygame.draw.rect(surface, WOOD_EDGE, (post, y - 63, 9, 66), border_radius=3)
            pygame.draw.line(surface, WOOD_LIGHT, (post + 2, y - 60), (post + 2, y - 4), 2)
        beam_y = y - 60 if self.opened else y - 38
        pygame.draw.rect(surface, WOOD_EDGE, (x - 7, beam_y, TILE + 14, 13), border_radius=3)
        pygame.draw.circle(surface, SIGNAL if self.opened else BRASS, (x + TILE // 2, beam_y + 6), 4)
        return start.centerx, start.top - 72


def draw_objective(surface, x, y, kind, active, index):
    ink = BRASS if active else SIGNAL
    if kind == "telegraph":
        pygame.draw.rect(surface, WOOD_EDGE, (x - 22, y + 1, 44, 20), border_radius=4)
        pygame.draw.rect(surface, WOOD_LIGHT, (x - 19, y + 2, 38, 7), border_radius=2)
        pygame.draw.line(surface, WOOD_EDGE, (x - 12, y - 2), (x + 10, y - 10), 5)
        pygame.draw.circle(surface, ink, (x + 12, y - 11), 6)
        pygame.draw.line(surface, WOOD_EDGE, (x + 20, y + 2), (x + 20, y - 43), 4)
        pygame.draw.circle(surface, ink, (x + 20, y - 44), 4)
    elif kind == "pennant":
        color = ((216, 101, 78), (97, 147, 203))[index % 2] if active else SIGNAL
        pygame.draw.circle(surface, ink, (x, y), 24, 3)
        pygame.draw.line(surface, WOOD_EDGE, (x - 8, y - 13), (x - 8, y + 15), 3)
        pygame.draw.polygon(surface, color, [(x - 7, y - 13), (x + 15, y - 5), (x - 7, y + 2)])
        pygame.draw.line(surface, ink, (x - 7, y - 13), (x + 15, y - 5), 2)
    elif active and kind == "crank":
        pygame.draw.circle(surface, WOOD_EDGE, (x, y), 20)
        pygame.draw.circle(surface, ink, (x, y), 18, 4)
        pygame.draw.line(surface, ink, (x - 11, y + 10), (x + 12, y - 11), 4)
        pygame.draw.circle(surface, ink, (x + 11, y - 12), 5)
    elif active:
        pygame.draw.polygon(surface, WOOD_EDGE, [(x - 20, y - 16), (x + 22, y - 16),
                                                (x + 16, y + 18), (x - 23, y + 18)])
        pygame.draw.polygon(surface, (242, 213, 159), [(x - 17, y - 13), (x + 19, y - 13),
                                                       (x + 13, y + 15), (x - 20, y + 15)])
        pygame.draw.lines(surface, WOOD, False, [(x - 11, y + 7), (x - 4, y - 4),
                                                (x + 3, y + 1), (x + 12, y - 8)], 2)
