import json

import pytest

import levels
import main
from generator_poziomow import Editor
from level_format import validate_level


def document():
    rows = ["." * 24 for _ in range(8)]
    rows[4] = "..P.................F..."
    rows[5] = "#" * 24
    return {"id": "test", "name": "Plansza testowa", "rows": rows, "theme": {"tile": "sand"}}


@pytest.mark.parametrize("invalid_speed", [float("nan"), float("inf"), "x"])
def test_invalid_custom_enemy_is_rejected_before_simulation(tmp_path, invalid_speed):
    image = tmp_path / "sprite.png"
    image.touch()
    data = document()
    data["custom_objects"] = [{
        "col": 8, "row": 4, "category": "enemy", "base": "bandit",
        "sprite": image.name, "speed": invalid_speed,
    }]
    with pytest.raises(ValueError, match="szybkość przeciwnika"):
        validate_level(data, tmp_path / "bad.json", tmp_path)


def test_invalid_unicode_in_level_name_is_rejected_before_rendering(tmp_path):
    data = document()
    data["name"] = "\ud800"
    with pytest.raises(ValueError, match="nazwa poziomu"):
        validate_level(data, tmp_path / "bad.json", tmp_path)


def test_corrupt_map_does_not_block_its_neighbors(tmp_path, monkeypatch):
    good = tmp_path / "valid.json"
    good.write_text(json.dumps(document()), encoding="utf-8")
    nested = tmp_path / "deep.json"
    nested.write_text("[" * 2500 + "]" * 2500, encoding="utf-8")
    bad = tmp_path / "bad.json"
    bad.write_text('{"name":', encoding="utf-8")
    monkeypatch.setattr(levels, "CUSTOM_LEVELS_DIR", tmp_path)
    monkeypatch.setattr(levels, "LEVELS", [])
    levels.load_custom_levels()
    assert [level["id"] for level in levels.LEVELS] == ["test"]


def test_editor_reads_legacy_runtime_objects_without_definitions(tmp_path, monkeypatch):
    import generator_poziomow as editor

    image = tmp_path / "sprite.png"
    image.touch()
    data = document()
    data["custom_objects"] = [{
        "col": 8, "row": 4, "category": "enemy", "base": "bandit",
        "sprite": image.name, "speed": 1.4,
    }]
    path = tmp_path / "legacy.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    monkeypatch.setattr(editor, "BASE", tmp_path)
    state = Editor.read_document(path)
    normalized = state["custom_definitions"][state["grid"][4][8]]
    assert normalized["base"] == "bandit"
    assert state["enemy_speeds"][8, 4] == 1.4


def test_playtest_requires_the_requested_level_file(tmp_path):
    path = next(level["_source_file"] for level in main.LEVELS if "_source_file" in level)
    index = main.command_line_start_level(["--level-file", path])
    assert main.LEVELS[index]["_source_file"] == path
    with pytest.raises(SystemExit) as result:
        main.command_line_start_level(["--level-file", str(tmp_path / "missing.json")])
    assert result.value.code == 2

