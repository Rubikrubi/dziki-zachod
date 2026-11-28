import json
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

import pygame
import pytest

import app as app_module
import game_assets
import save_io
from config import WIDTH
from game_session import GameSession
from graphics import CustomArtCache
from levels import LEVELS
from save_data import SaveConflict, SaveFormat, backup_path
from save_io import load_save, write_save


@pytest.fixture
def save_format():
    return SaveFormat(("campaign:1", "campaign:2", "campaign:3"), (),
                      start_ammo=6, max_ammo=21, max_hearts=4)


def test_recovers_previous_save_and_preserves_damaged_file(tmp_path, save_format):
    path = tmp_path / "save.json"
    assert save_format.write(path, {"highscore": 30, "continue": {"level": 1}})
    assert save_format.write(path, {"highscore": 80, "continue": {"level": 2}})
    damaged = b'{"highscore":'
    path.write_bytes(damaged)

    loaded = save_format.load_result(path)
    assert loaded.notice
    assert loaded.data["highscore"] == 30
    assert loaded.data["continue"]["level"] == 1
    assert save_format.write(path, dict(loaded.data, volume=0.5), baseline=loaded.data)
    assert save_format.load(path)["volume"] == 0.5
    assert next(tmp_path.glob("*.damaged")).read_bytes() == damaged
    assert save_format.load(backup_path(path))["highscore"] == 30


def test_failed_replace_keeps_previous_save(tmp_path, save_format):
    path = tmp_path / "save.json"
    assert save_format.write(path, {"highscore": 70})
    old = path.read_bytes()
    replace = Path.replace

    def fail_primary(source, destination):
        if destination == path:
            raise PermissionError("Plik jest chwilowo zablokowany.")
        return replace(source, destination)

    with patch.object(Path, "replace", fail_primary):
        assert not save_format.write(path, {"highscore": 90})
    assert path.read_bytes() == old
    assert not list(tmp_path.glob("*.tmp"))
    assert save_format.write(path, {"highscore": 90})
    assert save_format.load(path)["highscore"] == 90


def test_two_sessions_merge_settings_and_records_but_protect_campaign(tmp_path, save_format):
    path = tmp_path / "save.json"
    before = save_format.load(path)
    first = deepcopy(before)
    first["continue"] = {"level": 1, "score": 40}
    first["best_times"] = {"0": 9000}
    first["medals"] = {"0": "gold"}
    assert save_format.write(path, first, baseline=before)

    second = deepcopy(before)
    second.update(muted=True, best_times={"0": 11000, "1": 13000}, medals={"0": "silver"})
    assert save_format.write(path, second, baseline=before)
    merged = save_format.load(path)
    assert merged["muted"]
    assert merged["continue"]["level"] == 1
    assert merged["best_times"] == {"0": 9000, "1": 13000}
    assert merged["medals"] == {"0": "gold"}

    stale = {**second, "continue": {"level": 2}}
    with pytest.raises(SaveConflict):
        save_format.write(path, stale, baseline=second)
    assert save_format.load(path)["continue"]["level"] == 1


def test_partial_corruption_keeps_valid_progress(tmp_path, save_format):
    path = tmp_path / "save.json"
    doc = {
        "volume": float("nan"),
        "fullscreen": "false",
        "continue": {"level": 2, "score": 910, "ammo": "uszkodzona wartość"},
        "checkpoint": {"level": 1, "x": 160, "bottom": 576},
        "medals": {"0": "gold", "999": "gold"},
    }
    path.write_text(json.dumps(doc), encoding="utf-8")
    saved = save_format.load(path)
    assert saved["volume"] == 0.8 and not saved["fullscreen"]
    assert saved["continue"]["score"] == 910 and saved["continue"]["ammo"] == 6
    assert saved["checkpoint"] is None
    assert saved["medals"] == {"0": "gold"}


