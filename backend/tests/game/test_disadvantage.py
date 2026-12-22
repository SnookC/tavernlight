"""Poisoned, frightened or exhausted heroes make ability checks with disadvantage; help cancels it."""

from __future__ import annotations

import json

from sqlmodel import Session, select

from dndllm26.db.models import Character
from dndllm26.game.play import create_pending_roll, prepare_action, prepare_roll_resolution
from dndllm26.game.schemas import RollDecisionOutput
from tests.game.test_help_action import _party
from tests.game.test_inspiration import Dice


def _check(session: Session, campaign_id: int, action: str, key: str):
    prep = prepare_action(
        session,
        campaign_id=campaign_id,
        idempotency_key=f"a-{key}",
        action=action,
        prompt_history_limit=10,
        stale_seconds=900,
    )
    return create_pending_roll(
        session,
        request_id=prep.request_id,
        decision=RollDecisionOutput(
            requires_roll=True, ability="Strength", skill="Athletics", dc=15, reason="Climb"
        ),
    )


def _poison(session: Session, campaign_id: int) -> None:
    hero = session.exec(
        select(Character).where(
            Character.campaign_id == campaign_id, Character.role == "protagonist"
        )
    ).one()
    hero.conditions_json = json.dumps(["poisoned"])
    session.add(hero)
    session.commit()


def test_a_poisoned_hero_rolls_two_d20s_and_keeps_the_lower(engine) -> None:
    with Session(engine) as session:
        campaign_id, _friend = _party(session)
        _poison(session, campaign_id)
        pending = _check(session, campaign_id, "I climb the wall", "1")
        assert pending.hindered_by == "poisoned"
        result = prepare_roll_resolution(
            session,
            campaign_id=campaign_id,
            pending_roll_id=pending.id,
            idempotency_key="r-1",
            random_source=Dice(15, 4),
        )
        roll = result.dice_roll
        assert roll.formula.startswith("2d20kl1") and list(roll.rolls) == [15, 4]
        assert roll.total == 4 + roll.modifier


def test_help_and_poison_cancel_out_to_one_ordinary_roll(engine) -> None:
    with Session(engine) as session:
        campaign_id, friend = _party(session)
        _poison(session, campaign_id)
        pending = _check(session, campaign_id, f"{friend.name} helps me climb the wall", "2")
        result = prepare_roll_resolution(
            session,
            campaign_id=campaign_id,
            pending_roll_id=pending.id,
            idempotency_key="r-2",
            random_source=Dice(11),
        )
        assert result.dice_roll.formula.startswith("1d20") and list(result.dice_roll.rolls) == [11]


def test_a_healthy_hero_rolls_normally(engine) -> None:
    with Session(engine) as session:
        campaign_id, _friend = _party(session)
        pending = _check(session, campaign_id, "I climb the wall", "3")
        assert pending.hindered_by == ""
