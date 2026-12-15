"""Gameplay readouts using the atlas and the western interface palette."""

import pygame

from gamemath import heartbeat
from interface import ACCENT, BORDER, PAPER, SECONDARY, draw_panel


DANGER = (255, 141, 123)
HUD_FILL = (35, 27, 29, 238)
READOUT = (32, 23, 24)


class TrailHUD:
    def __init__(self, app, width: int) -> None:
        self.text = app.outline_text
        self.fitted = app.fitted_text
        self.assets = app.assets
        self.status = pygame.Rect(20, 16, 365, 66)
        self.location = pygame.Rect(width // 2 - 238, 16, 476, 66)
        self.inventory = pygame.Rect(width - 385, 16, 365, 66)
        self.skills_hint = pygame.Rect(self.status.left, self.status.bottom + 12, 160, 34)
        self.cards = pygame.Surface((width, self.status.bottom + 4), pygame.SRCALPHA)
        for rect in (self.status, self.location, self.inventory):
            draw_panel(self.cards, rect, HUD_FILL, radius=8)

    def draw(self, surface, game, now):
        surface.blit(self.cards, (0, 0))
        self.draw_status(surface, game, now)
        self.draw_location(surface, game, now)
        self.draw_inventory(surface, game)
        self.draw_final_boss(surface, game)
        if not (game.app.paused or game.dead or game.level_done):
            self.draw_skills_hint(surface)

    def draw_skills_hint(self, surface):
        panel = self.skills_hint
        draw_panel(surface, panel, HUD_FILL, radius=6)
        key = self.text("tiny", "U", ACCENT, 0)
        cap = pygame.Rect(panel.left + 6, panel.top + 5, 25, 24)
        draw_panel(surface, cap, (78, 50, 32), BORDER, radius=5, shadow=False)
        surface.blit(key, key.get_rect(center=cap.center))
        label = self.text("tiny", "Umiejętności", PAPER, 0)
        surface.blit(label, label.get_rect(midleft=(cap.right + 10, panel.centery)))

    def draw_skills(self, surface, skills):
        panel = pygame.Rect(self.skills_hint.left, self.skills_hint.top, self.status.width,
                            96 + max(1, len(skills)) * 56)
        draw_panel(surface, panel, (37, 26, 21), ACCENT)
        title = self.text("ui", "Umiejętności", PAPER, 0)
        surface.blit(title, (panel.left + 16, panel.top + 13))

        row = pygame.Rect(panel.left + 12, panel.top + 52, panel.width - 24, 51)
        if not skills:
            empty = self.text("small", "Brak zdobytych umiejętności", PAPER, 0)
            hint = self.text("tiny", "Ulepszenia kupisz w sklepach na planszach.", SECONDARY, 0)
            surface.blit(empty, (row.left + 4, row.top + 1))
            surface.blit(hint, (row.left + 4, row.top + 27))

        for label, rank, effect in skills:
            draw_panel(surface, row, (55, 37, 28), radius=7, shadow=False)
            name = self.fitted("tiny", label, PAPER, row.width - 69)
            detail = self.fitted("tiny", effect, SECONDARY, row.width - 24)
            level = self.text("tiny", f"{rank}/3", ACCENT, 0)
            surface.blit(name, (row.left + 12, row.top + 5))
            surface.blit(detail, (row.left + 12, row.top + 26))
            surface.blit(level, level.get_rect(topright=(row.right - 12, row.top + 5)))
            row.y += 56

        close = self.text("tiny", "U / Esc  ·  Wróć do gry", ACCENT, 0)
        surface.blit(close, close.get_rect(midbottom=(panel.centerx, panel.bottom - 11)))

    def draw_final_boss(self, surface, game):
        boss = next((enemy for enemy in game.world.enemies
                     if enemy.active and enemy.finale
                     and abs(enemy.rect.centerx - game.player.rect.centerx) < 700), None)
        if boss is None or game.dead or game.level_done:
            return
        panel = pygame.Rect(self.location.centerx - 166, 96, 332, 46)
        draw_panel(surface, panel, (43, 27, 22), BORDER, radius=9)
        title = self.text("tiny", "GRIZZLY", PAPER, 0)
        state = "SZAŁ" if boss.hp <= boss.max_hp // 2 else ""
        health = self.text("tiny", f"{state}  {boss.hp}/{boss.max_hp}".strip(), DANGER, 0)
        surface.blit(title, (panel.left + 12, panel.top + 5))
        surface.blit(health, health.get_rect(topright=(panel.right - 12, panel.top + 5)))
        bar = pygame.Rect(panel.left + 12, panel.bottom - 13, panel.width - 24, 6)
        max_hp = max(1, boss.max_hp)
        step = bar.width // max_hp
        if step < 5:
            # Przy dużej liczbie punktów życia osobne komórki byłyby zbyt wąskie
            # (lub o ujemnej szerokości) — rysujemy wtedy ciągły pasek.
            pygame.draw.rect(surface, (90, 57, 45), bar, border_radius=2)
            filled = bar.copy()
            filled.width = round(bar.width * max(0, min(boss.hp, max_hp)) / max_hp)
            if filled.width:
                pygame.draw.rect(surface, DANGER, filled, border_radius=2)
            return
        for i in range(max_hp):
            cell = pygame.Rect(bar.left + i * step, bar.top, step - 3, bar.height)
            pygame.draw.rect(surface, DANGER if i < boss.hp else (90, 57, 45), cell, border_radius=2)

    def draw_status(self, surface, game, now):
        panel = self.status
        health_x = panel.left + 59
        caption = self.text("tiny", "ŻYCIE", SECONDARY, 0)
        surface.blit(caption, caption.get_rect(midtop=(health_x, panel.top + 7)))
        for i in range(game.max_hearts):
            center = (health_x + round((i - (game.max_hearts - 1) / 2) * 24), panel.top + 42)
            last_heart = i == 0 and game.hearts == 1
            # Ostatnie serce bije w tym samym rytmie co czerwona winieta kadru.
            pulse = 0.0
            if last_heart and game.max_hearts > 1 and not game.app.save.get("reduced_shake", False):
                pulse = heartbeat(now)
            heart = self.assets.heart(27 + int(round(5 * pulse)), i < game.hearts)
            if last_heart:
                pygame.draw.circle(surface, (110, 43, 34), center, 14 + int(round(2 * pulse)))
            surface.blit(heart, heart.get_rect(center=center))

        elapsed_ms = game.level_elapsed_ms if game.level_done else max(0, now - game.level_started_at)
        minutes, seconds = divmod(elapsed_ms // 1000, 60)
        stats = (
            ("PUNKTY", str(game.score), PAPER, 157, 72),
            ("MONETY", str(game.coin_count), ACCENT, 237, 72),
            ("CZAS", f"{minutes:02d}:{seconds:02d}", PAPER, 318, 78),
        )
        x = panel.left + 113
        pygame.draw.line(surface, BORDER, (x, panel.top + 11), (x, panel.bottom - 11))
        for label, value, color, offset, width in stats:
            x = panel.left + offset
            caption = self.text("tiny", label, SECONDARY, 0)
            number = self.fitted("ui", value, color, width)
            surface.blit(caption, caption.get_rect(midtop=(x, panel.top + 7)))
            surface.blit(number, number.get_rect(center=(x, panel.top + 42)))

    def draw_location(self, surface, game, now):
        panel = self.location
        mode = "TEST" if game.app.test_mode else "POWTÓRKA" if game.app.replay_mode else "POZIOM"
        prefix = self.text("tiny", f"{mode} {game.level_index + 1:02d}", ACCENT, 0)
        surface.blit(prefix, (panel.left + 14, panel.top + 7))
        completion = round(100 * game.collectibles_collected / max(1, game.collectibles_total))
        caption = self.text("tiny", f"SKARBY {completion}%", SECONDARY, 0)
        surface.blit(caption, caption.get_rect(topright=(panel.right - 14, panel.top + 7)))

        title = self.fitted("ui", game.world.level["name"], PAPER, panel.width - 28)
        surface.blit(title, title.get_rect(center=(panel.centerx, panel.top + 36)))
        star_ms = game.star_remaining(now)
        status = ""
        status_color = ACCENT
        # Alarm ma pierwszeństwo: to informacja o zagrożeniu, a czas
        # Gwiazdy i tak widać po poświacie postaci.
        if game.world.bank_alarm:
            status = "ALARM"
            status_color = DANGER
        elif star_ms:
            status = f"GWIAZDA  {(star_ms + 999) // 1000} s"
        elif game.combo >= 2 and now < game.combo_until:
            status = f"SERIA ×{game.combo}"
        if status:
            badge = self.text("tiny", status, status_color, 0)
            surface.blit(badge, badge.get_rect(midtop=(panel.centerx, panel.top + 6)))

        if game.world.flag:
            span = game.world.flag[0] - game.level_origin_x
            if abs(span) > 1:
                progress = max(0.0, min(1.0, (game.player.rect.centerx - game.level_origin_x) / span))
                track = pygame.Rect(panel.left + 15, panel.bottom - 10, panel.width - 30, 3)
                pygame.draw.rect(surface, (110, 76, 60), track, border_radius=2)
                fill = track.copy()
                fill.width = round(progress * track.width)
                if fill.width:
                    pygame.draw.rect(surface, ACCENT, fill, border_radius=2)
                x, y = track.left + fill.width, track.centery
                pygame.draw.polygon(surface, ACCENT, ((x - 4, y), (x, y - 4), (x + 4, y), (x, y + 4)))

    def draw_inventory(self, surface, game):
        panel = self.inventory
        selected = game.use_dumdum and game.dumdum > 0
        slots = (
            ("NABOJE", "cartridge", 0.10, f"{game.ammo}/{game.max_ammo}", not selected, game.ammo == 0),
            ("DUM-DUM", "bullet", 0.15, str(game.dumdum), selected, game.dumdum == 0),
            ("DYNAMIT", "dynamite", 0.085, str(game.dynamites), False, game.dynamites == 0),
            ("TARCZA", "artifact", 0.095, str(game.shield_charges), False, game.shield_charges == 0),
        )
        for i, (label, key, scale, value, active, empty) in enumerate(slots):
            slot = pygame.Rect(panel.left + 7 + i * 89, panel.top + 7, 84, 52)
            if active:
                draw_panel(surface, slot, (77, 47, 32), ACCENT, radius=6, shadow=False)
            else:
                draw_panel(surface, slot, READOUT, (78, 54, 48), radius=6, shadow=False)
            caption = self.text("tiny", label, ACCENT if active else SECONDARY, 0)
            surface.blit(caption, caption.get_rect(midtop=(slot.centerx, slot.top + 3)))
            icon = self.assets.image(key, scale)
            color = DANGER if active and empty else SECONDARY if empty else PAPER
            space = slot.width - icon.get_width() - 10
            number = self.text("small", value, color, 0)
            if number.get_width() > space:
                number = self.fitted("tiny", value, color, space)
            x = slot.centerx - (icon.get_width() + number.get_width() + 5) // 2
            surface.blit(icon, icon.get_rect(midleft=(x, slot.top + 35)))
            surface.blit(number, number.get_rect(midleft=(x + icon.get_width() + 5, slot.top + 35)))

