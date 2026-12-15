"""Validation, recovery and atomic updates for campaign progress."""

import hashlib
import json
import logging
import math
import os
import sys
import tempfile
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from difficulty import normalize_difficulty


LOGGER = logging.getLogger(__name__)
LEVEL_RECORDS = ("medals", "completion", "best_times")
CAMPAIGN_FIELDS = ("continue", "checkpoint")
SETTINGS = ("skin", "muted", "volume", "fullscreen", "reduced_shake", "tutorials", "difficulty")
MEDAL_RANK = {"bronze": 1, "silver": 2, "gold": 3}
MAX_COUNTER = 2**31 - 1
# Prawidłowy zapis to kilkadziesiąt KB; limit chroni start gry przed
# uszkodzonym/złośliwym plikiem z milionami wpisów.
MAX_SAVE_BYTES = 4 * 1024 * 1024
MAX_CHECKPOINT_ENTRIES = 10_000
MAX_TIPS_SEEN = 512


class SaveConflict(RuntimeError):
    """The campaign changed on disk since this session loaded it."""


@dataclass(frozen=True)
class SaveLoad:
    data: dict
    notice: str = ""


def atomic_write(path: Path, contents: bytes) -> None:
    """Replace a file only after its complete new contents reach disk."""
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(
            dir=path.parent, prefix=f".{path.stem}.", suffix=".tmp", delete=False,
        ) as stream:
            temporary = Path(stream.name)
            stream.write(contents)
            stream.flush()
            os.fsync(stream.fileno())
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def write_json(path: Path, data: dict) -> bytes:
    document = json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False)
    contents = (document + "\n").encode("utf-8")
    atomic_write(path, contents)
    return contents


@contextmanager
def save_lock(path: Path):
    """Serialize updates across game processes, releasing the lock on exit or crash."""
    lock_path = path.with_name(path.name + ".lock")
    with lock_path.open("a+b") as stream:
        stream.seek(0)
        if sys.platform == "emscripten":
            yield  # przeglądarka: jedna sesja, brak blokad plików
        elif os.name == "nt":
            import msvcrt

            msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            yield
        else:
            import fcntl

            fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            yield


def number(value, default=0, minimum=0, maximum=MAX_COUNTER):
    try:
        return max(minimum, min(maximum, int(value)))
    except (TypeError, ValueError, OverflowError):
        return default


def finite(value):
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return result if math.isfinite(result) else None


def switch(value, default=False):
    if isinstance(value, bool):
        return value
    if type(value) is int and value in (0, 1):
        return bool(value)
    if isinstance(value, str):
        value = value.strip().casefold()
        if value in ("true", "false", "0", "1"):
            return value in ("true", "1")
    return default


def valid_text(value) -> bool:
    if not isinstance(value, str) or not value:
        return False
    return not any(0xD800 <= ord(character) <= 0xDFFF for character in value)


def backup_path(path: Path) -> Path:
    return path.with_name(path.name + ".bak")


def read_document(path: Path) -> tuple[bytes | None, dict | None]:
    """Keep the original bytes available for recovery if a document is invalid."""
    try:
        if path.stat().st_size > MAX_SAVE_BYTES:
            # Za duży dokument traktujemy jak uszkodzony: wczytanie sięgnie
            # po kopię zapasową zamiast parsować megabajty śmieci.
            return b"", None
        raw = path.read_bytes()
    except FileNotFoundError:
        return None, None
    try:
        data = json.loads(raw.decode("utf-8-sig"))
    except (ValueError, RecursionError):
        return raw, None
    return raw, data if isinstance(data, dict) else None


