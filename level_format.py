"""Grid and asset rules shared by the game and both level generators."""

import json
import math
import re
from pathlib import Path


MIN_WIDTH, MAX_WIDTH = 20, 312
MIN_HEIGHT, MAX_HEIGHT = 8, 30
DEFAULT_WIDTH, DEFAULT_HEIGHT = 64, 12
TILE_THEMES = ("sand", "dirt", "stone", "grass")
TILE_CODES = frozenset(".#=-MV!^LsfeiBGJcghadAT?PFCjSbmrKR")


def read_grid(rows):
    if not isinstance(rows, list) or not rows or not all(isinstance(row, str) for row in rows):
        raise ValueError("Pole rows musi zawierać listę wierszy planszy.")
    width, height = len(rows[0]), len(rows)
    if not (MIN_WIDTH <= width <= MAX_WIDTH and MIN_HEIGHT <= height <= MAX_HEIGHT):
        raise ValueError(f"Plansza musi mieć rozmiar {MIN_WIDTH}–{MAX_WIDTH} × {MIN_HEIGHT}–{MAX_HEIGHT} pól.")
    if any(len(row) != width for row in rows):
        raise ValueError("Wiersze planszy mają różną długość.")
    if any(not TILE_CODES.issuperset(row) for row in rows):
        raise ValueError("Plansza zawiera nieznane znaczniki.")
    for code, name in (("P", "START"), ("F", "META")):
        count = sum(row.count(code) for row in rows)
        if count != 1:
            raise ValueError(f"Plansza wymaga jednego znacznika {name}. Znaleziono {count}.")
    if sum(row.count("K") for row in rows) > 1:
        raise ValueError("Plansza może mieć tylko jeden skarbiec.")
    return rows


def asset_path(base: Path, relative_path: str) -> Path:
    if not isinstance(relative_path, str) or not relative_path.strip():
        raise ValueError("Brak ścieżki do własnej grafiki.")
    candidate = (base / relative_path).resolve()
    if base not in candidate.parents or not candidate.is_file():
        raise ValueError(f"Brak grafiki w katalogu gry: {relative_path}.")
    return candidate


def read_theme(theme):
    if not isinstance(theme, dict) or theme.get("tile") not in TILE_THEMES:
        raise ValueError("Nieprawidłowy motyw terenu.")
    if "bg" in theme and not isinstance(theme["bg"], str):
        raise ValueError("Nazwa wbudowanego tła musi być tekstem.")
    if "fog" in theme and type(theme["fog"]) is not bool:
        raise ValueError("Filtr mgły musi mieć wartość true lub false.")
    tint = theme.get("bg_tint")
    if tint is not None and (
        not isinstance(tint, list) or len(tint) != 3
        or any(type(channel) is not int or not 0 <= channel <= 255 for channel in tint)
    ):
        raise ValueError("Filtr tła wymaga trzech wartości RGB od 0 do 255.")
    return theme

ENEMY_CODES = frozenset("sBfeiGJ")
CUSTOM_BASES = {
    "enemy": frozenset(("bandit", "outlaw", "vulture", "scorpion", "indian", "boss")),
    "pickup": frozenset(("coin", "gem", "heart", "ammo", "dynamite", "artifact")),
    "platform": frozenset(("solid", "oneway", "moving_x", "moving_y")),
    "decoration": frozenset(("visual",)),
}

# Inne nazwy typów, które mogły trafić do plików plansz (np. „prospector”
# z krótkiej wersji gry z poszukiwaczem złota zamiast Indianina).
LEGACY_BASES = {"prospector": "indian"}


def normalize_base(base: str) -> str:
    """Zamień dawną nazwę typu obiektu na obecną."""
    return LEGACY_BASES.get(base, base)


def level_number(value, label, minimum, maximum):
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"Nieprawidłowa wartość: {label}.") from exc
    if not math.isfinite(number):
        raise ValueError(f"Nieprawidłowa wartość: {label}.")
    return max(minimum, min(maximum, number))


