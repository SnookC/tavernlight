"""The neighbor comes for the land: the letter, four weeks, the day, and going home."""

from __future__ import annotations

import re

import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError
from dndllm26.db.models import Combatant, Encounter, Turn
from dndllm26.game import combat
from dndllm26.game.campaigns import build_campaign_context
from dndllm26.game.clock import current_time, sleep_until_morning
from dndllm26.game.realm import rule, war
from dndllm26.game.realm.field import FOES, MEASURES, MOMENT, MOMENTS
from dndllm26.game.realm.lands import LAND, WORK
from dndllm26.game.skills import SKILL_ABILITIES
from dndllm26.game.stories.shape import LADDERS
from tests.game.test_realm import Dice, chair


@pytest.fixture
def session(engine):
    with Session(engine) as one:
        yield one


@pytest.fixture(autouse=True)
def calm(monkeypatch):
    monkeypatch.setattr(combat, "run_opening_turns", lambda *_: [])


def _state(session: Session, cid: int) -> dict:
    return rule.read(session, cid)


def at_war(session: Session, stage: str = "letter", **changes) -> int:
    """A land of some size, with a war going on in it."""
    cid = chair(session, "harrow")
    state = _state(session, cid) | {"gold": 5_000, "card": None, "rank": 1}
    war.begin(cid, state, rule._day(session, cid))
    state["war"] |= {"stage": stage, **changes}
    rule._put(session, cid, state)
    session.commit()
    return cid


def test_everything_written_is_whole() -> None:
    assert set(FOES) == set(LAND) == set(war.THEIR_VILLAGES)
    assert len(MOMENT) == len(MOMENTS) and sum(one.when == "first" for one in MOMENTS) >= 3
    kept = {"", "drill", "scouted", "hired", "friends", "ditch", "fed", "magic"}
    for one in MOMENTS:
        assert 3 <= len(one.moves) <= 4, one.key
        assert one.at in {"left", "middle", "right", "behind", "front"}, one.key
        assert not one.work or one.work in WORK, one.key
        for move in one.moves:
            assert all(skill in SKILL_ABILITIES for skill in move.skills), one.key
            assert bool(move.skills) == bool(move.bad), (one.key, move.label)
            assert move.needs in kept and (not move.fight or move.fight in LADDERS), one.key
    for one in MEASURES:
        assert bool(one.skills) == bool(one.bad), one.key
    for foe in FOES.values():
        for text in (moment.title + moment.told + "".join(m.label + m.good.said for m in moment.moves) for moment in MOMENTS):  # fmt: skip
            assert "{" not in war._named(text, foe, {"men": 77, "foes": 412})


def test_nobody_writes_in_the_first_weeks_and_somebody_does_in_the_end(session) -> None:
    cid = chair(session, "harrow")
    state = _state(session, cid)
    first = next(day for day in range(7, 400, 7) if war.may_come(cid, state, day))
    assert (
        war.QUIET * 7 <= first - int(state["since"]) + 7
        and first <= int(state["since"]) + war.AT_LAST * 7 + 7
    )
    state["peace"] = first + 70
    assert not war.may_come(cid, state, first)
    state["taken"] = 3
    assert not any(war.may_come(cid, state, day) for day in range(7, 2000, 7))


def test_a_letter_may_be_answered_so_well_that_there_is_no_war(session) -> None:
    cid = at_war(session)
    said = rule.at_war(session, cid, "reply", 1, Dice(20))
    state = _state(session, cid)
    assert "framed" in said and state["war"] is None and state["won"][-1]["how"] == "talked"
    assert rule.view(session, cid)["land"]["peace"] >= 29
    assert "talked the Abbess out of a war" in rule.line_for(session, cid)
    assert rule.ruled(session, cid)["letters"] == 1


def test_a_bad_letter_cheers_them_up_and_only_one_is_written(session) -> None:
    cid = at_war(session)
    rule.at_war(session, cid, "reply", 1, Dice(1))
    assert (
        _state(session, cid)["war"]["stage"] == "ready"
        and _state(session, cid)["war"]["theirs"] == 7
    )
    with pytest.raises(ConflictError):
        rule.at_war(session, cid, "reply", 0)


