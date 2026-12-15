# -*- coding: utf-8 -*-
"""Walka w sesji gry (mixin klasy GameSession)."""

from __future__ import annotations

import random

import pygame

import bandit_rig
from collision import sweep_fraction
from effects import Crater, DefeatFx, Particle
from enemies import Enemy, EnemyProjectile
from entities import Bullet, DynamiteStick
from gamemath import clamp, distance
from tuning import (
    BANDIT_AIM_LEAN, BANDIT_RIG_STRIDE_PX, HUMAN_SPRITE_SCALE,
    BULLET_LIFE_MS, BULLET_SPEED, COMBAT_FLASH_MS, COMBO_MAX, COMBO_WINDOW_MS, CREAM,
    DAMAGE_FLASH_MS, DEATH_ANIM_MS, DEATH_FREEZE_MS, DEATH_POP_VEL, DEATH_RETRY_AFTER_MS,
    DEFEAT_SQUASH_LIFE,
    BOSS_KILL_HITSTOP_MS, BOSS_SLOWMO_MS, DESTRUCTIBLE_WALL_SCORE, DYNAMITE_COOLDOWN_MS, DYNAMITE_RADIUS, GOLD,
    HITSTOP_MS, HURT_HITSTOP_MS, LADDER_REGRAB_MS, RED,
    SHIELD_FLASH_MS, SHOOT_POSE_MS, STOMP_BOUNCE, STOMP_BOUNCE_HELD,
)


