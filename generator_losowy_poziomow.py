# -*- coding: utf-8 -*-
"""
Generator losowych poziomów kompatybilny z generatorem_poziomow.py (edytorem).

Wygenerowany plik JSON można otworzyć w edytorze (OTWÓRZ) bez błędów walidacji
i bez brakujących plików tła.
"""

from __future__ import annotations

import random
import re
from pathlib import Path

from level_format import (
    DEFAULT_HEIGHT, DEFAULT_WIDTH, MAX_HEIGHT, MAX_WIDTH, MIN_HEIGHT, MIN_WIDTH, TILE_THEMES,
)
from save_data import write_json

# Motywy akceptowane przez edytor (cycle_theme + BACKGROUND_OPTIONS)
BACKGROUND_KEYS = [
    "bg_canyon", "bg_town", "bg_mine", "bg_night", "bg_gorge",
    "bg_bank", "bg_shaft", "bg_prairie", "bg_fortress", "bg_duel",
    "bg_scorpion_canyon",
]

# Znaki zgodne z BUILTIN_ITEMS edytora
GROUND_ENEMIES = ("s", "B", "e", "i")
PICKUP_CHARS = ["c", "g", "h", "a", "d", "A", "T", "?"]
DECOR_CHARS = ["b", "m", "r"]


def make_gaps(width: int) -> list[tuple[int, int]]:
    """Pits fit a held running jump and leave clear takeoff and landing banks."""
    gaps = []
    cursor = random.randint(8, min(12, width - 11))
    while cursor + 3 <= width - 8:
        length = random.randint(2, 3)
        end = cursor + length
        gaps.append((cursor, end))
        cursor = end + random.randint(7, 17)
    return gaps


def place_secret_walls(grid: list[list[str]], count: int = 2):
    """Dodaje skruszone ściany na trasie; dynamit otwiera przez nie skróty."""
    height = len(grid)
    width = len(grid[0])
    candidates = [
        (c, height - 4)
        for c in range(4, width - 4)
        if grid[height - 4][c] == "."
        and all(grid[height - 3][near] == "#" for near in range(c - 3, c + 4))
    ]
    random.shuffle(candidates)
    for c, r in candidates[:count]:
        grid[r][c] = "!"


def slugify(text: str) -> str:
    table = str.maketrans("ąćęłńóśźżĄĆĘŁŃÓŚŹŻ", "acelnoszzACELNOSZZ")
    slug = re.sub(r"[^a-z0-9]+", "_", text.translate(table).lower()).strip("_")
    return slug or "nowy_poziom"


def make_empty_grid(width: int, height: int) -> list[list[str]]:
    return [["." for _ in range(width)] for _ in range(height)]


def paint_ground(grid: list[list[str]], gaps: list[tuple[int, int]] | None = None):
    """Trzy dolne warstwy podłoża (# / = / =) z opcjonalnymi przerwami."""
    height = len(grid)
    width = len(grid[0])
    gap_set = set()
    if gaps:
        for start, end in gaps:
            for c in range(max(0, start), min(width, end)):
                gap_set.add(c)

    for col in range(width):
        if col in gap_set:
            # przepaść / woda
            grid[height - 1][col] = "^"
            continue
        grid[height - 3][col] = "#"
        grid[height - 2][col] = "="
        grid[height - 1][col] = "="


