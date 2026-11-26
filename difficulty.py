"""Gameplay rules for the three selectable difficulty levels."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Difficulty:
    label: str
    summary: str
    hearts: int
    start_ammo: int
    ammo_pickup: int
    hurt_invuln_ms: int
    enemy_speed: float
    enemy_recovery: float
    bandit_warning_ms: int
    boss_warning_offset_ms: int = 0
    checkpoint_heals: bool = False
    bandit_followup_ms: int = 0


DIFFICULTIES = {
    "easy": Difficulty(
        "Łatwy", "4 serca, leczenie przy checkpointach i wolniejsi wrogowie.",
        hearts=4, start_ammo=8, ammo_pickup=6, hurt_invuln_ms=1900,
        enemy_speed=0.78, enemy_recovery=1.30, bandit_warning_ms=520,
        boss_warning_offset_ms=130, checkpoint_heals=True,
    ),
    "normal": Difficulty(
        "Normalny", "3 serca, standardowe zapasy i pojedyncze strzały bandytów.",
        hearts=3, start_ammo=6, ammo_pickup=4, hurt_invuln_ms=1500,
        enemy_speed=1.0, enemy_recovery=1.0, bandit_warning_ms=360,
    ),
    "hard": Difficulty(
        "Trudny", "2 serca, mniej amunicji, bandyci strzelają seriami.",
        hearts=2, start_ammo=4, ammo_pickup=2, hurt_invuln_ms=1050,
        enemy_speed=1.18, enemy_recovery=0.78, bandit_warning_ms=280,
        boss_warning_offset_ms=-120, bandit_followup_ms=280,
    ),
}


def normalize_difficulty(value: object) -> str:
    return value if isinstance(value, str) and value in DIFFICULTIES else "normal"
