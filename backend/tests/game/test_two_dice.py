"""Advantage and disadvantage in fights are two dice, as in the book, not plus or minus two."""

from __future__ import annotations

import json

import pytest

from dndllm26.db.models import Combatant
from dndllm26.game.edges import edge_line, helpless_hit, roll_swing, swing_edges


def fighter(name: str = "Ash", side: str = "party", lane: str = "front", *conditions: str,
            key: str = "", **held: object) -> Combatant:  # fmt: skip
    return Combatant(
        encounter_id=1, name=name, side=side, lane=lane, initiative=10, max_hp=20, current_hp=20,
        armor_class=14, attack_bonus=5, damage_formula="1d8+3", conditions_json=json.dumps(conditions),
        resources_json=json.dumps({**({"enemy_key": key} if key else {}), **held}),
    )  # fmt: skip


def foe(*conditions: str, key: str = "ogre", lane: str = "front") -> Combatant:
    return fighter("Ogre", "enemy", lane, *conditions, key=key)


class Rolls:
    def __init__(self, *values: int) -> None:
        self.values = list(values)

    def randint(self, _low: int, _high: int) -> int:
        return self.values.pop(0)


def edges(actor, target, *others, melee: bool = True, **rest):
    return swing_edges(actor, target, [actor, target, *others], melee=melee, **rest)


@pytest.mark.parametrize("state", ["blinded", "restrained", "paralyzed", "stunned", "sleeping", "exposed", "reckless"])  # fmt: skip
def test_a_foe_in_trouble_is_easier_to_hit(state: str) -> None:
    good, bad = edges(fighter(), foe(state))
    assert len(good) == 1 and bad == []


@pytest.mark.parametrize("state", ["poisoned", "frightened", "terrified", "prone", "restrained", "blinded", "sapped", "hindered"])  # fmt: skip
def test_a_fighter_in_trouble_swings_worse(state: str) -> None:
    good, bad = edges(fighter("Ash", "party", "front", state), foe())
    assert good == [] and len(bad) == 1


def test_someone_on_the_ground_is_easy_up_close_and_hard_from_afar() -> None:
    assert edges(fighter(), foe("prone")) == (["Prone"], [])
    assert edges(fighter(), foe("prone"), melee=False) == ([], ["Prone, from afar"])


def test_hiding_and_dodging_make_you_hard_to_hit() -> None:
    assert edges(foe(), fighter("Ash", "party", "back", "hidden"))[1]
    assert edges(foe(), fighter("Ash", "party", "front", "dodging"))[1]
    assert edges(fighter("Ash", "party", "back", "hidden"), foe())[0] == ["Hidden"]


def test_wolves_hunt_in_packs() -> None:
    wolf, mate = foe(key="wolf"), foe(key="wolf")
    assert edges(wolf, fighter(), mate)[0] == ["Pack"]
    assert edges(wolf, fighter())[0] == []


def test_a_blurred_target_and_the_dark() -> None:
    assert edges(foe(), fighter(), blurred=True)[1]
    lost = fighter("Ash", "party", "front", "in_darkness")
    assert edges(lost, foe())[1] == ["In the dark"]
    assert edges(foe(), lost)[0] == ["In the dark"]  # ogres see in the dark
    assert edges(foe(key="bandit"), lost) == ([], [])  # both as blind as each other
    assert edges(lost, foe(key="bandit")) == ([], [])


def test_any_advantage_and_any_disadvantage_cancel_out() -> None:
    assert roll_swing(5, ["a", "b"], ["c"], dice=Rolls(9)).total == 14  # one die only
    assert roll_swing(5, ["a"], [], dice=Rolls(9, 17)).rolls == [17]
    assert roll_swing(5, [], ["a"], dice=Rolls(9, 17)).rolls == [9]
    assert roll_swing(5, [], [], dice=Rolls(9)).total == 14


def test_a_hit_on_the_helpless_up_close_is_critical() -> None:
    assert helpless_hit(foe("paralyzed"), melee=True)
    assert helpless_hit(foe("sleeping"), melee=True)
    assert not helpless_hit(foe("paralyzed"), melee=False)
    assert not helpless_hit(foe("stunned"), melee=True)


def test_the_button_says_what_will_tilt_the_roll() -> None:
    assert edge_line(["Prone", "Hidden"], []) == "Advantage: Prone, Hidden"
    assert edge_line([], ["Poisoned"]) == "Disadvantage: Poisoned"
    assert (
        edge_line(["Prone"], ["Poisoned"])
        == "Advantage (Prone) and disadvantage (Poisoned) cancel out"
    )
    assert edge_line([], []) == ""