def level_cell(item):
    if not isinstance(item, dict):
        raise ValueError("Element planszy musi być obiektem JSON.")
    coordinates = []
    for key in ("col", "row"):
        value = item.get(key)
        try:
            index = int(value)
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError("Pozycja elementu musi wskazywać całe pole planszy.") from exc
        if isinstance(value, bool) or isinstance(value, float) and value != index:
            raise ValueError("Pozycja elementu musi wskazywać całe pole planszy.")
        coordinates.append(index)
    return tuple(coordinates)


def level_text(value, label):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Nieprawidłowy tekst: {label}.")
    try:
        value.encode("utf-8")
    except UnicodeError as exc:
        raise ValueError(f"Nieprawidłowe znaki: {label}.") from exc
    return value.strip()


def validate_story(story, rows, occupied):
    """Sprawdź położenie celów, tablic i odblokowywanego przejścia."""
    width, height = len(rows[0]), len(rows)

    def position(item):
        col, row = level_cell(item)
        if not (0 <= col < width and 0 <= row < height):
            raise ValueError("Element fabuły znajduje się poza planszą.")
        return col, row

    if not isinstance(story, dict):
        raise ValueError("Fabuła planszy musi być obiektem JSON.")
    signs, objectives = story.get("signs", []), story.get("objectives")
    if not isinstance(signs, list) or not isinstance(objectives, list) or not objectives:
        raise ValueError("Fabuła wymaga listy tablic i co najmniej jednego celu.")

    notices = []
    for item in signs:
        col, row = position(item)
        notices.append(dict(col=col, row=row,
                            title=level_text(item.get("title"), "tytuł tablicy"),
                            detail=level_text(item.get("detail"), "treść tablicy")))

    goals, used = [], set(occupied)
    for item in objectives:
        col, row = position(item)
        kind = item.get("kind")
        if rows[row][col] != "." or (col, row) in used:
            raise ValueError("Cel fabularny wymaga wolnego pola.")
        if kind not in ("crank", "map", "telegraph", "pennant"):
            raise ValueError("Nieznany rodzaj celu fabularnego.")
        goals.append(dict(col=col, row=row, kind=kind,
                          title=level_text(item.get("title"), "nazwa celu"),
                          detail=level_text(item.get("detail"), "opis celu")))
        used.add((col, row))

    shortcut = story.get("shortcut")
    col, row = position(shortcut)
    end_col, end_row = position(shortcut.get("end"))
    kind = shortcut.get("kind")
    if kind == "bridge" and end_row == row and col <= end_col:
        cells = ((x, row) for x in range(col, end_col + 1))
    elif kind == "lift" and end_col == col and end_row < row:
        cells = ((col, y) for y in range(end_row, row + 1))
    else:
        raise ValueError("Przejście fabularne ma nieprawidłowy kierunek.")
    if any(rows[y][x] in "#=!-MRV^?" or (x, y) in occupied for x, y in cells):
        raise ValueError("Przejście fabularne przecina teren lub własny obiekt.")
    route = dict(kind=kind, col=col, row=row, end=dict(col=end_col, row=end_row),
                 title=level_text(shortcut.get("title"), "nazwa przejścia"),
                 locked=level_text(shortcut.get("locked"), "opis zamkniętego przejścia"),
                 ready=level_text(shortcut.get("ready"), "opis otwartego przejścia"))
    return dict(signs=notices, objectives=goals, shortcut=route,
                completion=level_text(story.get("completion"), "komunikat ukończenia"))


ROUTE_HINT_KINDS = frozenset({
    "ladder", "bonus", "moving_x", "moving_y", "spring", "long_jump", "landing",
})


def valid_route_hint_anchor(rows, col, row):
    return (0 <= row < len(rows) - 1 and 0 <= col < len(rows[row])
            and rows[row][col] == "." and rows[row + 1][col] in "#=R")


def validate_route_hints(raw, rows, occupied):
    """Drogowskaz wymaga wolnego pola nad stabilnym gruntem."""
    if not isinstance(raw, list):
        raise ValueError("Drogowskazy muszą być listą.")
    result, used = [], set(occupied)
    for hint in raw:
        col, row = level_cell(hint)
        kind = hint.get("kind")
        if not isinstance(kind, str) or kind not in ROUTE_HINT_KINDS:
            raise ValueError("Nieznany rodzaj drogowskazu.")
        if not valid_route_hint_anchor(rows, col, row) or (col, row) in used:
            raise ValueError("Drogowskaz wymaga wolnego pola tuż nad gruntem.")
        result.append(dict(col=col, row=row, kind=kind))
        used.add((col, row))
    return result


