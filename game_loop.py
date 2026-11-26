"""Fixed-step simulation scheduling, independent of the render rate."""

from collections.abc import Iterator


STEP_SECONDS = 1 / 120
MAX_FRAME_SECONDS = 0.1


class FixedStep:
    def __init__(self) -> None:
        self.remainder = 0.0

    def reset(self) -> None:
        self.remainder = 0.0

    def ticks(self, elapsed: float, frame_time: int) -> Iterator[tuple[float, int]]:
        self.remainder += min(MAX_FRAME_SECONDS, max(0.0, elapsed))
        while self.remainder + 1e-9 >= STEP_SECONDS:
            self.remainder = max(0.0, self.remainder - STEP_SECONDS)
            yield STEP_SECONDS, frame_time - round(self.remainder * 1000)