def place_platforms(grid: list[list[str]], count: int = 6):
    height = len(grid)
    width = len(grid[0])
    for _ in range(count):
        length = random.randint(3, 8)
        col = random.randint(2, width - length - 2)
        row = random.randint(max(2, height - 6), height - 5)
        if any(grid[row][c] != "." for c in range(col, col + length)):
            continue
        if random.random() < 0.24:
            grid[row][col + length // 2] = random.choice(("M", "V"))
        else:
            grid[row][col:col + length] = ["-"] * length


def place_ladders(grid: list[list[str]], count: int = 2):
    height = len(grid)
    width = len(grid[0])
    candidates = [
        (col, row) for row in range(2, height - 4) for col in range(3, width - 3)
        if grid[row][col] == "-" and grid[height - 3][col] == "#"
        and grid[row][col - 1] == "-" and grid[row][col + 1] == "-"
    ]
    random.shuffle(candidates)
    for col, top in candidates[:count]:
        for row in range(top, height - 3):
            if grid[row][col] in {".", "-"}:
                grid[row][col] = "L"


def place_pickups_and_decor(grid: list[list[str]], pickups: int = 10, decor: int = 6):
    height = len(grid)
    width = len(grid[0])
    supported = [
        (c, r)
        for r in range(1, height - 3)
        for c in range(1, width - 1)
        if grid[r][c] == "."
        and (grid[r + 1][c] in {"#", "-"} or grid[r][c - 1] == "L" or grid[r][c + 1] == "L")
    ]
    random.shuffle(supported)
    for i, (c, r) in enumerate(supported[:pickups]):
        if i == 0:
            grid[r][c] = "d"
        else:
            choices = PICKUP_CHARS if grid[r + 1][c] == "-" else PICKUP_CHARS[:-1]
            grid[r][c] = random.choice(choices)
    for c, r in supported[pickups:pickups + decor]:
        grid[r][c] = random.choice(DECOR_CHARS)


def place_start_and_finish(grid: list[list[str]]) -> None:
    """Dokładnie jeden P i jeden F na bezpiecznym podłożu."""
    height = len(grid)
    width = len(grid[0])
    # szukamy kolumn z solidnym podłożem (#)
    solid_cols = [c for c in range(width) if grid[height - 3][c] == "#"]
    if len(solid_cols) < 4:
        solid_cols = list(range(2, width - 2))

    start_col = random.choice(solid_cols[1:4])
    finish_col = random.choice(solid_cols[-4:-1])

    actor_row = height - 4
    grid[actor_row][start_col] = "P"
    grid[actor_row][finish_col] = "F"


def place_enemies(
    grid: list[list[str]], count: int | None = None
) -> list[dict]:
    """Wstawia litery wrogów do siatki i zwraca enemy_settings."""
    height = len(grid)
    if count is None:
        count = random.randint(3, 7)

    actor_row = height - 4
    start_col = grid[actor_row].index("P")
    finish_col = grid[actor_row].index("F")
    candidates = [
        (c, r)
        for r in (actor_row - 2, actor_row)
        for c in range(start_col + 5, finish_col - 2)
        if grid[r][c] == "."
        and (r != actor_row or all(grid[r + 1][near] == "#" for near in range(c - 2, c + 3)))
    ]
    random.shuffle(candidates)

    used_cols: set[int] = set()
    settings: list[dict] = []
    placed = 0

    for c, r in candidates:
        if placed >= count:
            break
        if any(abs(c - uc) < 4 for uc in used_cols):
            continue
        char = random.choice(GROUND_ENEMIES) if r == actor_row else "f"
        grid[r][c] = char
        speed = round(random.uniform(0.75, 1.6), 2)
        settings.append({"col": c, "row": r, "speed": speed})
        used_cols.add(c)
        placed += 1

    settings.sort(key=lambda x: (x["row"], x["col"]))
    return settings


def place_checkpoints(grid: list[list[str]], count: int = 1):
    height = len(grid)
    width = len(grid[0])
    row = height - 4
    solid = [c for c in range(width // 4, width * 3 // 4)
             if grid[row + 1][c] == "#" and grid[row][c] == grid[row - 1][c] == "."]
    for i in range(count):
        if not solid:
            break
        target = width * (i + 1) / (count + 1)
        col = min(solid, key=lambda c: abs(c - target))
        grid[row][col] = "C"
        solid = [candidate for candidate in solid if abs(col - candidate) >= 6]


def generuj_poziom(
    numer_poziomu: int,
    nazwa: str,
    *,
    width: int = DEFAULT_WIDTH,
    height: int = DEFAULT_HEIGHT,
    bez_tla: bool = False,
) -> dict:
    width = max(MIN_WIDTH, min(MAX_WIDTH, width))
    height = max(MIN_HEIGHT, min(MAX_HEIGHT, height))

    id_poziomu = f"{numer_poziomu:02d}_{slugify(nazwa)}"

    grid = make_empty_grid(width, height)

    paint_ground(grid, make_gaps(width))

    place_platforms(grid, count=random.randint(4, 9))
    place_ladders(grid, count=random.randint(1, 3))
    place_start_and_finish(grid)
    place_checkpoints(grid, count=2 if width >= 96 else 1)
    place_secret_walls(grid, count=random.randint(1, 3))
    enemy_settings = place_enemies(grid, count=random.randint(3, 7))
    place_pickups_and_decor(
        grid,
        pickups=random.randint(6, 14),
        decor=random.randint(3, 8),
    )

    # Konwersja siatki na listę stringów (format edytora)
    rows = ["".join(row) for row in grid]

    theme = {
        "tile": random.choice(TILE_THEMES),
        "bg": "bg_none" if bez_tla else random.choice(BACKGROUND_KEYS),
    }

    document = {
        "format": 1,
        "id": id_poziomu,
        "name": nazwa.strip() or f"Poziom {numer_poziomu}",
        "theme": theme,
        "rows": rows,
        "custom_objects": [],
        "enemy_settings": enemy_settings,
        "editor": {
            "custom_definitions": [],
            "generator": "generator_losowy_poziomow.py",
        },
    }
    return document


def main() -> None:
    print("--- GENERATOR LOSOWYCH POZIOMÓW (kompatybilny z edytorem) ---")
    try:
        nr = int(input("Podaj numer nowego poziomu (np. 23): ").strip())
    except ValueError:
        print("Numer musi być liczbą całkowitą.")
        return

    tytul = input("Podaj nazwę poziomu (np. Złoty Wąwóz): ").strip() or f"Poziom {nr}"
    tryb_tla = input("Czy poziom ma być BEZ TŁA? (t/n): ").strip().lower() == "t"

    # Opcjonalnie szerokość/wysokość (Enter = domyślne)
    w_txt = input(f"Szerokość [{DEFAULT_WIDTH}] (Enter = domyślna): ").strip()
    h_txt = input(f"Wysokość [{DEFAULT_HEIGHT}] (Enter = domyślna): ").strip()
    width = int(w_txt) if w_txt.isdigit() else DEFAULT_WIDTH
    height = int(h_txt) if h_txt.isdigit() else DEFAULT_HEIGHT

    nowy_poziom = generuj_poziom(nr, tytul, width=width, height=height, bez_tla=tryb_tla)

    # Zapis do katalogu custom_levels (jeśli istnieje) lub do bieżącego
    base = Path(__file__).resolve().parent
    custom_dir = base / "custom_levels"
    if custom_dir.is_dir():
        out_path = custom_dir / f"{nowy_poziom['id']}.json"
    else:
        out_path = Path(f"{nowy_poziom['id']}.json")

    base_path = out_path
    suffix = 2
    while out_path.exists():
        out_path = base_path.with_stem(f"{base_path.stem}_{suffix}")
        suffix += 1
    nowy_poziom["id"] = out_path.stem
    write_json(out_path, nowy_poziom)
    print(f"\n[SUKCES] Wygenerowano i zapisano poziom do pliku:\n  {out_path.resolve()}")
    print("Możesz go otworzyć w generatorze poziomów (przycisk OTWÓRZ).")


if __name__ == "__main__":
    main()
