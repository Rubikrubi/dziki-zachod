"""Drabiny 33–60: inwentarz oraz odtworzenie wspinaczki do celu.

Sceny lokalne zaczynają się przez zwykły odczyt punktu odrodzenia na
stabilnym podłożu; później gracz porusza się wyłącznie wejściami pada.
Pełna trasa i wcześniejsze odnogi mają osobne przejścia od startu.
"""

import re
import random

import pygame
import pytest

from app import App
from game_loop import STEP_SECONDS as STEP
from game_session import GameSession
from levels import LEVELS, TILE
from night_run import axis_to


# Kolumna i wierzch drabiny, nagroda/podest (kol., rząd, typ).
# Po prawej od niecki jest bezpieczny punkt startowy lokalnej próby.
RAVINES = {
    33: (219, 7, (220.5, 11), (217, 6, 'T')),
    34: (219, 7, (220.5, 12), (221, 6, 'T')),
    35: (232, 10, (230.5, 14), (229, 9, 'h')),
    36: (220, 9, (221.5, 14), (218, 8, 'T')),
    37: (220, 5, (221.5, 9), (222, 4, 'T')),
    38: (218, 11, (219.5, 16), (220, 10, 'T')),
    39: (252, 10, (254.5, 14), (250, 9, 'T')),
    40: (218, 9, (219.5, 14), (220, 8, 'T')),
    41: (218, 5, (219.5, 9), (220, 4, 'T')),
    42: (219, 9, (220.5, 13), (217, 8, 'T')),
    43: (219, 11, (220.5, 15), (221, 10, 'T')),
    44: (220, 9, (222.5, 15), (222, 8, 'T')),
    45: (218, 5, (219.5, 10), (216, 4, 'T')),
    46: (220, 9, (221.5, 13), (222, 8, 'T')),
    47: (217, 8, (218.5, 12), (219, 7, 'T')),
    48: (236, 9, (238.5, 13), (234, 8, 'T')),
    49: (218, 9, (219.5, 13), (220, 8, 'T')),
    50: (220, 6, (222.5, 10), (222, 5, 'T')),
    51: (218, 6, (219.5, 10), (216, 5, 'T')),
    52: (218, 7, (219.5, 12), (220, 6, 'T')),
    53: (232, 9, (234.5, 13), (234, 8, 'T')),
    54: (220, 9, (221.5, 13), (218, 8, 'T')),
    55: (220, 6, (221.5, 10), (222, 5, 'T')),
    56: (220, 8, (221.5, 13), (222, 7, 'T')),
    57: (220, 12, (217.5, 16), (218, 11, 'T')),
    58: (220, 8, (222.5, 12), (222, 7, 'T')),
    59: (218, 5, (219.5, 9), (220, 4, 'T')),
    60: (220, 8, (223.5, 12), (222, 8, 'landing')),
}

# Krótsze górne drabiny. Klatka na najwyższej półce nie zastępuje testu
# następnej odnogi (np. diament nad półką 238 na 33).
DECKS = [
    (33, 238, 6, 9, 237, 6, "landing"),
    (34, 203, 8, 11, 204, 7, "T"),
    (36, 174, 8, 11, 178, 8, "A"),
    (37, 237, 6, 9, 238, 5, "T"),
    (38, 254, 11, 14, 254, 10, "d"),
    (39, 190, 10, 13, 191, 9, "c"),
    (41, 190, 6, 9, 191, 5, "T"),
    (42, 238, 8, 11, 239, 7, "T"),
    (44, 255, 10, 13, 259, 10, "g"),
    (47, 239, 7, 10, 243, 7, "g"),
    (48, 240, 9, 12, 241, 9, "landing"),
    (50, 189, 8, 11, 194, 8, "g"),
    (51, 221, 6, 9, 219, 6, "landing"),
    (53, 256, 8, 11, 257, 7, "T"),
    (54, 270, 8, 11, 271, 7, "T"),
    (56, 238, 8, 11, 243, 8, "A"),
    (58, 270, 6, 9, 271, 5, "T"),
]
# Wcześniejsze użyteczne odnogi, zweryfikowane od startu w testach
# test_adventure_* i odtworzeniach normalnych wejść.
SIDE_ROUTES = {
    33: [85], 34: [85], 35: [72], 36: [84], 37: [84], 38: [86], 39: [52],
    41: [26], 44: [64], 45: [175], 46: [84], 47: [87], 48: [68], 49: [86],
    50: [84], 51: [86], 52: [86], 53: [72, 81], 54: [84], 55: [19],
    56: [84], 57: [84], 59: [175],
}
# Nowy tunel nad dolną groblą (potwierdzony od startu w test_styles_54_60).
THROUGH_LADDERS = {57: [178]}
REMOVED = {40: 86, 41: 86, 42: 85, 43: 85, 44: 84, 45: 86,
           55: 84, 58: 84, 59: 86, 60: 84}


@pytest.fixture(scope="module")
def ladder_app():
    app = App()
    app.save.update(difficulty="normal", tutorials=False)
    yield app
    pygame.quit()


