"""Odczyt sterowania gracza jest niezależny od urządzenia i od sesji gry."""

import os
from collections import defaultdict
from types import SimpleNamespace
from unittest import mock

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame
import pytest

import main
from player import PAD_CLIMB_DEADZONE, PAD_RUN_DEADZONE, Player, PlayerInput


def idle_game(**overrides):
    state = dict(
        pad_axis_x=0.0, pad_axis_y=0.0, pad_hat_x=0, pad_hat_y=0, pad_jump_held=False,
        jump_pressed=False, space_pressed=False, quick_jump_tap=False,
    )
    state.update(overrides)
    return SimpleNamespace(**state)


def read(game, *held_keys):
    keys = defaultdict(bool, {key: True for key in held_keys})
    with mock.patch.object(pygame.key, "get_pressed", return_value=keys):
        return PlayerInput.read(game)


def test_main_exposes_the_extracted_player():
    assert main.Player is Player


def test_opposite_directions_cancel_out():
    controls = PlayerInput(left=True, right=True)
    assert controls.axis_x == 0
    assert controls.any_direction


def test_up_takes_priority_over_down():
    assert PlayerInput(up=True, down=True).axis_y == -1
    assert PlayerInput(down=True).axis_y == 1
    assert PlayerInput().axis_y == 0


def test_no_input_reads_as_neutral():
    assert read(idle_game()) == PlayerInput()


def test_keyboard_and_pad_map_to_the_same_state():
    from_keys = read(idle_game(), pygame.K_d)
    from_stick = read(idle_game(pad_axis_x=1.0))
    from_hat = read(idle_game(pad_hat_x=1))
    assert from_keys == from_stick == from_hat
    assert from_keys.axis_x == 1


def test_partial_stick_tilt_is_proportional_and_digital_input_takes_priority():
    assert read(idle_game(pad_axis_x=0.62)).move_x == pytest.approx(0.5)
    assert read(idle_game(pad_axis_x=-0.62)).move_x == pytest.approx(-0.5)
    assert read(idle_game(pad_axis_x=-1.0), pygame.K_d).move_x == 1.0


def test_stick_inside_deadzone_is_ignored():
    controls = read(idle_game(pad_axis_x=PAD_RUN_DEADZONE - 0.01, pad_axis_y=-PAD_CLIMB_DEADZONE + 0.01))
    assert not controls.any_direction


def test_up_holds_jump_but_only_space_counts_as_hop():
    climbing = read(idle_game(jump_pressed=True), pygame.K_UP)
    assert climbing.up and climbing.jump_held and climbing.jump_pressed
    assert not climbing.hop_pressed

    hopping = read(idle_game(jump_pressed=True, space_pressed=True), pygame.K_SPACE)
    assert hopping.jump_held and hopping.hop_pressed and not hopping.up


@pytest.mark.parametrize("vertical", [
    {"pad_axis_y": -0.8},
    {"pad_hat_y": 1},
])
def test_pad_up_is_climb_only_and_does_not_extend_jump(vertical):
    climbing = read(idle_game(**vertical))
    assert climbing.up and not climbing.jump_held and not climbing.hop_held
    hopping = read(idle_game(pad_jump_held=True, **vertical))
    assert hopping.up and hopping.jump_held and hopping.hop_held
