"""Scenografia skarbca i dachów rysowana w przestrzeni świata."""

import math
import re
from functools import lru_cache

import pygame

from fonts import load_game_font
from entities import Chest
from levels import TILE


@lru_cache(maxsize=12)
def roof_tile(variant: int, left_end: bool, right_end: bool) -> pygame.Surface:
    tile = pygame.Surface((TILE, TILE))
    tile.fill((91, 43, 36))
    for row in range(3):
        y = 5 + row * 13
        for x in range(-9 if row % 2 else 0, TILE, 16):
            shade = (x // 16 + row * 3 + variant) % 5
            color = (154 + 5 * shade - 7 * row, 66 + 3 * shade, 48 + 2 * shade)
            pygame.draw.rect(tile, color, (x + 1, y, 15, 11), border_radius=3)
    pygame.draw.rect(tile, (247, 175, 114), (0, 0, TILE, 3))
    pygame.draw.rect(tile, (61, 39, 33), (0, 43, TILE, 21))
    pygame.draw.rect(tile, (153, 96, 65), (0, 44, TILE, 7))
    pygame.draw.rect(tile, (98, 62, 48), (0, 53, TILE, 5))
    if left_end:
        pygame.draw.rect(tile, (50, 29, 28), (0, 3, 3, TILE - 3))
    if right_end:
        pygame.draw.rect(tile, (50, 29, 28), (TILE - 3, 3, 3, TILE - 3))
    return tile


@lru_cache(maxsize=1)
def chimney_tile() -> pygame.Surface:
    tile = pygame.Surface((TILE, TILE), pygame.SRCALPHA)
    pygame.draw.rect(tile, (64, 40, 35), (3, 5, 58, 59))
    bricks = tile.subsurface((6, 13, 52, 50))
    for row in range(4):
        y = row * 13
        for x in range(-13 if row % 2 else 0, bricks.get_width(), 26):
            shade = (row * 3 + x // 26) % 4
            pygame.draw.rect(bricks, (128 + 9 * shade, 76 + 5 * shade, 60 + 4 * shade),
                             (x + 1, y, 24, 11), border_radius=2)
    pygame.draw.rect(tile, (67, 42, 35), (0, 0, TILE, 14), border_radius=4)
    pygame.draw.rect(tile, (180, 124, 88), (3, 2, TILE - 6, 6), border_radius=3)
    return tile


@lru_cache(maxsize=1)
def cellar_wall() -> pygame.Surface:
    wall = pygame.Surface((TILE * 4, TILE * 2))
    wall.fill((42, 34, 32))
    for row in range(4):
        for x in range(-32 if row % 2 else 0, wall.get_width(), 64):
            seed = (x // 16 + row * 7) % 5
            col = (78 + 5 * seed, 60 + 3 * seed, 51 + 2 * seed)
            pygame.draw.rect(wall, col, (x + 1, row * 32 + 1, 62, 29), border_radius=3)
            pygame.draw.line(wall, (115, 88, 68), (x + 5, row * 32 + 2), (x + 59, row * 32 + 2))
            pygame.draw.line(wall, (61, 48, 43), (x + 6, row * 32 + 28), (x + 57, row * 32 + 28))
    return wall


@lru_cache(maxsize=32)
def facade_column(height: int, palette: int, window: bool) -> pygame.Surface:
    colors = ((125, 85, 67), (135, 109, 81), (93, 107, 104))
    base = colors[palette]
    dark = tuple(channel - 22 for channel in base)
    light = tuple(channel + 13 for channel in base)
    wall = pygame.Surface((TILE, height))
    wall.fill(base)
    for y in range(0, height, 18):
        pygame.draw.line(wall, dark, (0, y), (TILE, y), 2)
        pygame.draw.line(wall, light, (0, y + 2), (TILE, y + 2))
    pygame.draw.rect(wall, dark, (0, 0, 4, height))
    for y in range(30, height - 75, 152):
        if window:
            pygame.draw.rect(wall, dark, (10, y, 45, 68), border_radius=3)
            pygame.draw.rect(wall, (52, 43, 40), (16, y + 6, 33, 56))
            pygame.draw.rect(wall, (105, 81, 56), (20, y + 10, 25, 44))
            pygame.draw.line(wall, light, (32, y + 7), (32, y + 58), 3)
            pygame.draw.line(wall, light, (16, y + 28), (48, y + 28), 3)
            pygame.draw.rect(wall, light, (9, y + 63, 47, 5))
    pygame.draw.rect(wall, dark, (0, height - 24, TILE, 24))
    return wall


@lru_cache(maxsize=2)
def vault_door(opened: bool) -> pygame.Surface:
    img = pygame.Surface((224, 215), pygame.SRCALPHA)
    frame = (30, 30, 30)
    pygame.draw.rect(img, frame, (6, 16, 212, 207), border_radius=38)
    pygame.draw.rect(img, (112, 99, 77), (12, 20, 200, 203), border_radius=34)
    pygame.draw.rect(img, (69, 62, 54), (19, 27, 186, 197), border_radius=29)

    center = (112, 120)
    pygame.draw.circle(img, frame, center, 84)
    pygame.draw.circle(img, (144, 127, 98), center, 78, 6)
    pygame.draw.circle(img, (29, 29, 33) if opened else (102, 100, 88), center, 69)
    if opened:
        pygame.draw.ellipse(img, (186, 147, 79), (75, 154, 74, 21))
        pygame.draw.ellipse(img, (227, 184, 103), (85, 154, 54, 12))
    else:
        pygame.draw.circle(img, (129, 126, 105), center, 62, 3)
        pygame.draw.circle(img, (60, 50, 42), center, 34, 7)
        pygame.draw.circle(img, (223, 183, 106), center, 31, 4)
        for angle in (0, 120, 240):
            arm = pygame.Vector2(28, 0).rotate(angle)
            pygame.draw.line(img, (223, 183, 106), center, arm + center, 4)
        pygame.draw.circle(img, (83, 65, 47), center, 7)
    for i in range(10):
        angle = i * math.tau / 10
        bolt = (112 + round(78 * math.cos(angle)), 120 + round(78 * math.sin(angle)))
        pygame.draw.circle(img, frame, bolt, 4)
        pygame.draw.circle(img, (193, 174, 135), bolt, 2)
    return img


@lru_cache(maxsize=2)
def wall_lamp(alert: bool) -> pygame.Surface:
    img = pygame.Surface((80, 80), pygame.SRCALPHA)
    color = (236, 93, 61) if alert else (247, 175, 76)
    for radius in range(36, 7, -2):
        alpha = round(63 * (1 - radius / 38) ** 1.5)
        pygame.draw.circle(img, (*color, alpha), (40, 40), radius)
    pygame.draw.rect(img, (44, 31, 28), (27, 26, 26, 29), border_radius=6)
    pygame.draw.rect(img, color, (31, 30, 18, 21), border_radius=4)
    pygame.draw.line(img, (255, 222, 164), (35, 34), (35, 46), 2)
    pygame.draw.line(img, (82, 48, 39), (28, 42), (52, 42), 3)
    return img


@lru_cache(maxsize=48)
def sign(title: str, detail: str, alarm: bool = False) -> pygame.Surface:
    large = load_game_font("menu", 19).render(title, True, (255, 226, 171))
    small = load_game_font("menu", 13).render(detail, True, (248, 192, 130))
    width = max(154, max(large.get_width(), small.get_width()) + 30)
    img = pygame.Surface((width, 54), pygame.SRCALPHA)
    fill = (95, 35, 33) if alarm else (62, 38, 30)
    frame = (218, 114, 77) if alarm else (172, 115, 65)
    pygame.draw.rect(img, (34, 24, 21), (0, 3, width, 51), border_radius=6)
    pygame.draw.rect(img, fill, (0, 0, width, 50), border_radius=6)
    pygame.draw.rect(img, frame, (1, 1, width - 2, 48), 2, border_radius=5)
    img.blit(large, large.get_rect(midtop=(width // 2, 6)))
    img.blit(small, small.get_rect(midtop=(width // 2, 29)))
    return img


class BankScenery:
    def __init__(self, rows: list[str], vault: Chest):
        self.vault = vault
        self.roofs = [pygame.Rect(match.start() * TILE, row * TILE, (match.end() - match.start()) * TILE, TILE)
                      for row, line in enumerate(rows) for match in re.finditer("R+", line)]
        self.room = None
        self.signs = []
        vault_col = int(vault.x) // TILE
        floor = round(vault.bottom + 2)
        room_row = floor // TILE - 1
        shafts = [c for c, cell in enumerate(rows[room_row]) if cell == "L"]
        left = max((c for c in shafts if c < vault_col), default=None)
        right = min((c for c in shafts if c > vault_col), default=None)
        if left is not None and right is not None:
            top = room_row
            while top > 0 and rows[top - 1][left] == "L":
                top -= 1
            street = (top + 1) * TILE
            if street < floor:
                room_left = max(0, left - 3) * TILE
                room_right = min(len(rows[room_row]), right + 4) * TILE
                self.room = pygame.Rect(room_left, street, room_right - room_left, floor - street)
                self.signs.append((left * TILE + TILE // 2, street - 80, "SKARBIEC", "ZEJDŹ DRABINĄ · OPCJONALNIE"))
                self.signs.append((right * TILE - 92, floor - 106, "WYJŚCIE", "DRABINA PO PRAWEJ"))
                if self.roofs:
                    first_roof = min(self.roofs, key=lambda roof: roof.left)
                    self.signs.append((first_roof.left - 3 * TILE, street - 128, "DACHY", "WSPIĘCIE LUB SKOK"))
        self.facade_bottom = (len(rows) - 1) * TILE + 16

    def draw(self, surface: pygame.Surface, cam_x: int, cam_y: int):
        view = surface.get_rect().move(cam_x, cam_y)
        lamp = wall_lamp(self.vault.opened)
        for index, roof in enumerate(self.roofs):
            height = self.facade_bottom - roof.bottom
            if height <= 0:
                continue
            facade = pygame.Rect(roof.left, roof.bottom, roof.width, height)
            visible = facade.clip(view)
            if visible.width and visible.height:
                first_x = max(roof.left, visible.left // TILE * TILE)
                for x in range(first_x, visible.right, TILE):
                    window = ((x - roof.left) // TILE) % 2 == 0
                    surface.blit(facade_column(height, index % 3, window), (x - cam_x, roof.bottom - cam_y))
                mount = (roof.centerx - cam_x, roof.bottom + 18 - cam_y)
                surface.blit(lamp, lamp.get_rect(center=mount))

        if self.room and self.room.colliderect(view):
            brick = cellar_wall()
            for y in range(self.room.top, self.room.bottom, brick.get_height()):
                for x in range(self.room.left, self.room.right, brick.get_width()):
                    width = min(brick.get_width(), self.room.right - x)
                    height = min(brick.get_height(), self.room.bottom - y)
                    surface.blit(brick, (x - cam_x, y - cam_y), (0, 0, width, height))

        x, bottom = round(self.vault.x - cam_x), round(self.vault.bottom + 2 - cam_y)
        if -140 <= x <= surface.get_width() + 140 and 0 <= bottom <= surface.get_height() + 225:
            door = vault_door(self.vault.opened)
            surface.blit(door, door.get_rect(midbottom=(x, bottom)))
            title = sign("ALARM", "PATROLE NA DACHACH", True) if self.vault.opened else sign("REZERWA BANKU", "ŁUP URUCHOMI ALARM")
            surface.blit(title, title.get_rect(midright=(x - 120, bottom - 151)))
            for offset in (-148, 148):
                surface.blit(lamp, lamp.get_rect(center=(x + offset, bottom - 97)))
        for x, bottom, heading, detail in self.signs:
            if view.inflate(240, 120).collidepoint(x, bottom):
                plaque = sign(heading, detail)
                surface.blit(plaque, plaque.get_rect(midbottom=(x - cam_x, bottom - cam_y)))
