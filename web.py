"""Pomocnicze funkcje wersji przeglądarkowej (pygbag).

Na komputerze wszystkie funkcje nic nie robią. W przeglądarce muzykę gra
element <audio> strony, bo dekodowanie długiego nagrania w Pythonie (WebAssembly)
obciąża główny wątek i powoduje trzaski. Pełny ekran włącza API przeglądarki.
"""

from __future__ import annotations

import logging
import sys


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
