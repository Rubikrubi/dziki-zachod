# -*- coding: utf-8 -*-
"""Odczyt i zapis pliku save.json w formacie SaveFormat."""

from __future__ import annotations

import web

from levels import LEVELS
from save_data import SaveFormat, SaveLoad
from tuning import MAX_AMMO, MAX_HEARTS, START_AMMO, UPGRADE_DEFS
from config import SAVE_FILE


SAVE_FORMAT = SaveFormat(
    (f"custom:{level['id']}" if "_custom" in level else f"campaign:{index + 1}"
     for index, level in enumerate(LEVELS)),
    UPGRADE_DEFS,
    start_ammo=START_AMMO,
    max_ammo=MAX_AMMO + 9,
    max_hearts=MAX_HEARTS,
)
sanitize_upgrades = SAVE_FORMAT.sanitize_upgrades
sanitize_checkpoint = SAVE_FORMAT.sanitize_checkpoint


def load_save_result() -> SaveLoad:
    web.restore_save(SAVE_FILE)
    return SAVE_FORMAT.load_result(SAVE_FILE)


def load_save() -> dict:
    return load_save_result().data


def write_save(data: dict, *, baseline: dict | None = None) -> bool:
    saved = SAVE_FORMAT.write(SAVE_FILE, data, baseline=baseline)
    if saved:
        web.persist_save(SAVE_FILE)
    return saved
