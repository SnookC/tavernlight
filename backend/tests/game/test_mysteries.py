"""Quests with something to find out have an answer, and the hero comes on it clue by clue."""

from __future__ import annotations

import asyncio

import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ModelUnavailableError
from dndllm26.db.models import Quest, Turn
from dndllm26.game.campaigns import build_campaign_context, campaign_detail
from dndllm26.game.jobs import jobs_view, take_job
from dndllm26.game.mysteries import (
    TRIES,
    _is_told,
    _stems,
    journal,
    mysteries,
    note_clues,
    without_answer,
    work_out,
)
from dndllm26.game.prompts import build_dm_prompt
from dndllm26.game.schemas import ComeTrueOutput, QuestTruthOutput, WorldUpdateOutput
from dndllm26.game.world import analyse_world_update
from tests.game.test_gm_quests import _ready, _turn

CLUES = [
    "The stagehands have seen a shadow with a lantern in the wings after midnight.",
    "Bertrand has been paying Lucan Bright large sums to keep quiet about something.",
    "Marlon sold a jar of white face powder to a former actress on Monday.",
]


class Planner:
    utility_model = "helper"

    def __init__(self, **changes) -> None:
        self.asked: list[str] = []
        self.changes = changes

    async def chat_structured(self, _system, user, response_model, **_kwargs):
        assert response_model is QuestTruthOutput
        self.asked.append(user)
        name = user.split("behind_it: what ")[1].split(" is,")[0]
        return QuestTruthOutput(**{
            "behind_it": f"{name}, a former actress", "clues": CLUES, "where": "the prop room",
            "truth": f"{name} was dismissed out of jealousy, and plays the ghost to get her part back.",
            "done": "she is back on the stage", **self.changes,
        })  # fmt: skip


def _ghost(session: Session, title: str = "Investigate the ghost") -> int:
    cid = _ready(session)
    session.add(Quest(campaign_id=cid, title=title, objective="Find out what it wants.",
                      status="active", milestone_reward=1))  # fmt: skip
    session.commit()
    return cid


def _known(engine, cid: int, **changes) -> Planner:
    planner = Planner(**changes)
    assert asyncio.run(work_out(engine, planner, cid))  # type: ignore[arg-type]
    return planner


def test_a_quest_gets_its_truth_once(engine) -> None:
    with Session(engine) as session:
        cid = _ghost(session)
        planner = _known(engine, cid)
        assert 'A new quest has come up: "Investigate the ghost"' in planner.asked[0]
        one = mysteries(session, cid)["Investigate the ghost"]
        assert one.what == "a former actress" and one.clues == tuple(CLUES) and one.found == ()
        assert without_answer(session, cid) is None or (
            without_answer(session, cid).title != "Investigate the ghost")  # fmt: skip


@pytest.mark.parametrize(
    "title", ["Manage the stall", "Deliver the wine", "Learn from Dobbin Marsh"]
)
def test_an_errand_has_nothing_behind_it(engine, title: str) -> None:
    with Session(engine) as session:
        cid = _ready(session)
        for quest in session.exec(select(Quest)).all():
            quest.status = "complete"
        session.add(Quest(campaign_id=cid, title=title, objective="Do it well.", status="active"))
        session.commit()
        assert without_answer(session, cid) is None


def test_jobs_have_their_own_secret(engine) -> None:
    from tests.game.test_jobs import _town

    with Session(engine) as session:
        cid = _town(session)
        for quest in session.exec(select(Quest)).all():
            quest.status = "complete"
        take_job(session, cid, jobs_view(session, cid)["offers"][0]["key"])
        assert without_answer(session, cid) is None


def test_when_nothing_comes_of_it_the_game_goes_on(engine) -> None:
    class Silent(Planner):
        async def chat_structured(self, *_args, **_kwargs):
            raise ModelUnavailableError("asleep")

    with Session(engine) as session:
        cid = _ghost(session)
        assert not asyncio.run(work_out(engine, Silent(), cid))  # type: ignore[arg-type]
        for _ in range(TRIES):
            assert not asyncio.run(work_out(engine, Planner(clues=["No."]), cid))  # type: ignore[arg-type]
        left = without_answer(session, cid)
        assert left is None or left.title != "Investigate the ghost"


