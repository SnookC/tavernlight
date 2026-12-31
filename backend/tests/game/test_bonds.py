"""What's between the hero and the people who come along: loyalty, stories by the fire, and going there together."""

from __future__ import annotations

import json
import re

import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError
from dndllm26.db.models import Character, Turn, WorldState
from dndllm26.game import bonds, tales
from dndllm26.game.campaigns import build_campaign_context
from dndllm26.game.catalog import CLASSES, SKILL_ABILITIES
from dndllm26.game.clock import _set
from dndllm26.game.feats import feats_of
from tests.game.party import make_party, protagonist
from tests.game.test_bones import Dice


@pytest.fixture
def session(engine):
    with Session(engine) as one:
        yield one


class Always:
    """The same roll every time, or the highest there is."""

    def __init__(self, roll: int) -> None:
        self.roll = roll

    def randint(self, _a: int, b: int) -> int:
        return min(self.roll, b)


def road(session: Session, *, companions: int = 1, level: int = 5, charisma: int = 14) -> int:
    campaign_id = make_party(session, companions=companions)
    for one in session.exec(select(Character).where(Character.campaign_id == campaign_id)).all():
        one.level, one.max_hp, one.current_hp, one.charisma = level, 40, 40, 10
        if one.role == "protagonist":
            one.charisma, one.inventory_json = charisma, json.dumps(["dagger", "5000 gp"])
        session.add(one)
    _set(session, campaign_id, 3, "night")
    session.commit()
    return campaign_id


def mates(session: Session, campaign_id: int) -> list[Character]:
    return bonds.friends(session, campaign_id)


def nights(session: Session, campaign_id: int, first: int, last: int) -> list[str]:
    said = []
    for day in range(first, last + 1):
        _set(session, campaign_id, day, "night")
        if line := bonds.by_the_fire(session, campaign_id):
            said.append(line)
        session.commit()
    return said


def stands_at(session: Session, campaign_id: int, place: str) -> None:
    state = session.exec(
        select(WorldState).where(WorldState.campaign_id == campaign_id)
    ).first() or WorldState(campaign_id=campaign_id)
    state.current_location = place
    session.add(state)
    session.commit()


def asked(session: Session, campaign_id: int, key: str = "bell") -> int:
    """Somebody whose story is known up to the asking."""
    one = mates(session, campaign_id)[0]
    bonds._write(
        session, campaign_id, what="met", who=one.id, name=one.name, tale=key, loyalty=7, day=1
    )
    for step in (1, 2, 3):
        bonds._write(session, campaign_id, what="told", who=one.id, step=step, day=step)
    session.commit()
    return one.id or 0


# --- The tales ---


def test_the_tales_are_whole() -> None:
    assert len(tales.TALES) >= 16 and len(tales.BY_KEY) == len(tales.TALES)
    assert len({one.place for one in tales.TALES}) == len(tales.TALES)
    for one in tales.TALES:
        assert set(one.suits) <= set(CLASSES), one.key
        assert len(one.ways) == 3, one.key
        for way in one.ways:
            assert way.who in {"companion", "hero", "gold"}
            assert way.skill in SKILL_ABILITIES if way.who != "gold" else way.gold > 0, one.key
        for text in (
            one.there,
            one.good,
            one.poor,
            *(w.label for w in one.ways),
            *(w.good for w in one.ways),
        ):
            told = text.format(name="Elira")
            assert "{" not in told and "}" not in told
        for text in (one.hint, one.truth, one.ask):
            assert "{" not in text and "“" not in text.replace("“You may as well", "").replace(
                "“it”", ""
            ).replace("“Bertrand's Own.”", ""), one.key
        assert one.place.removeprefix("the ").casefold() in one.ask.casefold(), one.key


def test_nobody_is_he_or_she_who_might_be_the_other() -> None:
    """The companion's own pronoun isn't known, so the endings name them."""
    for one in tales.TALES:
        for text in (one.there, one.good, one.poor, *(way.label for way in one.ways)):
            assert not re.search(
                r"\{name\}[^.“”;:]* (?:his|her|him|himself|herself) own\b", text
            ), one.key


def test_every_class_has_a_tale_that_was_written_for_it() -> None:
    written = {name for one in tales.TALES for name in one.suits}
    assert set(CLASSES) - written == set()


# --- By the fire ---


