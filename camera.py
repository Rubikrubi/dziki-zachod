"""Frame-rate independent camera tracking for the platformer."""

from __future__ import annotations

import math
from dataclasses import dataclass

import pygame


LOOK_AHEAD_SECONDS = 0.34
MAX_LOOK_AHEAD = 92.0
LOOK_AHEAD_RESPONSE = 4.5
VERTICAL_LOOK_RESPONSE = 4.0
CAMERA_RESPONSE = 7.0
VERTICAL_ANCHOR = 0.58
LOOK_UP_PIXELS = -58.0
LOOK_DOWN_PIXELS = 144.0
LOOK_DOWN_DELAY = 0.18
LOOK_DOWN_MAX_SPEED = 36.0

# Vertical comfort window used while the player is airborne. An ordinary hop
# stays inside it, so the horizon does not bob with every jump; the camera only
# starts to follow once the player climbs or drops out of the window.
AIR_WINDOW_UP = 170.0
AIR_WINDOW_DOWN = 40.0
# A long fall pushes the view down so the landing spot is visible in time.
FALL_LOOK_START_SPEED = 420.0
FALL_LOOK_FULL_SPEED = 1000.0
FALL_LOOK_PIXELS = 110.0
FALL_LOOK_RESPONSE = 3.5


def _smooth(current: float, target: float, response: float, dt: float) -> float:
    """Approach a target by the same amount regardless of frame size."""
    alpha = -math.expm1(-response * max(0.0, dt))
    return current + (target - current) * alpha


def _clamp_to_world(value: float, world: float, view: float) -> float:
    return max(0.0, min(float(max(0, world - view)), value))


@dataclass(slots=True)
class Camera:
    """Track a player with look-ahead, vertical peeking and world bounds."""

    x: float = 0.0
    y: float = 0.0
    look_ahead: float = 0.0
    vertical_look: float = 0.0
    fall_look: float = 0.0
    look_down_hold: float = 0.0
    # World-space height the view is centred on. It equals the player's centre
    # on the ground and lags behind inside the comfort window in the air.
    anchor_y: float | None = None

    def snap(
        self,
        player: pygame.Rect,
        world_size: tuple[int, int],
        viewport_size: tuple[int, int],
    ) -> None:
        """Jump straight to the player — for level starts and respawns."""
        view_w, view_h = viewport_size
        world_w, world_h = world_size
        self.look_ahead = 0.0
        self.vertical_look = 0.0
        self.fall_look = 0.0
        self.look_down_hold = 0.0
        self.anchor_y = float(player.centery)
        self.x = _clamp_to_world(player.centerx - view_w * 0.5, world_w, view_w)
        self.y = _clamp_to_world(
            self.anchor_y - view_h * VERTICAL_ANCHOR, world_h, view_h,
        )

    def follow(
        self,
        player: pygame.Rect,
        velocity_x: float,
        world_size: tuple[int, int],
        viewport_size: tuple[int, int],
        dt: float,
        *,
        look_up: bool = False,
        look_down: bool = False,
        grounded: bool | None = None,
        velocity_y: float = 0.0,
    ) -> None:
        """Advance camera tracking by one simulation step.

        ``grounded`` enables the airborne comfort window. Leaving it as
        ``None`` keeps the simple behaviour of always centring on the player.
        """
        view_w, view_h = viewport_size
        world_w, world_h = world_size
        desired_ahead = max(
            -MAX_LOOK_AHEAD,
            min(MAX_LOOK_AHEAD, velocity_x * LOOK_AHEAD_SECONDS),
        )
        self.look_ahead = _smooth(
            self.look_ahead, desired_ahead, LOOK_AHEAD_RESPONSE, dt,
        )
        # Przytrzymanie dołu podczas postoju pozwala ocenić lądowanie.
        # Krótkie naciśnięcie przy schodzeniu przez półkę nie przesuwa kadru.
        if look_down and grounded and abs(velocity_x) <= LOOK_DOWN_MAX_SPEED:
            self.look_down_hold = min(LOOK_DOWN_DELAY, self.look_down_hold + max(0.0, dt))
        else:
            self.look_down_hold = 0.0
        desired_vertical = 0.0
        if look_up:
            desired_vertical = LOOK_UP_PIXELS
        elif self.look_down_hold >= LOOK_DOWN_DELAY:
            desired_vertical = LOOK_DOWN_PIXELS
        self.vertical_look = _smooth(
            self.vertical_look, desired_vertical, VERTICAL_LOOK_RESPONSE, dt,
        )

        focus_y = float(player.centery)
        airborne = grounded is False
        if not airborne or self.anchor_y is None:
            self.anchor_y = focus_y
        elif focus_y < self.anchor_y - AIR_WINDOW_UP:
            self.anchor_y = focus_y + AIR_WINDOW_UP
        elif focus_y > self.anchor_y + AIR_WINDOW_DOWN:
            self.anchor_y = focus_y - AIR_WINDOW_DOWN

        desired_fall = 0.0
        if airborne and velocity_y > FALL_LOOK_START_SPEED:
            span = FALL_LOOK_FULL_SPEED - FALL_LOOK_START_SPEED
            desired_fall = FALL_LOOK_PIXELS * min(
                1.0, (velocity_y - FALL_LOOK_START_SPEED) / span,
            )
        self.fall_look = _smooth(
            self.fall_look, desired_fall, FALL_LOOK_RESPONSE, dt,
        )

        target_x = _clamp_to_world(
            player.centerx - view_w * 0.5 + self.look_ahead, world_w, view_w,
        )
        target_y = _clamp_to_world(
            self.anchor_y - view_h * VERTICAL_ANCHOR
            + self.vertical_look + self.fall_look,
            world_h, view_h,
        )
        self.x = _smooth(self.x, target_x, CAMERA_RESPONSE, dt)
        self.y = _smooth(self.y, target_y, CAMERA_RESPONSE, dt)
