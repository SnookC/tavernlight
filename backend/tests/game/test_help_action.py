"""The Help action: a companion who lends a hand gives the hero advantage on the check."""

from __future__ import annotations

from sqlmodel import Session, select

from dndllm26.db.models import Character
from dndllm26.game.help_action import helper_in
from dndllm26.game.play import create_pending_roll, prepare_action, prepare_roll_resolution
from dndllm26.game.schemas import RollDecisionOutput
from tests.game.party import make_party
from tests.game.test_inspiration import Dice


def _party(session: Session) -> tuple[int, Character]:
    from dndllm26.db.models import CampaignOpening

    campaign_id = make_party(session, companions=1)
    opening = session.exec(
        select(CampaignOpening).where(CampaignOpening.campaign_id == campaign_id)
    ).one()
    opening.status = "complete"
    session.add(opening)
    session.commit()
    friend = session.exec(
        select(Character).where(
            Character.campaign_id == campaign_id, Character.role != "protagonist"
        )
    ).one()
    return campaign_id, friend


def test_naming_a_companion_and_asking_for_help_counts(engine) -> None:
    with Session(engine) as session:
        _cid, friend = _party(session)
        first = friend.name.split()[0]
        assert helper_in(f"{first} helps me climb the wall", [friend]) == friend.name
        assert helper_in(f"Together with {first} I lift the gate", [friend]) == friend.name
        assert helper_in("I climb the wall", [friend]) is None
        assert helper_in(f"I tell {first} to wait here while I climb", [friend]) is None
        friend.current_hp = 0
        assert helper_in(f"{first} helps me climb the wall", [friend]) is None


def test_a_helped_check_is_rolled_with_advantage_without_spending_inspiration(engine) -> None:
    with Session(engine) as session:
        campaign_id, friend = _party(session)
        first = friend.name.split()[0]
        action = prepare_action(
            session,
            campaign_id=campaign_id,
            idempotency_key="a-1",
            action=f"{first} helps me force the gate",
            prompt_history_limit=10,
            stale_seconds=900,
        )
        pending = create_pending_roll(
            session,
            request_id=action.request_id,
            decision=RollDecisionOutput(
                requires_roll=True,
                ability="Strength",
                skill="Athletics",
                dc=15,
                reason="Heavy gate",
            ),
        )
        assert pending.helped_by == friend.name
        result = prepare_roll_resolution(
            session,
            campaign_id=campaign_id,
            pending_roll_id=pending.id,
            idempotency_key="r-1",
            random_source=Dice(5, 16),
        )
        assert result.dice_roll.formula.startswith("2d20kh1")
        assert list(result.dice_roll.rolls) == [5, 16]