def test_loyalty_begins_at_half_the_highest_charisma(session: Session) -> None:
    campaign_id = road(session, charisma=17)
    bond = next(iter(bonds.meet(session, campaign_id).values()))
    assert bond.loyalty == 8 and bonds.most_loyal(session, campaign_id) == 17


def test_the_story_comes_in_three_parts_with_days_between(session: Session) -> None:
    campaign_id = road(session)
    said = nights(session, campaign_id, 3, 12)
    name = mates(session, campaign_id)[0].name
    tale = tales.BY_KEY[next(iter(bonds.meet(session, campaign_id).values())).tale]
    assert [one.split("“", 1)[1].rstrip("”") for one in said] == [tale.hint, tale.truth, tale.ask]
    assert all(one.startswith(f"{name}, by the fire: ") for one in said)
    seen = bonds.view(session, campaign_id)[0]
    assert seen["place"] == tale.place and not seen["here"] and seen["ways"] == []


def test_two_companions_tell_different_stories_and_only_one_asks_at_a_time(session: Session) -> None:  # fmt: skip
    campaign_id = road(session, companions=2)
    nights(session, campaign_id, 3, 18)
    both = list(bonds.meet(session, campaign_id).values())
    assert len({one.tale for one in both}) == 2
    assert sorted(one.step for one in both) == [2, 3]


def test_alone_there_is_nobody_to_talk(session: Session) -> None:
    campaign_id = road(session, companions=0)
    assert nights(session, campaign_id, 3, 9) == []
    assert bonds.view(session, campaign_id) == [] and bonds.line_for(session, campaign_id) == ""


def test_somebody_who_waits_too_long_stops_hoping(session: Session) -> None:
    campaign_id = road(session)
    who = asked(session, campaign_id)
    said = nights(session, campaign_id, 22, 30)
    assert len(said) == 1 and "hasn't said another word about the old ferry landing" in said[0]
    assert bonds.meet(session, campaign_id)[who].loyalty < 7


def test_with_nothing_left_they_go(session: Session) -> None:
    campaign_id = road(session)
    one = mates(session, campaign_id)[0]
    bonds.meet(session, campaign_id)
    line = bonds.moved(session, campaign_id, one.id or 0, -20, "You sold their horse.")
    assert "looking down the road" in line
    name = one.name
    gone = nights(session, campaign_id, 5, 5)
    assert gone and name in gone[0]
    assert mates(session, campaign_id) == []


def test_nobody_grows_more_loyal_than_the_book_allows(session: Session) -> None:
    campaign_id = road(session, charisma=12)
    one = mates(session, campaign_id)[0]
    bonds.meet(session, campaign_id)
    bonds.moved(session, campaign_id, one.id or 0, 30, "You did it all.")
    assert bonds.view(session, campaign_id)[0]["loyalty"] == 12


def test_a_gift_with_magic_in_it_counts_once(session: Session) -> None:
    campaign_id = road(session)
    one = mates(session, campaign_id)[0]
    before = bonds.meet(session, campaign_id)[one.id or 0].loyalty
    bonds.a_gift(session, campaign_id, one.id or 0, "rope")
    bonds.a_gift(session, campaign_id, one.id or 0, "healing potion")
    assert bonds.meet(session, campaign_id)[one.id or 0].loyalty == before
    for _ in range(3):
        bonds.a_gift(session, campaign_id, one.id or 0, "+1 longsword")
    assert bonds.meet(session, campaign_id)[one.id or 0].loyalty == before + 1


# --- Going there ---


def test_it_can_only_be_done_there(session: Session) -> None:
    campaign_id = road(session)
    who = asked(session, campaign_id)
    stands_at(session, campaign_id, "The Gilded Otter")
    with pytest.raises(ConflictError):
        bonds.go(session, campaign_id, who, 0, Always(20))
    stands_at(session, campaign_id, "The road to the old ferry landing")
    assert not bonds.view(session, campaign_id)[0]["here"]
    stands_at(session, campaign_id, "Old Ferry Landing, by the water")
    seen = bonds.view(session, campaign_id)[0]
    assert seen["here"] and len(seen["ways"]) == 3 and "nineteen names" in seen["there"]


def test_having_said_that_you_go_is_enough(session: Session) -> None:
    campaign_id = road(session)
    asked(session, campaign_id)
    stands_at(session, campaign_id, "Riverbend")
    seen = bonds.view(session, campaign_id)[0]
    assert not seen["here"]
    session.add(Turn(campaign_id=campaign_id, speaker="Player", content=seen["say"]))
    session.commit()
    assert bonds.view(session, campaign_id)[0]["here"]


