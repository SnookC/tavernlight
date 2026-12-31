"""A ship of the hero's own: bought, loaded, sailed, mended and lost."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError
from dndllm26.db.models import Combatant, Encounter, Turn, WorldState
from dndllm26.game import chase, combat, style
from dndllm26.game.campaigns import build_campaign_context
from dndllm26.game.clock import _set, current_time
from dndllm26.game.combat import active_encounter
from dndllm26.game.fortunes import fortune
from dndllm26.game.inventory import parse_entry
from dndllm26.game.market import purse_copper
from dndllm26.game.ships import events, sea, voyage
from dndllm26.game.skills import SKILL_ABILITIES
from dndllm26.game.stories.shape import LADDERS
from tests.game.party import make_party, protagonist
from tests.game.test_bonds import Always


@pytest.fixture
def session(engine):
    with Session(engine) as one:
        yield one


@pytest.fixture(autouse=True)
def calm(monkeypatch):
    monkeypatch.setattr(combat, "run_opening_turns", lambda *_: [])
    before = style._current
    style._current = "true"
    yield
    style._current = before


class Dice:
    """A wind and a quiet sea, or whatever it's told."""

    def __init__(self, wind: int = 3, luck: int = 20, rest: int = 10) -> None:
        self.wind, self.luck, self.rest = wind, luck, rest

    def randint(self, _a: int, b: int) -> int:
        return self.wind if b == 6 else self.luck if b == 20 else min(b, self.rest)


def harbour(
    session: Session, *, gold: int = 60_000, level: int = 5, place: str = "The harbour, Riverbend"
) -> int:
    campaign_id = make_party(session, companions=0)
    hero = protagonist(session, campaign_id)
    hero.level, hero.max_hp, hero.current_hp = level, 50, 50
    hero.inventory_json = json.dumps(["longsword", f"{gold} gp"])
    state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first() or WorldState(campaign_id=campaign_id)  # fmt: skip
    state.current_location = place
    session.add_all([hero, state])
    _set(session, campaign_id, 14, "morning")
    session.commit()
    return campaign_id


def owner(session: Session, hull: str = "sailing_ship", **more) -> int:
    campaign_id = harbour(session, **more)
    voyage.buy(session, campaign_id, hull, "Second Thoughts")
    return campaign_id


def gold(session: Session, campaign_id: int) -> int:
    hero = protagonist(session, campaign_id)
    session.refresh(hero)
    return purse_copper(hero) // 100


def ship(session: Session, campaign_id: int, **changes) -> dict:
    state = voyage.read(session, campaign_id)
    if changes:
        state.update(changes)
        voyage._put(session, campaign_id, state)
        session.commit()
    return state


def at_sea(session: Session, campaign_id: int, event: str = "", to: str = "gullhaven") -> dict:
    voyage.set_sail(session, campaign_id, to)
    state = ship(session, campaign_id)
    state["voyage"]["event"] = event or None
    return ship(session, campaign_id, voyage=state["voyage"])


# --- The chart and what happens on it ---


def test_the_book_has_these_ships() -> None:
    assert {one.key: one.price for one in sea.HULLS} == {
        "keelboat": 3_000, "sailing_ship": 10_000, "longship": 10_000, "warship": 25_000, "galley": 30_000, "airship": 40_000,
    }  # fmt: skip


def test_every_port_makes_something_and_wants_something() -> None:
    assert len(sea.PORTS) == 9
    for one in sea.PORTS:
        assert set(one.cheap) | set(one.dear) <= set(sea.GOOD) and not set(one.cheap) & set(
            one.dear
        )
        assert one.cheap and one.dear and 0 < one.x < 100 and 0 < one.y < 64
    wanted = {good for one in sea.PORTS for good in one.dear}
    assert set(sea.GOOD) - wanted == {"timber", "salt"} - wanted or set(sea.GOOD) - wanted <= {
        "timber",
        "salt",
    }


def test_every_event_can_be_got_through() -> None:
    assert len(events.EVENTS) >= 24
    for one in events.EVENTS:
        assert 2 <= len(one.choices) <= 3, one.key
        for choice in one.choices:
            assert choice.skill in {*SKILL_ABILITIES, "Wisdom", ""}, (one.key, choice.skill)
            assert bool(choice.bad) == bool(choice.skill), (one.key, choice.label)
            for effect in filter(None, (choice.good, choice.bad)):
                assert effect.said.strip() and (not effect.fight or effect.fight in LADDERS)
                assert effect.find in {"", "map", "magic"}


