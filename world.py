# -*- coding: utf-8 -*-
"""Budowa świata planszy: kafelki, obiekty, przeciwnicy i rysowanie terenu."""

from __future__ import annotations

import math
import random

import pygame

from bank_art import BankScenery, chimney_tile, roof_tile
from collision import StaticCollisionIndex
from difficulty import DIFFICULTIES, normalize_difficulty
from enemies import Enemy
from entities import Checkpoint, Chest, CoinBox, MovingPlatform, Pickup, Shop, TileObj
from gamemath import clamp
from level_format import CUSTOM_BASES, level_number, normalize_base
from level_story import LevelStory
from route_hints import draw_route_hints
from levels import TILE
from tuning import DRAW_CULL_MARGIN, PLAYER_SIZE, UPGRADE_OFFERS
from config import HEIGHT, WIDTH
from terrain_art import OUTLINE as TERRAIN_OUTLINE, TERRAIN_VARIANTS, draw_basin, draw_rapid, water_basins
from decor_art import FLAG_POLE_X, POSTER_CENTER, POSTER_H, POST_X as POSTER_POST_X
from graphics import TUFT_COLORS, drop_shadow_strip, terrain_edge_shadows
from game_assets import Assets



DEPTH_SMOOTH_RADIUS = 3
DEPTH_SMOOTH_MAX_STEP = 3
NIGHT_WATER_LEVELS = frozenset(str(n) for n in range(33, 61))


def pickup_look(assets: Assets, it: Pickup) -> tuple[pygame.Surface, tuple | None, int]:
    """Obraz znajdźki oraz kolor i rozmiar jej poświaty (None = bez poświaty).

    Wspólne dla rysowania planszy i efektu zebrania przedmiotu.
    """
    if it.kind == "coin":
        img, glow = assets.image("coin_dollar", 0.18), ((255, 214, 110), 44)
    elif it.kind == "gem":
        img, glow = assets.image("gem_realistic", 0.22), ((255, 236, 130), 56)
    elif it.kind == "heart":
        img, glow = assets.heart(44), ((255, 120, 140), 48)
    elif it.kind == "ammo":
        img, glow = assets.image("cartridge", 0.18), (None, 0)
    elif it.kind == "dynamite":
        img, glow = assets.image("dynamite", 0.2), (None, 0)
    else:
        img, glow = assets.image("artifact", 0.28), ((255, 224, 140), 72)
    if it.custom_sprite:
        img = assets.custom_image(it.custom_sprite, it.custom_scale)
    return img, glow[0], glow[1]


def tile_variant(rect: pygame.Rect) -> int:
    """Stały, pseudolosowy wariant kafla — mniej powtarzalny wzór terenu."""
    c, r = rect.x // TILE, rect.y // TILE
    return ((c * 73856093) ^ (r * 19349663)) % TERRAIN_VARIANTS

