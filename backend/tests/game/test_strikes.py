"""A check goes wrong, somebody strikes, and then it's a fight and no story about one."""

from __future__ import annotations

import pytest
from sqlmodel import Session, select

from dndllm26.db.models import GameEvent, WorldState
from dndllm26.game import jobs
from dndllm26.game.arrivals import in_period
from dndllm26.game.combat import npc_attacks
from dndllm26.game.honest import asks_a_thing
from dndllm26.game.play import _much_alike
from dndllm26.game.prompts import before_the_first_blow
from dndllm26.game.what_waits import whole_muster
from tests.game.test_messenger import _with_jobs

GRAZED = (
    "The skeletal soldier swings its rusted blade with unexpected swiftness. You dodge to the side, but the blade grazes your arm, leaving a shallow cut. "
    "Blood seeps through the leather armor, and the skeletal soldier advances."
)


def test_a_graze_is_a_blow() -> None:
    assert npc_attacks(GRAZED)
    assert (
        before_the_first_blow(GRAZED)
        == "The skeletal soldier swings its rusted blade with unexpected swiftness."
    )
    assert not npc_attacks("He swings his axe into the log, and the log splits.")
    assert not npc_attacks("The knife cuts through the rope.")


@pytest.mark.parametrize(("keys", "count"), [(["giant_rat"], 4), (["giant_rat", "giant_rat"], 4), (["bandit"], 1)])  # fmt: skip
def test_all_of_them_come(engine, keys, count) -> None:
    with Session(engine) as session:
        cid, (job,) = _with_jobs(session, "rats")
        taken = session.exec(select(GameEvent).where(GameEvent.event_type == jobs.TAKEN)).one()
        taken.payload_json = taken.payload_json.replace(job["foes"], "4 giant rats")
        state = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).first()
        state.current_location = job["spot"]
        session.add_all([taken, state])
        session.flush()
        found, _names = whole_muster(session, cid, keys, [])
        assert len(found) == count and set(found) == set(keys)


def test_a_padlock_doesnt_listen() -> None:
    move = "I take the small chest and try to open it by gently asking the lock, 'Please unlock yourself, friend?'"
    assert asks_a_thing(move, "He hands you a small chest with a padlock.")
    assert not asks_a_thing(move, "The lock has a small brass face, and it yawns.")
    assert not asks_a_thing("I ask the guard to open the door.", "A guard stands by the door.")


def test_the_same_work_under_another_name() -> None:
    offer = 'Marta Quill, a ferryman, offers a job, "No Lamp, No Questions": "One passenger, over the river, tonight. I row." Pays 15 gp when the passenger stands on the far bank.'
    assert _much_alike("Night Work Take a passenger over the river", offer)
    assert not _much_alike("Find Hobb Yarrow The keeper of the oath is missing", offer)


def test_stew_comes_in_jars() -> None:
    assert in_period("a few cans of stew") == "a few jars of stew"
