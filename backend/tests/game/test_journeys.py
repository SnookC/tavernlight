"""Days on the road, to places that are worth the walk."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError, ValidationError
from dndllm26.db.models import Character, Encounter, Turn, WorldState
from dndllm26.game import combat, progression
from dndllm26.game.campaigns import build_campaign_context, campaign_detail
from dndllm26.game.combat import active_encounter
from dndllm26.game.elixirs import use_item
from dndllm26.game.exhaustion import add_exhaustion, exhaustion_level
from dndllm26.game.inventory_moves import drop_item
from dndllm26.game.journeys import lands, trail, travel, wonders
from dndllm26.game.magic_items import save_bonus
from dndllm26.game.progression import in_the_wild, party_rations, settled
from dndllm26.game.skills import SKILL_ABILITIES
from dndllm26.game.stories.shape import LADDERS
from dndllm26.game.traders import shop_here
from dndllm26.game.treasury import identify
from tests.game.party import make_party, protagonist


@pytest.fixture
def session(engine):
    with Session(engine) as one:
        yield one


@pytest.fixture(autouse=True)
def calm(monkeypatch):
    monkeypatch.setattr(combat, "run_opening_turns", lambda *_: [])
    # A kind sky, unless a test wants another.
    monkeypatch.setattr("dndllm26.game.clock.weather_for", lambda *_: "overcast")


class Dice:
    """d20s as told; everything else in the middle. A d6 of 1 would break the night's rest."""

    def __init__(self, twenty: int = 12, six: int = 4) -> None:
        self.twenty, self.six = twenty, six

    def randint(self, _a: int, b: int) -> int:
        return self.twenty if b == 20 else min(b, self.six)


def out(session: Session, to: str = "well", *, level: int = 5, food: int = 40, pack: list[str] | None = None) -> int:  # fmt: skip
    cid = make_party(session, companions=1)
    for one in session.exec(select(Character).where(Character.campaign_id == cid)).all():
        one.level, one.max_hp, one.current_hp = level, 60, 60
        session.add(one)
    hero = protagonist(session, cid)
    hero.inventory_json = json.dumps(["longsword", "5000 gp", f"{food} rations", *(pack or [])])
    state = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).first() or WorldState(campaign_id=cid)  # fmt: skip
    state.current_location = "The Gilded Otter, a tavern"
    session.add_all([hero, state])
    session.commit()
    if to:
        travel.set_out(session, cid, to)
    return cid


def _walk(session: Session, cid: int, dice: Dice, pace: str = "normal", days: int = 30) -> int:
    for day in range(days):
        if not travel.read(session, cid)["trip"]:
            return day
        travel.go_on(session, cid, pace, dice)
    raise AssertionError("the road has no end")


def test_the_places_and_the_road_are_well_made() -> None:
    assert len(wonders.WONDERS) == 12 and len(trail.EVENT) == len(trail.EVENTS) == 24
    for wonder in wonders.WONDERS:
        assert wonder.land in lands.LAND and wonder.land in travel.LADDERS_OF
        assert len(wonder.rites) == 3
        for rite in wonder.rites:
            assert (rite.skill in SKILL_ABILITIES and rite.bad) or rite.gold, rite.label
        for kind in wonder.gift:
            assert kind in {"map", "magic", "blade", "gold"} or identify(kind).kind == "gift", kind
    for land in lands.LAND:
        assert len(trail.fitting(land)) >= 9
        assert all(one in LADDERS for one in travel.LADDERS_OF[land])
    for event in trail.EVENTS:
        assert event.lands == "any" or set(event.lands.split()) <= set(lands.LAND)
        for choice in event.choices:
            assert not choice.skill or choice.skill in SKILL_ABILITIES
            assert bool(choice.skill) == bool(choice.bad)
            for effect in filter(None, (choice.good, choice.bad)):
                assert not effect.fight or effect.fight in LADDERS


@pytest.mark.parametrize("key", list(wonders.WONDER))
def test_out_there_is_out_there(session, key: str) -> None:
    """The Quiet Market sells nothing, and the City That Went Away has no inn."""
    cid = out(session, key)
    for back in (False, True):
        place = travel.place_out_there(session, cid)
        assert in_the_wild(session, cid) and not settled(session, cid), place
        assert shop_here(session, cid) is None, place
        state = travel.read(session, cid)
        if not back:
            state["trip"], state["at"] = None, key
            travel._put(session, cid, state)


