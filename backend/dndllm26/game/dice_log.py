"""The dice log: the latest rolls, laid open, and how the d20s have averaged.

The GM never fudges a roll, and this is how the player can check: every roll is listed with its
dice, modifier, total and DC, and the average d20 over the whole campaign sits beside the 10.5
a fair die gives.
"""

from __future__ import annotations

import json
import re

from sqlmodel import Session, col, select

from dndllm26.db.models import DiceRoll
from dndllm26.game.tally import _natural

LIMIT = 30
_RESOLVE = re.compile(r"^Resolve (.+?)\.?$")


def _what(roll: DiceRoll) -> str:
    reason = (roll.reason or "").strip()
    if not reason:
        return roll.formula
    match = _RESOLVE.match(reason)
    if match:
        return match.group(1).capitalize()
    return reason[:120]


def dice_log(session: Session, campaign_id: int, limit: int = LIMIT) -> dict[str, object]:
    rows = session.exec(
        select(DiceRoll)
        .where(DiceRoll.campaign_id == campaign_id)
        .order_by(col(DiceRoll.id).desc())
    ).all()
    naturals: list[int] = []
    listed: list[dict[str, object]] = []
    for index, roll in enumerate(rows):
        try:
            faces = [int(value) for value in json.loads(roll.rolls_json or "[]")]
        except (TypeError, ValueError):
            faces = []
        natural = _natural(roll.formula, faces)
        if natural:
            naturals.append(natural)
        if index < limit:
            listed.append(
                {
                    "id": roll.id,
                    "what": _what(roll),
                    "formula": roll.formula,
                    "faces": faces,
                    "natural": natural or None,
                    "modifier": roll.modifier,
                    "total": roll.total,
                    "dc": roll.dc,
                    "outcome": roll.outcome,
                }
            )
    return {
        "rolls": listed,
        "d20_count": len(naturals),
        "d20_average": round(sum(naturals) / len(naturals), 1) if naturals else None,
    }
