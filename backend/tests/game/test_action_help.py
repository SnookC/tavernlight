"""Plain-words help for every action and spell, built from the rules the engine uses."""

from __future__ import annotations

from fastapi.testclient import TestClient

from dndllm26.game.action_help import describe_action
from dndllm26.game.catalog import COMBAT_ACTIONS


def test_spells_and_actions_explain_themselves() -> None:
    assert describe_action("sacred_flame") == (
        "Cantrip. Light falls on a foe; armour is no help · 1d8 radiant damage · Dexterity save. "
        "Stronger at levels 5, 11 and 17. (Cleric)"
    )
    fireball = describe_action("fireball")
    assert fireball.startswith("3rd-level spell. ") and "up to 4 foes" in fireball
    assert "Stronger from a higher slot." in fireball and "(Sorcerer, Wizard)" in fireball
    assert "bonus action" in describe_action("healing_word")
    assert "reaction" in describe_action("shield")
    assert (
        describe_action("second_wind")
        == "Heal yourself: 1d10 HP. 2 uses per rest, more as you level."
    )
    assert describe_action("cunning_action") == (
        "Move to the other lane (from level 2). Slips away without drawing a parting swing."
    )


def test_every_action_has_help() -> None:
    for key in COMBAT_ACTIONS:
        assert describe_action(key), key


def test_the_app_can_ask_for_all_of_it(settings) -> None:
    from dndllm26.main import create_app

    with TestClient(create_app(settings)) as client:
        actions = client.get("/api/actions").json()
    assert actions["bless"]["label"] == "Bless"
    assert actions["bless"]["summary"].startswith("1st-level spell.")
