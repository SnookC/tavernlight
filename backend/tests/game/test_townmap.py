"""The town on one sheet: where things are, by the names they always have."""

from __future__ import annotations

import json
import random

import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ValidationError
from dndllm26.db.models import Campaign, CampaignAdventure, FallenHero, GameEvent, Turn, WorldState
from dndllm26.game import townmap
from dndllm26.game.campaigns import add_event, build_campaign_context, campaign_detail
from dndllm26.game.clock import _set
from dndllm26.game.holdings import BOUGHT, HOLDINGS, RENAMED, TROUBLE
from dndllm26.game.prompts import build_dm_prompt
from dndllm26.game.traders import _of_place
from tests.game.party import protagonist
from tests.game.test_journeys import out

CORAS = (
    "Grand Bazaar|Counting House|Harbor|The Second-Best Inn|Elara's Shop|the docks|Cora's Counting House|"
    "The Spice Exchange|wrecked ship|Silver Mine|Moonlit Wonders|Outskirts near wrecked ship|Hidden cache tunnel|"
    "Tansy's Other Corner|Hadrak Goldvein's residence|Old lighthouse|crooked tower|The Flying Barrel|Cliffs|Town Hall|"
    "Founder's Tomb|Zephyr Stonecut|Mayor Wat Pickering's office|Leaning belfry|Monastery|Crow's Nest Farm|"
    "mill by the weir|walled garden|miller's house|The Bonesetter's Hut, in the marshes|Cartwright's End|"
    "City of gold under a mountain|On the trail of Auntie Dusk, in the marshes|Salt Flats of Orr|"
    "Lower theatre of the old anatomy school|Tobias Grey's office"
).split("|")


def town(session: Session, *been: str, setting: str = "A rich trading city with markets and banks.") -> int:  # fmt: skip
    cid = out(session, "", level=5, food=9)
    campaign = session.get(Campaign, cid)
    campaign.setting = setting
    session.add(campaign)
    for place in been:
        add_event(session, cid, "choices_updated", {"location": place, "choices": []})
    state = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).first()
    if been:
        state.current_location = been[-1]
        session.add(state)
    _set(session, cid, 3, "morning")
    session.commit()
    return cid


def by_name(session: Session, cid: int) -> dict[str, dict]:
    return {one["name"]: one for one in townmap.view(session, cid)["places"]}


@pytest.mark.parametrize("kind", townmap.KINDS, ids=lambda kind: kind.key)
def test_every_made_up_name_says_what_it_is(kind: townmap.Kind) -> None:
    """ "Ember and Daughter" is no smithy to the market, which goes by the word for it."""
    for name in kind.names:
        first = next((one for one, finds in townmap._FINDS if finds.search(name)), None)
        assert first is kind, (name, first and first.key)
        assert not townmap._FAR.search(name)
        if kind.key in {"arms", "potions", "magic", "inn", "stables"}:
            assert kind.key in _of_place(name), name
    assert kind.quarter in {"heart", "hill", "lower", "water", "gate"} and kind.what and kind.keeper
    assert bool(kind.panel) == bool(kind.opens)


def test_what_the_story_has_named_keeps_its_name_and_finds_its_place(engine) -> None:
    with Session(engine) as session:
        cid = town(session, *CORAS)
        found = by_name(session, cid)
        kinds = {name: one["kind"] for name, one in found.items()}
        assert kinds["Grand Bazaar"] == "market" and kinds["The Second-Best Inn"] == "inn"
        assert kinds["Moonlit Wonders"] == "magic" and kinds["Town Hall"] == "hall"
        assert kinds["Harbor"] == "harbor" and kinds["Elara's Shop"] == "door"
        assert kinds["Crow's Nest Farm"] == "outside" and kinds["Old lighthouse"] == "outside"
        # A school with a theater in it isn't the theater; and there's one of each thing, and not two.
        assert kinds["Lower theatre of the old anatomy school"] == "door"
        assert [one["kind"] for one in found.values()].count("market") == 1
        # What is far away is on the other map, and who is a person is on neither.
        for gone in ("Salt Flats of Orr", "City of gold under a mountain", "Hidden cache tunnel"):
            assert gone not in found
        assert found["Tobias Grey's office"]["here"]
        assert sum(one["here"] for one in found.values()) == 1
        # What nobody has been to has a name all the same, and somebody in it.
        smithy = next(one for one in found.values() if one["kind"] == "arms")
        assert smithy["new"] and smithy["keeper"] and not found["Grand Bazaar"]["keeper"]


