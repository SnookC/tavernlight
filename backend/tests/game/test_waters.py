"""The 2024 rules under water, and how far a hero can jump."""

from __future__ import annotations

from dataclasses import replace
import json

import pytest
from sqlmodel import Session, select

from dndllm26.db.models import Character, Combatant, WorldState
from dndllm26.game.campaigns import get_or_create_world_state
from dndllm26.game.combat import start_encounter
from dndllm26.game.damage_types import submerged, temper
from dndllm26.game.edges import swing_edges
from dndllm26.game.types import CharacterSnapshot
from dndllm26.game.waters import breath, leap_line, reach, under_water
from tests.game.test_demand_surrender import _seasoned

HERO = CharacterSnapshot(
    "Cora", "human", "Fighter", "", "protagonist", 3,
    (("strength", 16), ("dexterity", 12), ("constitution", 14)), 24, 24, 16, (), (), (),
)  # fmt: skip


@pytest.mark.parametrize(
    ("place", "wet"),
    [
        ("Beneath the waves off Gull Point", True),
        ("The sea floor", True),
        ("The underwater temple", True),
        ("The Drowned Lantern Inn", False),
        ("The Waterfront", False),
        ("Under the bridge", False),
        ("The flooded cellar", False),  # it's to the knees
        ("The lake shore", False),
    ],
)
def test_where_it_is_under_water(place, wet) -> None:
    assert under_water(place) is wet


def _wet_fight(session: Session, weapon: str, *foes: str, place: str = "The sea floor"):
    cid = _seasoned(session)
    hero = session.exec(select(Character).where(Character.campaign_id == cid)).one()
    hero.inventory_json = json.dumps([weapon])
    session.add(hero)
    state: WorldState = get_or_create_world_state(session, cid)
    state.current_location = place
    session.add(state)
    session.commit()
    encounter = start_encounter(session, cid, list(foes or ("bandit",)))
    everyone = session.exec(select(Combatant).where(Combatant.encounter_id == encounter.id)).all()
    party = next(one for one in everyone if one.side == "party")
    foe = next(one for one in everyone if one.side == "enemy")
    return party, foe, everyone


def _swing(who, whom, everyone, *, melee: bool = True) -> list[str]:
    return swing_edges(who, whom, everyone, melee=melee, ranged=not melee, shot=not melee)[1]


def test_a_longsword_is_slow_under_water_and_a_spear_is_not(engine) -> None:
    with Session(engine) as session:
        hero, foe, everyone = _wet_fight(session, "longsword")
        assert "Under water" in _swing(hero, foe, everyone)
        assert "Under water" in _swing(foe, hero, everyone)  # a bandit is no fish
    with Session(engine) as session:
        hero, foe, everyone = _wet_fight(session, "spear", "reef_shark")
        assert "Under water" not in _swing(hero, foe, everyone)
        assert "Under water" not in _swing(foe, hero, everyone)


def test_every_shot_is_slow_under_water(engine) -> None:
    with Session(engine) as session:
        hero, foe, everyone = _wet_fight(session, "longbow")
        assert "Under water" in _swing(hero, foe, everyone, melee=False)


def test_on_dry_land_nothing_changes(engine) -> None:
    with Session(engine) as session:
        hero, foe, everyone = _wet_fight(session, "longsword", place="The market")
        assert "Under water" not in _swing(hero, foe, everyone)


def test_whoever_swims_strikes_as_ever(engine) -> None:
    with Session(engine) as session:
        cid_hero = "ring of swimming"
        cid = _seasoned(session)
        hero = session.exec(select(Character).where(Character.campaign_id == cid)).one()
        hero.inventory_json = json.dumps(["longsword", cid_hero])
        state = get_or_create_world_state(session, cid)
        state.current_location = "Under the sea"
        session.add_all([hero, state])
        session.commit()
        encounter = start_encounter(session, cid, ["bandit"])
        everyone = session.exec(
            select(Combatant).where(Combatant.encounter_id == encounter.id)
        ).all()
        mine = next(one for one in everyone if one.side == "party")
        foe = next(one for one in everyone if one.side == "enemy")
        assert "Under water" not in _swing(mine, foe, everyone)


def test_fire_loses_half_its_heat() -> None:
    assert temper("bandit", 20, ("fire",)) == (20, "")
    with submerged(True):
        assert temper("bandit", 20, ("fire",)) == (10, "resists")
        assert temper("bandit", 20, ("cold",)) == (20, "")
    assert temper("bandit", 20, ("fire",)) == (20, "")


def test_how_long_and_how_far() -> None:
    assert breath(14) == "3 minutes" and breath(10) == "1 minute" and breath(6) == "30 seconds"
    assert reach(HERO) == (16, 6)
    assert reach(replace(HERO, abilities=(("strength", 6),))) == (6, 1)


def test_the_referee_hears_of_a_leap() -> None:
    told = leap_line("I jump across the gap", HERO)
    assert "16 feet" in told and "8" in told and "6 feet" in told
    assert leap_line("I ask Mara about the leap year", HERO) == ""
    assert leap_line("I jump across the gap", None) == ""
