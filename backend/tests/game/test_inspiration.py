"""Inspiration: the GM rewards great roleplay, and the player spends it to roll with advantage."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ValidationError
from dndllm26.db.models import CampaignOpening, Character, Turn
from dndllm26.game.campaigns import build_campaign_context
from dndllm26.game.inspiration import has_inspiration
from dndllm26.game.play import (
    create_pending_roll,
    persist_narrative,
    prepare_action,
    prepare_roll_resolution,
)
from dndllm26.game.prompts import build_world_update_messages
from dndllm26.game.schemas import RollDecisionOutput
from dndllm26.game.types import WorldUpdate
from tests.game.party import make_party


class Dice:
    def __init__(self, *rolls: int) -> None:
        self.rolls = list(rolls)

    def randint(self, _low: int, _high: int) -> int:
        return self.rolls.pop(0)


def _ready(session: Session) -> tuple[int, Character]:
    campaign_id = make_party(session, companions=0)
    opening = session.exec(
        select(CampaignOpening).where(CampaignOpening.campaign_id == campaign_id)
    ).one()
    opening.status = "complete"
    session.add(opening)
    session.commit()
    hero = session.exec(select(Character).where(Character.campaign_id == campaign_id)).one()
    return campaign_id, hero


def _turn(session: Session, campaign_id: int, key: str, award: str = "") -> None:
    action = prepare_action(
        session,
        campaign_id=campaign_id,
        idempotency_key=key,
        action="I give my last coin to the orphan.",
        prompt_history_limit=10,
        stale_seconds=900,
    )
    update = WorldUpdate(
        location="Gate", objective="Go", summary="Kindness.", choices=(), inspiration_awarded=award
    )
    persist_narrative(session, request_id=action.request_id, dm_text="Story.", world_update=update)
    session.commit()


def _roll(
    session: Session, campaign_id: int, key: str, dice: Dice, inspired: bool, portent=None
):  # fmt: skip
    action = prepare_action(
        session,
        campaign_id=campaign_id,
        idempotency_key=f"a-{key}",
        action="Climb the wall",
        prompt_history_limit=10,
        stale_seconds=900,
    )
    pending = create_pending_roll(
        session,
        request_id=action.request_id,
        decision=RollDecisionOutput(
            requires_roll=True, ability="Strength", skill="Athletics", dc=15, reason="Climb"
        ),
    )
    return prepare_roll_resolution(
        session,
        campaign_id=campaign_id,
        pending_roll_id=pending.id,
        idempotency_key=f"r-{key}",
        random_source=dice,
        use_inspiration=inspired,
        portent=portent,
    )


def _finish(session: Session, preparation) -> None:
    from dndllm26.db.models import ActionRequest

    request = session.get(ActionRequest, preparation.request_id)
    request.status = "complete"
    session.add(request)
    session.commit()


def test_the_gm_can_award_inspiration_once(engine) -> None:
    with Session(engine) as session:
        campaign_id, hero = _ready(session)
        _turn(session, campaign_id, "i-0001", "gave away their last coin")
        session.refresh(hero)
        assert has_inspiration(hero)
        notes = [
            t.content for t in session.exec(select(Turn).where(Turn.speaker == "System")).all()
        ]
        assert "Ash gains Inspiration: gave away their last coin." in notes


def test_awards_are_rare(engine) -> None:
    with Session(engine) as session:
        campaign_id, hero = _ready(session)
        _turn(session, campaign_id, "i-0001", "kind")
        _finish(session, _roll(session, campaign_id, "1", Dice(5, 18), inspired=True))
        _turn(session, campaign_id, "i-0002", "kind again")
        session.refresh(hero)
        assert not has_inspiration(hero)
        for number in range(10):
            _turn(session, campaign_id, f"w-{number:04d}")
        _turn(session, campaign_id, "i-0003", "brave")
        session.refresh(hero)
        assert has_inspiration(hero)


def test_spending_inspiration_rolls_two_d20s_and_keeps_the_higher(engine) -> None:
    with Session(engine) as session:
        campaign_id, hero = _ready(session)
        _turn(session, campaign_id, "i-0001", "kind")
        result = _roll(session, campaign_id, "1", Dice(4, 17), inspired=True)
        roll = result.dice_roll
        assert list(roll.rolls) == [4, 17]
        assert roll.formula.startswith("2d20kh1")
        assert roll.total == 17 + roll.modifier
        session.refresh(hero)
        assert not has_inspiration(hero)


def test_a_natural_twenty_on_the_kept_die_succeeds(engine) -> None:
    with Session(engine) as session:
        campaign_id, _hero = _ready(session)
        _turn(session, campaign_id, "i-0001", "kind")
        result = _roll(session, campaign_id, "1", Dice(1, 20), inspired=True)
        assert result.dice_roll.outcome == "success"


def test_asking_without_inspiration_just_rolls_once(engine) -> None:
    with Session(engine) as session:
        campaign_id, _hero = _ready(session)
        result = _roll(session, campaign_id, "1", Dice(9), inspired=True)
        assert list(result.dice_roll.rolls) == [9]


def test_the_helper_knows_whether_the_hero_has_inspiration(engine) -> None:
    with Session(engine) as session:
        campaign_id, _hero = _ready(session)
        context = build_campaign_context(session, campaign_id, turn_limit=10)
        _system, helper = build_world_update_messages("Story.", context.world)
        assert "inspiration_awarded" in helper


def test_the_sheet_shows_inspiration(engine) -> None:
    with Session(engine) as session:
        campaign_id, hero = _ready(session)
        _turn(session, campaign_id, "i-0001", "kind")
        session.refresh(hero)
        assert json.loads(hero.resources_json)["inspiration"] is True


def test_a_portent_takes_the_place_of_the_roll(engine) -> None:
    with Session(engine) as session:
        campaign_id, hero = _ready(session)
        hero.character_class, hero.level = "Wizard", 3
        hero.resources_json = json.dumps({"subclass": "divination", "portents": [19, 4]})
        session.add(hero)
        session.commit()
        preparation = _roll(session, campaign_id, "seen", Dice(2), False, portent=19)
        assert (
            list(preparation.dice_roll.rolls) == [19] and preparation.dice_roll.outcome == "success"
        )
        session.refresh(hero)
        assert json.loads(hero.resources_json)["portents"] == [4]
        _finish(session, preparation)
        with pytest.raises(ValidationError, match="already come to pass"):
            _roll(session, campaign_id, "again", Dice(2), False, portent=19)


def test_a_near_miss_draws_on_the_heros_path(engine, monkeypatch) -> None:
    from dndllm26.game import caster_paths
    from tests.game.test_spells_in_fights import Table

    monkeypatch.setattr(caster_paths, "roll_formula", Table(rest=5))
    with Session(engine) as session:
        campaign_id, hero = _ready(session)
        hero.character_class, hero.level, hero.charisma = "Warlock", 6, 16
        hero.resources_json = json.dumps({"subclass": "fiend"})
        session.add(hero)
        session.commit()
        first = _roll(session, campaign_id, "x", Dice(2), False)  # hopeless: the luck is kept
        bonus = first.dice_roll.modifier
        _finish(session, first)
        found = _roll(session, campaign_id, "luck", Dice(12 - bonus), False)
        assert found.dice_roll.total == 17 and found.dice_roll.outcome == "success"
        session.refresh(hero)
        assert json.loads(hero.resources_json)["path_used"] == {"own_luck": 1}
