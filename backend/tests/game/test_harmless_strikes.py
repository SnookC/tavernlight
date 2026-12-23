"""Striking a match, kicking a door open or shooting at a target in a contest is not a fight.
These used to start one against a bandit when the model's reply couldn't be used."""

from __future__ import annotations

import pytest

from dndllm26.game.combat import assess_combat
from dndllm26.game.schemas import fallback_roll_decision


def _starts(action: str) -> bool:
    decision = fallback_roll_decision(action)
    return assess_combat(action, model_enemy_keys=decision.encounter_enemies).starts


@pytest.mark.parametrize(
    "action",
    [
        "I strike a match to light the lantern",
        "I strike the gong to call the monks",
        "I fire at the target in the archery contest",
        "I punch the dough into shape",
        "I kick the door open",
        "I shoot an arrow at the apple on the post",
        "I attack the lock with my crowbar",
    ],
)
def test_things_are_not_foes(action: str) -> None:
    assert not _starts(action), action


@pytest.mark.parametrize(
    "action",
    ["I attack the bandit", "I punch the guard", "I shoot the goblin", "I kick the cultist"],
)
def test_people_and_monsters_still_are(action: str) -> None:
    assert _starts(action), action
