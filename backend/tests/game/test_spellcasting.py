"""Spells outside fights follow the rules: the GM knows them, and casting spends real slots."""

from __future__ import annotations

import json

from sqlmodel import Session, select

from dndllm26.db.models import CampaignOpening, Character, Turn
from dndllm26.game.campaigns import build_campaign_context
from dndllm26.game.play import persist_narrative, prepare_action
from dndllm26.game.prompts import build_dm_prompt, build_world_update_messages
from dndllm26.game.spellcasting import spell_summary
from dndllm26.game.types import WorldUpdate
from tests.game.party import make_party


def _ready(session: Session) -> int:
    campaign_id = make_party(session, companions=1)
    opening = session.exec(
        select(CampaignOpening).where(CampaignOpening.campaign_id == campaign_id)
    ).one()
    opening.status = "complete"
    session.add(opening)
    session.commit()
    return campaign_id


def _cast(session: Session, campaign_id: int, key: str, *spells: str) -> None:
    action = prepare_action(
        session,
        campaign_id=campaign_id,
        idempotency_key=key,
        action="Act.",
        prompt_history_limit=10,
        stale_seconds=900,
    )
    update = WorldUpdate(
        location="Road",
        objective="Go on",
        summary="Magic.",
        choices=("Go on.",),
        spells_cast=spells,
    )
    told = f"Somebody casts {', '.join(one.rpartition(': ')[2] for one in spells)}."
    persist_narrative(session, request_id=action.request_id, dm_text=told, world_update=update)
    session.commit()


def _cleric(session: Session, campaign_id: int) -> Character:
    return session.exec(
        select(Character).where(
            Character.campaign_id == campaign_id, Character.character_class == "Cleric"
        )
    ).one()


def _slots(character: Character) -> dict[str, int]:
    from dndllm26.game.catalog import normalise_resources

    resources = json.loads(character.resources_json)
    return normalise_resources(character.character_class, character.level, resources)["spell_slots"]


def _notes(session: Session, campaign_id: int) -> list[str]:
    return [
        turn.content
        for turn in session.exec(
            select(Turn).where(Turn.campaign_id == campaign_id, Turn.speaker == "System")
        ).all()
    ]


def test_the_sheet_summary_lists_spells_and_slots_left(engine) -> None:
    with Session(engine) as session:
        campaign_id = _ready(session)
        cleric = _cleric(session, campaign_id)
        line = spell_summary(cleric)
        assert "Sacred Flame (cantrip)" in line and "Healing Word (1st)" in line
        assert line.endswith("spell slots left 1st 2/2")
        assert line.count("(1st)") == 4 and line.count("(cantrip)") == 3
        fighter = session.exec(
            select(Character).where(
                Character.campaign_id == campaign_id, Character.character_class == "Fighter"
            )
        ).one()
        assert spell_summary(fighter) == ""


def test_the_gm_knows_spells_slots_and_the_rule(engine) -> None:
    with Session(engine) as session:
        campaign_id = _ready(session)
        context = build_campaign_context(session, campaign_id, turn_limit=10)
        system, story = build_dm_prompt(context, "Ally0 heals me.", [])
        assert "spell slots left 1st 2/2" in story
        assert "needs a free spell slot" in system
        _system, helper = build_world_update_messages("Story.", context.world)
        assert "spells_cast" in helper


def test_casting_a_leveled_spell_spends_a_slot(engine) -> None:
    with Session(engine) as session:
        campaign_id = _ready(session)
        _cast(session, campaign_id, "s-0001", "Ally0: Cure Wounds")
        assert _slots(_cleric(session, campaign_id)) == {"1": 1}
        assert "Ally0 casts Cure Wounds (1st-level slot, 1 left)." in _notes(session, campaign_id)


def test_a_bare_spell_name_finds_whoever_knows_it(engine) -> None:
    with Session(engine) as session:
        campaign_id = _ready(session)
        _cast(session, campaign_id, "s-0001", "Bless")
        assert _slots(_cleric(session, campaign_id)) == {"1": 1}


def test_cantrips_and_unknown_spells_cost_nothing(engine) -> None:
    with Session(engine) as session:
        campaign_id = _ready(session)
        _cast(session, campaign_id, "s-0001", "Ally0: Sacred Flame", "Ash: Fireball", "Wish")
        assert _slots(_cleric(session, campaign_id)) == {"1": 2}
        assert _notes(session, campaign_id) == [] or all(
            "casts" not in note for note in _notes(session, campaign_id)
        )


def test_running_out_of_slots_is_noted_and_never_goes_negative(engine) -> None:
    with Session(engine) as session:
        campaign_id = _ready(session)
        _cast(session, campaign_id, "s-0001", "Cure Wounds", "Healing Word")
        _cast(session, campaign_id, "s-0002", "Cure Wounds")
        assert _slots(_cleric(session, campaign_id)) == {"1": 0}
        assert "Ally0 has no spell slot left for Cure Wounds." in _notes(session, campaign_id)
