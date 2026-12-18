"""Test helpers: a campaign with a hero and companions."""

from __future__ import annotations

from sqlmodel import Session, select

from dndllm26.db.models import Character, Hero
from dndllm26.game.campaigns import create_campaign
from dndllm26.game.catalog import ABILITIES, build_hero_sheet


def roster_hero(
    session: Session, name: str, ancestry: str = "Human", klass: str = "Fighter"
) -> Hero:
    sheet = build_hero_sheet(ancestry, klass)
    hero = Hero(
        name=name,
        ancestry=ancestry,
        character_class=klass,
        backstory=f"{name} wants glory.",
        **{ability: sheet[ability] for ability in ABILITIES},
        max_hp=sheet["max_hp"],
        armor_class=sheet["armor_class"],
        speed=sheet["speed"],
    )
    session.add(hero)
    session.flush()
    return hero


def make_party(session: Session, companions: int = 1) -> int:
    hero = roster_hero(session, "Ash")
    allies = [roster_hero(session, f"Ally{i}", "Dwarf", "Cleric") for i in range(companions)]
    campaign = create_campaign(
        session,
        title="Grim road",
        setting="A ruined road",
        tone="grim",
        protagonist_id=hero.id or 0,
        companion_ids=[ally.id or 0 for ally in allies],
        lore_document_ids=[],
    )
    return campaign.id or 0


def protagonist(session: Session, campaign_id: int) -> Character | None:
    return session.exec(
        select(Character)
        .where(Character.campaign_id == campaign_id)
        .where(Character.role == "protagonist")
    ).first()