def test_they_can_be_paid_to_stay_at_home(session) -> None:
    cid = at_war(session)
    before = _state(session, cid)
    rule.at_war(session, cid, "reply", 2)
    after = _state(session, cid)
    assert (
        after["gold"] == before["gold"] - 10 * rule.a_week(before)
        and after["love"] == before["love"] - 1
    )
    assert after["war"] is None and after["peace"] > rule._day(session, cid) + 200


def test_no_answer_is_an_answer(session) -> None:
    cid = at_war(session)
    for _night in range(8):
        sleep_until_morning(session, cid)
    assert _state(session, cid)["war"]["stage"] == "ready"


def test_the_two_of_them_at_noon(session) -> None:
    cid = at_war(session)
    rule.at_war(session, cid, "reply", 3)
    fight = session.exec(select(Encounter).where(Encounter.campaign_id == cid)).one()
    fight.status = "victory"
    session.add(fight)
    session.commit()
    land = rule.view(session, cid)["land"]
    assert land["war"]["stage"] == "over" and land["war"]["result"] == "duel"
    gold = land["gold"]
    rule.at_war(session, cid, "home", 0)
    state = _state(session, cid)
    assert state["war"] is None and state["gold"] > gold and not state.get("taken")


def test_four_weeks_and_then_they_are_there(session) -> None:
    cid = at_war(session, "ready")
    day = current_time(session, cid)[0]
    men = _state(session, cid)["war"]["men"]
    for what in ("call", "drill", "scout", "ditch"):
        rule.at_war(session, cid, f"prepare:{what}", 0, Dice(20))
    state = _state(session, cid)
    assert current_time(session, cid)[0] == day + 28
    assert state["war"]["stage"] == "field" and state["war"]["men"] > men
    assert (
        set(state["war"]["has"]) == {"call", "drill", "scouted", "ditch"}
        and state["war"]["line"] == 2
    )
    told = rule.view(session, cid)["land"]
    assert told["war"]["title"] == "The Day" and told["card"] is None
    with pytest.raises(ConflictError):
        rule.at_war(session, cid, "prepare:drill", 0)


def test_what_cant_be_paid_for_and_what_has_been_done(session) -> None:
    cid = at_war(session, "ready")
    state = _state(session, cid) | {"gold": 0}
    rule._put(session, cid, state)
    offered = {one["key"]: one for one in rule.view(session, cid)["land"]["war"]["measures"]}
    assert not offered["hire"]["can"] and offered["hire"]["why"] and offered["call"]["can"]
    with pytest.raises(ConflictError):
        rule.at_war(session, cid, "prepare:hire", 0)
    rule.at_war(session, cid, "prepare:feed", 0)
    assert next(
        one for one in rule.view(session, cid)["land"]["war"]["measures"] if one["key"] == "feed"
    )["done"]


def _through(session: Session, cid: int, twenty: int) -> str:
    """The whole day, always the way with a check in it."""
    rule.at_war(session, cid, "field", 0)
    for _moment in range(war.ROUNDS):
        now = rule.view(session, cid)["land"]["war"]
        if now["stage"] == "over":
            break
        way = next(at for at, one in enumerate(now["ways"]) if "DC" in one["how"] and one["can"])
        rule.at_war(session, cid, "act", way, Dice(twenty))
    return rule.view(session, cid)["land"]["war"]["result"]


def test_a_day_that_goes_well(session) -> None:
    cid = at_war(session, "field")
    assert _through(session, cid, 20) == "won"
    before = _state(session, cid)
    said = rule.at_war(session, cid, "home", 0)
    after = _state(session, cid)
    assert after["taken"] == 1 and after["gold"] > before["gold"] and after["love"] > before["love"]
    assert "Cold Ash" in said and len(rule.view(session, cid)["land"]["villages"]) == 6
    assert rule.ruled(session, cid)["battles"] == 1
    told = " ".join(session.exec(select(Turn.content).where(Turn.campaign_id == cid)).all())
    assert "Seven in the Morning" in told and "is won" in told  # the deed, and the milestone
    assert "They beat the Abbess" in rule.told_of(session, cid)


