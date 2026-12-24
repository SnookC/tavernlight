"""Work for hire: jobs in town, and being paid what was promised."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError, NotFoundError
from dndllm26.db.models import Campaign, Character, GameEvent, Quest, Turn, WorldState
from dndllm26.game.campaigns import add_event, build_campaign_context, campaign_detail
from dndllm26.game.combat import _enemy_template
from dndllm26.game.job_list import BY_KEY, JOBS
from dndllm26.game.jobs import PAY, ask_for_more, jobs_view, open_jobs, pay_for, take_job
from dndllm26.game.market import purse_copper
from dndllm26.game.progression import complete_quest, finish_quest
from dndllm26.game.prompts import build_dm_prompt
from dndllm26.game.stories.shape import LADDERS
from tests.game.test_first_evening import Show
from tests.game.test_inventory_tracking import _ready_party


def _in(session: Session, cid: int, place: str) -> None:
    state = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).one()
    state.current_location = place
    session.add(state)
    session.commit()


def _town(session: Session, level: int = 1) -> int:
    cid = _ready_party(session)
    for one in session.exec(select(Character).where(Character.campaign_id == cid)).all():
        one.level = level
        session.add(one)
    _in(session, cid, "Town of Eldoria")
    return cid


def _hero(session: Session, cid: int) -> Character:
    return session.exec(
        select(Character).where(Character.campaign_id == cid, Character.role == "protagonist")
    ).one()


def _day(session: Session, cid: int, day: int) -> None:
    add_event(session, cid, "clock", {"day": day, "time": "morning"})
    session.commit()


def test_every_job_is_whole() -> None:
    assert len(JOBS) >= 40 and len(BY_KEY) == len(JOBS)
    assert len({job.title for job in JOBS}) == len(JOBS)
    for job in JOBS:
        assert job.ladder in {"", *LADDERS} and job.risk in (0, 1, 2)
        assert (job.risk == 0) == (job.ladder == ""), job.key
        assert len(job.spots) >= 2 and len(job.twists) >= 2, job.key
        assert job.pitch.endswith((".", "?")) and not job.done.endswith("."), job.key
        assert all(twist.endswith(".") for twist in job.twists), job.key
        assert len(job.title) <= 60 and len(job.pitch) <= 200, job.key


def test_a_widow_is_a_woman_and_one_danger_is_enough(engine) -> None:
    from dndllm26.game.job_list import MEN, WOMEN
    from dndllm26.game.jobs import _offer
    import random

    with Session(engine) as session:
        cid = _town(session)
        party = [_hero(session, cid)]
        for seed in range(20):
            dice = random.Random(seed)
            assert _offer(BY_KEY["parrot"], party, dice)["who"] in WOMEN
            assert _offer(BY_KEY["bride"], party, dice)["who"] in MEN
            assert _offer(BY_KEY["crate"], party, dice)["who"] == "A stranger"
        for day in range(1, 60, 3):
            _day(session, cid, day)
            risks = [one["risk"] for one in jobs_view(session, cid)["offers"]]
            assert len(risks) == 4 and risks.count("Dangerous") <= 1, day


def test_work_is_found_in_town_and_changes_with_the_days(engine) -> None:
    with Session(engine) as session:
        cid = _town(session)
        board = jobs_view(session, cid)
        assert board["in_town"] and len(board["offers"]) == 4
        assert any(one["risk"] == "No fighting expected" for one in board["offers"])
        assert "twist" not in json.dumps(board) and "Only you know" not in json.dumps(board)
        assert jobs_view(session, cid) == board
        assert campaign_detail(session, cid, turn_limit=5)["jobs"] == board
        _day(session, cid, 9)
        assert jobs_view(session, cid)["offers"] != board["offers"]
        _in(session, cid, "Deep Forest")
        assert jobs_view(session, cid)["offers"] == []
        with pytest.raises(ConflictError, match="in town"):
            take_job(session, cid, board["offers"][0]["key"])


def test_a_job_taken_is_a_quest_the_gm_knows_all_about(engine) -> None:
    with Session(engine) as session:
        cid = _town(session, level=3)
        offer = next(o for o in jobs_view(session, cid)["offers"] if BY_KEY[o["key"]].ladder)
        said = take_job(session, cid, offer["key"])
        assert offer["who"] in said["note"] and f"{offer['pay']} gp" in said["note"]
        quest = session.exec(select(Quest).where(Quest.title == offer["title"])).one()
        twists = BY_KEY[offer["key"]].twists
        assert quest.milestone_reward == 1 and not any(one in quest.objective for one in twists)
        told = build_dm_prompt(build_campaign_context(session, cid, turn_limit=5), "I go", [])[1]
        assert any(one in told for one in twists) and "exactly these" in told
        job = open_jobs(session, cid)[0]
        assert _enemy_template(job["foes"]) in LADDERS[BY_KEY[offer["key"]].ladder]
        view = jobs_view(session, cid)
        assert offer["title"] not in [one["title"] for one in view["offers"]]
        assert [one["title"] for one in view["taken"]] == [offer["title"]]
        with pytest.raises(NotFoundError):
            take_job(session, cid, offer["key"])
        take_job(session, cid, view["offers"][0]["key"])
        with pytest.raises(ConflictError, match="Finish one first"):
            take_job(session, cid, jobs_view(session, cid)["offers"][0]["key"])


def test_done_means_paid_once(engine) -> None:
    with Session(engine) as session:
        cid = _town(session)
        before = purse_copper(_hero(session, cid))
        offer = jobs_view(session, cid)["offers"][0]
        take_job(session, cid, offer["key"])
        quest = session.exec(select(Quest).where(Quest.title == offer["title"])).one()
        complete_quest(session, cid, quest.id)
        assert purse_copper(_hero(session, cid)) == before + offer["pay"] * 100
        said = session.exec(select(Turn.content).where(Turn.speaker == "System")).all()
        assert any(f"{offer['pay']} gp for the job" in line for line in said)
        assert pay_for(session, cid, offer["title"]) == ""
        assert pay_for(session, cid, "Some other quest") == ""


def test_money_the_story_counted_out_isnt_paid_again(engine) -> None:
    from dndllm26.game.loot import without_paid_loot

    with Session(engine) as session:
        cid = _town(session)
        first, second = jobs_view(session, cid)["offers"][:2]
        for offer in (first, second):
            take_job(session, cid, offer["key"])
        campaign = session.get(Campaign, cid)
        before = purse_copper(_hero(session, cid))
        add_event(session, cid, "dm_response", {})
        add_event(session, cid, "inventory_changed", {"gained": [f"{first['pay']} gold pieces"]})
        quests = {q.title: q for q in session.exec(select(Quest)).all()}
        finish_quest(session, campaign, quests[first["title"]])
        assert purse_copper(_hero(session, cid)) == before
        # Paid by the game, then told about in the next scene.
        add_event(session, cid, "dm_response", {})
        finish_quest(session, campaign, quests[second["title"]])
        assert purse_copper(_hero(session, cid)) == before + second["pay"] * 100
        assert without_paid_loot(session, cid, [f"{second['pay']} gold pieces"]) == []


def test_haggling_once(engine) -> None:
    with Session(engine) as session:
        cid = _town(session)
        first, second = jobs_view(session, cid)["offers"][:2]
        won = ask_for_more(session, cid, first["key"], Show(20))
        assert won["won"] and won["pay"] > first["pay"]
        assert jobs_view(session, cid)["offers"][0]["pay"] == won["pay"]
        with pytest.raises(ConflictError, match="last offer"):
            ask_for_more(session, cid, first["key"], Show(20))
        lost = ask_for_more(session, cid, second["key"], Show(1))
        assert not lost["won"] and lost["pay"] == second["pay"]


def test_pay_grows_with_the_hero(engine) -> None:
    assert len(PAY) == 20 and list(PAY) == sorted(PAY)
    with Session(engine) as session:
        poor = _town(session, level=1)
        rich = _town(session, level=11)
        low = max(one["pay"] for one in jobs_view(session, poor)["offers"])
        high = min(one["pay"] for one in jobs_view(session, rich)["offers"])
        assert low < 40 and high > 300


def test_five_jobs_are_a_deed(engine) -> None:
    from dndllm26.game.deeds import award_deeds, earned_ids

    with Session(engine) as session:
        cid = _town(session)
        session.add_all([
            GameEvent(campaign_id=cid, event_type="job_paid", payload_json='{"title": "x"}')
            for _ in range(5)
        ])  # fmt: skip
        award_deeds(session, cid)
        assert "honest_work" in earned_ids(session, cid)
