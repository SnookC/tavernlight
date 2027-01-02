"""The rats come, and when they're beaten the cellar is a cellar."""

from __future__ import annotations

import pytest
from sqlmodel import Session, select

from dndllm26.db.models import Combatant, Encounter, GameEvent, Turn, WorldState
from dndllm26.game import jobs
from dndllm26.game.campaigns import add_event, build_campaign_context
from dndllm26.game.job_list import JOBS
from dndllm26.game.play import _track_quests
from dndllm26.game.prompts import build_dm_prompt
from dndllm26.game.what_waits import beaten, drags, foes_here, foes_line, opening_line
from tests.game.test_messenger import _update, _with_jobs


def _at(session: Session, cid: int, place: str, moves: int = 1) -> None:
    state = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).first()
    state.current_location = place
    session.add(state)
    for _ in range(moves):
        add_event(session, cid, "choices_updated", {"location": place, "choices": []})
    session.flush()


def _won(session: Session, cid: int, name: str, status: str = "victory") -> None:
    fight = Encounter(campaign_id=cid, name="Fight", status=status)
    session.add(fight)
    session.flush()
    session.add(Combatant(encounter_id=fight.id, name=name, side="enemy", max_hp=7, current_hp=0, armor_class=12, initiative=3))  # fmt: skip
    session.flush()


def test_they_come_for_whoever_goes_at_them_and_after_a_while_for_everybody(engine) -> None:
    with Session(engine) as session:
        cid, (job,) = _with_jobs(session, "rats")
        assert foes_here(session, cid) == ("", 0)
        _at(session, cid, job["spot"], 2)
        foes, moves = foes_here(session, cid)
        assert foes == job["foes"] and moves == 2
        assert foes in foes_line("I start clearing the rat nest.", (foes, moves))
        assert not foes_line("I look around.", (foes, moves))
        assert not foes_line("I avoid the nest and leave.", (foes, 9))
        _at(session, cid, job["spot"], 4)
        assert "they attack the hero" in foes_line("I look around.", foes_here(session, cid))
        _system, prompt = build_dm_prompt(build_campaign_context(session, cid, turn_limit=10), "I look around.", [])  # fmt: skip
        assert "What makes this place dangerous comes now" in prompt
        session.add(Turn(campaign_id=cid, speaker="Roll", content="Dexterity (Stealth): 1d20+5 -> [15] +5 = 20 vs DC 15: success"))  # fmt: skip
        session.flush()
        assert foes_here(session, cid)[1] == 0


@pytest.mark.parametrize(
    ("name", "status", "there", "done"),
    [("Giant Rat 2", "victory", True, True), ("Giant Rat", "fled", True, False), ("Giant Rat", "victory", False, False), ("Bandit", "victory", True, False)],
)  # fmt: skip
def test_beaten_is_done(engine, name, status, there, done) -> None:
    with Session(engine) as session:
        cid, (job,) = _with_jobs(session, "rats")
        taken = session.exec(select(GameEvent).where(GameEvent.event_type == jobs.TAKEN)).one()
        taken.payload_json = taken.payload_json.replace(job["foes"], "4 giant rats")
        session.add(taken)
        _at(session, cid, job["spot"] if there else "the market square")
        _won(session, cid, name, status)
        assert beaten(session, cid) == (job["title"] if done else "")
        _track_quests(
            session,
            cid,
            _update(said="I strike."),
            "It is quiet, and nothing moves any more in the dust.",
        )
        session.flush()
        assert bool(jobs.owed(session, cid)) == done


def test_only_jobs_with_somebody_to_beat() -> None:
    assert all(job.ladder and not job.wants and not job.gives for job in JOBS if job.by_force)
    assert sum(job.by_force for job in JOBS) >= 18


def test_after_a_while_the_way_lies_open(engine) -> None:
    with Session(engine) as session:
        cid, (job,) = _with_jobs(session, "quarrel")
        assert drags(session, cid) == ("", 0)
        _at(session, cid, job["spot"], 7)
        assert drags(session, cid) == (job["done"], 7) and not opening_line(drags(session, cid))
        _at(session, cid, job["spot"], 1)
        assert job["done"] in opening_line(drags(session, cid))
        _system, prompt = build_dm_prompt(build_campaign_context(session, cid, turn_limit=10), "I look around.", [])  # fmt: skip
        assert "the way to that lies open" in prompt
        _at(session, cid, job["spot"], 1)
        assert not opening_line(drags(session, cid))
