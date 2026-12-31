"""Companions joining and leaving: only an NPC who likes the hero can join, and the hero stays."""

from __future__ import annotations

import json

from sqlmodel import Session, select

from dndllm26.db.models import (
    Campaign,
    Character,
    Combatant,
    Encounter,
    NpcMemory,
    Turn,
    WorldState,
)
from dndllm26.game.catalog import ABILITIES, ANCESTRIES, CLASSES, build_hero_sheet
from dndllm26.game.types import WorldUpdate

MAX_PARTY = 4
WILLING = frozenset({"friendly", "loyal"})


def _pick(word_list: list[str], options: dict[str, object], default: str) -> str:
    lookup = {name.casefold(): name for name in options}
    return next((lookup[word] for word in word_list if word in lookup), default)


def tell(session: Session, campaign_id: int, text: str) -> None:
    session.add(Turn(campaign_id=campaign_id, speaker="System", content=text))


def _join(session: Session, campaign: Campaign, line: str) -> None:
    name, _colon, rest = line.partition(":")
    name = " ".join(name.split())[:100]
    party = list(session.exec(select(Character).where(Character.campaign_id == campaign.id)).all())
    if not name or len(party) >= MAX_PARTY:
        return
    if any(member.name.casefold() == name.casefold() for member in party):
        return
    memory = next(
        (
            row
            for row in session.exec(
                select(NpcMemory).where(NpcMemory.campaign_id == campaign.id)
            ).all()
            if row.name.casefold() == name.casefold()
        ),
        None,
    )
    if memory is None or memory.attitude not in WILLING:
        return
    words = [word.strip(",.").casefold() for word in rest.split()]
    ancestry = _pick(words, ANCESTRIES, "Human")
    character_class = _pick(words, CLASSES, "Fighter")
    state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign.id)).first()
    where = state.current_location if state else "the road"
    reasons = json.loads(memory.notes_json or "[]")
    backstory = f"{memory.name} joined the party at {where}" + (
        f" after {reasons[-1]}." if reasons else "."
    )
    enlist(session, campaign, memory.name, ancestry, character_class, backstory)
    tell(
        session, campaign.id or 0, f"{memory.name} ({ancestry} {character_class}) joins the party."
    )


def enlist(
    session: Session, campaign: Campaign, name: str, ancestry: str, character_class: str, backstory: str,
) -> Character:  # fmt: skip
    """Somebody new in the party, at the party's level."""
    sheet = build_hero_sheet(ancestry, character_class)
    recruit = Character(
        campaign_id=campaign.id or 0,
        name=name,
        ancestry=ancestry,
        character_class=character_class,
        backstory=backstory[:2000],
        inventory_json=json.dumps(sheet["inventory"], ensure_ascii=False),
        role="companion",
        level=1,
        **{ability: sheet[ability] for ability in ABILITIES},
        max_hp=sheet["max_hp"],
        current_hp=sheet["max_hp"],
        armor_class=sheet["armor_class"],
        speed=sheet["speed"],
        skills_json=json.dumps(sheet["skills"]),
        saves_json=json.dumps(sheet["saves"]),
        spells_json=json.dumps(sheet["spells"]),
        resources_json=json.dumps(sheet["resources"]),
    )
    from dndllm26.game.armor import armor_class_for

    recruit.armor_class = armor_class_for(recruit)
    session.add(recruit)
    session.flush()
    from dndllm26.game.progression import apply_levels

    apply_levels(session, campaign)  # arrive at the party's level
    return recruit


def dismiss(session: Session, campaign_id: int, name: str) -> None:
    name = " ".join(name.split()).strip(" .").casefold()
    companion = next(
        (
            member
            for member in session.exec(
                select(Character).where(
                    Character.campaign_id == campaign_id, Character.role == "companion"
                )
            ).all()
            if member.name.casefold() == name
        ),
        None,
    )
    if companion is None:
        return
    from dndllm26.game.hirelings import hand_back, wage_of

    if wage_of(companion):
        hand_back(session, campaign_id, companion)
    for combatant in session.exec(
        select(Combatant).where(Combatant.character_id == companion.id)
    ).all():
        combatant.character_id = None
        session.add(combatant)
    session.flush()
    tell(session, campaign_id, f"{companion.name} leaves the party.")
    session.delete(companion)
    session.flush()


def apply_recruits(session: Session, campaign_id: int, update: WorldUpdate) -> None:
    if not (update.companion_joined or update.companion_left):
        return
    fighting = session.exec(
        select(Encounter.id).where(
            Encounter.campaign_id == campaign_id, Encounter.status == "active"
        )
    ).first()
    campaign = session.get(Campaign, campaign_id)
    if fighting is not None or campaign is None:
        return
    if update.companion_left:
        dismiss(session, campaign_id, update.companion_left)
    if update.companion_joined:
        _join(session, campaign, update.companion_joined)
