# -*- coding: utf-8 -*-
"""
Dziki Zachód — port Phaser/TypeScript -> Python + pygame-ce.

Rozwijana wersja zachowuje:
- kampanię oraz poziomy automatycznie dołączane z generatora,
- oryginalne grafiki i atlas Kenney,
- dwie postacie,
- bieganie, skok z coyote time/jump buffer, drabiny,
- monety, klejnoty, serca, amunicję, dynamit, skrzynie i checkpointy,
- bandytów, sępy, skorpiony, Indian i finałowego grizzly,
- strzelanie, dynamit, pociski dum-dum i sklep na finale,
- ulepszenia broni, mini-bossy, skruszone ściany i wynik poziomu z medalem,
- flagę/metę, punktację, życia, ekran końca gry i rekord,
- menu opcji, kontroler i muzykę westernową.

Ten plik uruchamia grę. Kod mieszka w osobnych modułach:
- app.py, app_menus.py — aplikacja, pętla główna i ekrany menu,
- game_session.py      — sesja gry na planszy (rdzeń),
- session_combat.py, session_physics.py, session_draw.py — walka, ruch, rysowanie sesji,
- world.py, game_assets.py — świat planszy i zasoby graficzne,
- graphics.py, ui_layout.py, config.py, save_io.py — grafiki pomocnicze, układ ekranów,
  konfiguracja i plik zapisu,
- tuning.py   — stałe strojenia (fizyka, walka, animacja, ekonomia),
- player.py   — postać gracza i odczyt sterowania,
- enemies.py  — przeciwnicy i ich pociski,
- entities.py — obiekty świata i pociski gracza,
- effects.py  — efekty wizualne,
- fonts.py    — czcionki i polskie znaki.

Wymagane: pygame-ce (importuje się jako "pygame").
"""

from __future__ import annotations

import argparse
import asyncio
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

try:
    import pygame
except ImportError:
    print("Brak pygame-ce. Zainstaluj: py -m pip install pygame-ce")
    raise

from app import App
from levels import LEVELS

# Zgodność wsteczna: starsze skrypty i narzędzia importują te nazwy z main.
from game_assets import Assets  # noqa: F401
from game_session import GameSession  # noqa: F401
from player import Player  # noqa: F401
from save_io import SAVE_FORMAT  # noqa: F401


def command_line_start_level(arguments: list[str]) -> int | None:
    """Resolve a requested playtest before opening the game window."""
    parser = argparse.ArgumentParser(description="Dziki Zachód")
    target = parser.add_mutually_exclusive_group()
    target.add_argument("--level", type=int, help="numer testowanego poziomu")
    target.add_argument("--level-id", help="identyfikator testowanej planszy")
    target.add_argument("--level-file", type=Path, help="plik zapisanej planszy")
    request = parser.parse_args(arguments)
    if request.level is not None:
        if 1 <= request.level <= len(LEVELS):
            return request.level - 1
        parser.error(f"Numer poziomu musi mieścić się w zakresie 1–{len(LEVELS)}.")
    if request.level_id is not None:
        wanted = request.level_id.strip().lower()
        if wanted:
            for index, level in enumerate(LEVELS):
                if level.get("id") == wanted:
                    return index
        parser.error(f"Nie znaleziono planszy {request.level_id!r}.")
    if request.level_file is not None:
        try:
            path = request.level_file.resolve()
            for index, level in enumerate(LEVELS):
                source = level.get("_source_file")
                if source and Path(source).resolve() == path:
                    return index
        except (OSError, RuntimeError):
            pass
        parser.error(f"Nie udało się wczytać wskazanego pliku planszy: {request.level_file}.")
    return None


def main(arguments: list[str]) -> int:
    start_level = command_line_start_level(arguments)
    try:
        app = App(start_level)
    except (OSError, pygame.error, ET.ParseError, KeyError, ValueError) as exc:
        print(f"Nie udało się uruchomić Dziki Zachód: {exc}", file=sys.stderr)
        pygame.quit()
        return 1
    return app.run()


async def web_main() -> None:
    """Wersja przeglądarkowa (pygbag): bez argumentów i bez SystemExit."""
    app = App(None)
    await app.run_async()


if sys.platform == "emscripten":
    asyncio.run(web_main())
elif __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
