"""Foes at large: enemies who ran from a fight, or whom the party ran from.

The GM is told about them so the world can remember: they may come back for revenge, warn their
friends, or turn up again somewhere when it makes sense. A foe beaten later (same name) is no
longer at large.
"""

from __future__ import annotations

import json
import re

from sqlmodel import Session, col, select

from dndllm26.db.models import Combatant, Encounter
from dndllm26.game.catalog import ENEMIES

LIMIT = 5


def _names(names: list[str]) -> str:
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


def foes_at_large(session: Session, campaign_id: int) -> list[str]:
    encounters = session.exec(
        select(Encounter)
        .where(Encounter.campaign_id == campaign_id, Encounter.status != "active")
        .order_by(col(Encounter.id).desc())
    ).all()
    beaten_later: set[str] = set()
    found: list[str] = []
    for encounter in encounters:  # newest first
        foes = session.exec(
            select(Combatant).where(
                Combatant.encounter_id == encounter.id, Combatant.side == "enemy"
            )
        ).all()
        away: list[str] = []
        for foe in foes:
            resources = json.loads(foe.resources_json or "{}")
            fled = bool(resources.get("fled")) and not resources.get("talked_down")
            left_standing = encounter.status == "fled" and not foe.defeated
            if (fled or left_standing) and foe.name not in beaten_later:
                away.append(foe.name)
            elif foe.defeated and not resources.get("fled"):
                beaten_later.add(foe.name)
        if away and len(found) < LIMIT:
            how = "you fled from them" if encounter.status == "fled" else "fled"
            found.append(f"{_names(away)} ({how}: {encounter.name})")
    return found


_NUMBERED = re.compile(r"\s+\d+$")
GENERIC = {str(stats["name"]).casefold() for stats in ENEMIES.values()}


def _named(name: str) -> bool:
    """'Captain Rusk' is someone; 'Bandit 2' or 'Young Blue Dragon' is just a monster."""
    return _NUMBERED.sub("", name).casefold() not in GENERIC


def fallen_foes(session: Session, campaign_id: int, limit: int = 10) -> list[str]:
    """Named foes the party has killed or taken captive, newest first."""
    won = session.exec(
        select(Encounter.id)
        .where(Encounter.campaign_id == campaign_id, Encounter.status == "victory")
        .order_by(col(Encounter.id).desc())
    ).all()
    found: list[str] = []
    seen: set[str] = set()
    for encounter_id in won:
        for foe in session.exec(
            select(Combatant).where(
                Combatant.encounter_id == encounter_id,
                Combatant.side == "enemy",
                Combatant.defeated == True,  # noqa: E712 - SQL comparison
            )
        ).all():
            resources = json.loads(foe.resources_json or "{}")
            if resources.get("fled") or not _named(foe.name) or foe.name.casefold() in seen:
                continue
            seen.add(foe.name.casefold())
            found.append(f"{foe.name} ({'captured' if resources.get('surrendered') else 'slain'})")
    return found[:limit]


def slain_names(session: Session, campaign_id: int) -> set[str]:
    return {
        line.rsplit(" (", 1)[0].casefold()
        for line in fallen_foes(session, campaign_id, limit=100)
        if line.endswith("(slain)")
    }


RETURN_CHANCE_PER_DAY = 6  # one day in six, rolled per day that passes


def foe_returns(campaign_id: int, day: int, days_passed: int, foes: tuple[str, ...]) -> str:
    """The foe at large (the newest grudge) who comes back today, or ''. Each day that passed
    is a 1-in-6 chance; the answer is fixed for a given day, like the weather."""
    import hashlib

    if not foes:
        return ""
    for offset in range(max(1, days_passed)):
        seed = f"{campaign_id}:{day - offset}:return"
        roll = int(hashlib.sha256(seed.encode()).hexdigest(), 16) % RETURN_CHANCE_PER_DAY
        if roll == 0:
            return foes[0].split(" (")[0]
    return ""
