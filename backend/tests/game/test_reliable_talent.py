"""Reliable Talent (rogue 7): on a check with a trained skill, a d20 below 10 counts as 10.
Feral Instinct (barbarian 7): initiative rolled twice, keeping the better."""

from __future__ import annotations

import pytest

import json

from sqlmodel import Session, select

from dndllm26.db.models import Character
from dndllm26.game.play import create_pending_roll, prepare_action, prepare_roll_resolution
from dndllm26.game.schemas import RollDecisionOutput
from tests.game.test_help_action import _party
from tests.game.test_inspiration import Dice


def _rogue_check(session: Session, level: int, skill: str, natural: int):
    cid, _friend = _party(session)
    hero = session.exec(
        select(Character).where(Character.campaign_id == cid, Character.role == "protagonist")
    ).one()
    hero.character_class, hero.level = "Rogue", level
    hero.skills_json = json.dumps(["Stealth", "Acrobatics"])
    session.add(hero)
    session.commit()
    prep = prepare_action(session, campaign_id=cid, idempotency_key=f"a-{skill}-{level}",
                          action="I try it.", prompt_history_limit=10, stale_seconds=900)  # fmt: skip
    pending = create_pending_roll(
        session,
        request_id=prep.request_id,
        decision=RollDecisionOutput(
            requires_roll=True, ability="Dexterity", skill=skill, dc=15, reason="Try"
        ),
    )
    return prepare_roll_resolution(
        session,
        campaign_id=cid,
        pending_roll_id=pending.id,
        idempotency_key=f"r-{skill}-{level}",
        random_source=Dice(natural),
    ).dice_roll


def test_a_seasoned_rogue_never_rolls_below_ten_on_a_trained_skill(engine) -> None:
    with Session(engine) as session:
        roll = _rogue_check(session, 7, "Acrobatics", 3)
    assert roll.total == 10 + roll.modifier


def test_not_for_untrained_skills_or_younger_rogues(engine) -> None:
    with Session(engine) as session:
        untrained = _rogue_check(session, 7, "Athletics", 3)
    with Session(engine) as session:
        young = _rogue_check(session, 6, "Acrobatics", 3)
    assert untrained.total == 3 + untrained.modifier
    assert young.total == 3 + young.modifier


@pytest.mark.real_initiative
def test_feral_instinct_keeps_the_better_initiative() -> None:
    from dndllm26.game.combat import hero_initiative

    barbarian = Character(campaign_id=1, name="Ka", character_class="Barbarian", ancestry="Human",
                          dexterity=10, level=7)  # fmt: skip
    assert hero_initiative(barbarian, Dice(4, 17)) == 17
    barbarian.level = 6
    assert hero_initiative(barbarian, Dice(4, 17)) == 4


def test_both_are_announced_and_listed() -> None:
    from dndllm26.game.progression import new_at_level
    from dndllm26.game.saves import passive_save_features

    assert "Reliable Talent" in new_at_level("Rogue", 6, 7)
    assert "Feral Instinct" in new_at_level("Barbarian", 6, 7)
    rogue = Character(campaign_id=1, name="R", character_class="Rogue", ancestry="Human", level=7)
    assert any("Reliable Talent" in line for line in passive_save_features(rogue))
