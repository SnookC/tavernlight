"""Through a door to another world, and back: the doors, the laws, what goes wrong, what's given, and the bill."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError, ValidationError
from dndllm26.db.models import Encounter
from dndllm26.game import combat
from dndllm26.game.campaigns import build_campaign_context
from dndllm26.game.clock import _set, current_time
from dndllm26.game.exhaustion import exhaustion_level
from dndllm26.game.journeys import travel
from dndllm26.game.skills import SKILL_ABILITIES
from dndllm26.game.stories.shape import LADDERS
from dndllm26.game.worlds import visit
from dndllm26.game.worlds.planes import WORLD, WORLDS
from tests.game.party import protagonist
from tests.game.test_journeys import out as on_the_road


class Dice:
    def __init__(self, twenty: int = 20, rest: int = 0) -> None:
        self.twenty, self.rest = twenty, rest

    def randint(self, low: int, high: int) -> int:
        return self.twenty if high == 20 else self.rest or (low + high) // 2


@pytest.fixture
def session(engine):
    with Session(engine) as one:
        yield one


@pytest.fixture(autouse=True)
def calm(monkeypatch):
    monkeypatch.setattr(combat, "run_opening_turns", lambda *_: [])
    monkeypatch.setattr("dndllm26.game.clock.weather_for", lambda *_: "overcast")


def through(session: Session, key: str, monkeypatch, *, level: int = 17, scene: str = "", gold: int = 1000) -> int:  # fmt: skip
    cid = on_the_road(session, "", level=level)
    hero = protagonist(session, cid)
    hero.inventory_json = json.dumps(["longsword", f"{gold} gp"])
    session.add(hero)
    session.commit()
    monkeypatch.setattr(visit, "open_doors", lambda *_: list(WORLDS))
    visit.enter(session, cid, key)
    if scene:
        state = visit.read(session, cid)
        rest = [one.key for one in WORLD[key].scenes if one.key != scene]
        state["visit"]["order"] = [scene, *rest][: visit.MEETINGS]
        visit._put(session, cid, state)
        session.commit()
    return cid


def now(session: Session, cid: int) -> dict:
    return visit.read(session, cid)["visit"]


def test_the_worlds_are_whole() -> None:
    assert len(WORLD) == len(WORLDS) == 8
    laws = {one.law for one in WORLDS}
    assert laws == {"hours", "weight", "tens", "again", "clauses", "whim", "heat", "thought"}
    for world in WORLDS:
        assert len(world.scenes) == 6 and len(world.gifts) == 3, world.key
        for scene in world.scenes:
            assert len(scene.ways) == 3, scene.key
            for way in scene.ways:
                assert bool(way.skill) == bool(way.bad), (scene.key, way.label)
                assert not way.skill or way.skill in SKILL_ABILITIES, way.skill
                assert way.good.marks or way.good.gift, (scene.key, way.label)
                if way.bad and world.law != "again":
                    assert way.bad.strand == -1, (scene.key, way.label)
                for end in filter(None, (way.good, way.bad)):
                    assert end.said and (not end.fight or end.fight in LADDERS)


def test_doors_come_and_go(session) -> None:
    cid = on_the_road(session, "", level=4)
    assert visit.view(session, cid) is None
    hero = protagonist(session, cid)
    hero.level = 17
    session.add(hero)
    session.commit()
    seen = []
    for turn in range(1, 9):
        _set(session, cid, turn * 10, "morning")
        doors = visit.view(session, cid)["doors"]
        assert len(doors) == 1
        seen.append(doors[0]["key"])
    assert len(set(seen)) >= 6, "they take turns"
    hero.inventory_json = json.dumps(["amulet of the planes"])
    session.add(hero)
    session.commit()
    assert len(visit.view(session, cid)["doors"]) == 8


def test_there_and_back_with_a_blessing(session, monkeypatch) -> None:
    cid = through(session, "bright", monkeypatch, scene="name")
    assert travel.afoot(session, cid) and "Bright Wood" in travel.place_out_there(session, cid)
    assert "law there" in build_campaign_context(session, cid, turn_limit=4).world.elsewhere
    with pytest.raises(ConflictError, match="through a door already"):
        visit.enter(session, cid, "grey")
    for _scene in range(5):
        way = next(i for i, one in enumerate(visit._scene(now(session, cid)).ways) if one.skill)
        visit.choose(session, cid, way, dice=Dice(20))
    assert now(session, cid)["stage"] == "heart" and now(session, cid)["marks"] == 5
    day = current_time(session, cid)[0]
    said = visit.ask(session, cid, 2, Dice(3))
    assert "blessing of" in said and "the same bell's still ringing" in said
    assert "forgotten all of it" in said
    assert not travel.afoot(session, cid) and current_time(session, cid)[0] == day
    assert visit.been_through(session, cid) == {"worlds": 1, "blessed": 1, "shopped": 0}
    assert "blessing of" in protagonist(session, cid).inventory_json


def test_an_hour_there_may_be_forty_days(session, monkeypatch) -> None:
    cid = through(session, "bright", monkeypatch)
    day = current_time(session, cid)[0]
    assert "40 days later" in visit.leave(session, cid, Dice(20))
    assert current_time(session, cid)[0] == day + 40


def test_three_strands_and_out(session, monkeypatch) -> None:
    cid = through(session, "unmade", monkeypatch, scene="ground", gold=0)
    said = ""
    for _scene in range(3):
        way = next(
            i for i, one in enumerate(visit._scene(now(session, cid)).ways)
            if one.skill and not one.bad.fight
        )  # fmt: skip
        said = visit.choose(session, cid, way, dice=Dice(1, 6))
    assert "stall of fish" in said and visit.read(session, cid)["visit"] is None
    assert visit.read(session, cid)["been"]["unmade"]["lost"]


def test_no_luck_in_the_works(session, monkeypatch) -> None:
    cid = through(session, "works", monkeypatch, scene="queue")
    ways = visit.view(session, cid)["visit"]["ways"]
    assert all("against" in one["how"] and "do" in one["how"] for one in ways)
    for twenty in (1, 20):
        over, shown = visit._tries(session, cid, now(session, cid), WORLD["works"], "Stealth", 14, Dice(twenty))  # fmt: skip
        assert "Stealth 10" in shown and over == visit._tries(session, cid, now(session, cid), WORLD["works"], "Stealth", 14, Dice(10))[0]  # fmt: skip


def test_it_weighs_on_you(session, monkeypatch) -> None:
    cid = through(session, "grey", monkeypatch, scene="lamplighter")
    said = visit.choose(session, cid, 2, dice=Dice(1))
    assert "next thing will be harder" in said and now(session, cid)["heavy"]
    _over, shown = visit._tries(session, cid, now(session, cid), WORLD["grey"], "Stealth", 14, Dice(10))  # fmt: skip
    assert "the worse of" in shown


def test_nobody_stays_down_in_the_hall(session, monkeypatch) -> None:
    cid = through(session, "hall", monkeypatch, scene="bench")
    day = current_time(session, cid)[0]
    said = visit.choose(session, cid, 0, dice=Dice(1))
    there = now(session, cid)
    assert "wake at dawn" in said and there["at"] == 0 and there["strands"] == 3
    assert there["days"] == 1 and current_time(session, cid)[0] == day + 1


def test_everything_can_be_signed_for(session, monkeypatch) -> None:
    cid = through(session, "courts", monkeypatch, scene="waiting", gold=1000)
    for _scene in range(3):
        said = visit.choose(session, cid, 0, sign=True, dice=Dice(1))
        assert "signed for: clause" in said
    assert now(session, cid)["marks"] == 3
    said = visit.leave(session, cid)
    assert "the taste of strawberries" in said and "(100 gp)" in said
    hero = protagonist(session, cid)
    assert travel._purse(hero) == 900 and exhaustion_level(hero) == 1


def test_nobody_signs_anywhere_else(session, monkeypatch) -> None:
    cid = through(session, "hall", monkeypatch)
    with pytest.raises(ValidationError, match="pen"):
        visit.choose(session, cid, 0, sign=True)


def test_the_heat(session, monkeypatch) -> None:
    cid = through(session, "brass", monkeypatch, scene="gate")
    said = visit.choose(session, cid, 2, dice=Dice(1))
    assert "The heat, DC 8" in said and "(exhaustion level 1)" in said
    assert now(session, cid)["heat"] == 1


def test_the_white_awning(session, monkeypatch) -> None:
    cid = through(session, "brass", monkeypatch, gold=500_000)
    state = visit.read(session, cid)
    state["visit"] |= {"stage": "heart", "marks": 2}
    visit._put(session, cid, state)
    session.commit()
    visit.ask(session, cid, 1)
    shelf = visit.view(session, cid)["visit"]["ways"]
    assert len(shelf) == 5 and shelf[-1]["how"] == "200,000 gp"
    visit.buy(session, cid, 4)
    assert travel._purse(protagonist(session, cid)) == 300_000
    with pytest.raises(ConflictError, match="only the one"):
        visit.buy(session, cid, 4)
    visit.leave(session, cid)
    assert visit.been_through(session, cid)["shopped"] == 1


def test_by_thinking(session, monkeypatch) -> None:
    cid = through(session, "silver", monkeypatch)
    hero = protagonist(session, cid)
    world = WORLD["silver"]
    assert visit._bonus(hero, "Athletics", world) >= max(
        visit._bonus(hero, "Athletics", WORLD["hall"]) - 9, 0
    )
    _over, shown = visit._tries(session, cid, now(session, cid), world, "Arcana", 18, Dice(10))
    assert "by thinking" in shown


def test_it_comes_to_blows_there(session, monkeypatch) -> None:
    cid = through(session, "bright", monkeypatch, scene="hunt")
    visit.choose(session, cid, 2)
    fight = session.exec(select(Encounter).where(Encounter.campaign_id == cid)).one()
    assert visit.view(session, cid)["visit"]["fight"]
    for status, marks, strands in (("victory", 1, 3), ("fled", 0, 2)):
        fight.status = status
        session.add(fight)
        session.commit()
        there = now(session, cid)
        assert (there["marks"], there["strands"], there["at"]) == (marks, strands, 1)