@pytest.fixture(autouse=True)
def stable_random():
    state = random.getstate()
    yield
    random.setstate(state)


@pytest.mark.parametrize("number", range(33, 61))
def test_every_ladder_has_an_inventoried_destination_and_no_old_drain(number):
    level = LEVELS[number - 1]
    rows = level["rows"]
    columns = ["".join(col) for col in zip(*rows)]
    all_ladders = [x for x, column in enumerate(columns) for _ in re.finditer(r"L+", column)]
    main = level["night"]["upper_ladder"]
    ravine_x = RAVINES[number][0]
    expected = [main, ravine_x] + SIDE_ROUTES.get(number, []) + THROUGH_LADDERS.get(number, [])
    expected += [x for n, x, *_ in DECKS if n == number]
    assert sorted(all_ladders) == sorted(expected)
    assert rows[20][ravine_x] == "#" and [
        x for x, ch in enumerate(rows[20]) if x >= main and ch == "L"
    ] == sorted([main, *THROUGH_LADDERS.get(number, [])])
    if number in REMOVED:
        assert REMOVED[number] not in all_ladders

    # Najniższy szczebel nie sięga pod dolny brzeg przepaści.
    span = next(g for g in level["night"]["crossings"] if g[0] <= ravine_x < g[1])
    assert columns[ravine_x].rfind("L") < max(span[2:4])


def replay_to_destination(app, number, x, top, start, prize):
    app.test_level = number - 1
    random.seed(4213 + number)
    data = LEVELS[number - 1]
    pos = tuple(v * TILE for v in start)
    assert GameSession(app, number - 1).world.checkpoint_position(*pos) == pos
    game = GameSession(app, number - 1, checkpoint={
        "level": number - 1, "x": pos[0], "bottom": pos[1],
        "layout_version": data["layout_version"],
    })
    player = game.player
    assert player.rect.midbottom == pos
    tx, ty, kind = prize
    goal = (tx + 0.5) * TILE
    ladder_center = (x + 0.5) * TILE

    def pickup(col, row):
        return next((it for it in game.world.pickups
                     if int(it.x) // TILE == col and int(it.y) // TILE == row), None)

    item = pickup(tx, ty)
    chest = next((it for it in game.world.chests
                  if int(it.x) // TILE == tx and int(it.bottom) // TILE == ty), None)
    if kind == "T":
        assert chest is not None
    elif kind != "landing":
        assert item is not None
    stage = "approach"
    climbing_seen = False
    for frame in range(1, 900):
        game.reset_frame_inputs()
        game.pad_jump_held = stage in ("hop", "ridge")
        game.pad_hat_y = 0
        px, py = player.rect.midbottom

        if stage in ("approach", "climb"):
            game.pad_hat_y = 1
            game.pad_axis_x = axis_to(ladder_center - px)
            if player.on_ladder:
                climbing_seen = True
                stage = "climb"
                if py <= top * TILE + 24:
                    stage = "hop"
                    game.pad_hat_y = 0
                    game.pad_axis_x = axis_to(goal - px)
                    game.jump_pressed = game.space_pressed = game.pad_jump_held = True
            elif number == 57 and stage == "approach" and frame == 13 and player.grounded:
                # Podejście skokiem od lewego brzegu do szerszej niecki.
                game.pad_hat_y = 0
                game.jump_pressed = game.space_pressed = game.pad_jump_held = True
        else:
            game.pad_axis_x = axis_to(goal - px)
            if (number == 60 and stage == "hop" and player.grounded
                    and abs(py - (8 * TILE - 16)) <= 3 and abs(px - goal) < 35):
                # Pierwszy podest nie kończy trasy. Normalny skok prowadzi na
                # wyższy pomost przy wiatraku, gdzie czeka moneta.
                stage = "ridge"
                goal, item = 228.5 * TILE, pickup(228, 5)
                assert item is not None
                game.jump_pressed = game.space_pressed = game.pad_jump_held = True

        game.update(STEP, game.scene_started_at + round(frame * STEP * 1000))
        assert not game.dead
        on_shelf = (kind == "landing" and number != 60 and player.grounded
                    and abs(player.rect.bottom - (ty * TILE - 16)) <= 3
                    and abs(player.rect.centerx - goal) < 35)
        if stage in ("hop", "ridge") and (on_shelf or chest is not None and chest.opened
                                         or item is not None and not item.active):
            assert climbing_seen
            return
    pytest.fail(f"Drabina {x}, cel ({tx}, {ty}) nieosiągnięty; {stage}, {player.rect.midbottom}")


@pytest.mark.parametrize("number", RAVINES)
def test_ravine_ladder_leads_to_usable_destination(ladder_app, number):
    x, top, start, prize = RAVINES[number]
    replay_to_destination(ladder_app, number, x, top, start, prize)


@pytest.mark.parametrize("number,x,top,last,tx,ty,kind", DECKS)
def test_short_ladder_leads_to_treasure_or_next_ledge(ladder_app, number, x, top, last, tx, ty, kind):
    replay_to_destination(ladder_app, number, x, top, (x + 0.5, last + 1), (tx, ty, kind))