class GameSessionCombatMixin:
    """Walka: strzały, dynamit, kratery, obrażenia i pokonywanie wrogów.

    Część klasy GameSession (game_session.py) — metody operują na jej stanie.
    """

    def award_enemy_score(self, enemy: Enemy, x: float, y: float, label: str = ""):
        """Przyznaj punkty z premią za szybkie, kolejne pokonania."""
        now = self.now()
        if self.combo and now < self.combo_until:
            self.combo = min(COMBO_MAX, self.combo + 1)
        else:
            self.combo = 1
        self.combo_until = now + COMBO_WINDOW_MS

        self.clean_streak += 1
        clean_multiplier = 1.0 + min(0.5, self.clean_streak * 0.1)
        points = int(enemy.score * self.combo * clean_multiplier)
        self.add_score(points)
        parts = []
        if label:
            parts.append(label)
        if self.combo >= 2:
            parts.append(f"SERIA x{self.combo}")
        if self.clean_streak >= 2:
            parts.append(f"CZYSTA x{self.clean_streak}")
        parts.append(f"+{points}")
        self.add_message(" · ".join(parts), x, y, 1050, GOLD)

    def enemy_attack(self, enemy: Enemy):
        """Wypuść pocisk przeciwnika z prostym, czytelnym telegraphem."""
        if not enemy.active or self.dead or self.level_done:
            return
        now = self.now()
        direction = 1 if self.player.rect.centerx >= enemy.rect.centerx else -1
        if enemy.type in ("bandit", "outlaw") and (enemy.attack_warning_until or enemy.followup_shot_at):
            direction = enemy.aim_dir
        if enemy.type == "indian":
            projectile = EnemyProjectile(
                enemy.rect.centerx + direction * 24,
                enemy.rect.centery - 18,
                direction * 285,
                -315,
                "tomahawk",
                760,
                1700,
                now=now,
            )
            self.add_message("TOMAHAWK!", enemy.rect.centerx, enemy.rect.top - 18, 500, RED)
        else:
            spawn_x = enemy.rect.centerx + direction * 28
            spawn_y = enemy.rect.centery - 10
            if enemy.type in ("bandit", "outlaw"):
                # Pocisk wylatuje z lufy rewolweru w pozie celowania.
                captain = enemy.type == "outlaw"
                scale = 0.48 if captain else HUMAN_SPRITE_SCALE
                dx, dy = bandit_rig.muzzle_offset(
                    None, "brace", 2.0 * BANDIT_RIG_STRIDE_PX / scale, scale, BANDIT_AIM_LEAN,
                    rig=bandit_rig.CAPTAIN if captain else bandit_rig.BANDIT,
                )
                spawn_x = enemy.rect.centerx + direction * dx
                spawn_y = enemy.rect.bottom + dy
            projectile = EnemyProjectile(
                spawn_x,
                spawn_y,
                direction * 390,
                0,
                "bullet",
                0,
                1350,
                now=now,
            )
        enemy.attack_flash_until = now + 100
        enemy.shot_at = now
        enemy.aim_dir = direction
        origin = projectile.rect.copy()
        origin.centerx = enemy.rect.centerx
        obstruction, _ = self.first_projectile_contact(origin, projectile.rect)
        if obstruction is None:
            self.enemy_projectiles.append(projectile)
        else:
            projectile.x, projectile.y = self.projectile_impact_position(origin, projectile.rect, obstruction)
        self.particle_burst(projectile.x, projectile.y, RED if enemy.type == "indian" else GOLD, 4, 75)
        self.sounds.play("shot")

    def capture_enemy_sprite(self, enemy: Enemy, now: int):
        """Zdejmij bieżącą klatkę przeciwnika: (obraz, środek x, środek y)."""
        pad = 150
        canvas = pygame.Surface(
            (enemy.rect.width + pad * 2, enemy.rect.height + pad * 2), pygame.SRCALPHA,
        )
        cam_x = enemy.rect.left - pad
        cam_y = enemy.rect.top - pad
        enemy.draw(canvas, self.assets, cam_x, cam_y, now, overlays=False)
        bounds = canvas.get_bounding_rect()
        if bounds.width == 0 or bounds.height == 0:
            return None
        return canvas.subsurface(bounds).copy(), bounds.centerx + cam_x, bounds.centery + cam_y

    def spawn_defeat_fx(self, enemy: Enemy, shot: bool, hit_dir: int = 0):
        """Zostaw po pokonanym przeciwniku animowaną sylwetkę."""
        snapshot = self.capture_enemy_sprite(enemy, self.now())
        if snapshot is None:
            return
        image, x, y = snapshot
        if not shot and enemy.type != "vulture":
            self.defeat_fx.append(DefeatFx(image, x, y, squash=True, life=DEFEAT_SQUASH_LIFE))
            return
        if not shot:
            # Nadepnięty sęp po prostu spada z nieba.
            self.defeat_fx.append(DefeatFx(image, x, y, 0.0, 60.0, random.choice((-260, 260))))
            return
        direction = hit_dir or (1 if enemy.rect.centerx >= self.player.rect.centerx else -1)
        self.defeat_fx.append(DefeatFx(
            image, x, y,
            direction * random.uniform(150, 215),
            -random.uniform(330, 410),
            -direction * random.uniform(300, 430),
        ))

    def combat_feedback(
        self,
        x: float,
        y: float,
        color: tuple = GOLD,
        strength: float = 3.0,
        hitstop_ms: int = HITSTOP_MS,
    ):
        """Dodaj krótką, czytelną odpowiedź na trafienie bez zmiany balansu."""
        now = self.now()
        self.combat_flash_until = max(self.combat_flash_until, now + COMBAT_FLASH_MS)
        self.combat_flash_color = color
        self.spawn_ring(x, y, 4, 30, 0.22, color, 2)
        self.particle_burst(x, y, color, 5, 125)
        self.shake(strength, 90)
        self.hitstop_until = max(self.hitstop_until, now + max(0, int(hitstop_ms)))

    def _knock_player_back(self, from_x, speed_x: float, vel_y: float):
        """Odrzut po trafieniu: zrzuca też z drabiny i kasuje coyote time.

        Bez tego następny krok wspinaczki nadpisywał prędkość odrzutu
        i gracz zostawał na drabinie mimo utraty serca, a skok w oknie
        coyote kasował odrzut.
        """
        player = self.player
        player.on_ladder = False
        player.ladder_regrab_at = self.now() + LADDER_REGRAB_MS
        player.vel.x = -speed_x if player.rect.centerx < from_x else speed_x
        player.leave_ground(vel_y)

    def damage_player(self, from_x, respawn=False) -> bool:
        """Zadaj obrażenia graczowi. Zwraca True, gdy gracz stracił serce."""
        now = self.now()
        if self.level_done or self.dead:
            return False
        if now < self.invuln_until:
            # Lawa/przepaść tuż po trafieniu nie może zostawić gracza w pułapce:
            # wraca na spawn, ale nie traci drugiego serca.
            if respawn:
                self.respawn_player()
            return False
        invuln_until = now + self.world.rules.hurt_invuln_ms
        if self.star_active(now):
            self.invuln_until = invuln_until
            self.shield_flash_until = max(self.shield_flash_until, now + SHIELD_FLASH_MS)
            self.player.trigger_damage_reaction(now, from_x, GOLD)
            self.particle_burst(self.player.rect.centerx, self.player.rect.centery, GOLD, 8, 120)
            self.shake(3, 100)
            self.app.rumble(0.45, 90)
            if respawn:
                self.respawn_player()
            else:
                self._knock_player_back(from_x, 200, -250)
            return False

        self.damage_taken = True
        self.clean_streak = 0
        if self.shield_charges > 0:
            self.shield_charges -= 1
            self.invuln_until = invuln_until
            self.shield_flash_until = max(self.shield_flash_until, now + SHIELD_FLASH_MS)
            self.player.trigger_damage_reaction(now, from_x, GOLD)
            self.add_message("TARCZA! Trafienie zablokowane", self.player.rect.centerx,
                             self.player.rect.top - 18, 950, GOLD)
            self.particle_burst(self.player.rect.centerx, self.player.rect.centery, GOLD, 16, 165)
            self.spawn_ring(self.player.rect.centerx, self.player.rect.centery, 24, 72, 0.4, GOLD, 4)
            self.shake(5, 150)
            self.app.rumble(0.65, 130)
            if respawn:
                self.respawn_player()
            else:
                # Tarcza blokuje serce, ale nie zostawia gracza w hitboxie
                # wroga — odrzut jak przy Gwieździe Szeryfa.
                self._knock_player_back(from_x, 200, -250)
            return False

        self.combo = 0
        self.combo_until = 0
        self.hearts -= 1
        self.invuln_until = invuln_until
        self.damage_flash_until = max(self.damage_flash_until, now + DAMAGE_FLASH_MS)
        self.player.trigger_damage_reaction(now, from_x, RED)
        self.sounds.hurt()
        self.app.rumble(0.9, 180)
        self.particle_burst(self.player.rect.centerx, self.player.rect.centery, RED, 12, 175)
        self.shake(8, 220)
        # Krótkie zamrożenie podkreśla utratę serca (przy śmierci nadpisuje je
        # dłuższe DEATH_FREEZE_MS poniżej).
        self.hitstop_until = max(self.hitstop_until, now + HURT_HITSTOP_MS)
        if self.hearts <= 0:
            self.dead = True
            self.death_at = now + DEATH_ANIM_MS
            self.death_retry_at = now + DEATH_RETRY_AFTER_MS
            # Zatrzymanie i krótki odrzut komunikują porażkę przed ponowieniem.
            self.hitstop_until = max(self.hitstop_until, now + DEATH_FREEZE_MS)
            player = self.player
            away = -1 if player.rect.centerx < from_x else 1
            player.on_ladder = False
            player.grounded = False
            player.vel.update(away * 130.0, DEATH_POP_VEL)
            player.sync_pos_from_rect()
            return True
        if respawn:
            self.respawn_player()
        else:
            self._knock_player_back(from_x, 260, -320)
        return True

    def kill_enemy(self, enemy: Enemy, shot=True, hit_dir: int = 0):
        if not enemy.active:
            return
        if enemy.type == "boss" and not shot:
            return
        self.spawn_defeat_fx(enemy, shot, hit_dir)
        enemy.active = False
        self.award_enemy_score(enemy, enemy.rect.centerx, enemy.rect.top)
        self.particle_burst(enemy.rect.centerx, enemy.rect.centery, GOLD, 13, 180)
        self.spawn_ring(enemy.rect.centerx, enemy.rect.centery, 6, 46, 0.38, GOLD, 3)
        if enemy.type == "boss":
            # Pokonanie bossa to kulminacja planszy: mocniejszy wstrząs i dłuższa pauza.
            self.shake(12, 420)
            self.app.rumble(1.0, 300)
            hitstop_ms = BOSS_KILL_HITSTOP_MS
            # Po zamrożeniu świat na moment zwalnia — ostatni strzał wybrzmiewa.
            self.slowmo_until = self.now() + hitstop_ms + BOSS_SLOWMO_MS
        else:
            self.shake(4, 120)
            self.app.rumble(0.35, 80)
            hitstop_ms = HITSTOP_MS
        self.hitstop_until = max(self.hitstop_until, self.now() + hitstop_ms)
        self.sounds.play("stomp")

    def finish_enemy_in_crater(self, enemy: Enemy):
        """Kończy animowane zapadanie i przyznaje punkty za pułapkę."""
        if not enemy.active:
            return
        enemy.active = False
        crater = enemy.crater
        x = crater.x if crater else enemy.rect.centerx
        y = crater.top - 20 if crater else enemy.rect.top
        self.award_enemy_score(enemy, x, y, "WYRWA")
        self.particle_burst(x, y + 10, (112, 68, 34), 12, 125, upward=True)
        self.shake(4, 130)
        self.sounds.play("stomp")

    def try_drop_enemy_into_crater(self, enemy: Enemy, crater: Crater | None = None) -> bool:
        """Uruchamia upadek naziemnego przeciwnika, gdy wszedł nad wyrwę."""
        if (
            not enemy.active
            or enemy.falling_in_hole
            or enemy.type in ("vulture", "boss")
        ):
            return False
        candidates = (crater,) if crater else self.craters
        for hole in candidates:
            if hole and hole.catches(enemy.rect):
                enemy.falling_in_hole = True
                enemy.crater = hole
                enemy.charging = False
                enemy.vy = max(90.0, enemy.vy)
                enemy.pos.update(enemy.rect.x, enemy.rect.y)
                self.add_message("W DÓŁ!", hole.x, hole.top - 24, 650, GOLD)
                self.particle_burst(hole.x, hole.top, (126, 75, 36), 8, 100, upward=True)
                return True
        return False

    def create_crater(self, x: float, bottom: float, now: int) -> Crater | None:
        """Tworzy wyrwę na najbliższym stałym podłożu pod dynamitem."""
        # Skruszona ściana nie jest stałym podłożem — krater na niej wisiałby
        # w powietrzu po jej wysadzeniu.
        supports = [tile.rect for tile in self.world.tiles if tile.kind != "destructible"]
        supports += [platform.rect for platform in self.world.platforms]
        nearby = [
            rect for rect in supports
            if rect.left - 12 <= x <= rect.right + 12 and abs(rect.top - bottom) <= 34
        ]
        if not nearby:
            return None

        support = min(nearby, key=lambda rect: abs(rect.top - bottom))
        top = float(support.top)
        for old in self.craters:
            if abs(old.top - top) <= 8 and abs(old.x - x) < old.width * .65:
                return old

        # Odsuwamy środek od skrajnej krawędzi świata, aby cały otwór był
        # czytelny i nie wystawał poza planszę.
        half = 56.0
        crater = Crater(clamp(float(x), half, self.world.world_w - half), top, now)
        self.craters.append(crater)
        self.add_message("WYRWA!", crater.x, crater.top - 34, 850, (255, 174, 74))
        self.particle_burst(crater.x, crater.top, (118, 70, 33), 24, 220, upward=True)
        return crater

    @staticmethod
    def crater_opens_support(enemy: Enemy, support: pygame.Rect) -> bool:
        """Czy collider podłoża leży w szybie wyrwy danego przeciwnika."""
        crater = enemy.crater
        if not enemy.falling_in_hole or crater is None:
            return False
        left = crater.x - crater.width * .5
        right = crater.x + crater.width * .5
        return support.bottom >= crater.top - 4 and support.right > left and support.left < right

    # ---- walka ----
    def try_shoot(self, now) -> bool:
        if self.dead or self.level_done or now - self.last_shot_at < self.fire_cooldown_ms:
            return False
        d = self.player.facing
        origin_x = self.player.rect.centerx
        bx = origin_x + d * 30
        by = self.player.rect.centery - 2
        target = self.first_enemy_in_line(origin_x, by, d)
        if target is not None and target.type == "boss":
            # Grizzly ranią tylko DUM-DUM: strzał w niego automatycznie używa
            # pocisku specjalnego, a zwykłe naboje zostają w magazynku.
            if self.dumdum <= 0:
                self.last_shot_at = now
                self.sounds.empty()
                self.add_message("TYLKO DUM-DUM! KUP JE W SKLEPIE", self.player.rect.centerx,
                                 self.player.rect.top - 10, 900, RED)
                return False
            is_dd = True
        else:
            is_dd = self.choose_ammo_for_shot()
            if is_dd is None:
                # Powtarzanie klawisza nie może zasypywać ekranu komunikatami ani
                # odtwarzać kliknięcia pustego magazynka kilkadziesiąt razy na sekundę.
                self.last_shot_at = now
                self.sounds.empty()
                label = "BRAK NABOI · R / Y WYBIERA DUM-DUM" if self.dumdum else "BRAK AMUNICJI"
                self.add_message(label, self.player.rect.centerx, self.player.rect.top - 10, 900, RED)
                return False
        self.last_shot_at = now
        if is_dd:
            self.dumdum -= 1
        else:
            self.ammo -= 1
        bullet = Bullet(origin_x, by, d, is_dd, now, self.bullet_damage)
        if not self.resolve_player_bullet(bullet, bullet.rect.move(d * 30, 0)):
            bullet.rect.x += d * 30
            bullet.x = float(bullet.rect.x)
            self.bullets.append(bullet)
        self.particle_burst(bx, by, GOLD if is_dd else CREAM, 4, 90)
        self.muzzle_pos = (bx + d * 8, by)
        self.muzzle_until = now + 80
        # kurz prochowy unoszący się nad lufą
        for _ in range(3):
            self.particles.append(Particle(
                float(bx + d * 6), float(by - 2),
                d * random.uniform(18, 55), random.uniform(-55, -20),
                (176, 166, 152), random.uniform(2.5, 4.5), random.uniform(.5, .9),
            ))
        # Mosiężna łuska wyskakuje za plecy strzelca i spada łukiem.
        self.particles.append(Particle(
            float(origin_x - d * 4), float(by - 6),
            -d * random.uniform(70, 125), random.uniform(-215, -150),
            (224, 178, 72), 2.6, random.uniform(.55, .75),
        ))
        self.player.vel.x -= d * 60
        self.player.shoot_pose_until = now + SHOOT_POSE_MS
        self.sounds.play("shot")
        return True

    def first_projectile_contact(self, start: pygame.Rect, end: pygame.Rect, actors=()):
        nearest = None
        hit_actor = None
        bounds = start.union(end)
        for rect, _, _ in self.world.solid_near(bounds):
            fraction = sweep_fraction(start, end, rect)
            if fraction is not None and (nearest is None or fraction < nearest):
                nearest = fraction
        for actor in actors:
            if not bounds.colliderect(actor.rect):
                continue
            fraction = sweep_fraction(start, end, actor.rect)
            if fraction is not None and (nearest is None or fraction < nearest):
                nearest, hit_actor = fraction, actor
        return nearest, hit_actor

    @staticmethod
    def projectile_impact_position(start: pygame.Rect, end: pygame.Rect, fraction: float):
        return (
            round(start.centerx + (end.x - start.x) * fraction),
            round(start.centery + (end.y - start.y) * fraction),
        )

    def first_enemy_in_line(self, bx, by, direction):
        """Find the closest enemy along the same collision path used by bullets."""
        reach = round(BULLET_SPEED * BULLET_LIFE_MS / 1000) + 30
        start = pygame.Rect(int(bx - 8), int(by - 4), 16, 8)
        _, enemy = self.first_projectile_contact(
            start, start.move(direction * reach, 0),
            (enemy for enemy in self.world.enemies if enemy.active),
        )
        return enemy

    def resolve_player_bullet(self, bullet: Bullet, destination: pygame.Rect) -> bool:
        fraction, enemy = self.first_projectile_contact(
            bullet.rect, destination, (enemy for enemy in self.world.enemies if enemy.active),
        )
        if fraction is None:
            return False
        bullet.rect.center = self.projectile_impact_position(bullet.rect, destination, fraction)
        bullet.active = False
        if enemy is not None:
            self.bullet_hit_enemy(bullet, enemy)
        else:
            x, y = bullet.rect.center
            self.particle_burst(x, y, CREAM, 5, 95)
            self.spawn_ring(x, y, 2, 14, 0.18, CREAM, 2)
        return True

    def choose_ammo_for_shot(self):
        """Zwróć True dla DUM-DUM, False dla zwykłego naboju, None gdy brak amunicji."""
        # Wybrany typ pozostaje pod kontrolą gracza. Przełączamy awaryjnie
        # wyłącznie wtedy, gdy bieżący zapas się skończył, aby nie blokować
        # walki ani nie marnować DUM-DUM po jego zakupie.
        if self.use_dumdum and self.dumdum <= 0:
            self.use_dumdum = False
            if self.ammo > 0:
                self.add_message("DUM-DUM SIĘ SKOŃCZYŁY — ZWYKŁA AMUNICJA",
                                 self.player.rect.centerx, self.player.rect.top - 10, 900, CREAM)
        elif not self.use_dumdum and self.ammo <= 0 and self.dumdum > 0 and not self.boss_alive():
            self.use_dumdum = True
            self.add_message("MAGAZYNEK PUSTY — PRZEŁĄCZONO NA DUM-DUM",
                             self.player.rect.centerx, self.player.rect.top - 10, 900, GOLD)
        is_dd = self.use_dumdum
        if (self.dumdum if is_dd else self.ammo) <= 0:
            return None
        return is_dd

    def try_dynamite(self, now):
        if self.dead or self.level_done or now - self.last_plant_at < DYNAMITE_COOLDOWN_MS:
            return
        self.last_plant_at = now
        if self.dynamites <= 0:
            self.sounds.empty()
            self.add_message("BRAK DYNAMITU", self.player.rect.centerx, self.player.rect.top - 10, 700, RED)
            return
        self.dynamites -= 1
        self.sticks.append(DynamiteStick(self.player.rect.centerx, self.player.rect.bottom, now))
        self.sounds.reload()

    def explode(self, stick: DynamiteStick):
        stick.active = False
        self.sounds.explosion()
        self.app.rumble(0.8, 220)
        impact = (stick.x, stick.bottom - 20)
        self.add_message("BOOM!", stick.x, stick.bottom - 40, 500, GOLD)
        self.particle_burst(stick.x, stick.bottom - 20, (255, 125, 45), 36, 310)
        self.particle_burst(stick.x, stick.bottom - 20, (90, 60, 40), 14, 160, upward=True)
        self.spawn_ring(stick.x, stick.bottom - 20, 12, DYNAMITE_RADIUS * 0.85, 0.45, (255, 170, 70), 5)
        # Fala kurzu i dymu rozchodzi się po ziemi na boki od wybuchu.
        self.dust_puff(stick.x, stick.bottom - 4, 10, 330, color=(196, 176, 150), size=12.0, life=1.6)
        self.dust_puff(stick.x, stick.bottom - 26, 6, 140, color=(92, 82, 76), size=14.0, life=2.2)
        self.shake(13, 360)
        destroyed_walls = []
        for tile in list(self.world.tiles):
            if tile.kind != "destructible":
                continue
            closest = (
                clamp(float(stick.x), tile.rect.left, tile.rect.right),
                clamp(float(stick.bottom - 20), tile.rect.top, tile.rect.bottom),
            )
            if distance(impact, closest) <= DYNAMITE_RADIUS:
                destroyed_walls.append(tile)
        self.world.remove_destructible_walls({tile.rect.topleft for tile in destroyed_walls})
        for tile in destroyed_walls:
            self.add_score(DESTRUCTIBLE_WALL_SCORE)
            self.particle_burst(tile.rect.centerx, tile.rect.centery, (213, 151, 75), 12, 170)
            self.spawn_ring(tile.rect.centerx, tile.rect.centery, 4, 48, 0.34, (237, 188, 91), 3)
        if destroyed_walls:
            self.add_message(
                f"TAJNE PRZEJŚCIE! +{len(destroyed_walls) * DESTRUCTIBLE_WALL_SCORE}",
                stick.x, stick.bottom - 88, 1200, GOLD,
            )
            self.combat_feedback(stick.x, stick.bottom - 20, GOLD, 3.5)
        # Krater dopiero po usunięciu ścian, na podłożu, które faktycznie
        # zostało po wybuchu.
        crater = self.create_crater(stick.x, stick.bottom, self.now())
        for e in self.world.enemies:
            if not e.active or e.type == "boss":
                continue
            # Przeciwnik stojący bezpośrednio nad świeżą wyrwą zapada się
            # zamiast znikać natychmiast od obrażeń eksplozji.
            if crater and self.try_drop_enemy_into_crater(e, crater):
                continue
            if distance((stick.x, stick.bottom - 10), e.rect.center) <= DYNAMITE_RADIUS:
                self.kill_enemy(e, True, 1 if e.rect.centerx >= stick.x else -1)
        if distance((stick.x, stick.bottom - 10), self.player.rect.center) <= DYNAMITE_RADIUS * .6:
            self.damage_player(stick.x)

    def bullet_hit_enemy(self, b: Bullet, e: Enemy):
        b.active = False
        if e.type == "boss" and not b.dumdum:
            self.sounds.empty()
            self.add_message("TYLKO DUM-DUM!", e.rect.centerx, e.rect.top - 20, 800, RED)
            return
        e.hp -= 1 if b.dumdum else b.damage
        if e.finale and e.hp == e.max_hp // 2:
            now = self.now()
            e.next_attack = min(e.next_attack, now + 450)
            self.add_message("GRIZZLY WPADA W SZAŁ!", e.rect.centerx, e.rect.top - 58, 1200, GOLD)
        if e.hp <= 0:
            self.kill_enemy(e, True, b.dir)
        else:
            self.sounds.play("stomp")
            e.flash_until = self.now() + 90
            e.hit_dir = b.dir
            # Odrzut z kolizją: przeciwnik nie może zostać wepchnięty w ścianę.
            facing = e.dir
            self.move_enemy_horizontal(e, b.dir * 12)
            e.dir = facing
            self.combat_feedback(e.rect.centerx, e.rect.centery, GOLD, 2.5)

    # ---- interakcje ----
    def touch_enemy(self, e: Enemy):
        if not e.active or e.falling_in_hole or self.dead or self.level_done:
            return
        if self.star_active(self.now()) and e.type != "boss":
            self.kill_enemy(e, True)
            return
        if e.type == "boss":
            self.damage_player(e.rect.centerx)
            return
        falling = self.player.vel.y > 60
        above = self.player.rect.bottom <= e.rect.centery + 18
        if falling and above and not e.no_stomp:
            # Skok trzymany w chwili nadepnięcia odbija wyżej — pozwala
            # łańcuchowo przeskakiwać po przeciwnikach.
            self.player.leave_ground(
                STOMP_BOUNCE_HELD if self.player.jump_was_held else STOMP_BOUNCE)
            # Obłok spod butów dokładnie w miejscu nadepnięcia.
            self.dust_puff(self.player.rect.centerx, self.player.rect.bottom, 4, 115)
            e.hp -= 1
            if e.hp <= 0:
                self.kill_enemy(e, False)
            else:
                self.sounds.play("stomp")
                e.flash_until = self.now() + 90
                e.hit_dir = 0  # nadepnięcie: spłaszczenie zamiast odrzutu w bok
                self.combat_feedback(e.rect.centerx, e.rect.centery, CREAM, 2.5, 32)
        else:
            self.damage_player(e.rect.centerx)