def test_it_is_the_same_town_tomorrow(engine) -> None:
    with Session(engine) as session:
        cid = town(session, "Grand Bazaar")
        before = by_name(session, cid)
        _set(session, cid, 40, "evening")
        add_event(session, cid, "choices_updated", {"location": "Elara's Shop", "choices": []})
        session.commit()
        after = by_name(session, cid)
        assert set(before) <= set(after)
        for name, one in before.items():
            assert (one["kind"], one["keeper"]) == (after[name]["kind"], after[name]["keeper"])
        # Only what's going on is another matter.
        assert after[next(n for n, o in after.items() if o["kind"] == "inn")]["busy"]
        _set(session, cid, 40, "night")
        session.commit()
        late = by_name(session, cid)
        assert late["Grand Bazaar"]["shut"] and not after["Grand Bazaar"]["shut"]
        assert not any(
            one["shut"] for one in late.values() if one["kind"] in {"inn", "watch", "temple"}
        )


@pytest.mark.parametrize(
    ("name", "said"),
    [
        ("Harbor", "the harbor"), ("The Second-Best Inn", "the Second-Best Inn"), ("Elara's Shop", "Elara's Shop"),
        ("Grand Bazaar", "the Grand Bazaar"), ("Tobias Grey's office", "Tobias Grey's office"),
        ("Leaning belfry", "the leaning belfry"), ("mill by the weir", "the mill by the weir"),
        ("the docks", "the docks"), ("Moonlit Wonders", "the Moonlit Wonders"),
    ],
)  # fmt: skip
def test_a_move_says_the_name_as_people_do(name: str, said: str) -> None:
    assert townmap._with_the(name) == said


def test_a_village_has_less_and_a_desert_has_nothing(engine) -> None:
    with Session(engine) as session:
        small = town(session, setting="A quiet village in the hills.")
        drawn = townmap.view(session, small)
        assert drawn["size"] == "village"
        assert not {"bank", "theater", "harbor", "pit"} & {one["kind"] for one in drawn["places"]}
        cid = town(session, setting="The bones of a dead god, in space.")
        session.exec(select(WorldState).where(WorldState.campaign_id == cid)).first()
        for event in session.exec(select(GameEvent).where(GameEvent.campaign_id == cid)).all():
            if event.event_type == "choices_updated":
                session.delete(event)
        session.commit()
        assert townmap.view(session, cid) is None and townmap.for_the_gm(session, cid) == ""


def test_what_is_mine_is_marked_and_trouble_shows(engine) -> None:
    with Session(engine) as session:
        cid = town(session, "Grand Bazaar", "The Spice Exchange")
        add_event(session, cid, BOUGHT, {"key": "spice"})
        add_event(session, cid, TROUBLE, {"key": "spice"})
        session.commit()
        spice = by_name(session, cid)["The Spice Exchange"]
        assert spice["mine"] and spice["trouble"] and spice["panel"] == "business"


def test_the_dead_lie_in_the_graveyard(engine) -> None:
    with Session(engine) as session:
        cid = town(session, "Grand Bazaar")
        session.add(
            FallenHero(
                campaign_id=cid, name="Bram Ashby", ancestry="Human", character_class="Fighter", level=3,
                role="companion", fate="Fell at the mill.",
            )
        )  # fmt: skip
        session.commit()
        yard = next(one for one in by_name(session, cid).values() if one["kind"] == "yard")
        assert yard["notes"] == ["Here lies Bram Ashby."]