class SaveFormat:
    def __init__(self, level_keys, upgrade_keys, *, start_ammo, max_ammo, max_hearts):
        self.level_keys = tuple(level_keys)
        self.upgrade_keys = tuple(upgrade_keys)
        self.start_ammo = start_ammo
        self.max_ammo = max_ammo
        self.max_hearts = max_hearts
        self.record_indices = {str(index) for index in range(len(self.level_keys))}

    def remap_levels(self, data: dict) -> dict:
        previous = data.get("level_order")
        if not isinstance(previous, list):
            return data
        current_indices = {key: index for index, key in enumerate(self.level_keys)}
        remap = {
            str(index): current_indices[key]
            for index, key in enumerate(previous)
            if isinstance(key, str) and key in current_indices
        }
        migrated = data.copy()
        for name in LEVEL_RECORDS:
            records = data.get(name)
            if isinstance(records, dict):
                migrated[name] = {str(remap[key]): value for key, value in records.items() if key in remap}
        for name in CAMPAIGN_FIELDS:
            saved = data.get(name)
            if isinstance(saved, dict):
                old_level = saved.get("level")
                index = remap.get(str(old_level)) if isinstance(old_level, (str, int)) else None
                migrated[name] = dict(saved, level=index) if index is not None else None
        return migrated

    def merge(self, baseline: dict, local: dict, latest: dict) -> dict:
        """Apply local changes while preserving unrelated writes from other sessions."""
        old_campaign = tuple(baseline.get(key) for key in CAMPAIGN_FIELDS)
        local_campaign = tuple(local.get(key) for key in CAMPAIGN_FIELDS)
        disk_campaign = tuple(latest.get(key) for key in CAMPAIGN_FIELDS)
        changed_campaign = local_campaign != old_campaign
        if changed_campaign and disk_campaign not in (old_campaign, local_campaign):
            raise SaveConflict("Postęp kampanii został już zmieniony przez inną sesję.")

        merged = latest.copy()
        if changed_campaign:
            merged.update(zip(CAMPAIGN_FIELDS, local_campaign))
        for key in SETTINGS:
            if local.get(key) != baseline.get(key):
                merged[key] = local[key]
        merged["highscore"] = max(local["highscore"], latest["highscore"])
        merged["tips_seen"] = sorted(set(local["tips_seen"]) | set(latest["tips_seen"]))
        for name in LEVEL_RECORDS:
            records = latest[name].copy()
            for key, value in local[name].items():
                previous = records.get(key)
                if previous is None:
                    records[key] = value
                elif name == "medals":
                    records[key] = max(previous, value, key=MEDAL_RANK.get)
                elif name == "best_times":
                    records[key] = min(previous, value)
                else:
                    records[key] = max(previous, value)
            merged[name] = records
        return merged

    def write(self, path: Path, data: dict, *, baseline: dict | None = None) -> bool:
        try:
            with save_lock(path):
                raw, current = read_document(path)
                previous = current
                if current is None:
                    _, previous = read_document(backup_path(path))
                if baseline is not None:
                    data = self.merge(self.clean(baseline), self.clean(data), self.clean(previous or {}))
                else:
                    # Sanitizacja także bez baseline — zapis na dysku ma
                    # zawsze ten sam, zwalidowany kształt co po wczytaniu.
                    data = self.clean(data)
                payload = dict(data, level_order=self.level_keys)
                if current is not None:
                    atomic_write(backup_path(path), raw)
                elif raw:
                    checksum = hashlib.sha256(raw).hexdigest()[:12]
                    damaged = path.with_name(f"{path.name}.{checksum}.damaged")
                    if not damaged.exists():
                        atomic_write(damaged, raw)
                write_json(path, payload)
        except (OSError, TypeError, ValueError, RecursionError) as exc:
            LOGGER.warning("Nie udało się zapisać postępów w %s: %s", path, exc)
            return False
        return True

    def sanitize_upgrades(self, raw) -> dict[str, int]:
        if not isinstance(raw, dict):
            return {}
        return {key: number(raw.get(key), maximum=3) for key in self.upgrade_keys}

    def inventory(self, raw) -> dict:
        return {
            "score": number(raw.get("score")),
            "hearts": number(raw.get("hearts"), 3, 1, self.max_hearts),
            "ammo": number(raw.get("ammo"), self.start_ammo, maximum=self.max_ammo),
            "dynamites": number(raw.get("dynamites")),
            "dumdum": number(raw.get("dumdum")),
            "upgrades": self.sanitize_upgrades(raw.get("upgrades")) or self.sanitize_upgrades({}),
        }

    def sanitize_checkpoint(self, raw) -> dict | None:
        if not isinstance(raw, dict):
            return None
        level = number(raw.get("level"), -1, -1)
        x, bottom = finite(raw.get("x")), finite(raw.get("bottom"))
        if not 0 <= level < len(self.level_keys) or x is None or bottom is None:
            return None
        cleaned = {
            "level": level, "x": x, "bottom": bottom, **self.inventory(raw),
            "damage_taken": raw.get("damage_taken") is True,
        }
        for key in ("coins", "collectibles", "elapsed_ms", "shield_charges", "star_ms", "layout_version"):
            if key in raw:
                cleaned[key] = number(raw[key], maximum=3 if key == "shield_charges" else MAX_COUNTER)

        # Match positions to the current world when resuming. Keep fields
        # absent in older files absent so their collection count is retained.
        for field, y_key in (
            ("collected_pickups", "y"), ("coin_boxes", "y"),
            ("opened_chests", "bottom"), ("purchased_shops", "bottom"),
            ("defeated_enemies", "y"), ("destroyed_walls", "y"),
        ):
            entries = raw.get(field)
            if not isinstance(entries, list):
                continue
            objects = []
            for item in entries[:MAX_CHECKPOINT_ENTRIES]:
                if not isinstance(item, dict):
                    continue
                ox, oy = finite(item.get("x")), finite(item.get(y_key))
                if ox is None or oy is None:
                    continue
                point = {"x": ox, y_key: oy}
                if field in ("collected_pickups", "defeated_enemies"):
                    kind = item.get("kind")
                    if not valid_text(kind):
                        continue
                    if field == "collected_pickups" and kind not in {"coin", "gem", "heart", "ammo", "dynamite", "artifact", "story"}:
                        continue
                    point["kind"] = kind
                if field == "coin_boxes":
                    point["coins"] = number(item.get("coins"), maximum=3)
                objects.append(point)
            cleaned[field] = objects
        return cleaned

    def clean(self, data: dict) -> dict:
        data = self.remap_levels(data)
        volume = finite(data.get("volume"))
        progress = None
        raw_progress = data.get("continue")
        if isinstance(raw_progress, dict):
            # Poziom 0 jest poprawny: po zmianie kolejności plansz zapisany postęp
            # może trafić na pierwszą pozycję i nie wolno go wtedy skasować.
            index = number(raw_progress.get("level"), -1, -1)
            if 0 <= index < len(self.level_keys):
                progress = {"level": index, **self.inventory(raw_progress)}
        checkpoint = self.sanitize_checkpoint(data.get("checkpoint"))
        if progress and checkpoint and checkpoint["level"] != progress["level"]:
            checkpoint = None
        records = {key: {} for key in LEVEL_RECORDS}
        for name, cleaned in records.items():
            raw = data.get(name)
            if not isinstance(raw, dict):
                continue
            for key, value in raw.items():
                if key not in self.record_indices:
                    continue
                if name == "medals":
                    if isinstance(value, str) and value in MEDAL_RANK:
                        cleaned[key] = value
                elif name == "completion":
                    completion = number(value, -1, maximum=100)
                    if completion >= 0:
                        cleaned[key] = completion
                else:
                    elapsed = number(value)
                    if elapsed:
                        cleaned[key] = elapsed
        tips = data.get("tips_seen")
        return {
            "highscore": number(data.get("highscore")),
            "skin": data.get("skin") if data.get("skin") in ("A", "B") else "A",
            "muted": switch(data.get("muted")),
            "volume": 0.8 if volume is None else max(0, min(1, volume)),
            "fullscreen": switch(data.get("fullscreen")),
            "reduced_shake": switch(data.get("reduced_shake")),
            "tutorials": switch(data.get("tutorials"), True),
            "difficulty": normalize_difficulty(data.get("difficulty")),
            "continue": progress,
            "checkpoint": checkpoint,
            "tips_seen": sorted({value for value in tips[:MAX_TIPS_SEEN * 4] if valid_text(value)})[:MAX_TIPS_SEEN] if isinstance(tips, list) else [],
            **records,
        }

    def load_result(self, path: Path) -> SaveLoad:
        raw = None
        read_error = False
        try:
            raw, document = read_document(path)
            if document:
                # Pusty {} (np. po przycięciu pliku) nie jest prawidłowym
                # zapisem gry — sięgamy wtedy po kopię zapasową poniżej.
                return SaveLoad(self.clean(document))
        except OSError as exc:
            read_error = True
            LOGGER.warning("Nie udało się odczytać zapisu %s: %s", path, exc)
        try:
            _, backup = read_document(backup_path(path))
            if backup is not None:
                return SaveLoad(self.clean(backup), "Wczytano poprzedni zapis z kopii zapasowej.")
        except OSError as exc:
            LOGGER.warning("Nie udało się odczytać kopii zapisu %s: %s", path, exc)
        if raw is not None or read_error:
            return SaveLoad(self.clean({}), "Zapis jest niedostępny. Wczytano ustawienia domyślne.")
        return SaveLoad(self.clean({}))

    def load(self, path: Path) -> dict:
        return self.load_result(path).data

