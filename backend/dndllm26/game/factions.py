"""How groups regard the hero: the City Watch, a thieves' guild, a village. Every member of a
group shares its feeling, so one fight with a guard follows the hero to the next guard."""

from __future__ import annotations

import json

from sqlmodel import Session, col, select

from dndllm26.db.models import Character, GameEvent
from dndllm26.game.npc_memory import MAX_NOTES, parse_attitude

FACTION_EVENT = "faction_standing"
MAX_SHOWN = 6


def _key(name: str) -> str:
    folded = " ".join(name.split()).casefold()
    return folded[4:] if folded.startswith("the ") else folded


def record_factions(session: Session, campaign_id: int, lines: tuple[str, ...]) -> None:
    from dndllm26.game.campaigns import add_event

    party = {
        _key(name)
        for name in session.exec(
            select(Character.name).where(Character.campaign_id == campaign_id)
        ).all()
    }
    for line in lines:
        parsed = parse_attitude(line)
        if parsed is None:
            continue
        name, attitude, reason = parsed
        if _key(name) in party or _key(name.split()[0]) in party:
            continue
        add_event(
            session,
            campaign_id,
            FACTION_EVENT,
            {"name": name, "attitude": attitude, "reason": reason},
        )
    session.flush()


def faction_journal(session: Session, campaign_id: int) -> list[dict]:
    """Each group once, with its latest feeling and the reasons, most recently changed first."""
    groups: dict[str, dict] = {}
    for payload in session.exec(
        select(GameEvent.payload_json)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == FACTION_EVENT)
        .order_by(col(GameEvent.id))
    ).all():
        entry = json.loads(payload)
        key = _key(str(entry.get("name", "")))
        if not key:
            continue
        group = groups.pop(key, {"name": entry["name"], "attitude": "neutral", "notes": []})
        group["attitude"] = entry["attitude"]
        reason = str(entry.get("reason") or "")
        if reason and (not group["notes"] or group["notes"][-1] != reason):
            group["notes"] = [*group["notes"], reason][-MAX_NOTES:]
        groups[key] = group  # re-inserted last: the newest change
    return list(reversed(groups.values()))


def faction_lines(session: Session, campaign_id: int) -> tuple[str, ...]:
    """'City Watch: hostile (you fled from a guard)' for the GM, newest first."""
    return tuple(
        f"{group['name']}: {group['attitude']}"
        + (f" ({group['notes'][-1]})" if group["notes"] else "")
        for group in faction_journal(session, campaign_id)[:MAX_SHOWN]
    )
