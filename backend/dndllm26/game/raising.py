"""Calling the dead back with the party's own magic: Raise Dead, Reincarnate, Resurrection and True
Resurrection (2024 rules). The temple sells the same (temple.py)."""

from __future__ import annotations

import json

from sqlmodel import Session, col, select

from dndllm26.core.errors import ConflictError
from dndllm26.db.models import Character, FallenHero
from dndllm26.game.dice import RandomSource, roll_formula

# spell -> how many days somebody may have been dead.
WITHIN = {"raise_dead": 10, "reincarnate": 10, "resurrection": 36_500, "true_resurrection": 73_000}
NEW_BODY = ("Aasimar", "Dragonborn", "Dwarf", "Elf", "Gnome", "Goliath", "Halfling", "Human", "Orc",
            "Tiefling")  # fmt: skip


def call_back(
    session: Session, caster: Character, key: str, name: str, dice: RandomSource | None = None
) -> str:
    """The friend who died last, if the spell still reaches them. Returns the line. No commit."""
    from dndllm26.game.armor import armor_class_for
    from dndllm26.game.campaigns import add_event
    from dndllm26.game.clock import current_time
    from dndllm26.game.temple import CONDITION, ORDEAL, _day_of, _left_on_them, bring_back

    campaign_id = caster.campaign_id
    today = current_time(session, campaign_id)[0]
    fallen = session.exec(
        select(FallenHero)
        .where(FallenHero.campaign_id == campaign_id)
        .order_by(col(FallenHero.died_at).desc())
    ).all()
    dead = next(
        (one for one in fallen if today - _day_of(session, campaign_id, one) <= WITHIN[key]), None
    )
    if dead is None:
        raise ConflictError(f"There is nobody whom {name} could call back.")
    who, at = dead.name, dead.place
    back = bring_back(session, campaign_id, dead, inventory=_left_on_them(dead))
    line = f"{who} breathes again"
    sheet = json.loads(back.resources_json or "{}")
    sheet.pop("exhaustion", None)
    if key == "reincarnate":
        folk = NEW_BODY[roll_formula("1d10", random_source=dice).total - 1]
        line += f", in the body of {'an' if folk[0] in 'AEIOU' else 'a'} {folk.lower() if folk in {'Human'} else folk}"
        back.ancestry = folk
        back.current_hp = back.max_hp
    elif key == "true_resurrection":
        back.current_hp = back.max_hp
        line += ", whole and well"
    else:
        if key == "resurrection":
            back.current_hp = back.max_hp
        sheet[CONDITION] = ORDEAL
        back.conditions_json = json.dumps([CONDITION])
        line += f", with −{ORDEAL} on every d20 roll until rested: one less after each long rest"
    back.resources_json = json.dumps(sheet)
    back.armor_class = armor_class_for(back)
    session.add(back)
    session.flush()
    add_event(session, campaign_id, "revived", {"name": who, "by": caster.name, "at": at})
    return line + "."
