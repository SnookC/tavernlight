"""Saving throws in the story: the GM can ask for one (skill "Saving Throw"), and the hero adds
their proficiency when their class is trained in that save. Ancestry traits that work on saves
roll with advantage: Gnome Cunning (Int/Wis/Cha saves), Dwarven Resilience (against poison),
Fey Ancestry (elves, against charm) and Brave (halflings, against fear)."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.db.models import Character
from dndllm26.game.catalog import ability_modifier, proficiency_bonus
from dndllm26.game.play import create_pending_roll, prepare_action
from dndllm26.game.schemas import RollDecisionOutput
from tests.game.test_help_action import _party


def _hero(session: Session, campaign_id: int, klass: str, ancestry: str, saves: list[str]):
    hero = session.exec(
        select(Character).where(
            Character.campaign_id == campaign_id, Character.role == "protagonist"
        )
    ).one()
    hero.character_class, hero.ancestry, hero.saves_json = klass, ancestry, json.dumps(saves)
    session.add(hero)
    session.commit()
    return hero


def _save(session: Session, campaign_id: int, ability: str, action: str, key: str, reason: str):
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
            requires_roll=True, ability=ability, skill="Saving Throw", dc=13, reason=reason
        ),
    )


def test_a_trained_save_adds_proficiency(engine) -> None:
    with Session(engine) as session:
        cid, _ = _party(session)
        hero = _hero(session, cid, "Rogue", "Human", ["dexterity", "intelligence"])
        pending = _save(
            session, cid, "Dexterity", "I dive away from the falling stones", "1", "Rockfall"
        )
        expected = ability_modifier(hero.dexterity) + proficiency_bonus(hero.level)
        assert pending.formula == f"1d20{expected:+d}"
        assert not pending.helped_by


def test_an_untrained_save_is_the_plain_ability(engine) -> None:
    with Session(engine) as session:
        cid, _ = _party(session)
        hero = _hero(session, cid, "Rogue", "Human", ["dexterity", "intelligence"])
        pending = _save(session, cid, "Constitution", "I drink the strange brew", "2", "Bad ale")
        expected = ability_modifier(hero.constitution)
        assert pending.formula == (f"1d20{expected:+d}" if expected else "1d20")


@pytest.mark.parametrize(
    ("ancestry", "ability", "reason", "trait"),
    [
        ("Gnome", "Wisdom", "The witch's spell grips your mind", "Gnome Cunning"),
        ("Dwarf", "Constitution", "The dart's poison burns", "Dwarven Resilience"),
        ("Elf", "Wisdom", "The fey lord tries to charm you", "Fey Ancestry"),
        ("Half-Elf", "Wisdom", "The siren's song beguiles you", "Fey Ancestry"),
        ("Halfling", "Wisdom", "The dragon's roar fills you with fear", "Brave"),
    ],
)
def test_ancestry_traits_give_advantage_on_their_saves(engine, ancestry, ability, reason, trait):
    with Session(engine) as session:
        cid, _ = _party(session)
        _hero(session, cid, "Fighter", ancestry, ["strength", "constitution"])
        pending = _save(session, cid, ability, "I hold firm", "3", reason)
        assert pending.helped_by == trait


def test_traits_do_not_reach_other_saves(engine) -> None:
    with Session(engine) as session:
        cid, _ = _party(session)
        _hero(session, cid, "Fighter", "Gnome", ["strength", "constitution"])
        pending = _save(session, cid, "Dexterity", "I dive aside", "4", "A blade trap swings")
        assert not pending.helped_by


def test_the_downloaded_sheet_lists_trained_saves(engine) -> None:
    from dndllm26.game.hero_sheet import sheet_markdown

    with Session(engine) as session:
        cid, _ = _party(session)
        hero = _hero(session, cid, "Rogue", "Gnome", ["dexterity", "intelligence"])
        text = sheet_markdown(session, hero)
        dex = ability_modifier(hero.dexterity) + proficiency_bonus(hero.level)
        assert f"- Saving throws (trained): Dexterity {dex:+d}, Intelligence" in text
        assert "Gnomish Cunning" in text


def test_class_save_features_count_in_the_story(engine) -> None:
    """The same features that help in fights: a paladin's Aura of Protection, a barbarian's
    Danger Sense on Dexterity saves, and the Resilient feat."""
    with Session(engine) as session:
        cid, friend = _party(session)
        friend.character_class, friend.level, friend.charisma = "Paladin", 6, 16
        session.add(friend)
        hero = _hero(session, cid, "Barbarian", "Human", ["strength", "constitution"])
        hero.level = 2
        hero.resources_json = json.dumps(
            {**json.loads(hero.resources_json or "{}"), "feats": ["resilient"]}
        )
        session.add(hero)
        session.commit()
        pending = _save(session, cid, "Dexterity", "I leap clear", "5", "The floor gives way")
        assert pending.helped_by == "Danger Sense"
        assert pending.formula == f"1d20{ability_modifier(hero.dexterity) + 3:+d}"


def test_resilient_trains_constitution_saves(engine) -> None:
    with Session(engine) as session:
        cid, _ = _party(session)
        hero = _hero(session, cid, "Rogue", "Human", ["dexterity", "intelligence"])
        hero.resources_json = json.dumps(
            {**json.loads(hero.resources_json or "{}"), "feats": ["resilient"]}
        )
        session.add(hero)
        session.commit()
        pending = _save(session, cid, "Constitution", "I hold my breath", "6", "Choking smoke")
        expected = ability_modifier(hero.constitution) + proficiency_bonus(hero.level)
        assert pending.formula == f"1d20{expected:+d}"