def test_a_road_there_and_back(session) -> None:
    cid = out(session)
    assert "70 miles" in session.exec(select(Turn.content).order_by(Turn.id.desc())).first()
    before = party_rations(session, cid)
    assert _walk(session, cid, Dice()) == 3  # three days at 24 miles
    state = travel.read(session, cid)
    assert state["at"] == "well" and state["trip"] is None
    assert party_rations(session, cid) == before - 4  # two of them, two nights on the road
    with pytest.raises(ConflictError):
        travel.go_on(session, cid)
    travel.turn_back(session, cid)
    assert _walk(session, cid, Dice()) == 3
    here = session.exec(
        select(WorldState.current_location).where(WorldState.campaign_id == cid)
    ).one()
    assert here == "The Gilded Otter, a tavern" and not travel.afoot(session, cid)


def test_the_pace_and_the_country(session) -> None:
    cid = out(session, "stair")
    with pytest.raises(ConflictError, match="slow"):
        travel.go_on(session, cid, "fast")
    travel.go_on(session, cid, "slow", Dice(15))
    assert travel.read(session, cid)["trip"]["left"] == 110 - 18
    with pytest.raises(ValidationError):
        travel.go_on(session, cid, "gallop")


def test_losing_the_way(session) -> None:
    cid = out(session, "library")
    travel.go_on(session, cid, "normal", Dice(10, six=2))  # 10 and a bit against 15
    trip = travel.read(session, cid)["trip"]
    assert trip["left"] == 95 - (24 - 6) and "loses the way" in trip["log"][-1]
    state = travel.read(session, cid)
    state["trip"]["guide"] = True
    travel._put(session, cid, state)
    travel.go_on(session, cid, "normal", Dice(10, six=2))
    assert travel.read(session, cid)["trip"]["left"] == 95 - 18 - 24


def test_bad_weather_is_slow(session, monkeypatch) -> None:
    monkeypatch.setattr("dndllm26.game.clock.weather_for", lambda *_: "heavy rain")
    cid = out(session)
    travel.go_on(session, cid, "normal", Dice())
    assert travel.read(session, cid)["trip"]["left"] == 70 - 18


def test_food_from_the_land(session) -> None:
    cid = out(session, "beasts", food=2)
    travel.go_on(session, cid, "slow", Dice(17))
    assert party_rations(session, cid) > 2
    cid = out(session, "beasts", food=2)
    travel.go_on(session, cid, "normal", Dice(10))
    held = party_rations(session, cid)
    assert held >= 2


def test_something_happens_and_is_dealt_with(session) -> None:
    cid = out(session)
    travel.go_on(session, cid, "normal", Dice(5))
    state = travel.read(session, cid)
    assert state["trip"]["event"]
    card = campaign_detail(session, cid, turn_limit=5)["journey"]["trip"]["event"]
    assert card["title"] and len(card["choices"]) >= 2
    with pytest.raises(ConflictError):
        travel.go_on(session, cid)
    with pytest.raises(ConflictError):
        travel.turn_back(session, cid)
    state["trip"]["event"] = "tinker"
    travel._put(session, cid, state)
    said = travel.choose(session, cid, 0)
    assert "100 gp the poorer" in said and "Food for 8 days" in said
    assert "tinker" in travel.read(session, cid)["seen"]


@pytest.mark.parametrize("event", trail.EVENTS, ids=lambda one: one.key)
@pytest.mark.parametrize("roll", [2, 19])
def test_every_way_out_of_every_event(session, event, roll: int) -> None:
    for way in range(len(event.choices)):
        cid = out(session, "well")
        state = travel.read(session, cid)
        state["trip"].update({"event": event.key, "left": 40})
        travel._put(session, cid, state)
        said = travel.choose(session, cid, way, Dice(roll))
        assert event.choices[way].label in said
        after = travel.read(session, cid)["trip"]
        assert after["event"] is None and 1 <= after["left"] <= 94
        assert protagonist(session, cid).current_hp >= 1


def test_trouble_and_the_ways_round_it(session) -> None:
    cid = out(session)
    travel.go_on(session, cid, "normal", Dice(19))
    met = travel.read(session, cid)["trip"]["met"]
    assert met and met["count"] >= 1
    card = campaign_detail(session, cid, turn_limit=5)["journey"]["trip"]["event"]
    assert [one["label"] for one in card["choices"]][0] == "Fight"
    travel.choose(session, cid, 0)
    fight = active_encounter(session, cid)
    assert fight is not None
    with pytest.raises(ConflictError):
        travel.go_on(session, cid)
    fight.status = "victory"
    session.add(fight)
    session.commit()
    left = travel.read(session, cid)["trip"]["left"]
    travel.go_on(session, cid, "normal", Dice())
    assert travel.read(session, cid)["trip"]["left"] == max(0, left - 24)


