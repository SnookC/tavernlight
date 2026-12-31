"""The feasts of the year, and the contests that go with them."""

from __future__ import annotations

import json
from collections import Counter

import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError
from dndllm26.db.models import Turn, WorldState
from dndllm26.game.campaigns import build_campaign_context
from dndllm26.game.catalog import SKILL_ABILITIES
from dndllm26.game.clock import _set
from dndllm26.game.evening import bones, feasts, pit
from dndllm26.game.evening.calendar import FEASTS
from tests.game.party import protagonist
from tests.game.test_bones import Dice, gold, in_town


def on_day(session: Session, campaign_id: int, day: int, time: str = "afternoon") -> None:
    _set(session, campaign_id, day, time)
    session.commit()


def enter(session: Session, campaign_id: int, contest: int, how: str, *rolls: int) -> dict:
    return feasts.go(session, campaign_id, contest, how, dice=Dice(*rolls))


def test_every_skill_has_its_day_twice_a_year() -> None:
    skills = Counter(contest.skill for one in FEASTS for contest in one.contests)
    assert set(skills) == set(SKILL_ABILITIES)
    assert set(skills.values()) == {2}
    assert len({one.name for one in FEASTS}) == len(FEASTS) == 18


def test_there_is_a_feast_in_the_first_week_and_every_twenty_days(engine):
    with Session(engine) as session:
        campaign_id = in_town(session)
        kept = [day for day in range(1, 361) if feasts.on(campaign_id, day)]
        assert kept[0] <= 7 and len(kept) == 18
        assert {later - earlier for earlier, later in zip(kept, kept[1:], strict=False)} == {20}
        assert len({feasts.on(campaign_id, day).key for day in kept}) == 18
        assert feasts.on(campaign_id, kept[0]) == feasts.on(campaign_id, kept[0] + 360)
        assert feasts.on(1, kept[0]) != feasts.on(2, kept[0])  # another story, another year


def test_a_feast_is_announced_on_its_morning_and_the_storyteller_knows(engine):
    with Session(engine) as session:
        campaign_id = in_town(session)
        on_day(session, campaign_id, feasts.FIRST - 1)
        feast = feasts.on(campaign_id, feasts.FIRST)
        seen = feasts.view(session, campaign_id)
        assert seen["today"] is None and seen["next"] == {"name": feast.name, "days": 1}
        world = build_campaign_context(session, campaign_id, turn_limit=6).world
        assert feast.eve in world.feast and "omorrow" in world.feast
        on_day(session, campaign_id, feasts.FIRST, "morning")
        told = session.exec(select(Turn).where(Turn.speaker == "System")).all()
        assert any(feast.name in one.content for one in told)
        world = build_campaign_context(session, campaign_id, turn_limit=6).world
        assert feast.kept in world.feast


def test_far_from_town_there_is_no_feast(engine):
    with Session(engine) as session:
        campaign_id = in_town(session)
        state = session.exec(select(WorldState)).one()
        state.current_location = "Deep in the Thornwood"
        session.add(state)
        on_day(session, campaign_id, feasts.FIRST)
        assert not build_campaign_context(session, campaign_id, turn_limit=6).world.feast
        assert not feasts.view(session, campaign_id)["here"]
        with pytest.raises(ConflictError):
            enter(session, campaign_id, 0, "steady", 10)


def test_three_rounds_against_three_others(engine):
    with Session(engine) as session:
        campaign_id = in_town(session)
        on_day(session, campaign_id, feasts.FIRST)
        seen = enter(session, campaign_id, 0, "steady", 20, 1, 1, 1)
        contest = seen["contest"]
        assert contest["round"] == 1 and len(contest["standing"]) == 4
        assert contest["standing"][0]["you"] and contest["place"] is None
        with pytest.raises(ConflictError):
            enter(session, campaign_id, 1, "steady", 10, 10, 10, 10)  # one contest a feast
        enter(session, campaign_id, 0, "steady", 20, 1, 1, 1)
        seen = enter(session, campaign_id, 0, "steady", 20, 1, 1, 1)
        assert seen["contest"]["place"] == 1
        assert gold(session, campaign_id) == 20 + seen["contest"]["gold"] > 20
        hero = protagonist(session, campaign_id)
        feast = feasts.on(campaign_id, feasts.FIRST)
        assert feast.keepsake in " ".join(json.loads(hero.inventory_json))
        assert json.loads(hero.resources_json).get("inspiration")
        with pytest.raises(ConflictError):
            enter(session, campaign_id, 0, "steady", 10, 10, 10, 10)
        told = session.exec(select(Turn).where(Turn.speaker == "System")).all()
        assert any("first" in one.content and feast.name in one.content for one in told)


