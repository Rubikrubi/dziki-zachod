"""Pomocnicze funkcje wersji przeglądarkowej (pygbag).

Na komputerze wszystkie funkcje nic nie robią. W przeglądarce muzykę gra
element <audio> strony, bo dekodowanie długiego nagrania w Pythonie (WebAssembly)
obciąża główny wątek i powoduje trzaski. Pełny ekran włącza API przeglądarki.
"""

from __future__ import annotations

import json
import logging
import sys
from pathlib import Path


LOGGER = logging.getLogger(__name__)
WEB = sys.platform == "emscripten"
# Nazwa składana z części: pygbag przy budowaniu podmienia w kodzie napisy
# kończące się na ".mp3" na ".ogg", a strona udostępnia plik MP3.
MUSIC_URL = "theme." + "mp3"


def _eval(code: str):
    if not WEB:
        return None
    try:
        import platform  # w pygbag to moduł z dostępem do obiektu window

        return platform.window.eval(code)
    except Exception as exc:  # noqa: BLE001 - błąd JS nie może zatrzymać gry
        LOGGER.warning("Błąd JavaScript: %s", exc)
        return None


SAVE_STORAGE_PREFIX = "dziki_zachod:"


def _storage_get(key: str) -> str | None:
    value = _eval(f"localStorage.getItem({json.dumps(SAVE_STORAGE_PREFIX + key)})")
    return value if isinstance(value, str) else None


def _storage_set(key: str, value: str) -> None:
    _eval(f"localStorage.setItem({json.dumps(SAVE_STORAGE_PREFIX + key)},{json.dumps(value)})")


def _save_files(path: Path) -> tuple[Path, Path]:
    # Plik główny i jego kopia zapasowa (save_data.backup_path).
    return path, path.with_name(path.name + ".bak")


def restore_save(path: Path) -> None:
    """Odtwórz zapis z localStorage do pamięciowego systemu plików przeglądarki.

    W pygbag pliki znikają po przeładowaniu strony, a localStorage zostaje.
    """
    if not WEB:
        return
    for file in _save_files(path):
        text = _storage_get(file.name)
        if text is None:
            continue
        try:
            file.write_text(text, encoding="utf-8")
        except OSError as exc:
            LOGGER.warning("Nie udało się odtworzyć %s: %s", file.name, exc)


def persist_save(path: Path) -> None:
    """Skopiuj zapis i jego kopię zapasową do localStorage przeglądarki."""
    if not WEB:
        return
    for file in _save_files(path):
        try:
            text = file.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        _storage_set(file.name, text)


def start_music(volume: float) -> bool:
    if not WEB:
        return False
    result = _eval(
        "(function(){"
        "if(!window.dzMusic){"
        f"window.dzMusic=new Audio('{MUSIC_URL}');"
        "window.dzMusic.loop=true;window.dzMusic.preload='auto';}"
        f"window.dzMusic.volume={max(0.0, min(1.0, volume)):.3f};"
        "var p=window.dzMusic.play();if(p&&p.catch){p.catch(function(){});}"
        "return 1;})()"
    )
    return bool(result)


def set_music_volume(volume: float) -> None:
    if WEB:
        _eval(f"if(window.dzMusic){{window.dzMusic.volume={max(0.0, min(1.0, volume)):.3f};}}")


def is_fullscreen() -> bool:
    if not WEB:
        return False
    return bool(_eval("document.fullscreenElement||document.webkitFullscreenElement?1:0"))


def set_fullscreen(wanted: bool) -> bool:
    """Poproś przeglądarkę o pełny ekran; zwraca stan, o który poproszono."""
    if not WEB:
        return False
    if wanted:
        _eval(
            "(function(){var e=document.documentElement;"
            "document.body.style.background='#000';"
            "var f=e.requestFullscreen||e.webkitRequestFullscreen;"
            "if(f){var p=f.call(e);if(p&&p.catch){p.catch(function(){});}}"
            "setTimeout(function(){if(window.window_resize)window_resize();},300);})()"
        )
    else:
        _eval(
            "(function(){var d=document;"
            "var f=d.exitFullscreen||d.webkitExitFullscreen;"
            "if((d.fullscreenElement||d.webkitFullscreenElement)&&f){f.call(d);}"
            "setTimeout(function(){if(window.window_resize)window_resize();},300);})()"
        )
    return wanted