def test_there_is_money_in_it() -> None:
    """The right cargo to the right port pays the wages and more, week after week."""
    made = []
    for week in range(20):
        buy = sea.price(1, "vashti", week, "ginger")
        made.append((sea.price(1, "amber", week + 1, "ginger") - buy) / buy)
    assert 0.2 < sum(made) / len(made) < 0.45


# --- In the harbour ---


def test_ships_are_bought_in_a_harbour(session: Session) -> None:
    campaign_id = harbour(session, place="The Blackpine Forest")
    assert voyage.view(session, campaign_id) is None
    with pytest.raises(ConflictError):
        voyage.buy(session, campaign_id, "keelboat")
    inland = harbour(session, place="The Gilded Otter, a tavern")
    seen = voyage.view(session, inland)
    assert seen["for_sale"] == [] and seen["say"] == "I go to the harbour."


def test_buying_one_costs_what_the_book_says(session: Session) -> None:
    campaign_id = harbour(session)
    assert len(voyage.view(session, campaign_id)["for_sale"]) == 6
    before = fortune(session, campaign_id)
    line = voyage.buy(session, campaign_id, "sailing_ship", "Second Thoughts")
    assert "the Second Thoughts" in line and gold(session, campaign_id) == 50_000
    assert fortune(session, campaign_id) == before - 5_000  # she'd fetch half
    seen = voyage.view(session, campaign_id)
    assert seen["owned"] and seen["here"] and seen["hp"] == 300 and len(seen["ports"]) == 10
    with pytest.raises(ConflictError):
        voyage.buy(session, campaign_id, "keelboat")


def test_a_poor_hero_looks_and_goes_home(session: Session) -> None:
    campaign_id = harbour(session, gold=100)
    with pytest.raises(ConflictError):
        voyage.buy(session, campaign_id, "keelboat")
    assert voyage.read(session, campaign_id) is None


def test_a_hold_takes_so_much_and_a_port_has_so_much(session: Session) -> None:
    campaign_id = owner(session, "keelboat")
    with pytest.raises(ConflictError):
        voyage.load(session, campaign_id, "grain", 2)
    voyage.load(session, campaign_id, "ginger", 1)
    big = owner(session)
    with pytest.raises(ConflictError):
        voyage.load(session, big, "silver", 5)
    voyage.load(session, big, "silver", 4)
    with pytest.raises(ConflictError):
        voyage.load(session, big, "silver", 1)


def test_what_was_bought_here_is_not_sold_here(session: Session) -> None:
    campaign_id = owner(session)
    voyage.load(session, campaign_id, "wine", 10)
    with pytest.raises(ConflictError):
        voyage.unload(session, campaign_id)


def test_repairs_by_the_book(session: Session) -> None:
    campaign_id = owner(session)
    ship(session, campaign_id, hp=260)
    before, day = gold(session, campaign_id), current_time(session, campaign_id)[0]
    voyage.repair(session, campaign_id)
    assert ship(session, campaign_id)["hp"] == 300
    assert gold(session, campaign_id) == before - 800
    assert current_time(session, campaign_id)[0] == day + 4


def test_sold_she_fetches_half(session: Session) -> None:
    campaign_id = owner(session)
    voyage.sell_her(session, campaign_id)
    assert gold(session, campaign_id) == 55_000 and voyage.read(session, campaign_id) is None


# --- At sea ---


def test_there_and_landed(session: Session) -> None:
    campaign_id = owner(session)
    voyage.load(session, campaign_id, "wine", 20)
    voyage.set_sail(session, campaign_id, "gullhaven")
    assert voyage.aboard(session, campaign_id)
    assert (
        "Only the game sails her"
        in build_campaign_context(session, campaign_id, turn_limit=5).world.ship
    )
    before, day = gold(session, campaign_id), current_time(session, campaign_id)[0]
    voyage.sail_on(session, campaign_id, Dice())
    state = ship(session, campaign_id)
    assert state["port"] == "gullhaven" and not state["voyage"]
    assert current_time(session, campaign_id)[0] == day + 4
    assert gold(session, campaign_id) == before - 4 * 40
    where = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).one()
    assert where.current_location == "The harbour at Gullhaven"
    out = voyage.unload(session, campaign_id, Always(15))
    assert out["profit"] > 0 and not ship(session, campaign_id)["cargo"]


