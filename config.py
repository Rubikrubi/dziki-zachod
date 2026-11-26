# -*- coding: utf-8 -*-
"""Podstawowa konfiguracja: rozmiar ekranu, FPS i ścieżki plików gry."""

from __future__ import annotations

from pathlib import Path


WIDTH, HEIGHT = 1280, 720
FPS = 60
BASE = Path(__file__).resolve().parent
ASSET_DIR = BASE / "assets"
SAVE_FILE = BASE / "save.json"
