"""Forage: in the wild, the party's best survivor spends a few hours looking for food.

One try a day. Survival (the best in the party) against a DC set by the land; success finds
1d6 + Wisdom modifier days of rations. It takes the morning or the afternoon."""

from __future__ import annotations

import json
import re

from sqlmodel import Session, col, select

from dndllm26.core.errors import ConflictError
from dndllm26.db.models import Character, GameEvent, Turn, WorldState
from dndllm26.game.campaigns import add_event
from dndllm26.game.catalog import ability_modifier
from dndllm26.game.clock import TIMES, advance_clock, current_time
from dndllm26.game.dice import RandomSource, roll_formula
from dndllm26.game.inventory import apply_inventory_changes
from dndllm26.game.skills import skill_bonus

EVENT = "foraged"
HARSH = (
    "desert", "dunes", "tundra", "glacier", "badlands", "wasteland", "cave", "cavern", "mine",
    "dungeon", "crypt", "tomb", "barrow", "ruin", "ruins", "mountain", "mountains", "peak",
)  # fmt: skip


def forage_dc(place: str) -> int:
    lowered = place.casefold()
    return 15 if any(re.search(rf"\b{word}\b", lowered) for word in HARSH) else 10


def foraged_today(session: Session, campaign_id: int) -> bool:
    day, _time = current_time(session, campaign_id)
    payload = session.exec(
        select(GameEvent.payload_json)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == EVENT)
        .order_by(col(GameEvent.id).desc())
    ).first()
    return bool(payload) and json.loads(payload).get("day") == day


def forage(session: Session, campaign_id: int, *, dice: RandomSource | None = None) -> str:
    from dndllm26.game.combat import active_encounter
    from dndllm26.game.progression import in_the_wild

    if active_encounter(session, campaign_id):
        raise ConflictError("No time to forage in the middle of a fight.")
    if not in_the_wild(session, campaign_id):
        raise ConflictError("There's nothing to forage here; buy food instead.")
    day, time = current_time(session, campaign_id)
    if foraged_today(session, campaign_id):
        raise ConflictError("The party has already searched for food today.")
    party = [
        hero
        for hero in session.exec(select(Character).where(Character.campaign_id == campaign_id))
        if hero.current_hp > 0
    ]
    if not party:
        raise ConflictError("No one is fit to go looking for food.")
    forager = max(party, key=lambda hero: skill_bonus(hero, "Survival"))
    state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first()
    dc = forage_dc(state.current_location if state else "")
    bonus = skill_bonus(forager, "Survival")
    roll = roll_formula("1d20", random_source=dice).total
    total = roll + bonus
    if total >= dc:
        found = max(
            1, roll_formula("1d6", random_source=dice).total + ability_modifier(forager.wisdom)
        )
        forager.inventory_json = json.dumps(
            apply_inventory_changes(
                json.loads(forager.inventory_json or "[]"), [f"{found} rations"], []
            )
        )
        session.add(forager)
        note = (
            f"Forage: {forager.name} rolls Survival {roll} {bonus:+d} = {total} vs DC {dc}, success:"
            f" berries, roots and small game, enough for {found} rations."
        )
    else:
        note = (
            f"Forage: {forager.name} rolls Survival {roll} {bonus:+d} = {total} vs DC {dc}, failure:"
            " hours of searching turn up nothing worth eating."
        )
    add_event(session, campaign_id, EVENT, {"day": day})
    session.add(Turn(campaign_id=campaign_id, speaker="System", content=note))
    later = TIMES[min(TIMES.index(time) + 1, len(TIMES) - 1)] if time in TIMES else time
    advance_clock(session, campaign_id, later)
    session.commit()
    return note
