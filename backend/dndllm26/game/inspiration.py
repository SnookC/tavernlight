"""Inspiration: a rare reward for great roleplay that the player spends to roll with advantage."""

from __future__ import annotations

import json

from sqlmodel import Session, select

from dndllm26.db.models import Character, GameEvent, Turn

INSPIRATION_COOLDOWN = 10  # of the player's turns between awards


def _hero(session: Session, campaign_id: int) -> Character | None:
    return session.exec(
        select(Character).where(
            Character.campaign_id == campaign_id, Character.role == "protagonist"
        )
    ).first()


def has_inspiration(character: Character | None) -> bool:
    return bool(character and json.loads(character.resources_json or "{}").get("inspiration"))


def _set(character: Character, value: bool) -> None:
    resources = json.loads(character.resources_json or "{}")
    resources["inspiration"] = value
    character.resources_json = json.dumps(resources)


def _cooldown_over(session: Session, campaign_id: int) -> bool:
    last = session.exec(
        select(GameEvent.id)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == "inspiration_awarded")
        .order_by(GameEvent.id.desc())  # type: ignore[union-attr]
    ).first()
    if last is None:
        return True
    since = session.exec(
        select(GameEvent.id).where(
            GameEvent.campaign_id == campaign_id,
            GameEvent.event_type == "player_action",
            GameEvent.id > last,
        )
    ).all()
    return len(since) >= INSPIRATION_COOLDOWN


def award_inspiration(
    session: Session, campaign_id: int, reason: str, *, whenever: bool = False
) -> None:
    from dndllm26.game.campaigns import add_event

    hero = _hero(session, campaign_id)
    reason = " ".join(reason.split()).strip(" .")[:160]
    if not reason or hero is None or has_inspiration(hero) or hero.current_hp <= 0:
        return
    if not whenever and not _cooldown_over(session, campaign_id):
        return
    _set(hero, True)
    session.add(hero)
    session.add(
        Turn(
            campaign_id=campaign_id,
            speaker="System",
            content=f"{hero.name} gains Inspiration: {reason}.",
        )
    )
    add_event(session, campaign_id, "inspiration_awarded", {"reason": reason})


LUCK_USED = "luck_used"


def luck_left(character: Character | None) -> int:
    """Luck points a Lucky hero still has today: as many as their proficiency bonus, and one more for
    whoever carries a Luck Blade."""
    from dndllm26.game.catalog import proficiency_bonus
    from dndllm26.game.feats import has_feat

    from dndllm26.game.magic_items import wears

    if character is None:
        return 0
    points = proficiency_bonus(character.level) if has_feat(character, "lucky") else 0
    points += bool(wears(character, "luck"))  # a Luck Blade's one second chance a day
    used = int(json.loads(character.resources_json or "{}").get(LUCK_USED, 0))
    return max(0, points - used)


def spend_inspiration(session: Session, campaign_id: int) -> str:
    """Spend Heroic Inspiration, or else a luck point, for advantage on a roll. Returns what was
    spent, or '' if there was nothing. In a fight the fighter's own copy of the sheet is updated
    too, so it stays spent."""
    from dndllm26.db.models import Combatant
    from dndllm26.game.combat import active_encounter

    hero = _hero(session, campaign_id)
    if hero is None:
        return ""
    spent = {}
    if has_inspiration(hero):
        spent = {"inspiration": False}
    elif luck_left(hero):
        used = int(json.loads(hero.resources_json or "{}").get(LUCK_USED, 0))
        spent = {LUCK_USED: used + 1}
    if not spent:
        return ""
    hero.resources_json = json.dumps({**json.loads(hero.resources_json or "{}"), **spent})
    session.add(hero)
    if fight := active_encounter(session, campaign_id):
        for fighter in session.exec(
            select(Combatant).where(
                Combatant.encounter_id == fight.id, Combatant.character_id == hero.id
            )
        ):
            fighter.resources_json = json.dumps(
                {**json.loads(fighter.resources_json or "{}"), **spent}
            )
            session.add(fighter)
    return "Inspiration" if "inspiration" in spent else "Luck"
