"""The baron's dinner, which was about to begin for eighteen moves."""

import asyncio
import json
import random
from types import SimpleNamespace
from unittest.mock import AsyncMock

from sqlmodel import Session, select

from dndllm26.db.models import WorldState
from dndllm26.game import jobs
from dndllm26.game.campaigns import add_event, build_campaign_context
from dndllm26.game.job_list import BY_KEY
from dndllm26.game.jobs import _offer, give, open_jobs
from dndllm26.game.play import _track_quests
from dndllm26.game.prompts import build_dm_prompt
from dndllm26.game.rules import decide_roll
from dndllm26.game.schemas import RollDecisionOutput
from dndllm26.game.see_it_through import ended, ends_it, offer
from tests.game.test_jobs import _town
from tests.game.test_messenger import _update

BUTTON = "See “Take One Bite” through to its end."


def _at_dinner(session: Session, scenes: int, foes: str = "") -> int:
    cid = _town(session, level=2)
    job = {
        **_offer(BY_KEY["taster_job"], jobs._party(session, cid), random.Random(1)),
        "spot": "a manor with too many candles",
        "foes": foes,
    }
    give(session, cid, job, milestone=1)
    state = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).first()
    state.current_location = "The manor with too many candles"
    session.add(state)
    for _ in range(scenes):
        add_event(
            session, cid, "choices_updated", {"location": state.current_location, "choices": []}
        )
    session.commit()
    return cid


def _ideas(session: Session, cid: int) -> list[str]:
    offer(session, cid)
    session.flush()
    return json.loads(
        session.exec(select(WorldState.choices_json).where(WorldState.campaign_id == cid)).one()
        or "[]"
    )


def test_the_button_comes_when_it_has_gone_on_for_long(engine) -> None:
    with Session(engine) as session:
        assert BUTTON not in _ideas(session, _at_dinner(session, 7))
        cid = _at_dinner(session, 8)
        assert _ideas(session, cid)[0] == BUTTON == _ideas(session, cid)[0]
        assert _ideas(session, cid).count(BUTTON) == 1


def test_it_ends_in_that_scene(engine) -> None:
    with Session(engine) as session:
        cid = _at_dinner(session, 8)
        context = build_campaign_context(session, cid, turn_limit=6)
        line = ends_it(BUTTON, context.world.jobs)
        assert "has survived his dinner" in line and "in this very scene" in line
        assert line in build_dm_prompt(context, BUTTON, [], "focused")[1]
        models = SimpleNamespace(utility_model="u", chat_structured=AsyncMock())
        models.chat_structured.return_value = RollDecisionOutput(
            requires_roll=True, ability="Wisdom", skill="Perception", dc=15, narration=""
        )
        assert not asyncio.run(decide_roll(models, context, BUTTON)).requires_roll
        assert ended(session, cid, BUTTON) == "Take One Bite"
        _track_quests(
            session,
            cid,
            _update(said=BUTTON),
            "The plates are cleared, and the baron laughs for the first time.",
        )
        session.flush()
        assert not open_jobs(session, cid)


def test_nobody_says_it_on_the_first_evening(engine) -> None:
    with Session(engine) as session:
        cid = _at_dinner(session, 2)
        context = build_campaign_context(session, cid, turn_limit=6)
        assert ends_it(BUTTON, context.world.jobs) == "" == ended(session, cid, BUTTON)
        _track_quests(session, cid, _update(said=BUTTON), "The soup is served.")
        session.flush()
        assert open_jobs(session, cid)


def test_what_has_to_be_fought_is_fought(engine) -> None:
    with Session(engine) as session:
        cid = _at_dinner(session, 8, "3 giant rats")
        assert _ideas(session, cid)[0] == "Attack the giant rats!"
