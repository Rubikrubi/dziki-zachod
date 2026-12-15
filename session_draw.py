# -*- coding: utf-8 -*-
"""Rysowanie sesji gry (mixin klasy GameSession)."""

from __future__ import annotations

import math

import pygame

from gamemath import clamp, distance, heartbeat
from interface import (
    ACCENT, BORDER, MUTED as UI_MUTED, PAPER, SECONDARY, draw_panel, panel_surface, wrap_lines,
)
from levels import LEVELS, TILE
from tuning import (
    COMBAT_FLASH_MS, DAMAGE_FLASH_MS, DRAW_CULL_MARGIN, GOLD, GREEN, MEDAL_LABELS,
    MEDAL_ORDER, RED, RESPAWN_FADE_MS, SCENE_FADE_MS, SHIELD_FLASH_MS,
)
from config import HEIGHT, WIDTH
from ui_layout import (
    MEDAL_COLORS, PAUSE_BUTTON_RECTS, PAUSE_PANEL_RECT, RESULT_CARD_MS, RESULT_SKIP_AFTER_MS,
    SHOP_PANEL_RECT, SHOP_ROW_RECTS, format_coins, format_level_time,
)
from effects import particle_dot
from graphics import danger_vignette, world_rect_to_screen
from atmosphere import Atmosphere, draw_grain, draw_letterbox, letterbox_amount

# Częstości wstrząsu kadru (rad/s): ok. 14 i 17 Hz — wyraźne drgnięcie,
# które przy 60 kl./s nadal jest płynnym ruchem, a nie migotaniem.
SHAKE_FREQ_X = 88.0
SHAKE_FREQ_Y = 107.0
# Krycie czerwonej winiety ostatniego serca: między uderzeniami i w szczycie pulsu.
LOW_HEALTH_ALPHA = (60, 180)
# Napisy dłuższe niż tyle znaków „wyskakują” z mniejszym powiększeniem.
POPUP_SHORT_TEXT = 12
TIP_CARD_WIDTH = 420
TIP_CARD_MARGIN = 20

_MUZZLE_FLASHES: dict[tuple[int, int], pygame.Surface] = {}


