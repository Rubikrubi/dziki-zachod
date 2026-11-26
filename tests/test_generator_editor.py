import os
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock


os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

import generator_poziomow as editor_module


class GeneratorEditorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.editor = editor_module.Editor()

    @classmethod
    def tearDownClass(cls):
        pygame.quit()

    def setUp(self):
        self.editor.width = editor_module.DEFAULT_WIDTH
        self.editor.height = editor_module.DEFAULT_HEIGHT
        self.editor.cell_size = 42
        self.editor.create_default_grid()
        self.editor.layout()
        self.editor.tool = "brush"
        self.editor.painting = None
        self.editor.shape_start = self.editor.shape_end = None
        self.editor.stroke_seen.clear()
        self.editor.custom_definitions.clear()
        self.editor.level_name = "Nowa przygoda"
        self.editor.level_id = None
        self.editor.current_path = None
        self.editor.enemy_speed = 1.0
        self.editor.dirty = False

    def screen_position(self, col, row):
        ox, oy = self.editor.grid_origin()
        return (
            ox + col * self.editor.cell_size + self.editor.cell_size // 2,
            oy + row * self.editor.cell_size + self.editor.cell_size // 2,
        )

    def test_fast_stroke_fills_every_cell_between_mouse_events(self):
        self.editor.selected = "c"
        self.editor.begin_stroke("c", self.screen_position(5, 4))
        self.editor.paint_at(self.screen_position(12, 4))
        self.editor.end_stroke()

        self.assertEqual(self.editor.grid[4][5:13], ["c"] * 8)
        self.editor.undo()
        self.assertEqual(self.editor.grid[4][5:13], ["."] * 8)

    def test_line_tool_previews_then_commits_as_one_undo_step(self):
        self.editor.set_tool("line")
        self.editor.begin_stroke("d", self.screen_position(5, 3))
        self.editor.update_shape_preview(self.screen_position(10, 6))
        self.assertEqual(self.editor.grid[3][5], ".")

        expected = self.editor.line_cells((5, 3), (10, 6))
        self.editor.end_stroke()
        self.assertTrue(all(self.editor.grid[row][col] == "d" for col, row in expected))

        self.editor.undo()
        self.assertTrue(all(self.editor.grid[row][col] == "." for col, row in expected))

    def test_rectangle_and_fill_tools_modify_whole_regions(self):
        self.editor.set_tool("rect")
        self.editor.begin_stroke("c", self.screen_position(5, 3))
        self.editor.update_shape_preview(self.screen_position(8, 5))
        self.editor.end_stroke()
        self.assertTrue(
            all(self.editor.grid[row][col] == "c" for row in range(3, 6) for col in range(5, 9))
        )

        self.editor.set_tool("fill")
        self.editor.begin_stroke("g", self.screen_position(6, 4))
        self.assertTrue(
            all(self.editor.grid[row][col] == "g" for row in range(3, 6) for col in range(5, 9))
        )

        self.editor.undo()
        self.assertTrue(
            all(self.editor.grid[row][col] == "c" for row in range(3, 6) for col in range(5, 9))
        )

    def test_fit_to_view_shows_the_whole_largest_grid(self):
        self.editor.width = editor_module.MAX_WIDTH
        self.editor.height = editor_module.MAX_HEIGHT
        self.editor.create_default_grid()
        self.editor.fit_to_view()

        self.assertLessEqual(self.editor.width * self.editor.cell_size, self.editor.canvas_rect.w)
        self.assertLessEqual(self.editor.height * self.editor.cell_size, self.editor.canvas_rect.h)
        self.assertEqual((self.editor.camera_x, self.editor.camera_y), (0, 0))

    def test_minimap_click_moves_camera_to_far_end(self):
        self.editor.draw()
        self.assertGreater(self.editor.minimap_content_rect.w, 0)
        self.editor.navigate_minimap(self.editor.minimap_content_rect.midright)

        max_x = self.editor.width * self.editor.cell_size - self.editor.canvas_rect.w
        self.assertAlmostEqual(self.editor.camera_x, max_x)

    def test_boss_design_warnings_are_non_blocking(self):
        self.editor.grid[4][20] = "G"
        self.assertTrue(any("sklepu" in warning for warning in self.editor.validation_warnings()))
        self.assertEqual(self.editor.validation_errors(), [])

        self.editor.grid[8][24] = "S"
        for col in (18, 19, 20):
            self.editor.grid[3][col] = "c"
        self.assertFalse(any("DUM-DUM" in warning for warning in self.editor.validation_warnings()))

    def test_warning_detects_unsupported_start(self):
        self.editor.grid[self.editor.height - 3][2] = "."
        self.assertTrue(any("START" in warning for warning in self.editor.validation_warnings()))

    def test_no_op_and_cancelled_shape_preserve_redo(self):
        self.editor.begin_stroke("c", self.screen_position(5, 4))
        self.editor.end_stroke()
        self.editor.undo()
        self.assertEqual(len(self.editor.redo_stack), 1)

        self.editor.begin_stroke(".", self.screen_position(5, 4))
        self.editor.end_stroke()
        self.editor.set_tool("line")
        self.editor.begin_stroke("d", self.screen_position(5, 4))
        self.editor.cancel_shape()

        self.assertEqual(len(self.editor.redo_stack), 1)
        self.editor.redo()
        self.assertEqual(self.editor.grid[4][5], "c")

    def test_invisible_palette_items_cannot_be_clicked(self):
        self.editor.custom_definitions.update({f"custom:{index}": {"name": f"Element {index}", "category": "enemy"}
                                               for index in range(30)})
        self.editor.set_category("Własne")
        self.editor.palette_scroll = 150
        self.editor.draw()
        tab = next(rect for rect, _action, hint in self.editor.click_regions if hint == "WŁASNE")
        self.assertFalse(any(hint.startswith("WŁASNY  ") and rect.colliderect(tab)
                             for rect, _action, hint in self.editor.click_regions))

    def test_invalid_open_keeps_current_level_intact(self):
        original_grid = [row.copy() for row in self.editor.grid]
        original_name = self.editor.level_name
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "broken.json"
            document = {"rows": ["".join(row) for row in self.editor.grid],
                        "name": "Test", "theme": {"tile": "sand"}, "editor": {}}
            document["editor"]["custom_definitions"] = [{"id": "custom:broken", "category": "enemy",
                                                          "base": "bandit", "sprite": "../../missing.png"}]
            path.write_text(json.dumps(document), encoding="utf-8")
            with mock.patch.object(editor_module, "choose_file", return_value=path), \
                 mock.patch.object(self.editor, "show_message") as message:
                self.editor.open_level()
            message.assert_called_once()
        self.assertEqual(self.editor.grid, original_grid)
        self.assertEqual(self.editor.level_name, original_name)
        self.assertIsNone(self.editor.current_path)

    def test_save_preserves_document_changed_by_another_editor(self):
        with tempfile.TemporaryDirectory() as folder:
            directory = Path(folder)
            with mock.patch.object(editor_module, "CUSTOM_LEVELS_DIR", directory):
                path = self.editor.save_level()
                self.assertIsNotNone(path)
                external = path.read_bytes() + b" "
                path.write_bytes(external)
                self.editor.mark_dirty()
                with mock.patch.object(self.editor, "show_message") as message:
                    self.assertIsNone(self.editor.save_level())
                message.assert_called_once()
                self.assertTrue(self.editor.dirty)
                self.assertEqual(path.read_bytes(), external)

    def test_external_import_saves_copy_and_round_trips_custom_enemy(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            assets = root / "assets" / "custom"
            levels = root / "custom_levels"
            levels.mkdir()
            sprite = root / "source.png"
            sprite.write_bytes(b"test sprite")
            custom_id = "custom:test_enemy"
            self.editor.custom_definitions[custom_id] = {
                "id": custom_id, "name": "Testowy", "category": "enemy", "base": "bandit",
                "source": str(sprite), "sprite": "", "scale": 0.5,
            }
            self.editor.grid[4][5] = custom_id
            self.editor.enemy_speeds[(5, 4)] = 1.75
            self.editor.level_name = "Próba importu"
            with mock.patch.object(editor_module, "BASE", root), \
                 mock.patch.object(editor_module, "CUSTOM_ASSETS_DIR", assets), \
                 mock.patch.object(editor_module, "CUSTOM_LEVELS_DIR", levels):
                source = self.editor.save_level()
                self.assertIsNotNone(source)
                external = root / "external.json"
                external.write_bytes(source.read_bytes())
                external_bytes = external.read_bytes()
                source.unlink()

                with mock.patch.object(editor_module, "choose_file", return_value=external):
                    self.editor.open_level()
                self.assertTrue(self.editor.dirty)
                self.assertIsNone(self.editor.current_path)
                self.assertEqual(self.editor.grid[4][5], custom_id)
                self.assertEqual(self.editor.enemy_speeds[(5, 4)], 1.75)

                imported = self.editor.save_level()
                self.assertEqual(imported.parent, levels)
                self.assertEqual(external.read_bytes(), external_bytes)
                self.assertEqual(editor_module.Editor.read_document(imported)["grid"][4][5], custom_id)


if __name__ == "__main__":
    unittest.main()