def test_the_gm_gets_one_clue_at_a_time_and_the_truth_late(engine) -> None:
    with Session(engine) as session:
        cid = _ghost(session)
        _known(engine, cid)

        def told(move: str) -> str:
            context = build_campaign_context(session, cid, turn_limit=5)
            return build_dm_prompt(context, move, [])[1]

        first = told("I ask the stagehands what they have seen")
        assert CLUES[0] in first and CLUES[1] not in first
        assert "dismissed out of jealousy" not in first and "invent nobody" in first
        # Whoever goes for the ghost itself has to find somebody under the sheet.
        assert "dismissed out of jealousy" in told("I grab the ghost by the arm")

        scene = "“A shadow,” whispers a stagehand. “With a lantern, in the wings, after midnight.”"
        assert note_clues(session, cid, scene) == [f"Clue: {CLUES[0]}"]
        assert note_clues(session, cid, scene) == []
        session.commit()
        second = told("I ask Lucan Bright about his money")
        assert "has found out: The stagehands" in second and f"Next clue: {CLUES[1]}" in second
        note_clues(session, cid, "Bertrand pays Lucan Bright large sums, and Lucan keeps quiet.")
        session.commit()
        assert "dismissed out of jealousy" in told("I go to the spice stall")
        assert journal(session, cid)[0]["left"] == 1


def test_a_check_won_always_turns_something_up(engine) -> None:
    with Session(engine) as session:
        cid = _ghost(session)
        _known(engine, cid)
        vague = "You sense that the ghost has been among these props, and the wings feel cold."
        look = "I search the wings for traces of the ghost."
        assert note_clues(session, cid, vague, action=look) == []
        climb = "I climb up to the ghost."
        assert note_clues(session, cid, vague, action=climb, won="Athletics") == []
        assert (
            note_clues(session, cid, "You haggle.", action="I sell a fish", won="Persuasion") == []
        )
        assert note_clues(session, cid, vague, action=look, won="Investigation") == [
            f"It comes back to you. Clue: {CLUES[0]}"
        ]
        assert note_clues(session, cid, vague, action=look, won="Investigation") == [
            f"It comes back to you. Clue: {CLUES[1]}"
        ]


def test_an_ordinary_scene_gives_no_clue() -> None:
    assert not _is_told(CLUES[0], _stems("You walk past the stagehands and out into the night."))
    assert not _is_told(CLUES[2], _stems("Marlon sells you a jar of pepper."))


def test_the_player_sees_clues_and_at_the_end_the_truth(engine) -> None:
    with Session(engine) as session:
        cid = _ghost(session)
        _known(engine, cid)
        _turn(
            session,
            cid,
            "m-1",
            "A shadow with a lantern crosses the wings after midnight, says a stagehand.",
        )
        said = session.exec(select(Turn.content).where(Turn.speaker == "System")).all()
        assert f"Clue: {CLUES[0]}" in said
        view = campaign_detail(session, cid, turn_limit=5)["mysteries"]
        assert view[0]["clues"] == [CLUES[0]] and view[0]["left"] == 2 and view[0]["truth"] == ""
        quest = session.exec(select(Quest).where(Quest.title == "Investigate the ghost")).one()
        quest.status = "complete"
        session.commit()
        assert "a former actress" in journal(session, cid)[0]["truth"]


def test_two_quests_about_one_ghost_have_one_answer(engine) -> None:
    with Session(engine) as session:
        cid = _ghost(session)
        _known(engine, cid)
        note_clues(
            session, cid, "A stagehand saw a shadow with a lantern in the wings after midnight."
        )
        session.add(Quest(campaign_id=cid, title="Banish the ghost", objective="Get rid of it.",
                          status="active"))  # fmt: skip
        session.commit()
        planner = _known(engine, cid)
        assert planner.asked == []
        both = mysteries(session, cid)
        assert both["Banish the ghost"].who == both["Investigate the ghost"].who
        assert both["Banish the ghost"].found == (0,)
        assert len(build_campaign_context(session, cid, turn_limit=5).world.mysteries) == 1


def test_a_mystery_is_over_when_it_is_settled(engine) -> None:
    class Referee:
        utility_model = "helper"

        async def chat_structured(self, _system, user, response_model, **_kwargs):
            if response_model is ComeTrueOutput:
                assert "she is back on the stage, or it is settled another way" in user
                return ComeTrueOutput(still_to_do="find her", true_now=False)
            return WorldUpdateOutput(location="Playhouse", objective="o", summary="s",
                                     choices=["Go."], quest_completed="Investigate the ghost")  # fmt: skip

    with Session(engine) as session:
        cid = _ghost(session)
        _known(engine, cid)
        world = build_campaign_context(session, cid, turn_limit=5).world
        update = asyncio.run(
            analyse_world_update(Referee(), "The ghost bows.", world, action="I look")
        )  # type: ignore[arg-type]
        assert update.quest_completed == "" and update.quest_not_yet == "Investigate the ghost"