def validate_level(data, path: Path, base: Path, *, default_id=None) -> dict:
    """Validate and normalize the fields consumed by both the editor and the game."""
    if not isinstance(data, dict):
        raise ValueError("Poziom musi być obiektem JSON.")
    name = level_text(data.get("name", path.stem), "nazwa poziomu")
    identifier = data.get("id") or default_id or path.stem
    if not isinstance(identifier, (str, int)):
        raise ValueError("Nieprawidłowy identyfikator poziomu.")
    identifier = level_text(str(identifier), "identyfikator poziomu").lower()
    rows = read_grid(data.get("rows"))
    theme = read_theme(data.get("theme"))
    if "bg_file" in theme:
        asset_path(base, theme["bg_file"])

    raw_objects = data.get("custom_objects", [])
    raw_settings = data.get("enemy_settings", [])
    if not isinstance(raw_objects, list) or not isinstance(raw_settings, list):
        raise ValueError("Obiekty i ustawienia przeciwników muszą być listami.")
    width, height = len(rows[0]), len(rows)
    objects = []
    occupied = set()
    enemy_cells = {(col, row) for row, line in enumerate(rows) for col, value in enumerate(line) if value in ENEMY_CODES}
    for item in raw_objects:
        col, row = level_cell(item)
        if not (0 <= row < height and 0 <= col < width) or rows[row][col] != "." or (col, row) in occupied:
            raise ValueError("Własny obiekt zajmuje niedostępne pole planszy.")
        category = item.get("category")
        behavior = item.get("base", "visual" if category == "decoration" else "")
        if isinstance(behavior, str):
            behavior = normalize_base(behavior)
        if not isinstance(category, str) or not isinstance(behavior, str) or behavior not in CUSTOM_BASES.get(category, ()):
            raise ValueError("Nieprawidłowa mechanika własnego obiektu.")
        asset_path(base, item.get("sprite"))
        scale = level_number(item.get("scale", 1), "skala grafiki", 0.03, 4.0)
        title = level_text(str(item.get("name", behavior)), "nazwa obiektu")
        entry = dict(item, col=col, row=row, scale=scale, base=behavior, name=title)
        if category == "enemy":
            enemy_cells.add((col, row))
            if "speed" in item:
                entry["speed"] = level_number(item["speed"], "szybkość przeciwnika", 0.10, 4.0)
        occupied.add((col, row))
        objects.append(entry)

    speeds = {}
    for setting in raw_settings:
        col, row = level_cell(setting)
        speed = level_number(setting.get("speed", 1), "szybkość przeciwnika", 0.10, 4.0)
        if (col, row) in enemy_cells:
            speeds[col, row] = speed
    settings = [{"col": col, "row": row, "speed": speed} for (col, row), speed in speeds.items()]
    level = dict(data, id=identifier, name=name,
                 rows=rows, theme=theme, custom_objects=objects, enemy_settings=settings)
    if "route_hints" in data:
        level["route_hints"] = validate_route_hints(data["route_hints"], rows, occupied)
    if "story" in data:
        level["story"] = validate_story(data["story"], rows, occupied)
    return level


def read_level(path: Path, base: Path, *, default_id=None) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except RecursionError as exc:
        raise ValueError("Plik planszy zawiera zbyt głęboko zagnieżdżone dane.") from exc
    return validate_level(data, path, base, default_id=default_id)


def slugify(text: str) -> str:
    """Nazwa poziomu jako bezpieczny identyfikator (bez polskich znaków)."""
    table = str.maketrans("ąćęłńóśźżĄĆĘŁŃÓŚŹŻ", "acelnoszzACELNOSZZ")
    slug = re.sub(r"[^a-z0-9]+", "_", text.translate(table).lower()).strip("_")
    return slug or "nowy_poziom"
