"""Heroes who go on: whoever has lived through one campaign can be kept in the Hero Library as they are now, level,
gear, gold, feats and all, and begin another with them."""

from __future__ import annotations

import json
from typing import Any

from sqlmodel import Session, col, select

from dndllm26.core.errors import ConflictError, NotFoundError
from dndllm26.db.models import Campaign, Character, GameEvent, Hero, Quest, now_utc
from dndllm26.game.catalog import ABILITIES, normalise_resources

MARK = "veteran"  # in the sheet: {"of": the campaign's title, "of_id": its number}
# What belongs to a day, a fight or a place, and doesn't come along.
_LEFT_BEHIND = (
    "plague", "hired", "needled", "waded", "temp_hp", "beast", "elixirs", "exhaustion", "drained", "raised", "story_shape",
    "lent_hp", "retinue", "reactions_off", "relentless_dc", "natural_recovery_used", "arcane_recovery_used",
    "restoration_used", "pearl_used", "path_used", "portents", "shape", "iron_flask",
)  # fmt: skip
TOLD = 420


def veteran_of(resources_json: str | None) -> str:
    """The campaign this hero comes from, or ""."""
    try:
        held = json.loads(resources_json or "{}").get(MARK) or {}
    except (ValueError, AttributeError):
        return ""
    return str(held.get("of", ""))


def _rested(character: Character) -> tuple[dict[str, Any], int]:
    """The sheet as after a good week's sleep, and the hit points with nothing lent or taken."""
    from dndllm26.game.combat import FIGHT_FLAGS
    from dndllm26.game.story_magic import LENT

    sheet = json.loads(character.resources_json or "{}")
    most = character.max_hp + int(sheet.get("drained", 0) or 0) - int(sheet.get(LENT, 0) or 0)
    for gone in (*FIGHT_FLAGS, *_LEFT_BEHIND, LENT, "spell_slots", "class_uses"):
        sheet.pop(gone, None)
    path = {"subclass": sheet["subclass"]} if sheet.get("subclass") else {}
    fresh = normalise_resources(character.character_class, character.level, dict(path))
    sheet["spell_slots"], sheet["class_uses"] = fresh["spell_slots"], fresh["class_uses"]
    sheet["hit_dice"] = character.level
    return sheet, max(1, most)


def _what_they_did(session: Session, campaign: Campaign) -> str:
    done = session.exec(
        select(Quest.title)
        .where(Quest.campaign_id == campaign.id, Quest.status == "complete")
        .order_by(col(Quest.id).desc())
        .limit(6)
    ).all()
    line = f"Before this, there was {campaign.title}."
    if done:
        line += f" Deeds remembered: {'; '.join(reversed(done))}."
    return line[:TOLD]


def keep(session: Session, campaign_id: int, character_id: int) -> Hero:
    """Put a hero in the library as they are. Keeping them again brings the one that is there up to date."""
    from dndllm26.game.combat import active_encounter
    from dndllm26.game.hirelings import wage_of

    character = session.get(Character, character_id)
    campaign = session.get(Campaign, campaign_id)
    if campaign is None or character is None or character.campaign_id != campaign_id:
        raise NotFoundError("That hero isn't in this campaign.")
    if active_encounter(session, campaign_id):
        raise ConflictError("Finish the fight first.")
    if character.current_hp <= 0:
        raise ConflictError(f"{character.name} is in no state to go anywhere.")
    if wage_of(character):
        raise ConflictError(f"{character.name} works for you. Their life is their own.")
    sheet, most = _rested(character)
    before = json.loads(character.resources_json or "{}").get(MARK) or {}
    sheet[MARK] = {"of": campaign.title, "of_id": campaign_id}
    hero = next(
        (
            one for one in session.exec(select(Hero).where(Hero.name == character.name))
            if (json.loads(one.resources_json or "{}").get(MARK) or {}).get("of_id") == campaign_id
        ),
        None,
    ) or Hero(name=character.name)  # fmt: skip
    past = character.backstory
    tale = _what_they_did(session, campaign)
    if before.get("of_id") != campaign_id and tale not in past:
        past = f"{past.rstrip()[: 4000 - len(tale) - 2]}\n\n{tale}"
    hero.ancestry, hero.character_class, hero.backstory = (
        character.ancestry, character.character_class, past,
    )  # fmt: skip
    hero.level = character.level
    for ability in ABILITIES:
        setattr(hero, ability, getattr(character, ability))
    hero.max_hp, hero.armor_class, hero.speed = most, character.armor_class, character.speed
    hero.inventory_json = character.inventory_json
    hero.skills_json, hero.saves_json = character.skills_json, character.saves_json
    hero.spells_json, hero.resources_json = character.spells_json, json.dumps(sheet)
    hero.updated_at = now_utc()
    session.add(hero)
    session.add(GameEvent(
        campaign_id=campaign_id, event_type="hero_kept", payload_json=json.dumps({"name": character.name})
    ))  # fmt: skip
    session.commit()
    session.refresh(hero)
    return hero
