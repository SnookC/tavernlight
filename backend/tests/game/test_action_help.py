"""Plain-words help for every action and spell, built from the rules the engine uses."""

from __future__ import annotations

from fastapi.testclient import TestClient

from dndllm26.game.action_help import describe_action
from dndllm26.game.catalog import COMBAT_ACTIONS


def test_spells_and_actions_explain_themselves() -> None:
    assert describe_action("sacred_flame") == (
        "Cantrip. An enemy at any range makes a Dexterity save or takes 1d8 damage. Two damage "
        "dice from level 5."
    )
    assert describe_action("cure_wounds") == "1st-level spell. Heal an ally: 1d8+3 HP."
    assert (
        describe_action("bless")
        == "1st-level spell. The whole party is blessed (+1d4 to attacks and saving throws)."
    )
    assert (
        describe_action("fireball")
        == "3rd-level spell (from level 5). Damage every enemy at any range: 8d6 (a foe that "
        "makes its save takes half)."
    )
    assert (
        describe_action("second_wind")
        == "Heal yourself: 1d10 HP. 2 uses per rest, more as you level."
    )
    assert describe_action("cunning_action") == (
        "Move to the other lane (from level 2). Slips away without drawing a parting swing."
    )
    assert describe_action("vicious_mockery") == (
        "Cantrip. An enemy at any range makes a Wisdom save or takes 1d4 damage and is hindered "
        "(disadvantage on its attacks). Two damage dice from level 5."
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