def test_it_ends_well(session: Session) -> None:
    campaign_id = road(session)
    who = asked(session, campaign_id)
    stands_at(session, campaign_id, "the old ferry landing")
    one = session.get(Character, who)
    before = list(feats_of(one.resources_json))
    ending = bonds.go(session, campaign_id, who, 0, Dice(20, 19, 3))
    assert "nineteen names from the stone" in ending
    seen = bonds.view(session, campaign_id)[0]
    assert seen["ended"] == "good" and seen["loyalty"] == 10
    session.refresh(one)
    assert len(feats_of(one.resources_json)) == len(before) + 1
    with pytest.raises(ConflictError):
        bonds.go(session, campaign_id, who, 0, Always(20))


def test_it_ends_badly_and_still_it_was_done_together(session: Session) -> None:
    campaign_id = road(session)
    who = asked(session, campaign_id)
    stands_at(session, campaign_id, "the old ferry landing")
    one = session.get(Character, who)
    before = list(feats_of(one.resources_json))
    ending = bonds.go(session, campaign_id, who, 1, Dice(1))
    assert "turn their backs" in ending
    seen = bonds.view(session, campaign_id)[0]
    assert seen["ended"] == "poor" and seen["loyalty"] == 8
    session.refresh(one)
    assert feats_of(one.resources_json) == before


def test_money_can_do_it_and_costs_more_to_the_mighty(session: Session) -> None:
    campaign_id = road(session, level=5)
    who = asked(session, campaign_id, "brother")
    stands_at(session, campaign_id, "Stonegate Quarry")
    assert bonds.view(session, campaign_id)[0]["ways"][2]["how"] == "600 gp"
    ending = bonds.go(session, campaign_id, who, 2)
    assert "You've got fat" in ending
    assert "4400 gp" in json.loads(protagonist(session, campaign_id).inventory_json)


def test_a_poor_hero_keeps_the_money_and_the_chance(session: Session) -> None:
    campaign_id = road(session, level=5)
    who = asked(session, campaign_id, "brother")
    stands_at(session, campaign_id, "Stonegate quarry")
    hero = protagonist(session, campaign_id)
    hero.inventory_json = json.dumps(["20 gp"])
    session.add(hero)
    session.commit()
    with pytest.raises(ConflictError):
        bonds.go(session, campaign_id, who, 2)
    assert not bonds.view(session, campaign_id)[0]["ended"]


@pytest.mark.parametrize("key", list(tales.BY_KEY))
@pytest.mark.parametrize("won", [True, False])
def test_every_tale_can_be_played_out_every_way(session: Session, key: str, won: bool) -> None:
    for way in range(3):
        campaign_id = road(session)
        who = asked(session, campaign_id, key)
        stands_at(session, campaign_id, tales.BY_KEY[key].place)
        assert bonds.go(session, campaign_id, who, way, Always(20 if won else 1))
        assert bonds.line_for(session, campaign_id)


# --- What the storyteller hears ---


def test_the_storyteller_keeps_the_secret(session: Session) -> None:
    campaign_id = road(session)
    nights(session, campaign_id, 3, 5)
    told = build_campaign_context(session, campaign_id, turn_limit=8).world.bonds
    tale = tales.BY_KEY[next(iter(bonds.meet(session, campaign_id).values())).tale]
    assert "don't talk about" in told and tale.place not in told and tale.title not in told
    assert "has just rested" in told
    session.add(Turn(campaign_id=campaign_id, speaker="DM", content="The fire burns low."))
    session.commit()
    assert (
        "has just rested"
        not in build_campaign_context(session, campaign_id, turn_limit=8).world.bonds
    )


def test_running_from_somebody_on_the_ground_costs_dearly(session: Session) -> None:
    campaign_id = road(session)
    one = mates(session, campaign_id)[0]
    before = bonds.meet(session, campaign_id)[one.id or 0].loyalty
    bonds.left_behind(session, campaign_id, [one.name])
    assert bonds.meet(session, campaign_id)[one.id or 0].loyalty < before


def test_people_are_called_by_their_first_name_unless_it_is_a_title() -> None:
    assert bonds.first_name("Elira Vane") == "Elira"
    assert bonds.first_name("Sister Maud") == "Sister Maud"