def test_a_day_that_goes_badly(session) -> None:
    cid = at_war(session, "field", men=40, foes=160, heart=3)
    state = _state(session, cid) | {"works": ["mill", "well"]}
    rule._put(session, cid, state)
    assert _through(session, cid, 1) == "lost"
    rule.at_war(session, cid, "home", 0)
    after = _state(session, cid)
    assert (
        after["war"] is None
        and len(after["works"]) == 1
        and after["gold"] <= state["gold"] // 2 + 1
    )
    assert after["peace"] > rule._day(session, cid)


def test_a_fight_in_the_field_counts_once_and_the_same_every_time(session) -> None:
    cid = at_war(session, "field", moments=["left"] * 5, round=1)
    rule.at_war(session, cid, "act", 2)
    assert rule.view(session, cid)["land"]["war"]["fight"]
    with pytest.raises(ConflictError):
        rule.at_war(session, cid, "act", 0)
    fight = session.exec(select(Encounter).where(Encounter.campaign_id == cid)).one()
    fight.status = "fled"
    session.add(fight)
    session.commit()
    one, two = _state(session, cid)["war"], _state(session, cid)["war"]
    assert one == two and one["round"] == 2 and one["line"] < 0


def test_what_has_been_made_ready_opens_a_way(session) -> None:
    cid = at_war(session, "field", moments=["arrows"] * 5, round=1)
    ways = rule.view(session, cid)["land"]["war"]["ways"]
    assert not ways[0]["can"] and "drilled" in ways[0]["why"]
    with pytest.raises(ConflictError, match="drilled"):
        rule.at_war(session, cid, "act", 0)


def test_marching_is_for_those_with_a_title_and_without_a_paper(session) -> None:
    cid = chair(session, "harrow", card="pig")
    assert not rule.view(session, cid)["land"]["may_march"]
    with pytest.raises(ConflictError):
        rule.at_war(session, cid, "declare", 0)
    rule._put(session, cid, _state(session, cid) | {"rank": 1})
    assert rule.view(session, cid)["land"]["may_march"]
    rule.at_war(session, cid, "declare", 0)
    told = rule.view(session, cid)["land"]["war"]
    assert told["stage"] == "ready" and told["mine"] and not told["letter"]


def test_whoever_stays_away_is_waited_for(session) -> None:
    cid = at_war(session, "ready")
    love = _state(session, cid)["love"]
    for _night in range(28 + 14):
        sleep_until_morning(session, cid)
    state = _state(session, cid)
    assert state["war"]["stage"] == "field" and not state["war"]["round"] and state["love"] < love
    with pytest.raises(ConflictError):
        rule.give_back(session, cid)


def test_the_storyteller_tells_no_battle(session) -> None:
    cid = at_war(session, "ready")
    line = build_campaign_context(session, cid, turn_limit=3).world.realm
    assert "the Abbess of Cold Ash is coming with an army in" in line and re.search(
        r"tell no battle", line
    )


@pytest.mark.parametrize(
    ("count", "said"),
    [(12, "twenty"), (77, "eighty"), (97, "a hundred"), (160, "a hundred and fifty"), (412, "four hundred"), (1_020, "a thousand"),
     (1_240, "12 hundred and fifty"), (3_100, "three thousand")],
)  # fmt: skip
def test_a_number_as_people_say_it(count: int, said: str) -> None:
    assert war._about(count) == said


def test_whoever_loses_in_their_own_land_is_carried_home(session) -> None:
    from dndllm26.game.fate import apply_defeat
    from tests.game.party import protagonist

    cid = at_war(session, "field", moments=["left"] * 5, round=1)
    rule.at_war(session, cid, "act", 2)
    fight = session.exec(select(Encounter).where(Encounter.campaign_id == cid)).one()
    hero = protagonist(session, cid)
    for one in session.exec(select(Combatant).where(Combatant.encounter_id == fight.id)).all():
        one.current_hp = 0
        session.add(one)
    had = hero.inventory_json
    events: list[str] = []
    assert apply_defeat(session, fight, events) == []
    session.commit()
    assert hero.inventory_json == had and hero.current_hp == 1 and "Nobody's robbed" in events[0]
    assert _state(session, cid)["war"]["round"] == 2
