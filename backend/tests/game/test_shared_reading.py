"""A local model keeps what it has read. So all requests about one move begin alike, word for word,
and what changes with every move comes last."""

from __future__ import annotations

import asyncio
import os

import pytest
from sqlmodel import Session

from dndllm26.db.models import Turn
from dndllm26.game.campaigns import build_campaign_context
from dndllm26.game.prompts import (
    build_dm_prompt,
    build_roll_decision_messages,
    build_world_update_messages,
    shared_opening,
)
from dndllm26.game.rules import plainly_safe
from dndllm26.game.schemas import WorldUpdateOutput
from dndllm26.game.world import analyse_world_update
from tests.game.party import make_party


def _story(session: Session, moves: int) -> int:
    cid = make_party(session, companions=1)
    _go_on(session, cid, 0, moves)
    return cid


def _go_on(session: Session, cid: int, first: int, moves: int) -> None:
    for number in range(first, first + moves):
        session.add(Turn(campaign_id=cid, speaker="Player", content=f"I open door {number}."))
        session.add(
            Turn(campaign_id=cid, speaker="DM", content=f"Behind door {number} is a goat. " * 12)
        )
    session.commit()


def test_every_request_of_a_move_begins_alike(engine) -> None:
    with Session(engine) as session:
        context = build_campaign_context(session, _story(session, 3), turn_limit=24)
    system, block = shared_opening(context)
    move = "I look for the goat."
    records = build_world_update_messages("A goat.", context.world, opening=(system, block))
    for asked in (
        build_roll_decision_messages(context, move), build_dm_prompt(context, move, []), records,
    ):  # fmt: skip
        assert asked[0] == system and asked[1].startswith(block)
    assert "You keep the records" in records[1] and "rules referee" in (
        build_roll_decision_messages(context, move)[1])  # fmt: skip


def _shared(first: str, second: str) -> float:
    return len(os.path.commonprefix([first, second])) / len(first)


def test_the_next_move_is_mostly_old_news(engine) -> None:
    """Over a dozen moves, most of what is sent has been sent with the move before."""
    with Session(engine) as session:
        cid = _story(session, 12)
        before = shared_opening(build_campaign_context(session, cid, turn_limit=24))[1]
        kept = []
        for number in range(12, 24):
            _go_on(session, cid, number, 1)
            now = shared_opening(build_campaign_context(session, cid, turn_limit=24))[1]
            assert f"I open door {number}." in now and f"I open door {number - 3}." in now
            kept.append(_shared(now, before))
            before = now
    assert sum(share > 0.5 for share in kept) >= 9, kept


def test_records_ask_for_the_whole_story_only_where_it_is_free(engine) -> None:
    class Model:
        utility_model = "helper"
        shares_reading = True

        async def chat_structured(self, system, user, *_args, **_kwargs):
            self.seen = system, user
            return WorldUpdateOutput(location="Barn", objective="o", summary="s", choices=["Go."])

    with Session(engine) as session:
        context = build_campaign_context(session, _story(session, 2), turn_limit=24)
    model = Model()
    for shares in (True, False):
        model.shares_reading = shares
        asyncio.run(analyse_world_update(model, "A goat.", context.world, context=context))  # type: ignore[arg-type]
        assert ("Recent turns:" in model.seen[1]) is shares


@pytest.mark.parametrize(("move", "plain"), [
    ("I ask Skree: Thank you! What do you folk eat down here, and how many of you are there?", True),
    ("I ask the smith if I can open the crate and grab a sword.", False),
    ("I drink the green potion. What happens?", False),
])  # fmt: skip
def test_what_is_only_said_is_no_risk(engine, move: str, plain: bool) -> None:
    with Session(engine) as session:
        context = build_campaign_context(session, _story(session, 1), turn_limit=24)
    assert plainly_safe(move, context) is plain
