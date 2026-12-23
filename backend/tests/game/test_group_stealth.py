"""Sneaking as a party is a group check: it works if at least half the party passes."""

from __future__ import annotations

from sqlmodel import Session, select

from dndllm26.db.models import Turn
from dndllm26.game.play import create_pending_roll, prepare_action, prepare_roll_resolution
from dndllm26.game.schemas import RollDecisionOutput
from tests.game.test_help_action import _party
from tests.game.test_inspiration import Dice


def _sneak(session: Session, campaign_id: int, key: str, skill: str = "Stealth"):
    prep = prepare_action(
        session,
        campaign_id=campaign_id,
        idempotency_key=f"a-{key}",
        action="We sneak past the guards.",
        prompt_history_limit=10,
        stale_seconds=900,
    )
    return create_pending_roll(
        session,
        request_id=prep.request_id,
        decision=RollDecisionOutput(
            requires_roll=True, ability="Dexterity", skill=skill, dc=12, reason="Guards"
        ),
    )


def test_a_clumsy_companion_can_give_the_party_away(engine) -> None:
    with Session(engine) as session:
        campaign_id, friend = _party(session)
        pending = _sneak(session, campaign_id, "1")
        # hero rolls 20 (passes), companion rolls 1 (fails): 1 of 2 pass = half: success
        ok = prepare_roll_resolution(
            session,
            campaign_id=campaign_id,
            pending_roll_id=pending.id,
            idempotency_key="r-1",
            random_source=Dice(20, 1),
        )
        assert ok.dice_roll.outcome == "success"
        note = (
            session.exec(select(Turn).where(Turn.speaker == "Roll").order_by(Turn.id.desc()))
            .first()
            .content
        )
        assert "Group check" in note and friend.name in note


def test_when_most_of_the_party_fails_the_hero_is_caught_too(engine) -> None:
    with Session(engine) as session:
        campaign_id, _friend = _party(session)
        pending = _sneak(session, campaign_id, "2")
        # hero rolls 2 (fails), companion rolls 3 (fails)
        result = prepare_roll_resolution(
            session,
            campaign_id=campaign_id,
            pending_roll_id=pending.id,
            idempotency_key="r-2",
            random_source=Dice(2, 3),
        )
        assert result.dice_roll.outcome == "failure"


def test_other_checks_are_the_heros_alone(engine) -> None:
    with Session(engine) as session:
        campaign_id, _friend = _party(session)
        pending = _sneak(session, campaign_id, "3", skill="Athletics")
        result = prepare_roll_resolution(
            session,
            campaign_id=campaign_id,
            pending_roll_id=pending.id,
            idempotency_key="r-3",
            random_source=Dice(20),
        )
        note = (
            session.exec(select(Turn).where(Turn.speaker == "Roll").order_by(Turn.id.desc()))
            .first()
            .content
        )
        assert "Group check" not in note and result.dice_roll.outcome == "success"


def test_a_companion_in_chain_mail_rolls_twice_and_keeps_the_lower(engine) -> None:
    import json

    with Session(engine) as session:
        campaign_id, friend = _party(session)
        friend.character_class = "Fighter"
        friend.inventory_json = json.dumps(["chain mail"])
        session.add(friend)
        session.commit()
        pending = _sneak(session, campaign_id, "9")
        # hero 20 passes; companion rolls 19 then 1 and must keep the 1
        prepare_roll_resolution(
            session,
            campaign_id=campaign_id,
            pending_roll_id=pending.id,
            idempotency_key="r-9",
            random_source=Dice(20, 19, 1),
        )
        note = (
            session.exec(select(Turn).where(Turn.speaker == "Roll").order_by(Turn.id.desc()))
            .first()
            .content
        )
    assert "chain mail is noisy" in note and f"{friend.name} 1 " in note