def test_the_town_is_called_what_the_story_or_the_player_calls_it(engine) -> None:
    with Session(engine) as session:
        cid = town(session, "Grand Bazaar")
        assert townmap.view(session, cid)["name"] == ""
        for _ in range(4):  # a fair while into the story
            session.add(
                Turn(campaign_id=cid, speaker="DM", content="A cup of tea, and a bit of rain.")
            )
        session.add(Turn(campaign_id=cid, speaker="DM", content="He comes from the town of Ashby."))
        session.commit()
        assert townmap.view(session, cid)["name"] == ""  # said once, and it may be anywhere
        for _ in range(2):
            session.add(
                Turn(
                    campaign_id=cid,
                    speaker="DM",
                    content="The city of Brindleford wakes around you.",
                )
            )
        session.commit()
        assert townmap.view(session, cid)["name"] == "Brindleford"
        townmap.call_it(session, cid, "  Lantern   Gate ")
        assert townmap.view(session, cid)["name"] == "Lantern Gate"
        assert "The town is Lantern Gate." in townmap.for_the_gm(session, cid)
        with pytest.raises(ValidationError):
            townmap.call_it(session, cid, "...")
        townmap.call_it(session, cid, "")
        assert townmap.view(session, cid)["name"] == "Brindleford"


def test_how_the_tale_opens_names_the_town(engine) -> None:
    with Session(engine) as session:
        cid = town(session, "Grand Bazaar")
        told = "You stand in the Grand Market, in the heart of the trading city of Eldoria."
        session.add(Turn(campaign_id=cid, speaker="DM", content=told))
        session.commit()
        assert townmap.view(session, cid)["name"] == "Eldoria"


def test_the_storyteller_knows_the_names_and_who_stands_there(engine) -> None:
    with Session(engine) as session:
        cid = town(session, "Grand Bazaar")
        context = build_campaign_context(session, cid, turn_limit=5)
        told = build_dm_prompt(context, "I go to the smithy.", [])[1]
        smithy = next(one for one in by_name(session, cid).values() if one["kind"] == "arms")
        assert f"the smithy is {smithy['name']}" in told and "the market is Grand Bazaar" in told
        assert smithy["keeper"].split(",")[0] in told
        quiet = build_dm_prompt(context, "I think about the smithy.", [])[1]
        assert smithy["keeper"].split(",")[0] not in quiet


def test_going_back_from_the_wild_says_so(engine) -> None:
    with Session(engine) as session:
        cid = town(session, "Grand Bazaar", "a clearing in the deep forest")
        drawn = townmap.view(session, cid)
        assert not drawn["in_town"]
        bazaar = next(one for one in drawn["places"] if one["name"] == "Grand Bazaar")
        assert bazaar["say"] == "I go back to town, to the Grand Bazaar."


def test_the_detail_has_the_town(engine) -> None:
    with Session(engine) as session:
        cid = town(session, *random.Random(1).sample(CORAS, 12))
        drawn = campaign_detail(session, cid, turn_limit=5)["town"]
        assert drawn["places"] and json.dumps(drawn)
        keys = [one["key"] for one in drawn["places"]]
        assert len(keys) == len(set(keys))
        assert protagonist(session, cid)


def test_the_theater_is_the_one_i_own(engine) -> None:
    with Session(engine) as session:
        cid = town(session, "Grand Bazaar", "Harbor")
        names = ("The Gilded Mask Theater", "The Silver Fleet", "A Valley, with Everything in It")
        for holding, title in zip(HOLDINGS, names, strict=False):
            add_event(session, cid, BOUGHT, {"key": holding.key})
            add_event(session, cid, RENAMED, {"key": holding.key, "title": title})
        session.commit()
        places = townmap.view(session, cid)["places"]
        theaters = [one for one in places if one["kind"] == "theater"]
        assert [one["name"] for one in theaters] == [names[0]] and theaters[0]["mine"]
        quarter = {one["name"]: one["quarter"] for one in places if one["mine"]}
        assert quarter == {names[0]: "heart", names[1]: "water", names[2]: "outside"}
        assert f"the theater is {names[0]}" in townmap.for_the_gm(session, cid)


def test_a_book_that_has_shown_no_town_has_no_map(engine) -> None:
    with Session(engine) as session:
        cid = town(session, setting="A harbor town in the fog.")
        assert townmap.view(session, cid)["places"]
        for event in session.exec(select(GameEvent).where(GameEvent.campaign_id == cid)).all():
            if event.event_type == "choices_updated":
                session.delete(event)
        session.add(CampaignAdventure(campaign_id=cid, document_id=1))
        session.commit()
        assert townmap.view(session, cid) is None
