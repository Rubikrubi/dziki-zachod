import copy
import os
import unittest
from unittest import mock

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

import app as app_module
import app_menus
import save_io
from game_session import GameSession
from levels import LEVELS
from save_io import load_save, sanitize_upgrades
from ui_layout import (
    LEVEL_PAGE_NEXT_RECT, LEVEL_PAGE_PREV_RECT, LEVEL_SELECT_COLS, LEVEL_SELECT_PER_PAGE,
    MENU_BUTTON_RECTS, MENU_FOOTER_RECT, MENU_ITEMS, RESULT_CARD_MS, RESULT_SKIP_AFTER_MS, format_level_time, gold_time_limit_ms,
    level_cell_rect, level_gold_limit_ms,
)
from world import World


class LevelSelectTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with mock.patch.object(app_module, "write_save"):
            cls.app = app_module.App()

    @classmethod
    def tearDownClass(cls):
        pygame.quit()

    def setUp(self):
        self.saved = copy.deepcopy(self.app.save)
        patcher = mock.patch.object(app_module, "write_save")
        self.writer = patcher.start()
        self.addCleanup(patcher.stop)
        self.app.save["continue"] = None
        self.app.save["checkpoint"] = None
        self.app.save["medals"] = {}
        self.app.save["completion"] = {}
        self.app.save["best_times"] = {}
        self.app.replay_level = None
        self.app.level_select_index = 0
        self.app.state = "title"
        self.app.game = None

    def tearDown(self):
        self.app.save = self.saved
        self.app.replay_level = None
        self.app.test_level = None
        self.app.game = None
        self.app.state = "title"

    def test_menu_has_level_select_entry_and_buttons_fit_above_footer(self):
        keys = [key for key, _ in MENU_ITEMS]
        self.assertIn("levels", keys)
        self.assertEqual(len(MENU_BUTTON_RECTS), len(MENU_ITEMS))
        self.assertLess(MENU_BUTTON_RECTS[-1].bottom, MENU_FOOTER_RECT.top)
        self.app.activate_menu_item(keys.index("levels"))
        self.assertEqual(self.app.state, "levels")

    def test_page_buttons_reach_a_partial_last_page_from_any_tile(self):
        per_page = LEVEL_SELECT_PER_PAGE
        stages = [LEVELS[0]] * (per_page + 2)
        with mock.patch.object(app_menus, "LEVELS", stages):
            self.app.open_level_select()
            self.app.level_select_index = per_page - 1
            self.app.handle_level_select_event(pygame.event.Event(
                pygame.MOUSEBUTTONDOWN, button=1, pos=LEVEL_PAGE_NEXT_RECT.center,
            ))
            self.assertEqual(self.app.level_select_index, per_page + 1)
            self.app.handle_level_select_event(pygame.event.Event(
                pygame.MOUSEBUTTONDOWN, button=1, pos=LEVEL_PAGE_PREV_RECT.center,
            ))
            self.assertEqual(self.app.level_select_index, 1)

    def test_only_reached_levels_are_unlocked(self):
        self.assertTrue(self.app.level_unlocked(0))
        self.assertFalse(self.app.level_unlocked(1))
        self.app.save["medals"] = {"0": "bronze", "1": "gold"}
        self.assertTrue(self.app.level_unlocked(2))
        self.assertFalse(self.app.level_unlocked(3))
        self.app.save["continue"] = {"level": 5, "score": 0, "hearts": 3, "ammo": 6, "dynamites": 0}
        self.assertTrue(self.app.level_unlocked(5))
        self.assertFalse(self.app.level_unlocked(6))
        self.assertFalse(self.app.level_unlocked(-1))
        self.assertFalse(self.app.level_unlocked(len(LEVELS)))

    def test_locked_level_cannot_be_started(self):
        self.app.open_level_select()
        self.app.start_replay(4)
        self.assertEqual(self.app.state, "levels")
        self.assertIsNone(self.app.game)
        self.assertFalse(self.app.replay_mode)

    def test_replay_records_medal_and_time_but_keeps_campaign_save(self):
        campaign = {"level": 3, "score": 1234, "hearts": 2, "ammo": 8, "dynamites": 1,
                    "dumdum": 0, "upgrades": sanitize_upgrades(None)}
        self.app.save["continue"] = copy.deepcopy(campaign)
        self.app.save["highscore"] = 5
        self.app.open_level_select()
        self.app.start_replay(1)
        game = self.app.game
        self.assertTrue(self.app.replay_mode)
        self.assertEqual(game.level_index, 1)
        game.score = 99999
        self.app.save_checkpoint(game)
        game.complete_level(game.level_started_at + 20000)
        self.assertEqual(self.app.save["continue"], campaign)
        self.assertIsNone(self.app.save["checkpoint"])
        self.assertEqual(self.app.save["highscore"], 5)
        self.assertIn("1", self.app.save["medals"])
        self.assertEqual(self.app.save["best_times"]["1"], 20000)
        self.assertTrue(game.level_new_best_time)
        # Po karcie wyniku powtórka wraca na ekran wyboru, nie do kolejnej planszy.
        game.transition_at = 0
        game.update(1 / 60)
        self.assertEqual(self.app.state, "levels")
        self.assertIsNone(self.app.game)
        self.assertFalse(self.app.replay_mode)

    def test_campaign_start_and_title_leave_replay_mode(self):
        self.app.start_replay(0)
        self.assertTrue(self.app.replay_mode)
        self.app.return_to_title()
        self.assertFalse(self.app.replay_mode)
        self.app.start_replay(0)
        self.app.start_game(fresh=True)
        self.assertFalse(self.app.replay_mode)

    def test_gameover_in_replay_returns_to_level_select(self):
        self.app.start_replay(0)
        game = self.app.game
        self.app.show_gameover(game)
        self.assertEqual(self.app.state, "gameover")
        self.app.draw_gameover()
        self.app.retry_level()
        self.assertTrue(self.app.replay_mode)
        self.assertEqual(self.app.game.level_index, 0)
        self.app.show_gameover(self.app.game)
        self.app.leave_gameover()
        self.assertEqual(self.app.state, "levels")
        self.assertFalse(self.app.replay_mode)
        # W kampanii ten sam przycisk nadal prowadzi do menu głównego.
        self.app.start_game(fresh=True)
        self.app.show_gameover(self.app.game)
        self.app.leave_gameover()
        self.assertEqual(self.app.state, "title")

    def test_best_time_only_improves(self):
        self.assertEqual(self.app.best_time(2), 0)
        self.assertTrue(self.app.record_best_time(2, 30000))
        self.assertFalse(self.app.record_best_time(2, 31000))
        self.assertFalse(self.app.record_best_time(2, 30000))
        self.assertTrue(self.app.record_best_time(2, 25000))
        self.assertEqual(self.app.best_time(2), 25000)
        self.assertFalse(self.app.record_best_time(2, 0))

    def test_result_card_can_be_skipped_only_after_short_delay(self):
        game = GameSession(self.app, 0)
        self.app.game = game
        self.app.state = "game"
        now = pygame.time.get_ticks()
        game.complete_level(now)
        planned = game.transition_at
        self.assertEqual(planned, now + RESULT_CARD_MS)
        press = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN, mod=0, unicode="\r")
        with mock.patch.object(pygame.time, "get_ticks", return_value=now + 100):
            game.handle_event(press)
        self.assertEqual(game.transition_at, planned)
        late = now + RESULT_SKIP_AFTER_MS + 50
        with mock.patch.object(pygame.time, "get_ticks", return_value=late):
            game.handle_event(press)
        self.assertLessEqual(game.transition_at, late + 200)

    def test_keyboard_and_mouse_navigation(self):
        self.app.save["medals"] = {str(i): "bronze" for i in range(len(LEVELS))}
        self.app.open_level_select()
        self.assertTrue(self.app.level_unlocked(self.app.level_select_index))
        self.app.level_select_index = 0

        def key(code):
            self.app.handle_level_select_event(
                pygame.event.Event(pygame.KEYDOWN, key=code, mod=0, unicode=""))

        key(pygame.K_RIGHT)
        self.assertEqual(self.app.level_select_index, 1)
        if len(LEVELS) > LEVEL_SELECT_COLS + 1:
            key(pygame.K_DOWN)
            self.assertEqual(self.app.level_select_index, 1 + LEVEL_SELECT_COLS)
            key(pygame.K_UP)
        key(pygame.K_LEFT)
        self.assertEqual(self.app.level_select_index, 0)
        key(pygame.K_UP)
        self.assertEqual(self.app.level_select_index, 0)
        rect = level_cell_rect(2)
        self.app.handle_level_select_event(
            pygame.event.Event(pygame.MOUSEMOTION, pos=rect.center, rel=(0, 0), buttons=(0, 0, 0)))
        self.assertEqual(self.app.level_select_index, 2)
        key(pygame.K_ESCAPE)
        self.assertEqual(self.app.state, "title")

    def test_level_select_and_result_card_draw_without_errors(self):
        self.app.save["medals"] = {"0": "gold", "1": "silver", "2": "bronze"}
        self.app.save["best_times"] = {"0": 31200, "1": 75400}
        self.app.save["completion"] = {"0": 100, "1": 40}
        self.app.open_level_select()
        self.app.draw_level_select()
        self.app.level_select_index = len(LEVELS) - 1
        self.app.draw_level_select()
        self.app.start_replay(0)
        game = self.app.game
        now = pygame.time.get_ticks()
        game.complete_level(now)
        for offset in (0, 300, 900, 2000, RESULT_CARD_MS - 100):
            game.draw_level_result(self.app.screen, now + offset)

    def test_gold_limit_helper_matches_world_width(self):
        for index in (0, len(LEVELS) - 1):
            world = World(LEVELS[index], index, "normal")
            self.assertEqual(
                level_gold_limit_ms(index),
                gold_time_limit_ms(world.world_w),
            )
        self.assertEqual(level_gold_limit_ms(len(LEVELS) + 5), 0)

    def test_ending_screen_draws_medal_summary(self):
        self.app.save["medals"] = {"0": "gold", "1": "silver"}
        self.app.ending_score = 100
        self.app.draw_ending()

    def test_format_level_time(self):
        self.assertEqual(format_level_time(31200), "31.2 s")
        self.assertEqual(format_level_time(75400), "1:15.4")
        self.assertEqual(format_level_time(-5), "0.0 s")

    def test_save_file_sanitizes_best_times(self):
        import json
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "save.json"
            path.write_text(json.dumps({
                "best_times": {"0": 31200, "1": "abc", "2": -4, "3": "42000"},
            }), encoding="utf-8")
            with mock.patch.object(save_io, "SAVE_FILE", path):
                data = load_save()
        self.assertEqual(data["best_times"], {"0": 31200, "3": 42000})


if __name__ == "__main__":
    unittest.main()
