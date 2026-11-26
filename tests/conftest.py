"""Run the game tests with headless SDL and temporary saves."""

import pytest
import save_io


@pytest.fixture(scope="module", autouse=True)
def temporary_game_save(tmp_path_factory):
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("SDL_VIDEODRIVER", "dummy")
        patch.setenv("SDL_AUDIODRIVER", "dummy")
        patch.setattr(save_io, "SAVE_FILE", tmp_path_factory.mktemp("game-save") / "save.json")
        yield