def muzzle_flash_surface(radius: int, level: int) -> pygame.Surface:
    """Błysk lufy z cache (promień i jasność kwantowane)."""
    key = (radius, level)
    flash = _MUZZLE_FLASHES.get(key)
    if flash is None:
        if len(_MUZZLE_FLASHES) > 120:
            _MUZZLE_FLASHES.clear()
        k = level / 16
        flash = pygame.Surface((radius * 2 + 10, radius * 2 + 10), pygame.SRCALPHA)
        c = (flash.get_width() // 2, flash.get_height() // 2)
        pygame.draw.circle(flash, (255, 190, 80, int(150 * k)), c, radius)
        pygame.draw.circle(flash, (255, 244, 200, int(210 * k)), c, int(radius * 0.55))
        for ang in range(0, 360, 45):
            dx = math.cos(math.radians(ang)) * radius * 1.5
            dy = math.sin(math.radians(ang)) * radius * 1.5
            pygame.draw.line(flash, (255, 226, 150, int(170 * k)), c, (c[0] + dx, c[1] + dy), 3)
        _MUZZLE_FLASHES[key] = flash
    return flash


class GameSessionDrawMixin:
    """Rysowanie sesji gry: świat, cienie, HUD, samouczek, wynik i pauza.

    Część klasy GameSession (game_session.py) — metody operują na jej stanie.
    """

    def _fullscreen_overlay(self, color) -> pygame.Surface:
        """Współdzielona nakładka pełnoekranowa (błyski, fade).

        Wcześniej każda klatka efektu alokowała nową powierzchnię 1280×720.
        """
        overlay = getattr(self, "_overlay_surface", None)
        if overlay is None:
            overlay = self._overlay_surface = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill(color)
        return overlay

    def draw_craters(self, surface, cam_x: float, cam_y: float, now: int = 0):
        """Rysuje ciemny otwór oraz stałe pęknięcia w ziemi bez migotania.

        Świeży krater otwiera się przez ~180 ms (skala szerokości), zamiast
        pojawiać się skokowo w pełnym rozmiarze.
        """
        for crater in self.craters:
            cx = int(crater.x - cam_x)
            cy = int(crater.top - cam_y)
            if not (-160 <= cx <= WIDTH + 160 and -80 <= cy <= HEIGHT + 80):
                continue
            age = now - crater.created_at if now else 9999
            opening = clamp(age / 180, 0.15, 1.0)
            width = int(crater.width * (1.0 - (1.0 - opening) ** 2))
            outer = pygame.Rect(cx - width // 2, cy - 12, width, 34)
            inner = pygame.Rect(cx - width // 2 + 10, cy - 5, max(4, width - 20), 25)
            pygame.draw.ellipse(surface, (91, 52, 25), outer)
            pygame.draw.ellipse(surface, (18, 11, 8), inner)
            pygame.draw.arc(surface, (189, 112, 52), outer, math.pi, math.tau, 3)

            crack = (79, 44, 24)
            k = width / crater.width if crater.width else 1.0
            pygame.draw.lines(surface, crack, False, [(cx - 40 * k, cy + 2), (cx - 57 * k, cy - 8), (cx - 68 * k, cy - 5)], 3)
            pygame.draw.lines(surface, crack, False, [(cx + 38 * k, cy + 1), (cx + 54 * k, cy - 10), (cx + 66 * k, cy - 7)], 3)
            pygame.draw.lines(surface, crack, False, [(cx - 18 * k, cy - 5), (cx - 26 * k, cy - 16), (cx - 22 * k, cy - 23)], 2)
            pygame.draw.lines(surface, crack, False, [(cx + 18 * k, cy - 5), (cx + 27 * k, cy - 15), (cx + 24 * k, cy - 22)], 2)

    # ---- pomocnicze rysowanie ----
    def shadow_top_for(self, cx: float, feet_y: float, max_drop: float = 560.0):
        """Najwyższa powierzchnia podłogi poniżej stóp — dla rzutowanego cienia."""
        best = None
        search = pygame.Rect(
            math.floor(cx) - 5,
            math.floor(feet_y) - 5,
            11,
            math.ceil(max_drop) + 11,
        )
        rects = [entry[0] for entry in self.world.solid_near(search)]
        rects += [pl.rect for pl in self.world.platforms]
        rects += [mp.rect for mp in self.world.moving]
        for r in rects:
            if r.left - 4 <= cx <= r.right + 4 and r.top >= feet_y - 4:
                drop = r.top - feet_y
                if drop <= max_drop and (best is None or r.top < best):
                    best = r.top
        return best

    def draw_shadow(self, surface, cam_x, cam_y, centerx, feet, width, actor=None, now=None):
        top = self.shadow_top_for(centerx, feet)
        if top is None:
            return
        now = self.now() if now is None else now
        height_ratio = clamp((top - feet) / 420.0, 0.0, 1.0)
        landing_ratio = 0.0
        if actor is not None and hasattr(actor, "land_at"):
            landing_ratio = clamp(1.0 - (now - actor.land_at) / 180.0, 0.0, 1.0)

        # Wysoki skok wydłuża cień, a pierwsze klatki po lądowaniu go
        # spłaszczają. Delikatnie malejąca alfa sugeruje większe rozproszenie.
        width_factor = 0.78 + 0.62 * height_ratio
        width_factor *= 1.0 - 0.18 * landing_ratio
        w = max(6, int(width * width_factor))
        h = max(5, int(w * (0.24 - 0.055 * height_ratio)))
        alpha = int((82 - 30 * height_ratio) * (1.0 - 0.12 * landing_ratio))
        img = self.assets.shadow(w, h, alpha)
        surface.blit(img, (int(centerx - cam_x - w / 2), int(top - cam_y - h / 2) + 2))

    def draw_goal_hint(self, surface, cam_x: float, cam_y: float, now: int):
        """Pokaż kierunek mety, gdy kamera nie obejmuje jej jeszcze w kadrze."""
        if not self.world.flag or self.dead or self.level_done:
            return

        player = self.player.rect.center
        bosses = (enemy for enemy in self.world.enemies if enemy.active and enemy.type == "boss")
        boss = min(bosses, key=lambda enemy: distance(enemy.rect.center, player), default=None)
        flag_x, flag_bottom = self.world.flag
        target = boss.rect.center if boss else (flag_x, flag_bottom - 60)
        tx, ty = target[0] - cam_x, target[1] - cam_y
        if 44 <= tx <= WIDTH - 44 and 86 <= ty <= HEIGHT - 24:
            return

        direction = pygame.Vector2(tx - WIDTH / 2, ty - HEIGHT / 2).normalize()
        on_left = tx < 44
        label = "GRIZZLY" if boss else "META"
        label_color = RED if boss else GOLD
        tiles = max(1, round(distance(target, player) / TILE))
        unit = "pole" if tiles == 1 else "pola" if 2 <= tiles % 10 <= 4 and not 12 <= tiles % 100 <= 14 else "pól"

        label_text = self.app.outline_text("tiny", f"{label} · {tiles} {unit}", label_color, 0)
        panel = pygame.Rect(0, 96, label_text.get_width() + 48, 34)
        if on_left:
            panel.left = 18
            if not self.app.paused:
                panel.top = self.app.hud.skills_hint.bottom + 10
        else:
            panel.right = WIDTH - 18
        draw_panel(surface, panel, (42, 27, 18), radius=8)
        arrow = pygame.Vector2(panel.left + 16 if on_left else panel.right - 16, panel.centery)
        tail = arrow - direction * 5
        wing = pygame.Vector2(-direction.y, direction.x) * 5
        pygame.draw.polygon(surface, label_color, (
            arrow + direction * 7,
            tail + wing,
            tail - wing,
        ))
        surface.blit(label_text, label_text.get_rect(
            midleft=(panel.left + (28 if on_left else 13), panel.centery),
        ))

    def draw_hud(self, surface, now):
        self.app.hud.draw(surface, self, now)

    def draw_tutorial(self, surface, now: int):
        """Niewielka karta samouczka, która nie zasłania akcji ani HUD-u."""
        if self.tutorial_step < 0 or now < self.banner_until:
            return

        done = self.tutorial_step >= 3
        if done and now >= self.tutorial_complete_until:
            return

        elapsed = now - self.tutorial_step_started_at
        alpha = int(255 * clamp(elapsed / 220, 0.0, 1.0))
        if done:
            alpha = min(alpha, int(255 * clamp((self.tutorial_complete_until - now) / 320, 0.0, 1.0)))

        if done:
            title_text = "RUSZAJ NA SZLAK"
            detail_text = "Pozostałe sztuczki odkryjesz po drodze"
        else:
            hints = (
                ("RUSZ W DROGĘ", "A / D, strzałki lub lewa gałka"),
                ("PRZESKOCZ PRZESZKODĘ", "Przytrzymaj Spację lub A na padzie, by skoczyć wyżej."),
                ("ODDAJ STRZAŁ", "X / F, lewy przycisk myszy lub X na padzie"),
            )
            title_text, detail_text = hints[self.tutorial_step]

        width = TIP_CARD_WIDTH
        lines = wrap_lines(detail_text, lambda s: self.app.font_small.size(s)[0], width - 32)
        height = 62 + len(lines) * 24
        card = panel_surface((width, height), (41, 28, 21, 247), BORDER).copy()
        title = self.app.outline_text("ui", title_text, GREEN if done else GOLD, 0)
        card.blit(title, (16, 12))
        for i, line in enumerate(lines):
            detail = self.app.outline_text("small", line, PAPER, 0)
            card.blit(detail, (16, 41 + i * 24))

        if not done:
            for index in range(3):
                color = GOLD if index <= self.tutorial_step else (104, 72, 42)
                pygame.draw.circle(card, (*color, 255), (20 + index * 15, height - 12), 3)

        card.set_alpha(alpha)
        surface.blit(card, (TIP_CARD_MARGIN, HEIGHT - height - TIP_CARD_MARGIN))

    def draw_context_tip(self, surface, now: int):
        if not self.context_tip or now >= self.context_tip_until:
            return
        fade = min(
            clamp((self.context_tip_until - now) / 420.0, 0.0, 1.0),
            clamp((now - self.context_tip_started_at) / 240.0, 0.0, 1.0),
        )
        width = TIP_CARD_WIDTH
        lines = wrap_lines(self.context_tip, lambda s: self.app.font_small.size(s)[0], width - 36)
        height = 24 + len(lines) * 26
        card = panel_surface((width, height), (41, 28, 21, 247), BORDER).copy()
        for i, line in enumerate(lines):
            text = self.app.fitted_text("small", line, PAPER, width - 36)
            card.blit(text, text.get_rect(midtop=(width // 2, 10 + i * 26)))
        card.set_alpha(int(255 * fade))
        tutorial_visible = self.tutorial_step >= 0 and now >= self.banner_until and (
            self.tutorial_step < 3 or now < self.tutorial_complete_until
        )
        x = WIDTH - width - TIP_CARD_MARGIN if tutorial_visible else TIP_CARD_MARGIN
        surface.blit(card, (x, HEIGHT - height - TIP_CARD_MARGIN))

    def draw_level_result(self, surface, now: int):
        if not self.level_done or self.level_medal not in MEDAL_LABELS:
            return
        age = max(0, now - self.level_done_at)
        fade = min(clamp(age / 240.0, 0.0, 1.0), clamp((self.transition_at - now) / 260.0, 0.0, 1.0))
        if fade <= 0:
            return

        metal = MEDAL_COLORS[self.level_medal]
        width, height = 682, 355
        card = panel_surface((width, height), (39, 26, 19), metal, 16).copy()
        cx = width // 2
        title = self.app.outline_text("big", "POZIOM UKOŃCZONY", PAPER, 0)
        card.blit(title, title.get_rect(midtop=(cx, 24)))

        medal = self.app.outline_text("ui", MEDAL_LABELS[self.level_medal], metal, 0)
        card.blit(medal, medal.get_rect(midtop=(cx, 86)))
        for index in range(MEDAL_ORDER[self.level_medal]):
            scale = clamp((age - 200 - index * 105) / 180, 0.0, 1.0)
            if scale:
                offset = medal.get_width() // 2 + 24 + index * 24
                for direction in (-1, 1):
                    self.app.draw_star(card, (cx + direction * offset, 100), max(2, round(8 * scale)), metal)

        stats = (
            ("CZAS", format_level_time(self.level_elapsed_ms), ACCENT if self.level_new_best_time else PAPER),
            ("ZEBRANE SKARBY", f"{self.collectibles_collected} / {self.collectibles_total}", PAPER),
            ("BONUS", f"+{self.level_completion_bonus} pkt", PAPER),
        )
        for i, (label, value, color) in enumerate(stats):
            rect = pygame.Rect(22 + 215 * i, 133, 208, 82)
            draw_panel(card, rect, (56, 38, 28), BORDER, radius=8, shadow=False)
            caption = self.app.outline_text("tiny", label, SECONDARY, 0)
            number = self.app.fitted_text("ui", value, color, rect.width - 16)
            card.blit(caption, caption.get_rect(midtop=(rect.centerx, rect.top + 12)))
            card.blit(number, number.get_rect(midtop=(rect.centerx, rect.top + 35)))

        details = []
        if self.level_new_best_time:
            details.append("Nowy rekord")
        elif self.level_previous_best_ms:
            details.append(f"Rekord {format_level_time(self.level_previous_best_ms)}")
        if self.level_medal != "gold" and self.level_gold_limit_ms:
            details.append(f"Złoto {format_level_time(self.level_gold_limit_ms)}")
        if self.level_clean_bonus:
            details.append("Bez obrażeń")
        if self.world.bank_alarm:
            details.append("Skarbiec zdobyty")
        line = self.app.fitted_text("tiny", "   ·   ".join(details), SECONDARY, width - 44)
        card.blit(line, line.get_rect(midtop=(cx, 233)))

        if self.app.test_mode:
            next_label = "Zakończenie testu"
        elif self.app.replay_mode:
            next_label = "Powrót do wyboru poziomu"
        elif self.level_index + 1 < len(LEVELS):
            next_label = "Następny poziom"
        else:
            next_label = "Kampania ukończona"
        action = self.app.outline_text("small", next_label, PAPER, 0)
        card.blit(action, action.get_rect(midtop=(cx, 267)))
        if age >= RESULT_SKIP_AFTER_MS:
            hint = self.app.outline_text("tiny", "Enter / Spacja / A — dalej", SECONDARY, 0)
            card.blit(hint, hint.get_rect(midtop=(cx, 299)))

        track = pygame.Rect(22, height - 21, width - 44, 4)
        pygame.draw.rect(card, (94, 68, 46), track, border_radius=2)
        fraction = clamp((self.transition_at - now) / RESULT_CARD_MS, 0.0, 1.0)
        if fraction:
            fill = pygame.Rect(track.left, track.top, max(1, round(track.width * fraction)), track.height)
            pygame.draw.rect(card, metal, fill, border_radius=2)

        card.set_alpha(round(255 * fade))
        surface.blit(card, card.get_rect(center=(WIDTH // 2, HEIGHT // 2)))

    def draw_debug_overlay(self, surface, cam_x: float, cam_y: float):
        if not self.app.debug_mode:
            return
        for enemy in self.world.enemies:
            if enemy.active:
                pygame.draw.rect(surface, (255, 90, 65), world_rect_to_screen(enemy.rect, cam_x, cam_y), 1)
        pygame.draw.rect(surface, (80, 240, 120), world_rect_to_screen(self.player.rect, cam_x, cam_y), 1)
        for projectile in self.enemy_projectiles:
            pygame.draw.rect(surface, (255, 210, 70), world_rect_to_screen(projectile.rect, cam_x, cam_y), 1)
        lines = (
            f"DEBUG  FPS {self.app.clock.get_fps():.0f}",
            f"L{self.level_index + 1}  X {self.player.rect.centerx}  Y {self.player.rect.bottom}",
            f"wrogowie {sum(enemy.active for enemy in self.world.enemies)}  pociski {len(self.enemy_projectiles)}",
        )
        for index, line in enumerate(lines):
            text = self.app.outline_text("small", line, GREEN, 2)
            surface.blit(text, (16, 76 + index * 24))

    def draw_shop_menu(self, surface, now):
        shop = self.active_shop
        if shop is None or self.app.paused or self.level_done or self.dead:
            return
        items = self.shop_items(shop)
        self.shop_selected %= len(items)
        panel = SHOP_PANEL_RECT
        draw_panel(surface, panel, (42, 28, 21))
        title = self.app.outline_text("ui", "Sklep", PAPER, 0)
        surface.blit(title, (panel.left + 19, panel.top + 13))
        balance = self.app.fitted_text("small", format_coins(self.coin_count), ACCENT, 156)
        surface.blit(balance, balance.get_rect(topright=(panel.right - 19, panel.top + 17)))

        mouse = self.app.mouse_position()
        for i, (rect, item) in enumerate(zip(SHOP_ROW_RECTS, items)):
            selected = i == self.shop_selected or rect.collidepoint(mouse)
            sold_out = item.get("sold_out")
            fill = (73, 48, 34) if selected else (52, 36, 29)
            draw_panel(surface, rect, fill, ACCENT if selected else BORDER, radius=7, shadow=False)
            key = self.app.outline_text("tiny", str(i + 1), ACCENT, 0)
            chip = pygame.Rect(rect.left + 10, rect.centery - 12, 24, 24)
            draw_panel(surface, chip, (37, 25, 20), BORDER, radius=5, shadow=False)
            surface.blit(key, key.get_rect(center=chip.center))

            price = "Wyprzedane" if sold_out else format_coins(item["price"]) if item["price"] else "Bezpłatnie"
            price_color = UI_MUTED if sold_out else ACCENT if self.coin_count >= item["price"] else (255, 155, 133)
            value = self.app.outline_text("tiny", price, price_color, 0)
            surface.blit(value, value.get_rect(midright=(rect.right - 10, rect.centery)))
            left = chip.right + 10
            space = rect.right - 22 - value.get_width() - left
            name = self.app.fitted_text("tiny", item["label"], PAPER if not sold_out else UI_MUTED, space)
            detail = self.app.fitted_text("tiny", item["description"], SECONDARY, space)
            surface.blit(name, (left, rect.top + 5))
            surface.blit(detail, (left, rect.top + 25))

        hint = self.app.outline_text("tiny", "Klik lub 1–5 — kup  ·  Pad LB / RB", SECONDARY, 0)
        surface.blit(hint, hint.get_rect(midbottom=(panel.centerx, panel.bottom - 15)))

    # ---- rysowanie ----
    def atmosphere(self) -> Atmosphere:
        """Atmosfera bieżącej sceny (budowana raz na świat)."""
        atm = getattr(self, "_atmosphere", None)
        if atm is None or getattr(self, "_atmosphere_world", None) is not self.world:
            atm = Atmosphere(self.world)
            self._atmosphere = atm
            self._atmosphere_world = self.world
        return atm

    def draw(self, surface, now: int | None = None):
        now = self.now() if now is None else now
        shake = self.shake_amplitude(now)
        if shake > 0:
            # Płynny szum (dwie niewspółmierne sinusoidy na oś) zamiast losowania
            # pozycji co klatkę: kadr „kołysze się” po uderzeniu i wygasa, a nie
            # migocze. Każdy impuls dostaje własną fazę, więc wstrząsy się różnią.
            t = now * 0.001
            seed = self.shake_seed
            cam_x = self.camera.x + shake * (
                0.64 * math.sin(t * SHAKE_FREQ_X + seed) + 0.36 * math.sin(t * SHAKE_FREQ_X * 1.61 + seed * 2.3))
            cam_y = self.camera.y + shake * (
                0.64 * math.cos(t * SHAKE_FREQ_Y + seed * 1.7) + 0.36 * math.sin(t * SHAKE_FREQ_Y * 1.53 + seed))
        else:
            cam_x, cam_y = self.camera.x, self.camera.y
        # Kadr rysujemy na pełnych pikselach. Ułamkowa pozycja kamery sprawiała,
        # że obiekty o nieparzystej szerokości zaokrąglały się w innej chwili
        # niż teren i przy płynnym przesuwie drgały względem niego o 1 px.
        cam_x, cam_y = float(round(cam_x)), float(round(cam_y))

        self.world.draw(surface, self.assets, cam_x, cam_y, now, birds=self.birds)
        atmosphere = self.atmosphere()
        atmosphere.draw_glints(self.world, surface, cam_x, cam_y, now)
        self.draw_craters(surface, cam_x, cam_y, now)
        draw_area = pygame.Rect(
            int(cam_x) - DRAW_CULL_MARGIN,
            int(cam_y) - DRAW_CULL_MARGIN,
            WIDTH + 2 * DRAW_CULL_MARGIN,
            HEIGHT + 2 * DRAW_CULL_MARGIN,
        )

        # wrogowie (z miękkimi cieniami rzutowanymi na podłoże)
        for e in self.world.enemies:
            if not e.active or not draw_area.colliderect(e.rect):
                continue
            self.draw_shadow(surface, cam_x, cam_y, e.rect.centerx, e.rect.bottom,
                             e.rect.width * 0.92, actor=e, now=now)
            e.draw(surface, self.assets, cam_x, cam_y, now)
        for fx in self.defeat_fx:
            if draw_area.collidepoint(fx.x, fx.y):
                fx.draw(surface, cam_x, cam_y)

        # pociski — smuga za pociskiem + świecący rdzeń
        for b in self.bullets:
            tx = b.rect.centerx - cam_x
            ty = b.rect.centery - cam_y
            if not (-60 <= tx <= WIDTH + 60 and -40 <= ty <= HEIGHT + 40):
                continue
            trail = ((235, 200, 140), (215, 175, 110), (190, 150, 95)) if not b.dumdum \
                else ((255, 226, 120), (240, 196, 80), (214, 164, 50))
            for i, col in enumerate(trail):
                seg_w = 3 - i
                x2 = tx - b.dir * i * 9
                x1 = tx - b.dir * (i + 1) * 9
                pygame.draw.line(surface, col, (x1, ty), (x2, ty), seg_w)
            img = self.assets.image("bullet", 0.22 if b.dumdum else 0.14, b.dir < 0)
            surface.blit(img, (int(tx - img.get_width()/2), int(ty - img.get_height()/2)))

        for projectile in self.enemy_projectiles:
            projectile.draw(surface, cam_x, cam_y)

        # dynamity — iskrzący lont
        for s in self.sticks:
            if not (-60 <= s.x - cam_x <= WIDTH + 60 and -80 <= s.bottom - cam_y <= HEIGHT + 80):
                continue
            img = self.assets.image("dynamite", 0.22)
            x = int(s.x - cam_x - img.get_width()/2)
            y = int(s.bottom - cam_y - img.get_height())
            surface.blit(img, (x, y))
            spark_phase = (now // 120) % 2 == 0
            if spark_phase:
                sx, sy = int(s.x - cam_x), y - 2
                pygame.draw.circle(surface, (255, 90, 50), (sx, sy), 5)
                pygame.draw.circle(surface, (255, 210, 120), (sx, sy), 2)

        for particle in self.particles:
            if draw_area.collidepoint(particle.x, particle.y):
                particle.draw(surface, cam_x, cam_y)
        for ring in self.rings:
            if draw_area.collidepoint(ring.x, ring.y):
                ring.draw(surface, cam_x, cam_y)

        # gracz (cień + postać)
        p = self.player
        self.draw_shadow(surface, cam_x, cam_y, p.rect.centerx, p.rect.bottom, 52,
                         actor=p, now=now)
        p.draw(surface, self.assets, cam_x, cam_y, now,
               now < self.invuln_until and not self.dead, self.star_active(now))

        # błysk wystrzału przy lufie
        if now < self.muzzle_until:
            k = clamp((self.muzzle_until - now) / 80, 0.0, 1.0)
            mx = self.muzzle_pos[0] - cam_x
            my = self.muzzle_pos[1] - cam_y
            r = int(7 + 11 * k)
            flash = muzzle_flash_surface(r, max(1, int(k * 16)))
            surface.blit(flash, (int(mx - flash.get_width() / 2), int(my - flash.get_height() / 2)))

        # Dynamiczne światło: pociski, błyski luf, lonty i wybuchy rozjaśniają
        # otoczenie addytywnie (w ciemnych lokacjach mocniej).
        atmosphere.draw_world_lights(self, surface, cam_x, cam_y, now)

        # Unoszące się drobinki pyłu: cache'owane kropki prosto na ekran,
        # bez czyszczenia i blitowania pełnoekranowej warstwy co klatkę.
        for m in self.motes:
            radius = int(m["r"] + 0.6)
            dot = particle_dot(radius, (245, 232, 205), m["a"])
            surface.blit(dot, (int(m["x"]) - radius - 1, int(m["y"]) - radius - 1))

        # popupy w świecie — tekst z ciemnym obrysem dla czytelności
        for popup in self.popups:
            alpha = clamp((popup.until - now) / 300, 0.2, 1.0)
            rise, scale = popup.motion(now)
            if len(popup.text) > POPUP_SHORT_TEXT:
                # Długi komunikat powiększa się słabiej, żeby nie zasłaniał sceny.
                scale = 1.0 + (scale - 1.0) * 0.4
            txt = self.app.outline_text("small", popup.text, popup.color)
            if scale > 1.01:
                txt = pygame.transform.smoothscale(
                    txt, (int(txt.get_width() * scale), int(txt.get_height() * scale)))
                txt.set_alpha(int(alpha * 255))
            elif alpha < 1.0:
                # Kopia tylko, gdy trzeba zmienić krycie cache'owanego tekstu.
                txt = txt.copy()
                txt.set_alpha(int(alpha * 255))
            surface.blit(txt, (int(popup.x - cam_x - txt.get_width()/2),
                               int(popup.y - rise - cam_y - txt.get_height() + 4)))

        # Ostatnie serce: brzegi kadru pulsują czerwienią w rytmie bicia serca.
        reduced_effects = self.app.save.get("reduced_shake", False)

        # Pierwszy plan z głębszą paralaksą, potem korekcja barw lokacji.
        atmosphere.draw_foreground(surface, cam_x, cam_y, self.world.world_h)
        atmosphere.draw_grade(surface)

        # Promienie słońca w dziennych, otwartych lokacjach.
        atmosphere.draw_sky_light(surface, now, reduced_effects)

        # Winieta domyka kadr, zachowując paletę danej lokacji.
        surface.blit(self.app.vignette, (0, 0))
        # Delikatne ziarno filmowe (przy ograniczonych efektach — nieruchome).
        draw_grain(surface, now, animated=not reduced_effects)
        if self.hearts == 1 and self.max_hearts > 1 and not (self.dead or self.level_done):
            danger = danger_vignette(WIDTH, HEIGHT)
            # Ustawienie „mniej wstrząsów” wyłącza też pulsowanie — zostaje
            # spokojna, stała obwódka.
            pulse = 0.0 if reduced_effects else heartbeat(now)
            danger.set_alpha(int(LOW_HEALTH_ALPHA[0]
                                 + (LOW_HEALTH_ALPHA[1] - LOW_HEALTH_ALPHA[0]) * pulse))
            surface.blit(danger, (0, 0))

        # Czytelny, krótki feedback trafienia. Nakładka jest przed HUD-em,
        # żeby serca i amunicja pozostały widoczne również w krytycznym momencie.
        flash_strength = 0.25 if reduced_effects else 1.0
        if now < self.damage_flash_until or now < self.shield_flash_until:
            if now < self.damage_flash_until:
                remaining = clamp((self.damage_flash_until - now) / DAMAGE_FLASH_MS, 0.0, 1.0)
                color = (184, 28, 22, int(108 * remaining * flash_strength))
            else:
                remaining = clamp((self.shield_flash_until - now) / SHIELD_FLASH_MS, 0.0, 1.0)
                color = (255, 196, 45, int(82 * remaining * flash_strength))
            surface.blit(self._fullscreen_overlay(color), (0, 0))

        if not reduced_effects and now < self.combat_flash_until:
            remaining = clamp((self.combat_flash_until - now) / COMBAT_FLASH_MS, 0.0, 1.0)
            surface.blit(
                self._fullscreen_overlay((*self.combat_flash_color, int(38 * remaining))),
                (0, 0),
            )

        # Powtórka ma być czytelna od pierwszej klatki. Finał i pierwsze
        # wejście zachowują oprawę, chyba że wybrano ograniczone efekty.
        scene_age = max(0, now - self.scene_started_at)
        if not reduced_effects:
            intro_age = scene_age if self.show_intro else None
            result_age = RESULT_CARD_MS - (self.transition_at - now) if self.level_done else None
            amount = letterbox_amount(intro_age, result_age)
            if amount > 0.01:
                caption = None if self.level_done else self.app.outline_text(
                    "type", f"ROZDZIAŁ {self.level_index + 1}   ·   {self.world.level['name']}",
                    (236, 196, 116), 1)
                draw_letterbox(surface, amount, caption)

        self.draw_goal_hint(surface, cam_x, cam_y, now)
        self.draw_hud(surface, now)
        if not (self.app.paused or self.level_done or self.dead):
            self.draw_shop_menu(surface, now)
            self.draw_tutorial(surface, now)
            self.draw_context_tip(surface, now)
        self.draw_debug_overlay(surface, cam_x, cam_y)
        self.draw_level_result(surface, now)

        # Krótki fade-in maskuje pierwszą klatkę poziomu, a fade-out wygładza
        # przejście do kolejnej planszy lub ekranu końca gry.
        fade_alpha = 0
        if self.show_intro and scene_age < SCENE_FADE_MS:
            fade_alpha = int(255 * (1.0 - scene_age / SCENE_FADE_MS))
        respawn_age = now - self.respawn_fade_at
        if 0 <= respawn_age < RESPAWN_FADE_MS:
            # Odrodzenie po upadku: krótkie rozjaśnienie zamiast skoku kadru.
            fade_alpha = max(fade_alpha, int(215 * (1.0 - respawn_age / RESPAWN_FADE_MS)))
        if self.level_done:
            remaining = self.transition_at - now
            fade_alpha = max(
                fade_alpha,
                int(255 * clamp(1.0 - remaining / SCENE_FADE_MS, 0.0, 1.0)),
            )
        if self.dead:
            remaining = self.death_at - now
            fade_alpha = max(
                fade_alpha,
                int(255 * clamp(1.0 - remaining / SCENE_FADE_MS, 0.0, 1.0)),
            )
        if fade_alpha > 0:
            surface.blit(
                self._fullscreen_overlay(
                    (34, 6, 4, fade_alpha) if self.dead else (8, 5, 3, fade_alpha)),
                (0, 0),
            )

        if self.can_retry_after_death(now):
            hint = self.app.outline_text("small", "Ponów próbę: Enter / Spacja / A", PAPER)
            surface.blit(hint, hint.get_rect(midbottom=(WIDTH // 2, HEIGHT - 36)))

        if self.skills_open:
            self.app.hud.draw_skills(surface, self.acquired_skills())
        elif self.app.paused:
            self.draw_pause(surface)

    def draw_pause(self, surface):
        surface.blit(self.app.pause_shade, (0, 0))
        panel = PAUSE_PANEL_RECT
        draw_panel(surface, panel, (41, 27, 21), BORDER, radius=18)
        title = self.app.outline_text("big", "PAUZA", PAPER, 0)
        surface.blit(title, title.get_rect(midtop=(panel.centerx, panel.top + 28)))
        name = self.app.fitted_text("small", f"Poziom {self.level_index + 1}  ·  {self.world.level['name']}",
                                    SECONDARY, panel.width - 54)
        surface.blit(name, name.get_rect(midtop=(panel.centerx, panel.top + 87)))

        mouse = self.app.mouse_position()
        any_hovered = any(rect.collidepoint(mouse) for rect in PAUSE_BUTTON_RECTS)
        actions = (("Wznów grę", "Esc"), ("Ustawienia", "O"), ("Restartuj poziom", "R"), ("Menu główne", "Q"))
        for index, (rect, (label, key)) in enumerate(zip(PAUSE_BUTTON_RECTS, actions)):
            selected = rect.collidepoint(mouse) or (not any_hovered and index == self.pause_selected)
            self.app.draw_ui_button(rect, label, selected=selected, primary=index == 0,
                                    shortcut=key, surface=surface)

        x = PAUSE_BUTTON_RECTS[0].left
        right = PAUSE_BUTTON_RECTS[0].right
        pygame.draw.line(surface, BORDER, (x, panel.top + 387), (right, panel.top + 387))
        controls = (
            "Ruch WASD / strzałki   ·   Skok Spacja   ·   Umiejętności U",
            "Strzał X / F / LPM   ·   Dynamit C   ·   Amunicja R",
            "Pad A skok / X strzał   ·   F11 pełny ekran   ·   M dźwięk",
        )
        for row, label in enumerate(controls):
            hint = self.app.fitted_text("tiny", label, SECONDARY, right - x)
            surface.blit(hint, hint.get_rect(midtop=(panel.centerx, panel.top + 408 + row * 26)))
