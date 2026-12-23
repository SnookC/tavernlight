"""How NPCs feel about the hero, kept between turns so the GM plays them consistently."""

from __future__ import annotations

import json
import re

from sqlmodel import Session, select

from dndllm26.db.models import Character, NpcMemory, now_utc

ATTITUDES = ("hostile", "wary", "neutral", "friendly", "loyal")
_SYNONYMS = {
    "hostile": "hostile",
    "angry": "hostile",
    "furious": "hostile",
    "enemy": "hostile",
    "hateful": "hostile",
    "vengeful": "hostile",
    "wary": "wary",
    "suspicious": "wary",
    "distrustful": "wary",
    "cautious": "wary",
    "uneasy": "wary",
    "afraid": "wary",
    "fearful": "wary",
    "neutral": "neutral",
    "indifferent": "neutral",
    "friendly": "friendly",
    "grateful": "friendly",
    "warm": "friendly",
    "helpful": "friendly",
    "trusting": "friendly",
    "kind": "friendly",
    "loyal": "loyal",
    "devoted": "loyal",
}
_WORDS = re.compile(r"[a-z]+")
_REASON = re.compile(r"\s(?:-|–|—|because|since)\s*|,\s*|\(\s*", re.I)
_NEGATIONS = frozenset({"not", "no", "never", "nor", "longer", "less", "without"})
MAX_NOTES = 3
MAX_SHOWN = 8


def parse_attitude(line: str) -> tuple[str, str, str] | None:
    """Read 'Name: feeling - reason' as the GM writes it; anything else is ignored."""
    name, colon, rest = line.partition(":")
    name = " ".join(name.split())
    if not colon or not name or len(name) > 60:
        return None
    attitude = ""
    position = 0
    before: list[str] = []
    for match in _WORDS.finditer(rest.casefold()):
        negated = bool(_NEGATIONS.intersection(before[-2:]))
        before.append(match.group())
        if match.group() in _SYNONYMS and not negated:
            attitude = _SYNONYMS[match.group()]
            position = match.end()
            break
    if not attitude:
        return None
    reason = ""
    split = _REASON.search(rest, position)
    if split:
        reason = rest[split.end() :].strip(" .)")
    return name, attitude, " ".join(reason.split())[:140]


def record_attitudes(session: Session, campaign_id: int, lines: tuple[str, ...]) -> None:
    party = {
        name.casefold()
        for name in session.exec(
            select(Character.name).where(Character.campaign_id == campaign_id)
        ).all()
    }
    for line in lines:
        parsed = parse_attitude(line)
        if parsed is None:
            continue
        name, attitude, reason = parsed
        if name.casefold() in party or name.split()[0].casefold() in party:
            continue
        memory = next(
            (
                row
                for row in session.exec(
                    select(NpcMemory).where(NpcMemory.campaign_id == campaign_id)
                ).all()
                if row.name.casefold() == name.casefold()
            ),
            None,
        )
        if memory is None:
            memory = NpcMemory(campaign_id=campaign_id, name=name)
        notes = list(json.loads(memory.notes_json))
        if reason and (not notes or notes[-1] != reason):
            notes.append(reason)
        memory.attitude = attitude
        memory.notes_json = json.dumps(notes[-MAX_NOTES:])
        memory.updated_at = now_utc()
        session.add(memory)
        session.flush()


def _remembered(session: Session, campaign_id: int) -> list[NpcMemory]:
    party = {
        name.casefold()
        for name in session.exec(
            select(Character.name).where(Character.campaign_id == campaign_id)
        ).all()
    }
    return [
        memory
        for memory in session.exec(
            select(NpcMemory)
            .where(NpcMemory.campaign_id == campaign_id)
            .order_by(NpcMemory.updated_at.desc(), NpcMemory.id.desc())
        ).all()
        if memory.name.casefold() not in party
    ]


def _slain(session: Session, campaign_id: int) -> set[str]:
    from dndllm26.game.foes_at_large import slain_names

    return slain_names(session, campaign_id)


def npc_feelings(session: Session, campaign_id: int) -> tuple[str, ...]:
    """The GM's view: the NPCs most recently dealt with, and why they feel as they do."""
    lines = []
    dead = _slain(session, campaign_id)
    for memory in _remembered(session, campaign_id)[:MAX_SHOWN]:
        if memory.name.casefold() in dead:
            lines.append(f"{memory.name}: dead (slain by the party)")
            continue
        notes = json.loads(memory.notes_json)
        why = f" ({'; '.join(notes)})" if notes else ""
        lines.append(f"{memory.name}: {memory.attitude}{why}")
    return tuple(lines)


def npc_journal(session: Session, campaign_id: int) -> list[dict[str, str]]:
    """The player's view for the Journal: who they've met and the latest reason."""
    dead = _slain(session, campaign_id)
    return [
        {
            "name": memory.name,
            "attitude": memory.attitude,
            "note": "Slain by the party."
            if memory.name.casefold() in dead
            else (json.loads(memory.notes_json) or [""])[-1],
        }
        for memory in _remembered(session, campaign_id)
    ]