def test_invalid_enemy_kind_does_not_block_saving(tmp_path, save_format):
    path = tmp_path / "save.json"
    defeated = {"kind": "bandit", "x": 96, "y": 512}
    document = {
        "checkpoint": {
            "level": 0, "x": 160, "bottom": 576, "score": 910,
            "defeated_enemies": [defeated, {**defeated, "kind": "\ud800"}],
        },
    }
    path.write_text(json.dumps(document), encoding="utf-8")
    baseline = save_format.load(path)

    assert save_format.write(path, dict(baseline, volume=0.5), baseline=baseline)
    saved = save_format.load(path)
    assert saved["volume"] == 0.5
    assert saved["checkpoint"]["score"] == 910
    assert saved["checkpoint"]["defeated_enemies"] == [defeated]


@pytest.fixture
def isolated_app(tmp_path, monkeypatch):
    monkeypatch.setattr(save_io, "SAVE_FILE", tmp_path / "save.json")
    app = app_module.App()
    yield app
    pygame.quit()


def test_large_imported_sprite_keeps_small_scale_and_caps_large_scale(isolated_app, tmp_path, monkeypatch):
    assets = isolated_app.assets
    monkeypatch.setattr(game_assets, "BASE", tmp_path)
    original = pygame.Surface((1600, 800), depth=8)
    pygame.image.save(original, tmp_path / "wide.png")
    assert assets.custom_image("wide.png", 0.1).get_size() == (160, 80)
    assert assets.custom_image("wide.png", 4).get_size() == (WIDTH, WIDTH // 2)

    cache = CustomArtCache(pixel_limit=100)
    cache["a",] = pygame.Surface((8, 8))
    cache["b",] = pygame.Surface((4, 4))
    assert cache.get(("a",)) is not None
    cache["c",] = pygame.Surface((4, 8))
    assert cache.get(("b",)) is None
    assert cache.pixels == 96


def test_editor_preview_changes_only_memory_and_reload_uses_latest_save(isolated_app):
    app = isolated_app
    app.test_level = 0
    with patch.object(app_module, "write_save", wraps=write_save) as writer:
        app.change_volume(-0.2)
        app.set_skin("B")
        writer.assert_not_called()
    assert app.save["volume"] < 0.8

    external = load_save()
    assert write_save({**external, "continue": {"level": 1, "score": 420}})
    app.return_to_title()
    assert app.save["skin"] == "A" and app.sounds.volume == 0.8
    assert app.resume_data()["score"] == 420


def test_unsaved_checkpoint_is_reported_retried_and_protected_on_exit(isolated_app):
    app = isolated_app
    game = GameSession(app, 0)
    game.score = 65
    with patch.object(app_module, "write_save", return_value=False):
        app.save_checkpoint(game)
        assert app.save_error and app.save_retry_at
        app.request_exit()
        assert app.running and app.exit_confirmation
    assert app.persist_save()
    assert not app.save_error
    assert load_save()["checkpoint"]["score"] == 65


def test_final_record_is_durable_before_results_screen_ends(isolated_app):
    app = isolated_app
    game = GameSession(app, len(LEVELS) - 1)
    app.game = game
    game.score = 1000
    game.complete_level(game.level_started_at + 12000)

    saved = load_save()
    assert saved["highscore"] == game.score
    assert saved["continue"] is None and saved["checkpoint"] is None
    assert game.level_campaign_record



def test_web_save_survives_page_reload_through_local_storage(tmp_path, monkeypatch):
    import web

    storage = {}
    monkeypatch.setattr(web, "WEB", True)
    monkeypatch.setattr(web, "_storage_get", storage.get)
    monkeypatch.setattr(web, "_storage_set", storage.__setitem__)
    monkeypatch.setattr(save_io, "SAVE_FILE", tmp_path / "session1" / "save.json")
    (tmp_path / "session1").mkdir()

    assert write_save({**load_save(), "highscore": 777})
    assert write_save({**load_save(), "highscore": 888})
    assert set(storage) == {"save.json", "save.json.bak"}

    # Przeładowanie strony: pusty system plików, localStorage zostaje.
    (tmp_path / "session2").mkdir()
    monkeypatch.setattr(save_io, "SAVE_FILE", tmp_path / "session2" / "save.json")
    assert load_save()["highscore"] == 888
