"""Sterowanie, kamera i efekty odpowiadające za „game feel”."""

import copy
import os
import unittest
from unittest import mock

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

import app as app_module
from camera import AIR_WINDOW_UP, Camera
from config import HEIGHT, WIDTH
from effects import POPUP_RISE_MS, POPUP_RISE_PX, PickupFx, Popup, Puff
from enemies import Enemy
from entities import Bullet, CoinBox, Pickup, TileObj
from game_session import GameSession
from gamemath import heartbeat
from tuning import (
    ACCEL, APEX_GRAVITY_FACTOR, BOSS_SLOWMO_EASE_MS, BOSS_SLOWMO_SCALE, COIN_STREAK_MS, DEATH_POP_VEL, DEFEAT_KNOCK_LIFE, GRAVITY,
    JUMP_CUT_FACTOR, MOVE_SPEED, SPRING_VEL, STOMP_BOUNCE, STOMP_BOUNCE_HELD,
    TURN_ACCEL_BOOST,
)

STEP = 1 / 60


class HeldKeys:
    """Zamiennik pygame.key.get_pressed() z wybranymi wciśniętymi klawiszami."""

    def __init__(self, *keys):
        self.keys = set(keys)

    def __getitem__(self, key):
        return key in self.keys


class GameFeelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with mock.patch.object(app_module, "write_save"):
            cls.app = app_module.App()

    @classmethod
    def tearDownClass(cls):
        pygame.quit()

    def setUp(self):
        self.saved = copy.deepcopy(self.app.save)
        self.app.save["reduced_shake"] = False
        self.app.paused = False

    def tearDown(self):
        self.app.save = self.saved

    def arena(self, *tiles):
        """Pusta plansza z samymi podanymi bryłami (x, y, w, h)."""
        game = GameSession(self.app, 0)
        world = game.world
        world.tiles = [TileObj(pygame.Rect(*tile), "", "solid") for tile in tiles]
        for name in ("platforms", "moving", "coin_boxes", "ladders", "springs", "lava",
                     "enemies", "pickups", "chests", "checkpoints", "shops"):
            setattr(world, name, [])
        world.flag = None
        world._indexed_tile_count = -1
        return game

    @staticmethod
    def place(player, x, y, vx=0.0, vy=0.0, grounded=False):
        player.rect.topleft = (x, y)
        player.sync_pos_from_rect()
        player.vel.update(vx, vy)
        player.grounded = grounded

    # ---- wybaczanie narożników ----

    def test_head_clipping_a_ceiling_corner_slides_past_it(self):
        game = self.arena((200, 100, 64, 64))
        player = game.player
        # Prawa krawędź gracza wchodzi 8 px pod lewy róg sufitu.
        self.place(player, 200 + 8 - player.rect.width, 170, vy=-600.0)
        game.move_player(player, STEP)
        self.assertLessEqual(player.rect.right, 200)
        self.assertEqual(player.vel.y, -600.0)
        self.assertLess(player.rect.top, 164)

    def test_head_under_the_middle_of_a_ceiling_still_stops(self):
        game = self.arena((200, 100, 64, 64))
        player = game.player
        self.place(player, 210, 170, vy=-600.0)
        game.move_player(player, STEP)
        self.assertEqual(player.rect.top, 164)
        self.assertEqual(player.vel.y, 0)

    def test_coin_box_is_hit_even_by_its_corner(self):
        game = self.arena()
        box = CoinBox(pygame.Rect(200, 100, 64, 64))
        game.world.coin_boxes = [box]
        player = game.player
        self.place(player, 200 + 8 - player.rect.width, 170, vy=-600.0)
        game.move_player(player, STEP)
        self.assertEqual(box.coins, 2)
        self.assertEqual(player.vel.y, 0)

    def test_feet_catching_a_ledge_edge_are_pulled_onto_it(self):
        game = self.arena((300, 400, 64, 64))
        player = game.player
        # Stopy 6 px poniżej krawędzi półki, gracz leci w jej stronę.
        self.place(player, 298 - player.rect.width, 406 - player.rect.height, vx=270.0)
        game.move_player(player, STEP)
        self.assertEqual(player.rect.bottom, 400)
        self.assertEqual(player.vel.x, 270.0)
        self.assertGreater(player.rect.right, 300)
        # Po kilku klatkach lotu w tę samą stronę stoi już pewnie na półce.
        for _ in range(4):
            player.vel.y += GRAVITY * STEP
            game.move_player(player, STEP)
        self.assertEqual(player.rect.bottom, 400)
        self.assertTrue(player.grounded)

    def test_wall_much_higher_than_the_feet_still_blocks(self):
        game = self.arena((300, 400, 64, 64))
        player = game.player
        self.place(player, 298 - player.rect.width, 430 - player.rect.height, vx=270.0)
        game.move_player(player, STEP)
        self.assertEqual(player.rect.right, 300)
        self.assertEqual(player.vel.x, 0)

    def test_walking_player_is_never_lifted_onto_a_step(self):
        game = self.arena((300, 400, 64, 64))
        player = game.player
        self.place(player, 298 - player.rect.width, 406 - player.rect.height,
                   vx=270.0, grounded=True)
        game.move_player(player, STEP)
        self.assertEqual(player.rect.right, 300)

    # ---- skok i bieg ----

    def run_player(self, game, now, *keys):
        with mock.patch.object(pygame.key, "get_pressed", lambda: HeldKeys(*keys)), \
                mock.patch.object(game, "move_player"):
            game.player.update(game, STEP, now)

    def test_held_jump_hangs_at_the_apex(self):
        held = self.arena()
        self.place(held.player, 500, 300, vy=-40.0)
        self.run_player(held, 5000, pygame.K_SPACE)

        released = self.arena()
        self.place(released.player, 500, 300, vy=-40.0)
        self.run_player(released, 5000)

        self.assertAlmostEqual(
            held.player.vel.y, -40.0 + GRAVITY * APEX_GRAVITY_FACTOR * STEP)
        self.assertAlmostEqual(released.player.vel.y, -40.0 + GRAVITY * STEP)

    def test_turning_around_brakes_harder_than_accelerating(self):
        game = self.arena()
        self.place(game.player, 500, 300, vx=MOVE_SPEED, grounded=True)
        self.run_player(game, 5000, pygame.K_LEFT)
        self.assertAlmostEqual(
            game.player.vel.x,
            MOVE_SPEED - ACCEL * TURN_ACCEL_BOOST * STEP,
        )

    def test_releasing_jump_cuts_only_the_players_own_jump(self):
        own_jump = self.arena()
        self.place(own_jump.player, 500, 300, vy=-600.0)
        own_jump.player.jump_was_held = True
        own_jump.player.jump_cut_armed = True
        self.run_player(own_jump, 5000)
        self.assertAlmostEqual(
            own_jump.player.vel.y, -600.0 * JUMP_CUT_FACTOR + GRAVITY * STEP)

        spring = self.arena()
        self.place(spring.player, 500, 300, vy=SPRING_VEL)
        spring.player.jump_was_held = True
        self.run_player(spring, 5000)
        self.assertAlmostEqual(spring.player.vel.y, SPRING_VEL + GRAVITY * STEP)

    def test_stomp_bounces_higher_while_jump_is_held(self):
        for held, expected in ((False, STOMP_BOUNCE), (True, STOMP_BOUNCE_HELD)):
            with self.subTest(held=held):
                game = self.arena()
                enemy = Enemy("bandit", 600, 500, 0)
                game.world.enemies = [enemy]
                player = game.player
                self.place(player, enemy.rect.centerx - 22,
                           enemy.rect.top - player.rect.height + 6, vy=300.0)
                player.jump_was_held = held
                game.touch_enemy(enemy)
                self.assertEqual(player.vel.y, expected)
                self.assertFalse(enemy.active)

    # ---- pokonani wrogowie, śmierć, odrodzenie ----

    def test_stomped_enemy_leaves_a_squashed_silhouette(self):
        game = self.arena()
        enemy = Enemy("bandit", 600, 500, 0)
        game.world.enemies = [enemy]
        game.kill_enemy(enemy, shot=False)
        self.assertEqual(len(game.defeat_fx), 1)
        fx = game.defeat_fx[0]
        self.assertTrue(fx.squash)
        self.assertGreater(fx.image.get_width(), 10)
        # Sylwetka stoi tam, gdzie stał przeciwnik.
        self.assertAlmostEqual(fx.x, enemy.rect.centerx, delta=40)
        game.draw(self.app.screen)

    def test_shot_enemy_is_knocked_away_from_the_bullet(self):
        for direction in (1, -1):
            with self.subTest(direction=direction):
                game = self.arena()
                enemy = Enemy("bandit", 600, 500, 0)
                game.world.enemies = [enemy]
                bullet = Bullet(enemy.rect.centerx, enemy.rect.centery, direction,
                                     False, pygame.time.get_ticks())
                game.bullet_hit_enemy(bullet, enemy)
                fx = game.defeat_fx[0]
                self.assertFalse(fx.squash)
                self.assertGreater(fx.vx * direction, 0)
                self.assertLess(fx.vy, 0)
                game.draw(self.app.screen)
                fx.update(DEFEAT_KNOCK_LIFE + 0.01)
                self.assertFalse(fx.active)

    def test_every_enemy_type_can_be_captured_for_the_defeat_animation(self):
        game = self.arena()
        for etype in ("bandit", "outlaw", "scorpion", "indian", "vulture", "boss"):
            with self.subTest(etype=etype):
                enemy = Enemy(etype, 600, 500, 0)
                snapshot = game.capture_enemy_sprite(enemy, pygame.time.get_ticks())
                self.assertIsNotNone(snapshot)
                image, x, _y = snapshot
                self.assertGreater(image.get_width(), 10)
                # Kadr nie może być ucięty marginesem roboczej powierzchni.
                self.assertLess(image.get_width(), enemy.rect.width + 290)
                self.assertAlmostEqual(x, enemy.rect.centerx, delta=80)

    def test_grizzly_walk_keeps_pelvis_connected_in_every_phase(self):
        assets = self.app.assets
        metrics = assets._pose_metrics("grizzly")
        scale = 0.42
        source_x = metrics["split"]
        source_y = round(metrics["h"] * 0.8)
        self.assertGreater(assets.images["grizzly"].get_at((source_x, source_y)).a, 200)

        for half_step in range(16):
            with self.subTest(step=half_step / 2):
                image, anchor_x, anchor_y = assets.character_pose(
                    "grizzly", scale, False, step=half_step / 2, stride=6.0,
                )
                sample_x = round(anchor_x + (source_x - metrics["w"] / 2) * scale)
                sample_y = round(anchor_y + (source_y - metrics["anchor_y"]) * scale)
                self.assertGreater(image.get_at((sample_x, sample_y)).a, 200)

    def test_last_heart_starts_the_death_animation_before_game_over(self):
        game = self.arena()
        self.app.state = "game"
        game.hearts = 1
        game.shield_charges = 0
        game.invuln_until = 0
        player = game.player
        self.place(player, 500, 300, grounded=True)
        self.assertTrue(game.damage_player(player.rect.centerx + 50))
        self.assertTrue(game.dead)
        self.assertEqual(player.vel.y, DEATH_POP_VEL)
        self.assertLess(player.vel.x, 0)  # odrzut od źródła obrażeń
        self.assertGreater(game.hitstop_until, pygame.time.get_ticks())

        game.hitstop_until = 0
        start_y = player.rect.y
        for _ in range(6):
            game.update(STEP)
        self.assertLess(player.rect.y, start_y)
        self.assertNotEqual(player.death_angle, 0.0)
        self.assertEqual(self.app.state, "game")
        game.draw(self.app.screen)

        game.death_at = 0
        with mock.patch.object(app_module, "write_save"):
            game.update(STEP)
        self.assertEqual(self.app.state, "gameover")
        self.app.state = "title"

    def test_respawn_puts_the_camera_straight_on_the_player(self):
        game = GameSession(self.app, 0)
        game.shield_charges = 0
        game.invuln_until = 0
        game.player.teleport(game.world.spawn.x + 1400, game.world.spawn.y)
        game.camera.x = 1100.0
        self.assertTrue(game.damage_player(game.player.rect.centerx, respawn=True))

        expected = Camera()
        expected.snap(game.player.rect, (game.world.world_w, game.world.world_h),
                      (WIDTH, HEIGHT))
        self.assertEqual(game.player.rect.centerx, int(game.world.spawn.x))
        self.assertEqual((game.camera.x, game.camera.y), (expected.x, expected.y))
        self.assertGreater(game.respawn_fade_at, 0)

    def test_level_starts_with_the_camera_on_the_player(self):
        game = GameSession(self.app, 0)
        expected = Camera()
        expected.snap(game.player.rect, (game.world.world_w, game.world.world_h),
                      (WIDTH, HEIGHT))
        self.assertEqual((game.camera.x, game.camera.y), (expected.x, expected.y))

    # ---- wstrząs, dźwięk ----

    def test_screen_shake_fades_out_and_keeps_the_stronger_impulse(self):
        game = self.arena()
        with mock.patch.object(pygame.time, "get_ticks", return_value=10_000):
            game.shake(10, 200)
        self.assertAlmostEqual(game.shake_amplitude(10_000), 10.0)
        self.assertAlmostEqual(game.shake_amplitude(10_100), 5.0)
        self.assertEqual(game.shake_amplitude(10_200), 0.0)

        with mock.patch.object(pygame.time, "get_ticks", return_value=10_100):
            game.shake(2, 50)   # słabszy niż trwający — bez zmian
            self.assertAlmostEqual(game.shake_amplitude(10_100), 5.0)
            game.shake(8, 100)  # silniejszy — przejmuje
            self.assertAlmostEqual(game.shake_amplitude(10_100), 8.0)

    def test_synthesised_effects_and_coin_ladder_are_available(self):
        sounds = self.app.sounds
        if not sounds.available:
            self.skipTest("mikser niedostępny")
        for name in ("land", "step", "hurt", "explosion", "empty", "reload", "checkpoint"):
            with self.subTest(name=name):
                self.assertIn(name, sounds.sounds)
                self.assertGreater(sounds.sounds[name].get_length(), 0.03)
        self.assertEqual(sounds.coin_steps, 7)
        self.assertLess(sounds.sounds["coin7"].get_length(), sounds.sounds["coin"].get_length())
        sounds.coin(99)
        sounds.land(0.5)
        sounds.explosion()

    def test_coins_collected_in_a_row_climb_the_pitch_ladder(self):
        game = self.arena()
        with mock.patch.object(game.sounds, "coin") as coin:
            with mock.patch.object(pygame.time, "get_ticks", return_value=20_000):
                game.play_coin_sound()
            with mock.patch.object(pygame.time, "get_ticks", return_value=20_300):
                game.play_coin_sound()
            with mock.patch.object(pygame.time, "get_ticks", return_value=20_600):
                game.play_coin_sound()
            with mock.patch.object(pygame.time, "get_ticks",
                                   return_value=20_600 + COIN_STREAK_MS + 1):
                game.play_coin_sound()
        self.assertEqual([call.args[0] for call in coin.call_args_list], [0, 1, 2, 0])

    # ---- dopracowanie efektów ----

    def test_reward_popup_pops_in_then_rises_and_settles(self):
        popup = Popup("+10", 0, 0, 3000, born=1000)
        rise, scale = popup.motion(1000)
        self.assertEqual(rise, 0.0)
        self.assertGreater(scale, 1.2)
        rise, scale = popup.motion(1000 + POPUP_RISE_MS)
        self.assertAlmostEqual(rise, POPUP_RISE_PX)
        self.assertEqual(scale, 1.0)
        # Napis bez chwili narodzin (starszy kod, testy) pozostaje statyczny.
        self.assertEqual(Popup("x", 0, 0, 3000).motion(1500), (0.0, 1.0))

    def test_pause_shifts_popup_birth_together_with_its_expiry(self):
        game = self.arena()
        with mock.patch.object(pygame.time, "get_ticks", return_value=5000):
            game.add_message("+10", 0, 0, 900)
        game.shift_pause_timers(700)
        popup = game.popups[-1]
        self.assertEqual((popup.born, popup.until), (5700, 6600))

    def land_with(self, fall_speed):
        game = self.arena((0, 400, 2000, 64))
        player = game.player
        self.place(player, 300, 400 - player.rect.height - 4, vy=fall_speed)
        player.was_grounded = False
        with mock.patch.object(pygame.key, "get_pressed", return_value=HeldKeys()):
            player.update(game, STEP, 30_000)
        self.assertTrue(player.grounded)
        return game

    def test_hard_landing_raises_dust_and_shakes_the_frame(self):
        game = self.land_with(1000.0)
        self.assertGreaterEqual(sum(isinstance(p, Puff) for p in game.particles), 4)
        self.assertGreater(game.shake_strength, 0)

    def test_ordinary_landing_raises_dust_without_shaking(self):
        game = self.land_with(330.0)
        self.assertTrue(any(isinstance(p, Puff) for p in game.particles))
        self.assertEqual(game.shake_strength, 0)

    def test_dust_puff_fades_out_and_can_be_drawn_for_its_whole_life(self):
        game = self.arena()
        game.dust_puff(100, 100, 3, direction=-1)
        puffs = [p for p in game.particles if isinstance(p, Puff)]
        self.assertEqual(len(puffs), 3)
        self.assertTrue(all(p.vx < 0 for p in puffs))
        surface = pygame.Surface((240, 200), pygame.SRCALPHA)
        for _ in range(120):
            for puff in puffs:
                puff.draw(surface, 0, 0)
                puff.update(STEP)
        self.assertFalse(any(p.active for p in puffs))

    def test_collected_pickup_leaves_a_fly_up_effect(self):
        game = self.arena()
        coin = Pickup("coin", 100, 100, True, 0.0)
        game.world.pickups = [coin]
        game.collect(coin)
        effects = [p for p in game.particles if isinstance(p, PickupFx)]
        self.assertEqual(len(effects), 1)
        self.assertTrue(effects[0].spin)
        surface = pygame.Surface((240, 200), pygame.SRCALPHA)
        while effects[0].active:
            effects[0].draw(surface, 0, 0)
            effects[0].update(STEP)

    def test_heartbeat_pulse_beats_twice_per_period_within_range(self):
        values = [heartbeat(t) for t in range(1050)]
        self.assertTrue(all(0.0 <= value <= 1.0 for value in values))
        self.assertAlmostEqual(max(values), 1.0, places=2)
        peaks = sum(
            values[i - 1] < values[i] >= values[i + 1] and values[i] > 0.5
            for i in range(1, len(values) - 1)
        )
        self.assertEqual(peaks, 2)

    def test_boss_kill_slow_motion_eases_back_to_full_speed(self):
        game = self.arena()
        self.assertEqual(game.time_scale(49_000), 1.0)
        game.slowmo_until = 50_000
        self.assertAlmostEqual(game.time_scale(50_000 - BOSS_SLOWMO_EASE_MS - 1), BOSS_SLOWMO_SCALE)
        halfway = game.time_scale(50_000 - BOSS_SLOWMO_EASE_MS // 2)
        self.assertTrue(BOSS_SLOWMO_SCALE < halfway < 1.0)
        self.assertEqual(game.time_scale(50_000), 1.0)

    def test_frame_is_drawn_on_whole_pixels_and_shake_stays_within_amplitude(self):
        game = self.arena()
        surface = pygame.Surface((WIDTH, HEIGHT))
        game.camera.x, game.camera.y = 100.4, 20.6
        with mock.patch.object(game.world, "draw") as world_draw:
            game.draw(surface, 10_000)
            self.assertEqual(world_draw.call_args.args[2:4], (100.0, 21.0))
            with mock.patch.object(pygame.time, "get_ticks", return_value=10_000):
                game.shake(10, 200)
            for now in range(10_000, 10_200, 7):
                game.draw(surface, now)
                cam_x, cam_y = world_draw.call_args.args[2:4]
                limit = game.shake_amplitude(now) + 0.5
                self.assertEqual((cam_x, cam_y), (round(cam_x), round(cam_y)))
                self.assertLessEqual(abs(cam_x - 100.4), limit)
                self.assertLessEqual(abs(cam_y - 20.6), limit)


class CameraComfortWindowTests(unittest.TestCase):
    WORLD = (6000, 3000)
    VIEW = (1280, 720)

    def settled(self, player):
        camera = Camera()
        camera.snap(player, self.WORLD, self.VIEW)
        return camera

    def test_snap_centres_on_the_player_and_respects_world_bounds(self):
        camera = self.settled(pygame.Rect(3000, 2000, 44, 72))
        self.assertEqual(camera.x, 3022 - 640)
        corner = self.settled(pygame.Rect(10, 10, 44, 72))
        self.assertEqual((corner.x, corner.y), (0, 0))

    def test_ordinary_hop_does_not_move_the_camera(self):
        player = pygame.Rect(3000, 2000, 44, 72)
        camera = self.settled(player)
        resting_y = camera.y
        player.y -= int(AIR_WINDOW_UP) - 10
        for _ in range(60):
            camera.follow(player, 0, self.WORLD, self.VIEW, STEP, grounded=False)
        self.assertAlmostEqual(camera.y, resting_y, places=6)

    def test_climbing_out_of_the_window_pulls_the_camera_up(self):
        player = pygame.Rect(3000, 2000, 44, 72)
        camera = self.settled(player)
        resting_y = camera.y
        player.y -= 400
        for _ in range(120):
            camera.follow(player, 0, self.WORLD, self.VIEW, STEP, grounded=False)
        self.assertAlmostEqual(camera.y, resting_y - (400 - AIR_WINDOW_UP), delta=1.0)

    def test_landing_recentres_on_the_new_ground(self):
        player = pygame.Rect(3000, 2000, 44, 72)
        camera = self.settled(player)
        resting_y = camera.y
        player.y -= 120
        for _ in range(120):
            camera.follow(player, 0, self.WORLD, self.VIEW, STEP, grounded=True)
        self.assertAlmostEqual(camera.y, resting_y - 120, delta=1.0)

    def test_fast_fall_looks_ahead_downwards(self):
        player = pygame.Rect(3000, 1000, 44, 72)
        camera = self.settled(player)
        for _ in range(30):
            camera.follow(player, 0, self.WORLD, self.VIEW, STEP,
                          grounded=False, velocity_y=1000.0)
        self.assertGreater(camera.fall_look, 50)
        self.assertGreater(camera.y, self.settled(player).y)


if __name__ == "__main__":
    unittest.main()
