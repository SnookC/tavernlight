"""Life turns to history: recording fallen heroes and bringing in successors."""

from __future__ import annotations

import json

from sqlmodel import Session, select

from dndllm26.db.models import Character, Combatant, FallenHero, WorldState

_SHEET_FIELDS = (
    "name",
    "ancestry",
    "character_class",
    "role",
    "level",
    "strength",
    "dexterity",
    "constitution",
    "intelligence",
    "wisdom",
    "charisma",
    "max_hp",
    "armor_class",
    "speed",
    "backstory",
)
_SHEET_JSON_FIELDS = (
    "inventory_json",
    "skills_json",
    "saves_json",
    "spells_json",
    "resources_json",
    "conditions_json",
)


def record_fallen(session: Session, character: Character, cause: str) -> FallenHero:
    """Snapshot a dead character into history and remove them from the party."""
    state = session.exec(
        select(WorldState).where(WorldState.campaign_id == character.campaign_id)
    ).first()
    sheet: dict[str, object] = {field: getattr(character, field) for field in _SHEET_FIELDS}
    for field in _SHEET_JSON_FIELDS:
        sheet[field.removesuffix("_json")] = json.loads(getattr(character, field) or "null")
    fallen = FallenHero(
        campaign_id=character.campaign_id,
        name=character.name,
        ancestry=character.ancestry,
        character_class=character.character_class,
        level=character.level,
        role=character.role,
        backstory=character.backstory,
        sheet_json=json.dumps(sheet, ensure_ascii=False),
        cause=cause[:400],
        place=(state.current_location if state else "Unknown")[:240] or "Unknown",
    )
    session.add(fallen)
    for combatant in session.exec(
        select(Combatant).where(Combatant.character_id == character.id)
    ).all():
        combatant.character_id = None
        session.add(combatant)
    session.flush()
    session.delete(character)
    session.flush()
    return fallen


def needs_successor(session: Session, campaign_id: int) -> bool:
    has_hero = session.exec(
        select(Character.id)
        .where(Character.campaign_id == campaign_id)
        .where(Character.role == "protagonist")
    ).first()
    if has_hero is not None:
        return False
    return (
        session.exec(select(FallenHero.id).where(FallenHero.campaign_id == campaign_id)).first()
        is not None
    )


def fallen_heroes(session: Session, campaign_id: int) -> list[FallenHero]:
    return list(
        session.exec(
            select(FallenHero)
            .where(FallenHero.campaign_id == campaign_id)
            .order_by(FallenHero.died_at, FallenHero.id)
        ).all()
    )


def add_successor(session: Session, campaign_id: int, hero_id: int) -> Character:
    """A roster hero arrives to carry the story on after the last hero fell."""
    from dndllm26.core.errors import ConflictError, NotFoundError
    from dndllm26.db.models import Encounter, Hero, Turn
    from dndllm26.game.campaigns import add_event, character_from_hero, touch_campaign

    if not needs_successor(session, campaign_id):
        raise ConflictError("Your hero is still alive; there is no one to replace.")
    from dndllm26.game import one_life

    if one_life.vowed(session, campaign_id):
        raise ConflictError("It was one life, and it's over. Nobody takes their place.")
    hero = session.get(Hero, hero_id)
    if hero is None:
        raise NotFoundError("Hero not found.")
    party = session.exec(select(Character).where(Character.campaign_id == campaign_id)).all()
    if any(member.name.casefold() == hero.name.casefold() for member in party):
        raise ConflictError(f"{hero.name} is already in the party. Choose someone new.")
    for encounter in session.exec(
        select(Encounter).where(Encounter.campaign_id == campaign_id, Encounter.status == "active")
    ).all():
        encounter.status = "defeat"
        session.add(encounter)
    character = character_from_hero(hero, campaign_id, "protagonist")
    session.add(character)
    state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first()
    place = state.current_location if state else "the world"
    session.add(
        Turn(campaign_id=campaign_id, speaker="System", content=f"{hero.name} arrives in {place}.")
    )
    from dndllm26.db.models import Campaign
    from dndllm26.game.progression import apply_levels

    campaign = session.get(Campaign, campaign_id)
    if campaign is not None:
        session.flush()
        # A newcomer arrives at the level the party has earned, choices waiting on their sheet.
        for line in apply_levels(session, campaign):
            if line.startswith(hero.name):
                session.add(Turn(campaign_id=campaign_id, speaker="System", content=line))
        character.current_hp = character.max_hp
    add_event(session, campaign_id, "successor_joined", {"name": hero.name, "place": place})
    touch_campaign(session, campaign_id)
    session.flush()
    return character
