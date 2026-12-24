from __future__ import annotations

import asyncio
from dataclasses import replace

import pytest
from sqlmodel import Session

from dndllm26.game import style
from dndllm26.game.campaigns import build_campaign_context
from dndllm26.game.prompts import (
    NARRATION_SYSTEM,
    build_dm_prompt,
    build_roll_decision_messages,
    narration_system,
)
from dndllm26.game.rules import (
    REPEAT_FAILURE_EVENT,
    decide_roll,
    recent_failed_checks,
    record_failed_check,
    snap_dc,
)
from dndllm26.game.schemas import RollDecisionOutput
from tests.game.party import make_party


@pytest.fixture(autouse=True)
def _true_style():
    style.configure("true")
    yield
    style.configure("true")


@pytest.mark.parametrize(
    ("raw", "snapped"),
    [(5, 5), (7, 5), (8, 10), (12, 10), (13, 15), (18, 20), (23, 25), (25, 25)],
)
def test_snap_dc_uses_the_standard_scale(raw: int, snapped: int) -> None:
    assert snap_dc(raw) == snapped


def test_failed_checks_are_remembered_newest_first(engine) -> None:
    with Session(engine) as session:
        campaign_id = make_party(session)
        for index in range(8):
            record_failed_check(session, campaign_id, f"Pick lock {index}", "Sleight of Hand")
        session.commit()
        checks = recent_failed_checks(session, campaign_id)
        assert len(checks) == 6
        assert "Pick lock 7" in checks[0] and "Sleight of Hand" in checks[0]
        assert "Pick lock 2" in checks[-1]


class _Referee:
    """Stands in for the utility model: returns a fixed decision."""

    utility_model = "fake"

    def __init__(self, decision: RollDecisionOutput) -> None:
        self.decision = decision

    async def chat_structured(self, *_args, **_kwargs) -> RollDecisionOutput:
        return self.decision


def _context(engine, failed: tuple[str, ...] = ()):
    with Session(engine) as session:
        campaign_id = make_party(session)
        context = build_campaign_context(session, campaign_id, turn_limit=20)
    return replace(context, failed_checks=failed)


def test_true_style_snaps_the_referees_dc(engine) -> None:
    decision = RollDecisionOutput(requires_roll=True, ability="Strength", skill="Athletics", dc=12)
    result = asyncio.run(decide_roll(_Referee(decision), _context(engine), "I climb the wall."))
    assert result.dc == 10
    # Hiding has its own number in the book.
    decision = RollDecisionOutput(requires_roll=True, ability="Dexterity", skill="Stealth", dc=12)
    result = asyncio.run(decide_roll(_Referee(decision), _context(engine), "I sneak past."))
    assert result.dc == 15


def test_easy_style_keeps_the_referees_dc(engine) -> None:
    style.configure("easy")
    decision = RollDecisionOutput(requires_roll=True, ability="Dexterity", skill="Stealth", dc=12)
    result = asyncio.run(decide_roll(_Referee(decision), _context(engine), "I sneak past."))
    assert result.dc == 12


def test_repeating_a_failed_approach_fails_without_a_roll(engine) -> None:
    decision = RollDecisionOutput(
        requires_roll=True, ability="Strength", skill="Athletics", dc=15, repeat_of_failed=True
    )
    context = _context(engine, failed=("Athletics at Gate: Force the door",))
    result = asyncio.run(decide_roll(_Referee(decision), context, "I force the door again."))
    assert result.requires_roll is False and result.repeat_of_failed is True


def test_repeat_flag_is_ignored_when_nothing_has_failed(engine) -> None:
    decision = RollDecisionOutput(
        requires_roll=True, ability="Strength", skill="Athletics", dc=15, repeat_of_failed=True
    )
    result = asyncio.run(decide_roll(_Referee(decision), _context(engine), "I force the door."))
    assert result.requires_roll is True and result.repeat_of_failed is False


def test_referee_prompt_carries_the_scale_and_failures_in_true_style(engine) -> None:
    context = _context(engine, failed=("Athletics at Gate: Force the door",))
    _system, user = build_roll_decision_messages(context, "I force the door again.")
    assert "25 nearly impossible" in user and "Force the door" in user
    style.configure("easy")
    _system, user = build_roll_decision_messages(context, "I force the door again.")
    assert "25 nearly impossible" not in user


def test_narrator_is_impartial_in_true_style_only() -> None:
    assert "impartial" in narration_system()
    style.configure("easy")
    assert narration_system() == NARRATION_SYSTEM


def test_outcome_events_reach_the_narrator(engine) -> None:
    system, user = build_dm_prompt(
        _context(engine), "I force the door again.", [], outcome_events=(REPEAT_FAILURE_EVENT,)
    )
    assert REPEAT_FAILURE_EVENT in user and "impartial" in system


class _Low:
    def randint(self, _minimum: int, _maximum: int) -> int:
        return 3


def test_a_failed_roll_is_remembered(engine) -> None:
    from dndllm26.game.play import create_pending_roll, prepare_action, prepare_roll_resolution

    from sqlmodel import select

    from dndllm26.db.models import CampaignOpening

    with Session(engine) as session:
        campaign_id = make_party(session)
        opening = session.exec(select(CampaignOpening)).one()
        opening.status = "complete"
        session.add(opening)
        session.commit()
        action = prepare_action(
            session,
            campaign_id=campaign_id,
            idempotency_key="act-fail-1",
            action="Climb the wall",
            prompt_history_limit=10,
            stale_seconds=900,
        )
        pending = create_pending_roll(
            session,
            request_id=action.request_id,
            decision=RollDecisionOutput(
                requires_roll=True, ability="Strength", skill="Athletics", dc=20, reason="Climb"
            ),
        )
        prepare_roll_resolution(
            session,
            campaign_id=campaign_id,
            pending_roll_id=pending.id,
            idempotency_key="roll-fail-1",
            random_source=_Low(),
        )
        checks = recent_failed_checks(session, campaign_id)
        assert len(checks) == 1 and "Athletics" in checks[0] and "Climb the wall" in checks[0]


def test_repeat_flag_only_applies_to_actions_that_need_a_check(engine) -> None:
    decision = RollDecisionOutput(requires_roll=False, repeat_of_failed=True)
    context = _context(engine, failed=("Persuasion at Gate: Talk to the guard",))
    result = asyncio.run(decide_roll(_Referee(decision), context, "I say hello to the guard."))
    assert result.repeat_of_failed is False


def test_roll_narration_describes_the_outcome_without_numbers() -> None:
    import inspect

    from dndllm26.game import prompts

    text = inspect.getsource(prompts.build_roll_resolution_prompt)
    assert "reflect the stored dice result directly" not in text
    assert "never state dice numbers" in text