def test_the_ideas_name_somebody_who_could_know(engine) -> None:
    from dataclasses import replace

    from dndllm26.game.world import _errands

    with Session(engine) as session:
        cid = _ghost(session)
        _known(engine, cid)
        world = build_campaign_context(session, cid, turn_limit=5).world
        world = replace(world, npcs=("Lucan Bright, a playwright", "Marlon, a spice seller"))
        assert "Investigate the ghost." in _errands(world)
        note_clues(
            session, cid, "A stagehand saw a shadow with a lantern in the wings after midnight."
        )
        session.commit()
        world = build_campaign_context(session, cid, turn_limit=5).world
        world = replace(world, npcs=("Lucan Bright, a playwright", "Marlon, a spice seller"))
        assert "Look for Lucan Bright and ask about “Investigate the ghost”." in _errands(world)
        here = replace(world, scene_summary="Lucan Bright paces the stage.")
        assert "Ask Lucan Bright about “Investigate the ghost”." in _errands(here)


class _Settled:
    utility_model = "helper"

    def __init__(self, settled: bool) -> None:
        self.settled, self.asked = settled, 0

    async def chat_structured(self, _system, _user, response_model, **_kwargs):
        if response_model is ComeTrueOutput:
            self.asked += 1
            return ComeTrueOutput(still_to_do="", true_now=self.settled)
        return WorldUpdateOutput(location="Playhouse", objective="o", summary="s", choices=["Go."])


def test_face_to_face_the_game_asks_if_it_is_settled(engine) -> None:
    with Session(engine) as session:
        cid = _ghost(session)
        _known(engine, cid)
        who = mysteries(session, cid)["Investigate the ghost"].who
        told = f"{who} takes your hand. She will be on the stage tomorrow, under her own name."

        def look(model: _Settled, scene: str) -> str:
            world = build_campaign_context(session, cid, turn_limit=5).world
            return asyncio.run(analyse_world_update(model, scene, world)).quest_completed  # type: ignore[arg-type]

        early = _Settled(True)
        assert look(early, told) == "" and early.asked == 0  # too soon to know who she is
        for clue in CLUES:
            note_clues(session, cid, clue)
        session.commit()
        assert look(_Settled(True), told) == "Investigate the ghost"
        assert look(_Settled(False), told) == ""
        elsewhere = _Settled(True)
        assert look(elsewhere, "Rain falls on the harbor.") == "" and elsewhere.asked == 0


def test_one_ghost_laid_to_rest_closes_both_quests(engine) -> None:
    from tests.game.test_gm_quests import _quests

    with Session(engine) as session:
        cid = _ghost(session)
        _known(engine, cid)
        session.add(Quest(campaign_id=cid, title="Banish the ghost", objective="Get rid of it.",
                          status="active", milestone_reward=1))  # fmt: skip
        session.commit()
        _known(engine, cid)
        _turn(
            session,
            cid,
            "t-1",
            "The ghost bows and is gone.",
            quest_completed="Investigate the ghost",
        )
        status = dict(_quests(session, cid))
        assert status["Investigate the ghost"] == status["Banish the ghost"] == "complete"
        said = session.exec(select(Turn.content).where(Turn.speaker == "System")).all()
        assert sum("Quest completed" in line and "ghost" in line for line in said) == 2


def test_a_riddle_solved_under_another_name_is_solved(engine) -> None:
    """Cora banished the ghost, and "Investigate the ghost" stayed open for good."""
    from dndllm26.db.models import Campaign, Turn
    from dndllm26.game.play import _track_quests
    from dndllm26.game.types import WorldUpdate

    with Session(engine) as session:
        cid = _ghost(session)
        _known(engine, cid)
        session.add(Quest(campaign_id=cid, title="Banish the ghost", objective="Get rid of it.",
                          status="active"))  # fmt: skip
        session.commit()
        _known(engine, cid)
        solved = session.exec(select(Quest).where(Quest.title == "Banish the ghost")).one()
        solved.status = "complete"
        session.add(solved)
        session.commit()
        level = session.get(Campaign, cid)
        assert level is not None
        nothing = WorldUpdate(location="Playhouse", objective="", summary="", choices=("Go.",))
        _track_quests(session, cid, nothing, "The stage is quiet.")
        session.commit()
        left = session.exec(select(Quest).where(Quest.title == "Investigate the ghost")).one()
        assert left.status == "complete" and left.milestone_reward == 0
        said = session.exec(select(Turn.content).where(Turn.speaker == "System")).all()
        assert any("Investigate the ghost" in one for one in said)
