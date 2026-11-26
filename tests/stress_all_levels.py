# -*- coding: utf-8 -*-
"""Stresstest: przegania każdą planszę LEVELS headless, szukając crashy i anomalii."""
import os
import random
import sys
import tempfile
import traceback
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

import save_io
from app import App
from game_session import GameSession
from levels import LEVELS
from tuning import START_AMMO

class KeyDict(dict):
    def __getitem__(self, key):
        return bool(dict.get(self, key, False))


def run_level(app, index, frames=400):
    game = GameSession(app, index, 0, 3, START_AMMO, 0)
    app.state, app.game, app.test_level = "game", game, index
    held = KeyDict({pygame.K_d: True})
    with patch.object(pygame.key, "get_pressed", return_value=held):
        for frame in range(1, frames + 1):
            held[pygame.K_SPACE] = frame % 90 < 45
            if frame % 90 == 0:
                game.jump_pressed = True
                game.space_pressed = True
            if frame % 48 == 0:
                game.shoot_pressed = True
            if frame % 200 == 0:
                game.dynamite_pressed = True
            now = game.scene_started_at + round(frame * 1000 / 60)
            app.advance_game(1 / 60, now)
            game.draw(app.screen, now)
            if game.dead:
                return f"martwy na klatce {frame}"
            if game.level_done:
                return f"ukonczony na klatce {frame}"
    return "timeout-bez-meta (gracz zyje)"


def run_all():
    random.seed(42)
    app = App()
    app.save["tutorials"] = False
    failures = []
    for index in range(len(LEVELS)):
        name = LEVELS[index].get("name", f"poziom {index}")
        try:
            result = run_level(app, index)
            status = "OK " if ("ukonczony" in result or "zyje" in result or "martwy" in result) else "!!"
            print(f"[{status}] {index + 1:2d}. {name!r}: {result}")
            if status == "!!":
                failures.append((index, name, result))
        except Exception as exc:
            print(f"[CRASH] {index + 1:2d}. {name!r}: {exc.__class__.__name__}: {exc}")
            traceback.print_exc()
            failures.append((index, name, f"{exc.__class__.__name__}: {exc}"))
    print("=" * 60)
    print(f"Plansze: {len(LEVELS)}, problemy: {len(failures)}")
    for index, name, why in failures:
        print(f"  - {name!r}: {why}")
    return 1 if failures else 0


def main_run():
    with tempfile.TemporaryDirectory() as folder:
        with patch.object(save_io, "SAVE_FILE", Path(folder) / "save.json"):
            try:
                return run_all()
            finally:
                pygame.quit()


if __name__ == "__main__":
    sys.exit(main_run())
