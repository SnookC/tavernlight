"""Foes at large: enemies who ran from a fight, or whom the party ran from.

The GM is told about them so the world can remember: they may come back for revenge, warn their
friends, or turn up again somewhere when it makes sense. A foe beaten later (same name) is no
longer at large.
"""

from __future__ import annotations

import json

from sqlmodel import Session, col, select

from dndllm26.db.models import Combatant, Encounter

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
            fled = bool(resources.get("fled"))
            left_standing = encounter.status == "fled" and not foe.defeated
            if (fled or left_standing) and foe.name not in beaten_later:
                away.append(foe.name)
            elif foe.defeated and not resources.get("fled"):
                beaten_later.add(foe.name)
        if away and len(found) < LIMIT:
            how = "you fled from them" if encounter.status == "fled" else "fled"
            found.append(f"{_names(away)} ({how}: {encounter.name})")
    return found
