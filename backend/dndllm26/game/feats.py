"""Feats: at levels 4 and 8 (fighters also 6, rogues also 10) a hero may take one of these
instead of two ability points."""

from __future__ import annotations

import json
from typing import Any

from sqlmodel import Session

from dndllm26.core.errors import ConflictError, ValidationError
from dndllm26.db.models import Character, Turn

FEATS: dict[str, dict[str, str]] = {
    "tough": {"name": "Tough", "summary": "+2 maximum HP for every level you have, now and later."},
    "alert": {"name": "Alert", "summary": "+5 to initiative: you act sooner in fights."},
    "war_caster": {
        "name": "War Caster",
        "summary": "Roll twice and keep the better die when a hit tests your concentration.",
    },
    "savage_attacker": {
        "name": "Savage Attacker",
        "summary": "Your weapon damage is rolled twice and the higher roll is kept.",
    },
    "resilient": {
        "name": "Resilient (Constitution)",
        "summary": "+1 Constitution, and your proficiency bonus counts on Constitution saves.",
    },
}
TOUGH_PER_LEVEL = 2


def feats_of(resources: dict[str, Any] | str | None) -> list[str]:
    if isinstance(resources, str):
        try:
            resources = json.loads(resources or "{}")
        except json.JSONDecodeError:
            return []
    return [str(feat) for feat in (resources or {}).get("feats", [])]


def take_feat(session: Session, campaign_id: int, character_id: int, key: str) -> Character:
    character = session.get(Character, character_id)
    if character is None or character.campaign_id != campaign_id:
        raise ConflictError("That hero is not in this campaign.")
    if key not in FEATS:
        raise ValidationError("That is not a feat this game knows.")
    resources = json.loads(character.resources_json or "{}")
    if int(resources.get("ability_increase_pending", 0)) < 2:
        raise ConflictError("No ability increase is waiting to be chosen.")
    taken = feats_of(resources)
    if key in taken:
        raise ConflictError(f"{character.name} already has {FEATS[key]['name']}.")
    if key == "tough":
        character.max_hp += TOUGH_PER_LEVEL * character.level
        character.current_hp += TOUGH_PER_LEVEL * character.level
    if key == "resilient":
        character.constitution = max(character.constitution, min(20, character.constitution + 1))
    resources["feats"] = [*taken, key]
    resources["ability_increase_pending"] = int(resources["ability_increase_pending"]) - 2
    character.resources_json = json.dumps(resources)
    session.add(character)
    session.add(
        Turn(
            campaign_id=campaign_id,
            speaker="System",
            content=f"{character.name} takes the {FEATS[key]['name']} feat. {FEATS[key]['summary']}",
        )
    )
    session.commit()
    session.refresh(character)
    return character