def test_the_wind_blows_as_it_likes(session: Session) -> None:
    slow, fast = owner(session), owner(session)
    for campaign_id in (slow, fast):
        voyage.set_sail(session, campaign_id, "vashti")
    voyage.sail_on(session, slow, Dice(wind=1))
    voyage.sail_on(session, fast, Dice(wind=6))
    assert ship(session, slow)["voyage"]["left"] > ship(session, fast)["voyage"]["left"]


def test_nothing_goes_on_until_the_captain_decides(session: Session) -> None:
    campaign_id = owner(session)
    voyage.set_sail(session, campaign_id, "vashti")
    voyage.sail_on(session, campaign_id, Dice(luck=1, rest=1))
    seen = voyage.view(session, campaign_id)["voyage"]
    assert seen["event"] and len(seen["event"]["choices"]) >= 2
    with pytest.raises(ConflictError):
        voyage.sail_on(session, campaign_id)
    voyage.choose(session, campaign_id, 0, Always(20))
    assert voyage.view(session, campaign_id) is not None


def test_a_storm_hurts_her_and_a_scratch_does_not(session: Session) -> None:
    campaign_id = owner(session)
    at_sea(session, campaign_id, "storm")
    voyage.choose(session, campaign_id, 0, Dice(luck=1, rest=5, wind=5))
    assert ship(session, campaign_id)["hp"] == 270  # 6d10, fives
    state = ship(session, campaign_id)
    state["voyage"]["event"] = "rival"
    ship(session, campaign_id, voyage=state["voyage"])
    voyage.choose(session, campaign_id, 0, Dice(luck=1, rest=5, wind=5))
    assert ship(session, campaign_id)["hp"] == 270  # 2d10 is under her threshold


def test_at_nothing_she_goes_down_with_all_that_is_in_her(session: Session) -> None:
    campaign_id = owner(session)
    voyage.load(session, campaign_id, "wine", 20)
    at_sea(session, campaign_id, "reef")
    ship(session, campaign_id, hp=20)
    line = voyage.choose(session, campaign_id, 0, Dice(luck=2, rest=5))
    assert "goes down" in line and voyage.read(session, campaign_id) is None
    where = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).one()
    assert where.current_location.startswith("A beach near ")
    assert "the sea has her" in voyage.told_of(session, campaign_id)


def test_pirates_are_fought_on_deck_and_nobody_runs_from_a_ship(session: Session) -> None:
    campaign_id = owner(session)
    at_sea(session, campaign_id, "pirates")
    voyage.choose(session, campaign_id, 1)
    fight = active_encounter(session, campaign_id)
    assert fight is not None
    before = gold(session, campaign_id)
    for foe in session.exec(select(Combatant).where(Combatant.encounter_id == fight.id, Combatant.side == "enemy")).all():  # fmt: skip
        foe.defeated, foe.current_hp, foe.resources_json = (
            True,
            0,
            json.dumps({"fled": True, "enemy_key": "bandit"}),
        )
        session.add(foe)
    fight.status = "victory"
    session.add(fight)
    session.commit()
    chase.after_the_fight(session, fight)
    assert chase.view(session, campaign_id) is None
    voyage.sail_on(session, campaign_id, Dice())
    assert gold(session, campaign_id) > before - 400
    assert "What they had aboard is yours" in " ".join(session.exec(select(Turn.content)).all())


def test_the_ballistas_speak_first_and_leave_somebody_for_the_hero(session: Session) -> None:
    campaign_id = owner(session, "warship", level=9)
    at_sea(session, campaign_id, "pirates")
    voyage.choose(session, campaign_id, 1)
    fight = active_encounter(session, campaign_id)
    foes = [one for one in session.exec(select(Combatant).where(Combatant.encounter_id == fight.id)).all() if one.side == "enemy"]  # fmt: skip
    assert any(not one.defeated and one.current_hp > 0 for one in foes)
    assert "The ballistas speak first" in " ".join(session.exec(select(Turn.content)).all())


