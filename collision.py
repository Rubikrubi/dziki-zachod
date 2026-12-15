"""Broad phase for stationary, axis-aligned world colliders.

The narrow phase remains in the game logic. This index only avoids checking
every tile for each actor and projectile on every frame.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from typing import TypeAlias

import pygame


SolidEntry: TypeAlias = tuple[pygame.Rect, str, object]


def sweep_fraction(start: pygame.Rect, end: pygame.Rect, target: pygame.Rect) -> float | None:
    """Return when a translating hitbox first reaches a target during a step."""
    if start.colliderect(target):
        # Start w nakładaniu liczy się tylko, gdy ruch prowadzi w głąb
        # celu; pocisk wystrzelony w przeciwną stronę nie trafia wroga
        # stojącego za plecami gracza.
        dx = end.x - start.x
        dy = end.y - start.y
        toward = (
            (dx > 0 and target.centerx >= start.centerx)
            or (dx < 0 and target.centerx <= start.centerx)
            or (dy > 0 and target.centery >= start.centery)
            or (dy < 0 and target.centery <= start.centery)
        )
        return 0.0 if toward else None
    entry, exit_ = 0.0, 1.0
    axes = (
        (start.left, start.right, end.x - start.x, target.left, target.right),
        (start.top, start.bottom, end.y - start.y, target.top, target.bottom),
    )
    for low, high, delta, target_low, target_high in axes:
        if not delta:
            if high <= target_low or low >= target_high:
                return None
            continue
        near = (target_low - high) / delta
        far = (target_high - low) / delta
        entry = max(entry, min(near, far))
        exit_ = min(exit_, max(near, far))
        if entry >= exit_:
            return None
    return entry


class StaticCollisionIndex:
    """Index static rectangles in square cells, preserving insertion order."""

    def __init__(self, cell_size: int) -> None:
        if cell_size <= 0:
            raise ValueError("cell_size must be positive")
        self.cell_size = cell_size
        self._cells: dict[tuple[int, int], list[tuple[int, SolidEntry]]] = {}

    def rebuild(self, entries: Sequence[SolidEntry]) -> None:
        """Replace the index after a level change or a destroyed wall."""
        cells: dict[tuple[int, int], list[tuple[int, SolidEntry]]] = defaultdict(list)
        for order, entry in enumerate(entries):
            rect = entry[0]
            if rect.width <= 0 or rect.height <= 0:
                continue
            top_cell = rect.top // self.cell_size
            bottom_cell = (rect.bottom - 1) // self.cell_size
            left_cell = rect.left // self.cell_size
            right_cell = (rect.right - 1) // self.cell_size
            for cy in range(top_cell, bottom_cell + 1):
                for cx in range(left_cell, right_cell + 1):
                    cells[(cx, cy)].append((order, entry))
        self._cells = dict(cells)

    def query(self, area: pygame.Rect, margin: int = 0) -> list[SolidEntry]:
        """Return nearby rectangles in original order for the narrow phase."""
        if margin < 0:
            raise ValueError("margin must be non-negative")
        bounds = area.inflate(margin * 2, margin * 2)
        if bounds.width <= 0 or bounds.height <= 0:
            return []

        matches: dict[int, SolidEntry] = {}
        top_cell = bounds.top // self.cell_size
        bottom_cell = (bounds.bottom - 1) // self.cell_size
        left_cell = bounds.left // self.cell_size
        right_cell = (bounds.right - 1) // self.cell_size
        for cy in range(top_cell, bottom_cell + 1):
            for cx in range(left_cell, right_cell + 1):
                for order, entry in self._cells.get((cx, cy), ()):
                    if order not in matches and bounds.colliderect(entry[0]):
                        matches[order] = entry
        return [matches[order] for order in sorted(matches)]