def test_a_lost_fight_costs_miles_and_bread(session) -> None:
    cid = out(session)
    travel.go_on(session, cid, "normal", Dice(19))
    travel.choose(session, cid, 0)
    fight = session.exec(select(Encounter).where(Encounter.campaign_id == cid)).one()
    fight.status = "fled"
    session.add(fight)
    session.commit()
    state = travel.read(session, cid)
    left, food = state["trip"]["left"], party_rations(session, cid)
    travel._settle_fight(session, cid, state)
    assert state["trip"]["left"] == left + 6 and party_rations(session, cid) == food - 4


def test_a_broken_night(session) -> None:
    cid = out(session)
    travel.go_on(session, cid, "normal", Dice())
    travel.go_on(session, cid, "normal", Dice(six=1))
    trip = travel.read(session, cid)["trip"]
    assert trip["met"]["pace"] == "night" and trip["left"] == 46 and trip["camp"]


def test_a_night_is_broken_only_once(session) -> None:
    cid = out(session)
    travel.go_on(session, cid, "normal", Dice())
    travel.go_on(session, cid, "normal", Dice(six=1))
    travel.choose(session, cid, 1, Dice(20))
    travel.go_on(session, cid, "normal", Dice(six=1))
    trip = travel.read(session, cid)["trip"]
    assert trip["days"] == 2 and not trip["met"], "they slept, and walked on"
    assert "broken" not in trip, "the next night is a new one"


def test_turning_back_half_way(session) -> None:
    cid = out(session)
    travel.go_on(session, cid, "normal", Dice())
    travel.turn_back(session, cid)
    trip = travel.read(session, cid)["trip"]
    assert trip["back"] and trip["left"] == 24
    assert _walk(session, cid, Dice()) == 1


def test_what_the_well_gives(session) -> None:
    cid = out(session, "")
    state = travel.read(session, cid)
    state["at"], state["home"] = "well", "The Gilded Otter, a tavern"
    travel._put(session, cid, state)
    assert "hand out no gift" in travel.line_for(session, cid)
    said = travel.ask(session, cid, 1, Dice(2))
    assert "pennies" in said and "for a month" in said
    with pytest.raises(ConflictError, match="Not again"):
        travel.ask(session, cid, 1, Dice(20))
    state = travel.read(session, cid)
    state["tried"] = {}
    travel._put(session, cid, state)
    said = travel.ask(session, cid, 2, Dice(20))  # money always works, if there's enough
    hero = protagonist(session, cid)
    assert "300 gp" in said and "charm of vitality" in hero.inventory_json
    with pytest.raises(ConflictError, match="given what it gives"):
        travel.ask(session, cid, 0, Dice(20))
    assert campaign_detail(session, cid, turn_limit=5)["journey"]["at"]["won"] is True
    assert build_campaign_context(session, cid, turn_limit=5).world.journey


@pytest.mark.parametrize("key", list(wonders.WONDER))
@pytest.mark.parametrize("level", [3, 14])
def test_every_place_gives_something(session, key: str, level: int) -> None:
    cid = out(session, "", level=level)
    state = travel.read(session, cid)
    state["at"] = key
    travel._put(session, cid, state)
    before = protagonist(session, cid).inventory_json
    travel.ask(session, cid, 0, Dice(20))
    assert protagonist(session, cid).inventory_json != before


def test_charms_and_blessings(session) -> None:
    cid = out(session, "", pack=["charm of vitality", "charm of heroism", "blessing of protection"])
    hero = protagonist(session, cid)
    add_exhaustion(session, hero, 2)
    hero.current_hp = 5
    session.add(hero)
    session.commit()
    use_item(session, cid, hero.id, "charm of vitality")
    hero = protagonist(session, cid)
    assert hero.current_hp == 60 and exhaustion_level(hero) == 0
    assert "charm of vitality" not in hero.inventory_json
    use_item(session, cid, hero.id, "charm of heroism")
    assert json.loads(protagonist(session, cid).resources_json)["temp_hp"] >= 10
    assert save_bonus(protagonist(session, cid)) >= 1
    with pytest.raises(ConflictError, match="parted with"):
        drop_item(session, cid, hero.id, "blessing of protection", 1)


def test_from_a_town_and_one_road_at_a_time(session, monkeypatch) -> None:
    cid = out(session)
    with pytest.raises(ConflictError, match="One road"):
        travel.set_out(session, cid, "stair")
    other = out(session, "")
    state = session.exec(select(WorldState).where(WorldState.campaign_id == other)).one()
    state.current_location = "The old forest"
    session.add(state)
    session.commit()
    with pytest.raises(ConflictError, match="Set out from a town"):
        travel.set_out(session, other, "stair")
    assert campaign_detail(session, other, turn_limit=5)["journey"] is None
    assert progression.settled(session, other) is False
