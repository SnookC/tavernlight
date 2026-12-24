"""A small scoreboard for the Journal: moves made, fights, foes, lucky and unlucky dice, coin."""

from __future__ import annotations

import json

from sqlalchemy import func
from sqlmodel import Session, col, select

from dndllm26.db.models import Character, Combatant, DiceRoll, Encounter, GameEvent, Turn
from dndllm26.game.inventory import COIN_VALUES, parse_entry


def _natural(formula: str, rolls: list[int]) -> int:
    if not rolls:
        return 0
    if formula.startswith("2d20kh1"):
        return max(rolls)
    if formula.startswith("2d20kl1"):
        return min(rolls)
    return rolls[0] if formula.startswith("1d20") else 0


def campaign_tally(session: Session, campaign_id: int) -> dict[str, int]:
    moves = session.exec(
        select(func.count())
        .select_from(Turn)
        .where(Turn.campaign_id == campaign_id, Turn.speaker == "Player")
    ).one()
    encounters = session.exec(select(Encounter).where(Encounter.campaign_id == campaign_id)).all()
    won = [item.id for item in encounters if item.status == "victory"]
    foes = 0
    if won:
        for foe in session.exec(
            select(Combatant).where(
                col(Combatant.encounter_id).in_(won),
                Combatant.side == "enemy",
                Combatant.defeated == True,  # noqa: E712 - SQL comparison
            )
        ).all():
            if not json.loads(foe.resources_json or "{}").get("fled"):
                foes += 1
    twenties = ones = 0
    for formula, rolls_json, dc in session.exec(
        select(DiceRoll.formula, DiceRoll.rolls_json, DiceRoll.dc).where(
            DiceRoll.campaign_id == campaign_id
        )
    ).all():
        if dc is not None and dc <= 1:
            continue  # an automatic move (dodge, change lane): its d20 means nothing
        try:
            natural = _natural(formula, [int(value) for value in json.loads(rolls_json)])
        except (ValueError, TypeError):
            continue
        twenties += natural == 20
        ones += natural == 1
    copper = 0
    for payload in session.exec(
        select(GameEvent.payload_json).where(
            GameEvent.campaign_id == campaign_id, GameEvent.event_type == "loot_found"
        )
    ).all():
        for item in json.loads(payload).get("items", []):
            parsed = parse_entry(item)
            if parsed and parsed[0] in COIN_VALUES:
                copper += COIN_VALUES[parsed[0]] * parsed[1]
    from dndllm26.game.bastions.house import read, worth
    from dndllm26.game.market import purse_copper
    from dndllm26.game.trade_goods import worth_of

    party = session.exec(select(Character).where(Character.campaign_id == campaign_id)).all()
    packs = [str(entry) for member in party for entry in json.loads(member.inventory_json or "[]")]
    purse = (sum(purse_copper(member) for member in party) + worth_of(packs)) // 100
    return {
        "moves": int(moves),
        "fights_won": len(won),
        "fights_fled": sum(item.status == "fled" for item in encounters),
        "foes_defeated": foes,
        "natural_20s": twenties,
        "natural_1s": ones,
        "gold_found": copper // 100,
        "fortune": purse + worth(read(session, campaign_id)),
    }
