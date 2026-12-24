"""Going without sleep (Xanathar's rule): each day that ends more than a day after the last long
rest calls for a Constitution save, DC 10 and 5 harder for each day after that; a failure adds
a level of exhaustion."""

from __future__ import annotations

import json

from sqlmodel import Session, col, select

from dndllm26.db.models import Character, GameEvent, Turn
from dndllm26.game.dice import RandomSource, roll_formula

REST_EVENT = "long_rest_day"
FATIGUE_DIE: RandomSource | None = None  # tests swap in fixed dice


def mark_rested(session: Session, campaign_id: int, day: int) -> None:
    from dndllm26.game.campaigns import add_event

    add_event(session, campaign_id, REST_EVENT, {"day": day})


def _last_rest_day(session: Session, campaign_id: int, today: int) -> int:
    payload = session.exec(
        select(GameEvent.payload_json)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == REST_EVENT)
        .order_by(col(GameEvent.id).desc())
    ).first()
    if payload is None:
        # Saves from before this rule start counting from now.
        mark_rested(session, campaign_id, today)
        return today
    return int(json.loads(payload).get("day", today))


def _con_save(character: Character) -> int:
    from dndllm26.game.catalog import proficiency_bonus
    from dndllm26.game.scores import modifier

    trained = {str(s).casefold() for s in json.loads(character.saves_json or "[]")}
    from dndllm26.game.feats import feats_of

    if "resilient" in feats_of(character.resources_json):
        trained.add("constitution")
    bonus = modifier(character, "constitution")
    return bonus + (proficiency_bonus(character.level) if "constitution" in trained else 0)


def new_day_without_rest(session: Session, campaign_id: int, old_day: int, new_day: int) -> None:
    """Called when the clock turns over without sleep."""
    from dndllm26.game.exhaustion import add_exhaustion

    days = new_day - _last_rest_day(session, campaign_id, old_day)
    if days < 2:
        return
    dc = 10 + 5 * (days - 2)
    results = []
    for character in session.exec(
        select(Character).where(Character.campaign_id == campaign_id)
    ).all():
        if character.current_hp <= 0:
            continue
        bonus = _con_save(character)
        natural = roll_formula("1d20", random_source=FATIGUE_DIE).total
        total = natural + bonus
        if total >= dc:
            results.append(f"{character.name} {total} (holds up)")
            continue
        name = character.name
        level = add_exhaustion(session, character, cause="days without sleep")
        results.append(
            f"{name} {total} (dies of exhaustion)"
            if level >= 6
            else f"{name} {total} (exhaustion level {level})"
        )
    if results:
        session.add(
            Turn(
                campaign_id=campaign_id,
                speaker="System",
                content=(
                    f"{days - 1} day{'s' if days > 2 else ''} without a long rest: Constitution save, "
                    f"DC {dc}. " + "; ".join(results) + ". Each level of exhaustion takes 2 off "
                    "checks, saves and attacks; a long rest takes one level away."
                ),
            )
        )
