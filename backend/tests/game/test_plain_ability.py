"""A check without a skill: holding out in the cold is Constitution and nothing else. On the night of January 1, 2027 a
druid pulled out a flask in the snow, and the whole move fell over."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import where_it_broke
from dndllm26.db.models import Character
from dndllm26.game.play import create_pending_roll, prepare_action, prepare_roll_resolution
from dndllm26.game.schemas import RollDecisionOutput
from dndllm26.rehearsal.night import _what_broke
from tests.game.test_help_action import _party
from tests.game.test_inspiration import Dice

MOVES = (
    "I pull out my flask of warm ale and go on through the snow.",
    "I look it up in my book, with the map in my other hand, and ram the door with the ram.",
    "I ask Mira to help me hold on, and sing.",
)


@pytest.mark.parametrize(
    "ability", ["Strength", "Dexterity", "Constitution", "Intelligence", "Wisdom", "Charisma"]
)
@pytest.mark.parametrize("move", MOVES)
def test_a_check_without_a_skill(engine, ability, move) -> None:
    with Session(engine) as session:
        cid, _friend = _party(session)
        hero = session.exec(
            select(Character).where(Character.campaign_id == cid, Character.role == "protagonist")
        ).one()
        hero.inventory_json = json.dumps(
            [
                "old book",
                "map of the region",
                "portable ram",
                "lute",
                "thieves' tools",
                "chain mail",
                "stone of good luck",
            ]
        )
        hero.conditions_json = json.dumps(["poisoned"])
        session.add(hero)
        session.commit()
        prep = prepare_action(
            session,
            campaign_id=cid,
            idempotency_key="a-1",
            action=move,
            prompt_history_limit=10,
            stale_seconds=900,
        )
        pending = create_pending_roll(
            session,
            request_id=prep.request_id,
            decision=RollDecisionOutput(
                requires_roll=True, ability=ability, skill=None, dc=10, reason="The cold"
            ),
        )
        done = prepare_roll_resolution(
            session,
            campaign_id=cid,
            pending_roll_id=pending.id,
            idempotency_key="r-1",
            random_source=Dice(11, 11, 11, 11),
        )
        assert done.dice_roll.total >= 1


def test_the_report_says_what_broke() -> None:
    try:
        json.loads("{")
    except ValueError as problem:
        assert where_it_broke(problem).startswith("JSONDecodeError in decoder.py, line ")
    text = (
        "event: phase\ndata: {}\n\n" * 40 + 'event: error\ndata: {"code": "unexpected_error"}\n\n'
    )
    assert _what_broke(text).startswith("event: error") and "unexpected_error" in _what_broke(text)
