"""What the evening's pastimes share: who the hero is, whether this is a place with people, coins."""

from __future__ import annotations

import json
from typing import Any

from sqlmodel import Session, col, select

from dndllm26.db.models import Character, GameEvent, Turn
from dndllm26.game.dice import RandomSource, roll_formula
from dndllm26.game.inventory import apply_inventory_changes
from dndllm26.game.skills import skill_bonus

LATE = ("evening", "night")


def hero_of(session: Session, campaign_id: int) -> Character | None:
    return session.exec(
        select(Character).where(
            Character.campaign_id == campaign_id, Character.role == "protagonist"
        )
    ).first()


def among_people(session: Session, campaign_id: int) -> bool:
    from dndllm26.game.progression import settled

    return settled(session, campaign_id)


def latest(session: Session, campaign_id: int, kind: str) -> dict[str, Any]:
    payload = session.exec(
        select(GameEvent.payload_json)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == kind)
        .order_by(col(GameEvent.id).desc())
    ).first()
    return json.loads(payload) if payload else {}


def every(session: Session, campaign_id: int, kind: str) -> list[dict[str, Any]]:
    return [
        json.loads(payload)
        for payload in session.exec(
            select(GameEvent.payload_json)
            .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == kind)
            .order_by(col(GameEvent.id))
        ).all()
    ]


def keep(
    session: Session, campaign_id: int, kind: str, state: dict[str, Any], *, alone: bool = False
) -> None:
    """Write it down. `alone`: only the latest of its kind matters, so the ones before it go."""
    from dndllm26.game.campaigns import add_event

    if alone:
        for older in session.exec(
            select(GameEvent).where(
                GameEvent.campaign_id == campaign_id, GameEvent.event_type == kind
            )
        ).all():
            session.delete(older)
    add_event(session, campaign_id, kind, state)
    session.flush()


def coins(hero: Character, gold: int) -> None:
    """Gold into the hero's purse, or out of it when it's negative."""
    if not gold:
        return
    sum_ = [f"{abs(gold)} gp"]
    into, out = (sum_, []) if gold > 0 else ([], sum_)
    hero.inventory_json = json.dumps(
        apply_inventory_changes(json.loads(hero.inventory_json or "[]"), into, out),
        ensure_ascii=False,
    )


def into_the_pack(hero: Character, item: str) -> None:
    hero.inventory_json = json.dumps(
        apply_inventory_changes(json.loads(hero.inventory_json or "[]"), [item], []),
        ensure_ascii=False,
    )


def tell(session: Session, campaign_id: int, line: str) -> None:
    session.add(Turn(campaign_id=campaign_id, speaker="System", content=line))


def d(sides: int, dice: RandomSource | None) -> int:
    return roll_formula(f"1d{sides}", random_source=dice).total


def check(
    hero: Character, skill: str, dice: RandomSource | None, *, edge: bool = False
) -> tuple[int, str]:
    """A skill check of the hero's: the total, and how it came about ("Insight 14 + 3 = 17")."""
    bonus = skill_bonus(hero, skill)
    rolls = [d(20, dice) for _ in range(2 if edge else 1)]
    best = max(rolls)
    shown = f"the better of {rolls[0]} and {rolls[1]}" if edge else str(best)
    sign = "+" if bonus >= 0 else "−"
    return best + bonus, f"{skill} {shown} {sign} {abs(bonus)} = {best + bonus}"