class World:
    def __init__(self, level_def: dict, level_index: int, difficulty: str = "normal"):
        self.level = level_def
        self.level_index = level_index
        self.difficulty = normalize_difficulty(difficulty)
        self.rules = DIFFICULTIES[self.difficulty]
        self.rows = level_def["rows"]
        self.theme = level_def["theme"]
        self.world_w = max(len(r) for r in self.rows) * TILE
        self.world_h = len(self.rows) * TILE
        bg_name = str(self.theme.get("bg", ""))
        if "storm" in bg_name or "night" in bg_name:
            self.weather = "rain"
        elif "grizzly" in bg_name or "śnież" in self.level["name"].casefold():
            self.weather = "snow"
        elif "shaft" in bg_name or "mine" in bg_name:
            self.weather = "dust"
        else:
            self.weather = "clear"
        self.weather_seed = (level_index * 7919 + self.world_w * 17) % 997
        self._weather_layer = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA) if self.weather != "clear" else None
        self.enemy_speed_settings: dict[tuple[int, int], float] = {}
        settings = level_def.get("enemy_settings")
        for setting in settings if isinstance(settings, list) else ():
            try:
                col = int(setting["col"])
                row = int(setting["row"])
                speed = float(setting.get("speed", 1.0))
                if math.isfinite(speed):
                    self.enemy_speed_settings[(col, row)] = clamp(speed, 0.10, 4.0)
            except (TypeError, ValueError, KeyError, OverflowError):
                continue

        self.tiles: list[TileObj] = []
        self.platforms: list[TileObj] = []
        self.moving: list[MovingPlatform] = []
        self.lava: list[pygame.Rect] = []
        level_number_prefix = str(level_def.get("id", "")).partition("_")[0]
        self.water_basins = (water_basins(self.rows)
                             if level_number_prefix in NIGHT_WATER_LEVELS else None)
        self.ladders: list[pygame.Rect] = []
        self.pickups: list[Pickup] = []
        self.coin_boxes: list[CoinBox] = []
        self.chests: list[Chest] = []
        self.vault: Chest | None = None
        self.checkpoints: list[Checkpoint] = []
        self.shops: list[Shop] = []
        self.enemies: list[Enemy] = []
        self.decorations: list[tuple[str, float, float]] = []
        self.custom_decorations: list[dict] = []
        self.springs: list[pygame.Rect] = []
        self.ground_decor: list[tuple[str, float, float, float]] = []
        self.spring_anim: dict[int, int] = {}
        self.box_anim: dict[int, int] = {}
        self.flag: tuple[float, float] | None = None
        self.spawn = pygame.Vector2(100, 100)
        self._solid_index = StaticCollisionIndex(TILE)
        self._solid_entries: list[tuple[pygame.Rect, str, object]] = []
        self._indexed_tile_count = -1
        self._indexed_box_count = -1
        self._build()
        self._build_custom_objects()
        self.story = LevelStory(level_def["story"], self.rows) if "story" in level_def else None
        if self.story is not None:
            self.pickups.extend(goal for goal, _ in self.story.goals)
        self.bank_scenery = BankScenery(self.rows, self.vault) if self.vault is not None else None
        ladder_origins = {ladder.topleft for ladder in self.ladders}
        self.ladder_tops = {ladder.topleft for ladder in self.ladders
                            if (ladder.x, ladder.y - TILE) not in ladder_origins}
        self.destructible_origins = {tile.rect.topleft for tile in self.tiles if tile.kind == "destructible"}
        auto_shop_offers = {
            1: "magazine",
            2: "rapid_fire",
            4: "power",
            5: "shield",
            7: "high_jump",
        }
        if not self.shops and level_index in auto_shop_offers:
            # Co trzeci poziom dostaje mały sklep nawet w starszych planszach,
            # które nie miały jeszcze symbolu S w generatorze.
            preferred = min(len(self.rows[0]) - 1, max(3, int(len(self.rows[0]) * 0.58)))
            for offset in range(len(self.rows[0])):
                col = preferred + offset if offset % 2 == 0 else preferred - offset
                if not 0 <= col < len(self.rows[0]):
                    continue
                if self.rows[-3][col] in "#=":
                    x = col * TILE + TILE / 2
                    offer = auto_shop_offers[level_index]
                    self.shops.append(Shop(x, (len(self.rows) - 3) * TILE, offer))
                    break
        if level_index in (3, 6) and not any(enemy.type == "outlaw" for enemy in self.enemies):
            # Mini-boss pojawia się w środku kampanii na najbliższym pełnym
            # odcinku ziemi, z dala od innych wrogów i pełnych przeszkód.
            support_row = self.rows[-3]
            preferred = min(len(support_row) - 2, max(5, int(len(support_row) * 0.56)))
            for offset in range(len(support_row)):
                col = preferred + offset if offset % 2 == 0 else preferred - offset
                if 0 <= col < len(support_row) and support_row[col] in "#=":
                    x = col * TILE + TILE / 2
                    outlaw = Enemy(
                        "outlaw", x, (len(self.rows) - 3) * TILE,
                        self.level_index, col,
                    )
                    patrol_cells = math.ceil(
                        (outlaw.range + outlaw.rect.width / 2) / TILE,
                    )
                    if any(
                        lane_col < 0 or lane_col >= len(support_row)
                        or support_row[lane_col] not in "#="
                        for lane_col in range(col - patrol_cells, col + patrol_cells + 1)
                    ):
                        continue
                    if any(outlaw.rect.colliderect(tile.rect) for tile in self.tiles):
                        continue
                    if any(
                        outlaw.rect.colliderect(enemy.rect.inflate(TILE * 2, 0))
                        for enemy in self.enemies
                    ):
                        continue
                    self.enemies.append(outlaw)
                    break
        for enemy in self.enemies:
            enemy.speed *= self.rules.enemy_speed
            enemy.speed_multiplier *= self.rules.enemy_speed
            if enemy.type == "indian":
                enemy.charge_speed *= self.rules.enemy_speed
            if self.vault is not None and enemy.type in ("bandit", "outlaw"):
                row = int(enemy.base_y) // TILE
                col = int(enemy.base_x) // TILE
                enemy.bank_guard = row < len(self.rows) and col < len(self.rows[row]) and self.rows[row][col] == "R"
        self.style_terrain()
        self._build_ground_decor()

    def style_terrain(self):
        """Dobierz warianty kafli: zaokrąglone krawędzie, końce platform i głębię.

        Wywoływane po zbudowaniu planszy oraz po wysadzeniu ściany, aby nowe
        odsłonięte krawędzie od razu wyglądały naturalnie.
        """
        prefix = self.theme["tile"]
        solid = {
            (t.rect.x // TILE, t.rect.y // TILE)
            for t in self.tiles
            if not (isinstance(t.data, dict) and t.data.get("sprite"))
        }

        def column_depth(c: int, r: int) -> int:
            depth = 0
            while (c, r - depth - 1) in solid and depth < 8:
                depth += 1
            return depth

        for t in self.tiles:
            if isinstance(t.data, dict) and t.data.get("sprite"):
                continue
            c, r = t.rect.x // TILE, t.rect.y // TILE
            left = (c - 1, r) in solid
            right = (c + 1, r) in solid
            top_open = (c, r - 1) not in solid
            t.edges = (0 if left else 1) | (0 if right else 2)
            bottom_open = (c, r + 1) not in solid and r + 1 < len(self.rows)
            if top_open:
                if not left and not right:
                    t.frame = f"{prefix}.png"
                elif not left:
                    t.frame = f"{prefix}Left.png"
                elif not right:
                    t.frame = f"{prefix}Right.png"
                else:
                    t.frame = f"{prefix}Mid.png"
                t.depth = 0
                t.edges = 0  # zaokrąglone kafle mają własny brzeg
            else:
                t.frame = f"{prefix}Center.png"
                t.depth = column_depth(c, r)
            if bottom_open:
                t.edges |= 4

        # Wygładzenie głębi: pod wąskim słupkiem kolumna liczyłaby się jako
        # głębsza od sąsiadów i tworzyła ciemniejszy pionowy pas. Bierzemy
        # najpłytszą głębię w poziomym sąsiedztwie tej samej, ciągłej warstwy.
        # Duże różnice (szeroki klif nad gruntem) zostają — to osobna bryła.
        for t in self.tiles:
            if t.depth <= 0 or (isinstance(t.data, dict) and t.data.get("sprite")):
                continue
            c, r = t.rect.x // TILE, t.rect.y // TILE
            best = t.depth
            for step in (-1, 1):
                for k in range(1, DEPTH_SMOOTH_RADIUS + 1):
                    if (c + step * k, r) not in solid:
                        break
                    near = column_depth(c + step * k, r)
                    if t.depth - near <= DEPTH_SMOOTH_MAX_STEP:
                        best = min(best, near)
            t.depth = best

        # Końce półprzepuszczalnych platform zamiast uciętych kafli.
        cells = {
            (t.rect.x // TILE, t.rect.y): t
            for t in self.platforms
            if not (isinstance(t.data, dict) and t.data.get("sprite"))
        }
        for (c, y), t in cells.items():
            left = (c - 1, y) in cells
            right = (c + 1, y) in cells
            if not left and not right:
                t.frame = f"{prefix}Half.png"
            elif not left:
                t.frame = f"{prefix}Half_left.png"
            elif not right:
                t.frame = f"{prefix}Half_right.png"
            else:
                t.frame = f"{prefix}Half_mid.png"

        self.ground_bottom = max(
            (tile.rect.bottom for tile in self.tiles), default=self.world_h,
        )
        self.bottom_tiles = [
            tile for tile in self.tiles if tile.rect.bottom == self.ground_bottom
        ]

    def _build_ground_decor(self):
        """Deterministycznie rozsiewa kępki traw, krzaki i kamienie na krawędziach."""
        self.ground_decor.clear()
        solid_cells = {(t.rect.x // TILE, t.rect.y // TILE) for t in self.tiles}
        # "grass.png" w atlasie to pełny kafel ziemi, nie kępka — wyglądał jak
        # zabłąkany klocek. Kępki trawy rysujemy proceduralnie ("tuft:N").
        pool = (("tuft:0", 1.0), ("tuft:1", 1.0), ("tuft:2", 0.85), ("bush.png", 0.22),
                ("rock.png", 0.18), ("tuft:3", 0.9), ("plantPurple.png", 0.20))
        for tile in self.tiles:
            if tile.kind in ("roof", "chimney"):
                continue
            c, r = tile.rect.x // TILE, tile.rect.y // TILE
            # Zaokrąglone końce terenu opadają — dekoracja by tam wisiała.
            if (c - 1, r) not in solid_cells or (c + 1, r) not in solid_cells:
                continue
            # Dekorujemy wyłącznie odsłoniętą górną krawędź. Wcześniej każda
            # warstwa podłoża dostawała własne rośliny, przez co w przekroju
            # ziemi pojawiały się krzaki i kępki trawy.
            if (c, r - 1) in solid_cells:
                continue
            h = (c * 73856093) ^ (r * 19349663)
            if (h % 100) >= 34:
                continue
            frame, scale = pool[h % len(pool)]
            jitter = ((h >> 3) % 23) - 11
            x = c * TILE + TILE / 2 + jitter
            bottom = r * TILE + 3
            self.ground_decor.append((frame, x, bottom, scale))

    def _build(self):
        tile_prefix = self.theme["tile"]
        for r, row in enumerate(self.rows):
            for c, ch in enumerate(row):
                x = c * TILE + TILE / 2
                y = r * TILE + TILE / 2
                cell = pygame.Rect(c * TILE, r * TILE, TILE, TILE)

                if ch == "R":
                    self.tiles.append(TileObj(cell, "", "roof"))
                elif ch == "#":
                    chimney = r + 1 < len(self.rows) and self.rows[r + 1][c:c + 1] == "R"
                    self.tiles.append(TileObj(cell, f"{tile_prefix}Mid.png", "chimney" if chimney else "solid"))
                elif ch == "=":
                    self.tiles.append(TileObj(cell, f"{tile_prefix}Center.png"))
                elif ch == "!":
                    # Skruszona ściana jest pełnym colliderem, ale dynamit
                    # może ją usunąć i otworzyć skrót albo ukryty skarb.
                    self.tiles.append(TileObj(cell, f"{tile_prefix}Mid.png", "destructible"))
                elif ch == "-":
                    # Phaser tworzy tę grafikę w (x, y - TILE/4), przy skali 0.5.
                    # Daje to górną krawędź dokładnie r*TILE - TILE/4.
                    # Wcześniej collider był o 32 px za nisko względem oryginału.
                    rect = pygame.Rect(c * TILE, int(r * TILE - TILE / 4), TILE, 22)
                    self.platforms.append(TileObj(rect, f"{tile_prefix}Half_mid.png", "oneway"))
                elif ch in "MV":
                    self.moving.append(MovingPlatform(x, y, "x" if ch == "M" else "y"))
                elif ch == "^":
                    self.lava.append(pygame.Rect(c * TILE + 4, r * TILE + 8, TILE - 8, TILE - 26))
                elif ch == "L":
                    self.ladders.append(pygame.Rect(int(x - TILE * .3), r * TILE, int(TILE * .6), TILE))
                elif ch in "TK":
                    chest = Chest(x, (r + 1) * TILE - 2)
                    self.chests.append(chest)
                    if ch == "K":
                        self.vault = chest
                elif ch in "cghadA":
                    kinds = {"c": "coin", "g": "gem", "h": "heart", "a": "ammo", "d": "dynamite", "A": "artifact"}
                    self.pickups.append(Pickup(kinds[ch], x, y, True, random.random() * math.tau))
                elif ch == "?":
                    self.coin_boxes.append(CoinBox(cell.copy()))
                elif ch == "j":
                    self.springs.append(pygame.Rect(c * TILE + 6, (r + 1) * TILE - 28, TILE - 12, 26))
                elif ch == "C":
                    self.checkpoints.append(Checkpoint(x, (r + 1) * TILE))
                elif ch in "sB":
                    self.enemies.append(Enemy(
                        "outlaw" if ch == "B" else "bandit",
                        x, (r + 1) * TILE, self.level_index, c,
                        speed_multiplier=self.enemy_speed_at(c, r),
                    ))
                elif ch == "f":
                    self.enemies.append(Enemy(
                        "vulture", x, y, self.level_index, c,
                        speed_multiplier=self.enemy_speed_at(c, r),
                    ))
                elif ch == "e":
                    self.enemies.append(Enemy(
                        "scorpion", x, (r + 1) * TILE, self.level_index, c,
                        speed_multiplier=self.enemy_speed_at(c, r),
                    ))
                elif ch == "i":
                    self.enemies.append(Enemy(
                        "indian", x, (r + 1) * TILE, self.level_index, c,
                        speed_multiplier=self.enemy_speed_at(c, r),
                    ))
                elif ch in "GJ":
                    self.enemies.append(Enemy(
                        "boss", x, (r + 1) * TILE, self.level_index, c,
                        speed_multiplier=self.enemy_speed_at(c, r), finale=ch == "J",
                    ))
                elif ch == "S":
                    offer = "dumdum" if any("G" in row or "J" in row for row in self.rows) else \
                        UPGRADE_OFFERS[(self.level_index + len(self.shops)) % len(UPGRADE_OFFERS)]
                    self.shops.append(Shop(x, (r + 1) * TILE, offer))
                elif ch == "F":
                    self.flag = (x, (r + 1) * TILE)
                elif ch == "P":
                    self.spawn.update(x, (r + 1) * TILE)
                elif ch == "b":
                    self.decorations.append(("cactus.png", x, (r + 1) * TILE))
                elif ch == "m":
                    self.decorations.append(("fence.png", x, (r + 1) * TILE))
                elif ch == "r":
                    self.decorations.append(("rock.png", x, (r + 1) * TILE))

    def enemy_speed_at(self, col: int, row: int) -> float:
        return self.enemy_speed_settings.get((col, row), 1.0)

    @property
    def bank_alarm(self) -> bool:
        return self.vault is not None and self.vault.opened

    def remove_destructible_walls(self, positions: set[tuple[int, int]]) -> None:
        if not positions:
            return
        self.tiles[:] = [tile for tile in self.tiles if tile.kind != "destructible"
                         or tile.rect.topleft not in positions]
        self.style_terrain()
        self._build_ground_decor()

    def _build_custom_objects(self):
        """Dodaj obiekty ze sprite'ami zaimportowanymi przez generator."""
        objects = self.level.get("custom_objects", [])
        if not isinstance(objects, list):
            return

        for item in objects:
            try:
                if not isinstance(item, dict):
                    continue
                category = str(item.get("category", ""))
                base = normalize_base(str(item.get("base", "")))
                col = int(item.get("col"))
                row = int(item.get("row"))
                if not (0 <= row < len(self.rows) and 0 <= col < len(self.rows[row])):
                    continue
                sprite = str(item.get("sprite", "")).strip()
                if not sprite:
                    continue
                scale = level_number(item.get("scale", 1.0), "skala grafiki", 0.03, 4.0)
                x = col * TILE + TILE / 2
                y = row * TILE + TILE / 2
                bottom = (row + 1) * TILE

                if category == "enemy" and base in CUSTOM_BASES["enemy"]:
                    enemy_y = y if base == "vulture" else bottom
                    speed = level_number(item.get("speed", self.enemy_speed_at(col, row)),
                                         "szybkość przeciwnika", 0.10, 4.0)
                    self.enemies.append(
                        Enemy(base, x, enemy_y, self.level_index, col, sprite, scale, speed)
                    )
                elif category == "pickup" and base in CUSTOM_BASES["pickup"]:
                    self.pickups.append(
                        Pickup(base, x, y, True, random.random() * math.tau, sprite, scale)
                    )
                elif category == "decoration":
                    self.custom_decorations.append({
                        "sprite": sprite, "x": x, "bottom": bottom, "scale": scale,
                    })
                elif category == "platform" and base in CUSTOM_BASES["platform"]:
                    if base == "solid":
                        rect = pygame.Rect(col * TILE, row * TILE, TILE, TILE)
                        self.tiles.append(TileObj(
                            rect, "", "solid", {"sprite": sprite, "scale": scale},
                        ))
                    elif base == "oneway":
                        rect = pygame.Rect(col * TILE, int(row * TILE - TILE / 4), TILE, 22)
                        self.platforms.append(TileObj(
                            rect, "", "oneway", {"sprite": sprite, "scale": scale},
                        ))
                    else:
                        self.moving.append(MovingPlatform(
                            x, y, "x" if base == "moving_x" else "y", sprite, scale,
                        ))
            except (TypeError, ValueError, KeyError, OverflowError) as exc:
                print(f"Pominięto nieprawidłowy obiekt w poziomie {self.level.get('name')}: {exc}")

    def _refresh_solid_index(self) -> None:
        """Rebuild when tiles change, including walls removed by dynamite."""
        if (len(self.tiles) == self._indexed_tile_count
                and len(self.coin_boxes) == self._indexed_box_count):
            return
        self._solid_entries = [(tile.rect, tile.kind, tile) for tile in self.tiles]
        self._solid_entries.extend(
            (box.rect, "coinbox", box) for box in self.coin_boxes
        )
        self._solid_index.rebuild(self._solid_entries)
        self._indexed_tile_count = len(self.tiles)
        self._indexed_box_count = len(self.coin_boxes)

    def solid_entries(self) -> list[tuple[pygame.Rect, str, object]]:
        """Return all stationary colliders for rare full-world queries."""
        self._refresh_solid_index()
        return self._solid_entries

    def solid_near(
        self, area: pygame.Rect, margin: int = 0,
    ) -> list[tuple[pygame.Rect, str, object]]:
        """Return colliders touching a small search area."""
        self._refresh_solid_index()
        return self._solid_index.query(area, margin)

    def checkpoint_position(self, x: float, bottom: float) -> tuple[float, float] | None:
        """Find a stable, unobstructed landing directly under a respawn marker."""
        foot_area = pygame.Rect(round(x) - 1, round(bottom) - TILE // 4, 2, TILE + TILE // 4 + 1)
        terrain = [rect for rect, kind, _ in self.solid_near(foot_area)
                   if kind not in {"destructible", "coinbox"}]
        terrain.extend(platform.rect for platform in self.platforms)
        tops = sorted(rect.top for rect in terrain if rect.colliderect(foot_area))
        for top in tops:
            body = pygame.Rect((0, 0), PLAYER_SIZE)
            body.midbottom = (round(x), top)
            if any(body.colliderect(rect) for rect, _, _ in self.solid_near(body)):
                continue
            if any(body.colliderect(hazard) for hazard in self.lava):
                continue
            return x, top
        return None

    def one_way_near(self, area: pygame.Rect, margin: int = 0):
        bounds = area.inflate(margin * 2, margin * 2)
        for platform in (*self.platforms, *self.moving):
            if bounds.colliderect(platform.rect):
                yield platform.rect

    def draw(self, surface, assets: Assets, cam_x, cam_y, now, birds=None):
        visible = pygame.Rect(
            int(cam_x) - DRAW_CULL_MARGIN,
            int(cam_y) - DRAW_CULL_MARGIN,
            WIDTH + 2 * DRAW_CULL_MARGIN,
            HEIGHT + 2 * DRAW_CULL_MARGIN,
        )
        visible_tiles = [
            obj for _rect, tag, obj in self.solid_near(visible)
            if tag != "coinbox"
        ]
        # 1. TŁO z poziomym parallaxem — kamera przesuwa je wolniej niż teren,
        #    co daje poczucie głębi kanionu. Kafel dublowany, aby zakryć szczelinę.
        bg_strip = assets.background_strip(self.theme)
        strip_w = bg_strip.get_width()
        ox = int(cam_x * 0.22) % strip_w
        surface.blit(bg_strip, (-ox, 0))
        if strip_w - ox < WIDTH:
            surface.blit(bg_strip, (strip_w - ox, 0))

        if self.theme.get("fog"):
            surface.blit(assets.fog_haze, (0, 0))

        mist = assets.mist
        period = WIDTH + mist.get_width()
        for i in range(3):
            x = round((i * 590 + now * (0.012 + i * 0.004) - cam_x * 0.12) % period)
            y = round(HEIGHT * 0.39 + i * 46 - cam_y * 0.08)
            surface.blit(mist, (x - mist.get_width(), y))

        # ozdobne ptaki krojące niebem (tylko sylwetki, czysty klimat)
        if birds:
            for bird in birds:
                bx = bird["x"] - cam_x * 0.6
                by = bird["y"] - cam_y * 0.3
                flap = math.sin(bird["flap"]) * bird["size"] * 0.55
                col = (60, 45, 40, 150)
                pygame.draw.lines(surface, col, False,
                                  [(bx - bird["size"], by - flap), (bx, by), (bx + bird["size"], by - flap)], 2)

        # Skromna pogoda zależna od motywu: tylko warstwa atmosfery, bez
        # dodatkowych kolizji i bez obciążania logiki poziomu.
        if self._weather_layer is not None:
            atmosphere = self._weather_layer
            atmosphere.fill((0, 0, 0, 0))
            for i in range(52):
                phase = self.weather_seed + i * 17
                x = (phase * 41 + int(now * (0.06 if self.weather == "snow" else 0.18))) % (WIDTH + 80) - 40
                y = (phase * 23 + int(now * (0.10 if self.weather == "snow" else 0.34))) % (HEIGHT + 80) - 40
                if self.weather == "rain":
                    pygame.draw.line(atmosphere, (184, 204, 226, 44), (x, y), (x - 5, y + 18), 1)
                elif self.weather == "snow":
                    radius = 1 + (phase % 3)
                    pygame.draw.circle(atmosphere, (247, 244, 232, 78), (x, y), radius)
                else:
                    radius = 2 + phase % 3
                    pygame.draw.circle(atmosphere, (214, 187, 150, 30), (x, y), radius)
            surface.blit(atmosphere, (0, 0))

        if self.water_basins is not None:
            for water in self.water_basins:
                basin = water.rect
                if visible.colliderect(basin):
                    draw_basin(surface, water, int(cam_x), int(cam_y), now)
                    # W otworze dawnej drabiny niecka ma widoczny odpływ,
                    # aby tafla nie kończyła się w pustce pod posadzką.
                    row = basin.bottom // TILE
                    if row < len(self.rows):
                        for col in range(basin.left // TILE, basin.right // TILE):
                            if self.rows[row][col] == "L":
                                x, y = col * TILE - int(cam_x), basin.bottom - int(cam_y)
                                pygame.draw.rect(surface, (49, 44, 37), (x, y, TILE, 12))
                                pygame.draw.line(surface, (124, 101, 72), (x, y), (x + TILE - 1, y), 2)
                                for dx in range(5, TILE, 9):
                                    pygame.draw.line(surface, (91, 77, 59), (x + dx, y + 3),
                                                     (x + dx, y + 10), 2)

        if self.bank_scenery:
            self.bank_scenery.draw(surface, int(cam_x), int(cam_y))

        # dekoracje pod obiektami
        for frame, x, bottom in self.decorations:
            img = assets.decor(frame, 0.5, int(x) // TILE)
            world_rect = img.get_rect(midbottom=(int(x), int(bottom)))
            if visible.colliderect(world_rect):
                surface.blit(img, world_rect.move(-int(cam_x), -int(cam_y)))
        for decoration in self.custom_decorations:
            img = assets.custom_image(decoration["sprite"], decoration["scale"])
            world_rect = img.get_rect(midbottom=(
                int(decoration["x"]), int(decoration["bottom"]),
            ))
            if visible.colliderect(world_rect):
                surface.blit(img, world_rect.move(-int(cam_x), -int(cam_y)))

        if self.level.get("route_hints"):
            draw_route_hints(surface, self.level["route_hints"], int(cam_x), int(cam_y))

        # drabiny
        for r in self.ladders:
            if not visible.colliderect(r):
                continue
            is_top = r.topleft in self.ladder_tops
            img = assets.ladder(is_top)
            surface.blit(img, (int(r.centerx - cam_x - img.get_width() / 2), int(r.y - cam_y)))

        # teren
        tint = assets.terrain_tint_for(self.theme)
        edge_shadow, edge_shadow_r = terrain_edge_shadows()
        # Cienie pod nawisami i platformami rysujemy na tle, przed terenem,
        # dzięki czemu bryły wyraźnie odcinają się od malowanego krajobrazu.
        overhang = drop_shadow_strip(20, 78)
        for t in visible_tiles:
            if not t.edges & 4:
                continue
            if not visible.colliderect(t.rect):
                continue
            surface.blit(overhang, (t.rect.x - int(cam_x), t.rect.bottom - int(cam_y)))
        under_platform = drop_shadow_strip(16, 64)
        for t in self.platforms:
            if t.kind == "story_bridge" or not visible.colliderect(t.rect):
                continue
            surface.blit(under_platform, (t.rect.x - int(cam_x), t.rect.bottom - 2 - int(cam_y)))
        for mp in self.moving:
            if self.story is not None and mp is self.story.lift:
                continue
            surface.blit(under_platform, (mp.rect.x - int(cam_x), mp.rect.bottom - 2 - int(cam_y)))
        for t in visible_tiles:
            if not visible.colliderect(t.rect):
                continue
            if t.kind == "roof":
                col, row = t.rect.x // TILE, t.rect.y // TILE
                line = self.rows[row]
                img = roof_tile(col % 3, col == 0 or line[col - 1] != "R",
                                col + 1 == len(line) or line[col + 1] != "R")
                surface.blit(img, t.rect.move(-int(cam_x), -int(cam_y)))
            elif t.kind == "chimney":
                surface.blit(chimney_tile(), t.rect.move(-int(cam_x), -int(cam_y)))
            elif isinstance(t.data, dict) and t.data.get("sprite"):
                img = assets.custom_image(t.data["sprite"], t.data.get("scale", 1.0))
                surface.blit(img, (
                    int(t.rect.centerx - cam_x - img.get_width() / 2),
                    int(t.rect.bottom - cam_y - img.get_height()),
                ))
            else:
                img = assets.terrain(t.frame, t.depth, tint, tile_variant(t.rect))
                tx, ty = t.rect.x - int(cam_x), t.rect.y - int(cam_y)
                surface.blit(img, (tx, ty))
                if t.edges:
                    # Ciemniejszy brzeg ścian przepaści dodaje bryle objętości.
                    if t.edges & 1:
                        surface.blit(edge_shadow, (tx, ty))
                    if t.edges & 2:
                        surface.blit(edge_shadow_r, (tx + TILE - edge_shadow_r.get_width(), ty))
                    if t.edges & 4:
                        # Obrys spodu nawisu, jak kontur na malowanych tłach.
                        pygame.draw.rect(surface, TERRAIN_OUTLINE, (tx, ty + TILE - 3, TILE, 3))
            if t.kind == "destructible":
                # Czytelny, tani wizualnie sygnał dla gracza: ten blok nie
                # jest zwykłym podłożem i warto spróbować użyć dynamitu.
                tr = t.rect.move(-int(cam_x), -int(cam_y))
                crack = (61, 34, 23)
                pygame.draw.rect(surface, (226, 169, 82), tr, 2)
                pygame.draw.line(surface, crack, (tr.left + 13, tr.top + 10),
                                 (tr.centerx - 4, tr.centery - 2), 3)
                pygame.draw.line(surface, crack, (tr.centerx - 4, tr.centery - 2),
                                 (tr.right - 12, tr.bottom - 14), 3)
                pygame.draw.line(surface, crack, (tr.centerx - 4, tr.centery - 2),
                                 (tr.left + 25, tr.bottom - 8), 2)
                pygame.draw.circle(surface, (247, 207, 117), (tr.left + 10, tr.top + 10), 2)

        # Dno planszy powyżej dolnej krawędzi ekranu: przedłuż najniższą warstwę
        # obrazu, aby pod ziemią nie prześwitywało tło (efekt "lewitującej" wyspy).
        ground_bottom = self.ground_bottom
        overflow = HEIGHT - (ground_bottom - int(cam_y))
        if overflow > 0:
            for t in self.bottom_tiles:
                if t.rect.bottom != ground_bottom or (isinstance(t.data, dict) and t.data.get("sprite")):
                    continue
                if t.rect.right < cam_x - TILE or t.rect.left > cam_x + WIDTH + TILE:
                    continue
                extra = 1
                while (extra - 1) * TILE < overflow:
                    img = assets.terrain(f"{self.theme['tile']}Center.png", t.depth + extra, tint,
                                         tile_variant(t.rect.move(0, extra * TILE)))
                    tx = t.rect.x - int(cam_x)
                    ty = t.rect.y + extra * TILE - int(cam_y)
                    surface.blit(img, (tx, ty))
                    if t.edges & 1:
                        surface.blit(edge_shadow, (tx, ty))
                    if t.edges & 2:
                        surface.blit(edge_shadow_r, (tx + TILE - edge_shadow_r.get_width(), ty))
                    extra += 1

        # platformy stałe — grafika i collider mają tę samą górną krawędź
        for t in self.platforms:
            if t.kind == "story_bridge" or not visible.colliderect(t.rect):
                continue
            if isinstance(t.data, dict) and t.data.get("sprite"):
                img = assets.custom_image(t.data["sprite"], t.data.get("scale", 1.0))
                surface.blit(img, (
                    int(t.rect.centerx - cam_x - img.get_width() / 2),
                    int(t.rect.y - cam_y),
                ))
            else:
                img = assets.terrain(t.frame, None, tint, tile_variant(t.rect))
                surface.blit(img, (t.rect.x - int(cam_x), int(t.rect.y - cam_y)))

        # ruchome platformy — także bez sztucznego przesunięcia grafiki w górę
        frame = f"{self.theme['tile']}Half.png"
        default_moving_img = assets.terrain(frame, None, tint)
        for p in self.moving:
            if (self.story is not None and p is self.story.lift) or not visible.colliderect(p.rect):
                continue
            if p.custom_sprite:
                img = assets.custom_image(p.custom_sprite, p.custom_scale)
                pos = (
                    int(p.rect.centerx - cam_x - img.get_width() / 2),
                    int(p.rect.y - cam_y),
                )
            else:
                img = default_moving_img
                pos = (p.rect.x - int(cam_x), int(p.rect.y - cam_y))
            surface.blit(img, pos)

        # kępki traw / krzaki / kamienie na krawędziach terenu
        tuft_color = TUFT_COLORS.get(self.theme.get("tile", ""), (160, 140, 72))
        for dframe, dx, dbottom, dscale in self.ground_decor:
            if dx < cam_x - 48 or dx > cam_x + WIDTH + 48:
                continue
            if dframe.startswith("tuft:"):
                dimg = assets.grass_tuft(int(dframe[5:]), tuft_color)
                if dscale != 1.0:
                    dimg = pygame.transform.smoothscale(
                        dimg, (int(dimg.get_width() * dscale), int(dimg.get_height() * dscale)))
            else:
                dimg = assets.decor(dframe, dscale, int(dx) // TILE)
            surface.blit(dimg, (int(dx - cam_x - dimg.get_width() / 2),
                                int(dbottom - cam_y - dimg.get_height())))

        if self.water_basins is None:
            for hazard in self.lava:
                if hazard.right >= cam_x - 4 and hazard.left < cam_x + WIDTH + 4:
                    draw_rapid(surface, hazard, int(cam_x), int(cam_y), now)

        # skrzynki ? — podskakują po uderzeniu
        for b in self.coin_boxes:
            img = assets.crate(b.coins > 0)
            off = 0
            until = self.box_anim.get(id(b), 0)
            if now < until:
                t = (until - now) / 180
                off = -int(math.sin(t * math.pi) * 9)
            surface.blit(img, (b.rect.x - int(cam_x), b.rect.y - int(cam_y) + off))

        # sprężyny — ściśnięcie po odbiciu
        for r in self.springs:
            squeeze = 0.0
            until = self.spring_anim.get(id(r), 0)
            if now < until:
                squeeze = math.sin((until - now) / 220 * math.pi)
            img = assets.spring(squeeze)
            surface.blit(img, (int(r.centerx - cam_x - img.get_width() / 2),
                               int(r.bottom - cam_y - img.get_height())))

        # checkpointy — list gończy na słupie; po dotarciu dostaje pieczęć „ZŁAPANY”
        for cp in self.checkpoints:
            left = cp.x - POSTER_POST_X
            top = cp.bottom - POSTER_H
            if cp.active:
                pulse = 46 + int(math.sin(now * 0.005) * 22)
                glow = assets.glow(110, (255, 214, 110))
                glow.set_alpha(pulse)
                gx, gy = left + POSTER_CENTER[0], top + POSTER_CENTER[1]
                surface.blit(glow, (int(gx - cam_x - glow.get_width() / 2),
                                    int(gy - cam_y - glow.get_height() / 2)))
            img = assets.wanted_poster(cp.active)
            surface.blit(img, (int(left - cam_x), int(top - cam_y)))

        # meta — pulsująca złota poświata zaprasza do dojścia
        if self.flag:
            img = assets.finish_flag(now // 160)
            x, bottom = self.flag
            pulse = 52 + int(math.sin(now * 0.004) * 26)
            glow = assets.glow(150, (255, 220, 120))
            glow.set_alpha(pulse)
            surface.blit(glow, (int(x + 28 - cam_x - glow.get_width() / 2),
                                int(bottom - cam_y - 90 - glow.get_height() / 2)))
            surface.blit(img, (int(x - FLAG_POLE_X - cam_x), int(bottom - cam_y - img.get_height())))

        if self.story is not None:
            self.story.draw(surface, int(cam_x), int(cam_y))

        # pickups
        for it in self.pickups:
            if it.kind == "story" or not it.active or not visible.collidepoint(it.x, it.y):
                continue
            bob = math.sin(now / 500 + it.phase) * 6
            img, glow_color, glow_size = pickup_look(assets, it)
            if it.kind == "coin":
                # symulacja obrotu monety — ściskanie w osi X fazą cosinusa
                wf = abs(math.cos(now / 170 + it.phase))
                wf = max(0.18, wf)
                img = pygame.transform.scale(
                    img, (max(5, int(img.get_width() * wf)), img.get_height()))
            px = int(it.x - cam_x - img.get_width()/2)
            py = int(it.y - cam_y - img.get_height()/2 + bob)
            if glow_color:
                glow = assets.glow(glow_size, glow_color)
                glow.set_alpha(60 + int(math.sin(now * 0.006 + it.phase) * 22))
                surface.blit(glow, (int(px + img.get_width()/2 - glow.get_width()/2),
                                    int(py + img.get_height()/2 - glow.get_height()/2)))
            surface.blit(img, (px, py))

        # skrzynie
        for ch in self.chests:
            img = assets.image("chest_open" if ch.opened else "chest_closed", 0.30 if ch.opened else 0.32)
            world_rect = img.get_rect(midbottom=(int(ch.x), int(ch.bottom)))
            if visible.colliderect(world_rect):
                surface.blit(img, world_rect.move(-int(cam_x), -int(cam_y)))

        # sklepy
        for shop in self.shops:
            # Sklep pozostaje czynny po zakupie wyposażenia (amunicja itd.).
            img = assets.image("shop", 0.55)
            world_rect = img.get_rect(midbottom=(int(shop.x), int(shop.bottom)))
            if visible.colliderect(world_rect):
                surface.blit(img, world_rect.move(-int(cam_x), -int(cam_y)))
