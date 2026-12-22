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


def award_inspiration(session: Session, campaign_id: int, reason: str) -> None:
    from dndllm26.game.campaigns import add_event

    hero = _hero(session, campaign_id)
    reason = " ".join(reason.split()).strip(" .")[:160]
    if not reason or hero is None or has_inspiration(hero) or hero.current_hp <= 0:
        return
    if not _cooldown_over(session, campaign_id):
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


def spend_inspiration(session: Session, campaign_id: int) -> bool:
    hero = _hero(session, campaign_id)
    if not has_inspiration(hero):
        return False
    assert hero is not None
    _set(hero, False)
    session.add(hero)
    return True
