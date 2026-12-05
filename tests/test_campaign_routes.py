"""Check that the authored campaign has a route through the real player physics."""

import pygame
import pytest

import route_lab
from app import App
from game_session import GameSession
from level_format import read_grid
from levels import LEVELS, TILE
from save_io import sanitize_checkpoint
from tuning import BANK_VAULT_COINS, BANK_VAULT_SCORE


# Dotychczasowe mapy pozostają w analizie grafowej. Dwukierunkowe plansze
# nocne sprawdza osobny test, odtwarzając pełną trasę z włączoną walką;
# heurystyka grafu zakłada ruch w stronę mety, a tu najpierw trzeba się oddalić.
CAMPAIGN = [(index, level) for index, level in enumerate(LEVELS)
            if level.get("layout_version") and not level.get("night")]


@pytest.fixture(scope="module")
def campaign_app():
    app = App()
    app.save.update(difficulty="hard", tutorials=False)
    yield app
    pygame.quit()


@pytest.mark.parametrize("index,level", CAMPAIGN, ids=[level["name"] for _, level in CAMPAIGN])
def test_campaign_finish_is_reachable(campaign_app, index, level):
    read_grid(level["rows"])
    app = campaign_app
    app.test_level = index
    game = GameSession(app, index)
    world = game.world

    for x, bottom in (world.spawn, world.flag, *((cp.x, cp.bottom) for cp in world.checkpoints)):
        assert world.checkpoint_position(x, bottom) == (x, bottom)
    for enemy in world.enemies:
        if enemy.type != "vulture":
            assert not world.solid_near(enemy.rect)
            assert world.solid_near(enemy.rect.move(0, 3))
    if game.boss_alive():
        boss = next(enemy for enemy in world.enemies if enemy.type == "boss")
        assert any(world.spawn.x < shop.x < boss.rect.left for shop in world.shops)

    # The planner searches with the real player physics (jumps, ledges, ladders,
    # springs, moving platforms). Its input log is then replayed in a full game
    # session with combat switched off: the flag must be reached without damage.
    report = route_lab.Lab(app, index).explore(stop_at_goal=True)
    assert report.goal_log, "Planer nie znalazł trasy do mety"
    played, _ = route_lab.replay(app, index, report.goal_log)
    assert played.level_done, f"Nieosiągnięta meta, pozycja {played.player.rect.midbottom}"
    assert played.hearts == played.max_hearts, "Trasa kosztuje serce"
    if world.vault is not None:
        assert not played.world.bank_alarm, "Główna trasa powinna omijać skarbiec"
        assert max(played.world.checkpoints, key=lambda cp: cp.x).active


def test_bank_route_can_take_the_vault_then_escape(campaign_app):
    index = 5
    approach = route_lab.Lab(campaign_app, index)
    vault = approach.world.vault
    # Cel za skrzynią wymaga przejścia przez pole łupu, a nie tylko zbliżenia się.
    approach.world.flag = (vault.x + 1.5 * TILE, vault.bottom + 2)
    to_vault = approach.explore(stop_at_goal=True)
    assert to_vault.goal_log, "Skarbiec jest niedostępny od startu"

    escape = route_lab.Lab(campaign_app, index)
    for command in to_vault.goal_log:
        escape.step(command)
    to_finish = escape.explore(stop_at_goal=True)
    assert to_finish.goal_log, "Po zejściu do skarbca nie da się dotrzeć do mety"

    played, _ = route_lab.replay(campaign_app, index, to_vault.goal_log + to_finish.goal_log)
    assert played.level_done and played.world.bank_alarm
    assert played.hearts == played.max_hearts
    assert max(played.world.checkpoints, key=lambda cp: cp.x).active


def test_bank_alarm_and_reward_survive_the_rooftop_checkpoint(campaign_app):
    index = 5
    campaign_app.test_level = index
    game = GameSession(campaign_app, index)
    assert not game.world.bank_alarm
    guards = [enemy for enemy in game.world.enemies if enemy.bank_guard]
    assert len(guards) == 2
    game.open_chest(game.world.vault)
    game.open_chest(game.world.vault)
    assert game.world.bank_alarm
    assert (game.score, game.coin_count, game.collectibles_collected) == (BANK_VAULT_SCORE, BANK_VAULT_COINS, 1)

    rooftop = max(game.world.checkpoints, key=lambda cp: cp.x)
    game.activate_checkpoint(rooftop)
    checkpoint = sanitize_checkpoint(dict(game.world_progress_snapshot(), level=index,
                                          x=rooftop.x, bottom=rooftop.bottom,
                                          score=game.score, hearts=game.hearts, ammo=game.ammo, dynamites=0))
    resumed = GameSession(campaign_app, index, score=game.score, checkpoint=checkpoint)
    assert resumed.world.bank_alarm and resumed.player.rect.midbottom == (rooftop.x, rooftop.bottom)
    resumed.open_chest(resumed.world.vault)
    assert (resumed.score, resumed.coin_count, resumed.collectibles_collected) == (BANK_VAULT_SCORE, BANK_VAULT_COINS, 1)


def test_bank_alarm_changes_rooftop_guard_recovery(campaign_app, monkeypatch):
    def attack_delay(alarm):
        game = GameSession(campaign_app, 5)
        if alarm:
            game.open_chest(game.world.vault)
        guard = next(enemy for enemy in game.world.enemies if enemy.bank_guard)
        game.player.teleport(guard.base_x - TILE, guard.base_y)
        now = game.scene_started_at + 1000
        guard.attack_warning_until = now
        monkeypatch.setattr(game, "enemy_attack", lambda _enemy: None)
        guard.update(game, 0, now)
        assert guard.next_attack > now
        return guard.next_attack - now

    assert attack_delay(alarm=True) < attack_delay(alarm=False)


def test_old_checkpoint_keeps_inventory_and_restarts_changed_route(campaign_app):
    app = campaign_app
    app.test_level = 0
    checkpoint = sanitize_checkpoint({
        "level": 0, "x": 29.5 * TILE, "bottom": 8 * TILE,
        "score": 500, "coins": 9, "collectibles": 12, "elapsed_ms": 8000,
        "ammo": 1, "upgrades": {"magazine": 1},
    })
    game = GameSession(app, 0, score=checkpoint["score"], ammo=checkpoint["ammo"],
                            upgrades=checkpoint["upgrades"], checkpoint=checkpoint)
    assert game.player.rect.midbottom == game.world.spawn
    assert (game.score, game.coin_count, game.ammo, game.upgrades["magazine"]) == (500, 9, 1, 1)
    assert game.collectibles_collected == 0 and game.scene_started_at == game.level_started_at