def test_beaten_they_take_half(session: Session) -> None:
    campaign_id = owner(session)
    voyage.load(session, campaign_id, "wine", 20)
    at_sea(session, campaign_id, "pirates", to="vashti")
    voyage.choose(session, campaign_id, 1)
    fight = session.get(Encounter, active_encounter(session, campaign_id).id)
    fight.status = "fled"
    session.add(fight)
    session.commit()
    voyage.sail_on(session, campaign_id, Dice())
    assert ship(session, campaign_id)["cargo"][0]["count"] == 10


def test_unpaid_the_crew_comes_with_its_hats_in_its_hands(session: Session) -> None:
    campaign_id = owner(session, gold=10_050)
    voyage.set_sail(session, campaign_id, "vashti")
    voyage.sail_on(session, campaign_id, Dice())
    assert ship(session, campaign_id)["crew"] == 4
    ship(session, campaign_id, crew=1)
    voyage.sail_on(session, campaign_id, Dice(luck=1))
    assert ship(session, campaign_id)["voyage"]["event"] == "mutiny"


@pytest.mark.parametrize("key", list(events.EVENT))
@pytest.mark.parametrize("luck", [1, 20])
def test_every_event_every_way(session: Session, key: str, luck: int) -> None:
    for way in range(len(events.EVENT[key].choices)):
        campaign_id = owner(session)
        voyage.load(session, campaign_id, "wine", 30)
        at_sea(session, campaign_id, key, to="vashti")
        line = voyage.choose(session, campaign_id, way, Dice(luck=luck, rest=1 if luck == 1 else 3))
        assert line and "{" not in line
        assert voyage.view(session, campaign_id)["owned"]
        hero = protagonist(session, campaign_id)
        assert hero.current_hp > 0
        for entry in json.loads(hero.inventory_json):
            assert parse_entry(entry) is not None, entry


def test_a_sailor_knows_a_ship(session: Session) -> None:
    """Two dice and the better of them, for whoever grew up on one."""
    campaign_id = owner(session)
    hero = protagonist(session, campaign_id)
    assert not voyage._old_salt(hero)
    hero.resources_json = json.dumps(
        {**json.loads(hero.resources_json or "{}"), "background": "sailor"}
    )
    session.add(hero)
    session.commit()
    assert voyage._old_salt(hero)
    at_sea(session, campaign_id, "reef")
    assert "the better of" in voyage.choose(session, campaign_id, 0, Always(20))


def test_the_story_cannot_put_the_hero_ashore(session: Session) -> None:
    campaign_id = owner(session)
    voyage.set_sail(session, campaign_id, "vashti")
    assert voyage.place_at_sea(session, campaign_id) == "Aboard the Second Thoughts, at sea"
    voyage.sail_on(session, campaign_id, Dice())
    where = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).one()
    assert where.current_location == "Aboard the Second Thoughts, at sea"


def test_the_harbor_over_the_sea_is_still_over_the_sea(session) -> None:
    cid = harbour(session)
    at = "The harbour at the Isle of Bells"
    assert voyage.in_port(session, cid, at, "The harbor", "") == "The harbor"  # no ship, no sea
    voyage.buy(session, cid, "sailing_ship")
    assert voyage.in_port(session, cid, "The harbour, Riverbend", "The market", "") == "The market"
    state = voyage.read(session, cid)
    state["port"] = "isle_of_bells"
    voyage._put(session, cid, state)
    there = voyage.in_port(session, cid, at, "The harbor", "You step off the gangplank.")
    assert there == "The harbor, The Isle of Bells"
    assert (
        voyage.in_port(session, cid, there, "The monastery", "")
        == "The monastery, The Isle of Bells"
    )
    assert voyage.in_port(session, cid, at, at, "") == at
    assert voyage.in_port(session, cid, at, "Riverbend", "You teleport away.") == "Riverbend"
    assert voyage.in_port(session, cid, "Riverbend", "The market", "") == "The market"
    for place, here in ((there, True), ("The harbor", True), ("The monastery", False)):
        voyage._moves_to(session, cid, place)
        assert voyage._by_the_ship(session, cid, state) is here
