"""Drobne funkcje liczbowe współdzielone przez logikę i rysowanie."""

import math


def clamp(v, lo, hi):
    """Ogranicz wartość do przedziału [lo, hi]."""
    return max(lo, min(hi, v))


def approach(value: float, target: float, amount: float) -> float:
    """Przesuń wartość w stronę celu o co najwyżej `amount`, bez przestrzelenia."""
    if value < target:
        return min(value + amount, target)
    if value > target:
        return max(value - amount, target)
    return value


def heartbeat(now_ms: int, period_ms: int = 1050) -> float:
    """Puls „łup-łup” w zakresie 0..1: dwa krótkie uderzenia na okres."""
    t = (now_ms % period_ms) / period_ms

    def beat(at: float) -> float:
        return max(0.0, 1.0 - abs(t - at) / 0.085) ** 2

    return max(beat(0.10), 0.65 * beat(0.31))


def distance(a, b) -> float:
    """Odległość euklidesowa między dwoma punktami (x, y)."""
    return math.hypot(a[0] - b[0], a[1] - b[1])


def shade(color, factor: float) -> tuple:
    """Rozjaśnij (>1) lub przyciemnij (<1) kolor RGB, przycinając kanały do 0..255."""
    return tuple(max(0, min(255, int(c * factor))) for c in color)
