"""Take them alive: a melee blow that would bring a foe to 0 hit points can knock it out instead.

The player says once whether the party holds back its last blows; from then on every melee attack of
theirs that would kill leaves the foe out cold. Arrows, fire and most spells ask nobody."""

from __future__ import annotations

import json

from sqlmodel import Session, col, select

from dndllm26.db.models import Combatant, GameEvent

CHOSEN = "take_alive"
OUT = "knocked_out"


def alive_wanted(session: Session, campaign_id: int) -> bool:
    payload = session.exec(
        select(GameEvent.payload_json)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == CHOSEN)
        .order_by(col(GameEvent.id).desc())
    ).first()
    return bool(payload and json.loads(payload).get("on"))


def choose(session: Session, campaign_id: int, on: bool) -> bool:
    from dndllm26.game.campaigns import add_event

    if alive_wanted(session, campaign_id) != on:
        add_event(session, campaign_id, CHOSEN, {"on": on})
        session.commit()
    return on


def is_out(foe: Combatant) -> bool:
    return bool(json.loads(foe.resources_json or "{}").get(OUT))


def stayed(
    session: Session, campaign_id: int, foe: Combatant, events: list[str], *, melee: bool
) -> bool:
    """Whether the blow that just brought this foe down was held back at the last moment."""
    if not melee or not foe.defeated or foe.side != "enemy" or is_out(foe):
        return False
    if not alive_wanted(session, campaign_id):
        return False
    sheet = json.loads(foe.resources_json or "{}")
    sheet[OUT] = True
    foe.resources_json = json.dumps(sheet)
    session.add(foe)
    events.append(f"{foe.name} is knocked out, alive.")
    return True


def fate_of(foe: Combatant) -> str:
    """What became of a foe who no longer fights: "" is dead, or still standing."""
    sheet = json.loads(foe.resources_json or "{}")
    if sheet.get("talked_down"):
        return "talked down"
    if sheet.get("fled"):
        return "fled"
    if int(((sheet.get("holds") or {}).get("petrifying") or {}).get("failed") or 0) >= 3:
        return "stone"
    if sheet.get("surrendered"):
        return "surrendered"
    return "knocked out" if sheet.get(OUT) else ""


def note_the_sleepers(session: Session, campaign_id: int, foes: list[Combatant]) -> None:
    """Whoever was knocked out is a fact the GM must keep: alive, and at the party's mercy."""
    from dndllm26.game.campaigns import get_or_create_world_state
    from dndllm26.game.gm_memory import rule_fact

    names = [foe.name for foe in foes if foe.side == "enemy" and is_out(foe)]
    if not names:
        return
    where = get_or_create_world_state(session, campaign_id).current_location
    who = names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"
    rule_fact(
        session, campaign_id,
        f"{who} {'was' if len(names) == 1 else 'were'} knocked out by the party{f' at {where}' if where else ''}: "
        "alive, out cold for up to an hour, and at the party's mercy.",
    )  # fmt: skip
