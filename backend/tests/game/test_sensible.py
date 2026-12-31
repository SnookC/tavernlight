"""Suggested moves that make no sense for this hero, here and now, never reach the screen."""

from __future__ import annotations

from dataclasses import replace

import pytest

from dndllm26.game.foes_at_large import with_the_fallen
from dndllm26.game.sensible import sensible
from dndllm26.game.types import CharacterSnapshot, WorldSnapshot

CORA = CharacterSnapshot(
    "Cora", "human", "Fighter", "", "protagonist", 3, (), 24, 24, 16, (),
    ("longsword", "rope", "torch (3)"), (),
)  # fmt: skip
ELA = replace(CORA, name="Ela", character_class="Wizard", inventory=("quarterstaff",),
              spells="Cantrips: Light, Fire Bolt. Level 1: Magic Missile, Shield")  # fmt: skip
WORLD = WorldSnapshot(
    "Lantern Gate", "Find a way in", "", (),
    npcs=("Mara, keeper of the gate", "Old Tom - ferryman"),
    fallen_foes=("Rusk (slain)", "Grin (captured)"), clock="Day 3, night",
)  # fmt: skip
SCENE = "Mara turns the lantern down. Rusk lies by the grate, and the footprints lead off into the dark."


@pytest.mark.parametrize(
    "choice",
    [
        "Ask Rusk who sent him",  # he is dead
        "Cast Fireball at the grate",  # a fighter
        "Use a spell to read the footprints",
        "Fire your bow at the lantern",  # she has a sword
        "Raise your shield and wait",
        "Ask Old Tom for a ride",  # he isn't here
        "Will you trust Mara?",
        "The footprints lead north",
        "Bandage your wounds",  # she has none
        "Wait for nightfall",  # it is night
    ],
)
def test_what_makes_no_sense_is_dropped(choice) -> None:
    assert sensible([choice, "Follow the footprints"], scene=SCENE, hero=CORA, world=WORLD) == [
        "Follow the footprints"
    ]


@pytest.mark.parametrize(
    "choice",
    [
        "Search Rusk's body for a letter",
        "Ask Mara about Rusk",
        "Ask Grin who sent him",  # taken alive
        "Draw your longsword and step to the grate",
        "Draw your sword and step to the grate",
        "Go back to the river and ask Old Tom for a ride",
        "Ask the ferryman's boy where he went",
        "Light a torch and follow the footprints",
        "Look for a bow in the guardroom",
        "Buy a shield from Mara",
        "Wait for dawn before going in",
        "Cut the lantern's rope",
    ],
)
def test_what_makes_sense_stays(choice) -> None:
    assert sensible([choice], scene=SCENE, hero=CORA, world=WORLD) == [choice]


def test_a_wizard_casts_what_she_has() -> None:
    offered = [
        "Cast Light down the grate",
        "Cast Fireball at the grate",
        "Cast a spell to see further",
    ]
    assert sensible(offered, scene=SCENE, hero=ELA, world=WORLD) == [offered[0], offered[2]]


def test_the_hurt_may_see_to_their_wounds() -> None:
    hurt = replace(CORA, current_hp=9)
    assert sensible(["Bandage your wounds"], scene=SCENE, hero=hurt, world=WORLD)


def test_you_do_this_is_just_do_this() -> None:
    told = sensible(["You ask Mara about the key"], scene=SCENE, hero=CORA, world=WORLD)
    assert told == ["Ask Mara about the key"]


def test_whoever_was_here_a_moment_ago_still_is() -> None:
    before = "Old Tom leans on his pole."
    ask = "Ask Old Tom for a ride"
    assert sensible([ask], scene=SCENE, before=before, hero=CORA, world=WORLD) == [ask]


def test_without_a_sheet_only_the_words_count() -> None:
    offered = ["Cast Fireball at the grate", "Will you trust Mara?"]
    assert sensible(offered, scene=SCENE, hero=None, world=WORLD) == offered[:1]


def test_nobody_questions_who_fell_a_moment_ago() -> None:
    fight = {"status": "victory", "combatants": [
        {"side": "enemy", "name": "Old Tom", "defeated": True, "fate": ""},
        {"side": "enemy", "name": "Sly Bess", "defeated": True, "fate": "knocked out"},
        {"side": "enemy", "name": "Bandit 2", "defeated": True, "fate": ""},
        {"side": "party", "name": "Cora", "defeated": False, "fate": ""},
    ]}  # fmt: skip
    after = with_the_fallen(WORLD, fight)
    assert after.fallen_foes[:2] == ("Old Tom (slain)", "Sly Bess (captured)")
    assert len(after.fallen_foes) == 4
    asked = ["Ask Old Tom why", "Ask Sly Bess why"]
    assert (
        sensible(asked, scene=SCENE + " Old Tom lies still.", hero=CORA, world=after) == asked[1:]
    )
    assert with_the_fallen(WORLD, None) is WORLD
    assert with_the_fallen(WORLD, {**fight, "status": "active"}) is WORLD