def test_the_last_one_home_gets_a_drink(engine):
    with Session(engine) as session:
        campaign_id = in_town(session)
        on_day(session, campaign_id, feasts.FIRST)
        for _round in range(3):
            seen = enter(session, campaign_id, 1, "steady", 1, 20, 20, 20)
        assert seen["contest"]["place"] == 4 and seen["contest"]["gold"] == 0
        assert gold(session, campaign_id) == 20


def test_going_all_out_takes_the_better_of_two_or_a_fall(engine):
    with Session(engine) as session:
        campaign_id = in_town(session)
        on_day(session, campaign_id, feasts.FIRST)
        seen = enter(session, campaign_id, 0, "all_out", 8, 17, 1, 1, 1)
        first = seen["contest"]["mine"][0]
        assert "the better of 8 and 17" in first["shown"]
        seen = enter(session, campaign_id, 0, "all_out", 19, 3, 1, 1, 1)
        assert seen["contest"]["mine"][1]["points"] == 0
        assert "3" in seen["contest"]["mine"][1]["shown"]


def test_some_feasts_double_what_the_pit_or_the_dice_pay(engine, monkeypatch):
    with Session(engine) as session:
        campaign_id = in_town(session)
        monkeypatch.setattr(bones, "regulars", lambda *_: ["orla"])
        purse = pit.view(session, campaign_id)["next"]["purse"]
        by_gift = {one.gift: one for one in FEASTS}
        monkeypatch.setattr(feasts, "today", lambda *_: by_gift["pit"])
        assert pit.view(session, campaign_id)["next"]["purse"] == 2 * purse
        monkeypatch.setattr(feasts, "today", lambda *_: by_gift["dice"])
        assert bones.table(session, campaign_id)["crown"] == 100
        bones.act(session, campaign_id, "deal", who="orla", stake=2, dice=Dice(6, 6, 6, 6, 6, 6))
        table = bones.act(session, campaign_id, "roll", dice=Dice(3))
        assert table["game"]["result"]["gold"] == 4


def test_a_contest_left_unfinished_ends_with_the_day(engine):
    with Session(engine) as session:
        campaign_id = in_town(session)
        on_day(session, campaign_id, feasts.FIRST)
        enter(session, campaign_id, 0, "steady", 20, 1, 1, 1)
        on_day(session, campaign_id, feasts.FIRST + feasts.EVERY)
        assert feasts.view(session, campaign_id)["contest"] is None
        assert enter(session, campaign_id, 0, "steady", 5, 5, 5, 5)["contest"]["round"] == 1


def test_deeds_of_the_evening(engine, monkeypatch):
    from dndllm26.game.campaigns import add_event
    from dndllm26.game.deeds import award_deeds

    with Session(engine) as session:
        campaign_id = in_town(session)
        assert not {one.id for one in award_deeds(session, campaign_id)} & {
            "sand", "last_name", "cleaned_out", "toast_of_the_town", "all_the_feasts", "down_and_back",
        }  # fmt: skip
        add_event(
            session, campaign_id, pit.OVER, {"encounter": 1, "rung": 1, "won": True, "day": 1}
        )
        add_event(
            session, campaign_id, pit.OVER, {"encounter": 2, "rung": 2, "won": False, "day": 2}
        )
        add_event(session, campaign_id, bones.AWAY, {"key": "orla", "until": 9, "why": "empty"})
        add_event(session, campaign_id, feasts.WON, {"feast": "beasts"})
        add_event(session, campaign_id, "delve", {"what": "won"})
        assert {one.id for one in award_deeds(session, campaign_id)} == {
            "sand", "cleaned_out", "toast_of_the_town", "down_and_back",
        }  # fmt: skip
        add_event(session, campaign_id, pit.TITLE, {"held": True})
        for one in FEASTS[:5]:
            add_event(session, campaign_id, feasts.WON, {"feast": one.key})
        assert {one.id for one in award_deeds(session, campaign_id)} == {
            "last_name", "all_the_feasts",
        }  # fmt: skip


def test_first_place_is_written_down(engine):
    from dndllm26.game.evening.common import every

    with Session(engine) as session:
        campaign_id = in_town(session)
        on_day(session, campaign_id, feasts.FIRST)
        for _round in range(3):
            enter(session, campaign_id, 0, "steady", 20, 1, 1, 1)
        assert len(every(session, campaign_id, feasts.WON)) == 1
        told = session.exec(select(Turn).where(Turn.speaker == "System")).all()
        assert any("Toast of the Town" in one.content for one in told)
