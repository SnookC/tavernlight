"""Players who roll real dice at the table can type in what they rolled."""

from __future__ import annotations

import pytest
from sqlmodel import Session

from dndllm26.core.errors import ValidationError
from dndllm26.game.play import create_pending_roll, prepare_action, prepare_roll_resolution
from dndllm26.game.schemas import RollDecisionOutput
from tests.game.test_inspiration import _ready, _turn


def _pending(session: Session, campaign_id: int, key: str):
    action = prepare_action(
        session,
        campaign_id=campaign_id,
        idempotency_key=f"a-{key}",
        action="Climb the wall",
        prompt_history_limit=10,
        stale_seconds=900,
    )
    return create_pending_roll(
        session,
        request_id=action.request_id,
        decision=RollDecisionOutput(
            requires_roll=True, ability="Strength", skill="Athletics", dc=15, reason="Climb"
        ),
    )


def test_a_rolled_number_from_real_dice_is_used_as_the_roll(engine) -> None:
    with Session(engine) as session:
        campaign_id, _hero = _ready(session)
        pending = _pending(session, campaign_id, "1")
        result = prepare_roll_resolution(
            session,
            campaign_id=campaign_id,
            pending_roll_id=pending.id,
            idempotency_key="r-1",
            manual_rolls=[17],
        )
        assert list(result.dice_roll.rolls) == [17]
        assert result.dice_roll.total == 17 + result.dice_roll.modifier


def test_with_inspiration_both_real_dice_count_and_the_higher_is_kept(engine) -> None:
    with Session(engine) as session:
        campaign_id, _hero = _ready(session)
        _turn(session, campaign_id, "i-0001", "kind")
        pending = _pending(session, campaign_id, "2")
        result = prepare_roll_resolution(
            session,
            campaign_id=campaign_id,
            pending_roll_id=pending.id,
            idempotency_key="r-2",
            manual_rolls=[3, 19],
            use_inspiration=True,
        )
        assert list(result.dice_roll.rolls) == [3, 19]
        assert result.dice_roll.formula.startswith("2d20kh1")


@pytest.mark.parametrize("rolls", [[0], [21], [5, 6, 7], []])
def test_impossible_numbers_are_refused_and_nothing_is_rolled(engine, rolls) -> None:
    with Session(engine) as session:
        campaign_id, _hero = _ready(session)
        pending = _pending(session, campaign_id, "3")
        with pytest.raises(ValidationError):
            prepare_roll_resolution(
                session,
                campaign_id=campaign_id,
                pending_roll_id=pending.id,
                idempotency_key="r-3",
                manual_rolls=rolls,
            )
        again = prepare_roll_resolution(
            session,
            campaign_id=campaign_id,
            pending_roll_id=pending.id,
            idempotency_key="r-4",
            manual_rolls=[12],
        )
        assert list(again.dice_roll.rolls) == [12]


def test_a_lucky_halfling_who_types_a_one_still_gets_the_reroll(engine) -> None:
    """A typed 1 lets a halfling roll again; the app rolls that one instead of crashing."""
    with Session(engine) as session:
        campaign_id, hero = _ready(session)
        hero.ancestry = "Halfling"
        session.add(hero)
        session.commit()
        pending = _pending(session, campaign_id, "lucky")
        result = prepare_roll_resolution(
            session,
            campaign_id=campaign_id,
            pending_roll_id=pending.id,
            idempotency_key="r-lucky",
            manual_rolls=[1],
        )
        assert len(result.dice_roll.rolls) == 1
        assert 1 <= result.dice_roll.rolls[0] <= 20
