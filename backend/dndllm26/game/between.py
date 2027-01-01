"""Turning one of a class's resources into another: slots into sorcery points and back, a slot into
Inspiration, a minute's rite for a warlock's slots. The same trades are made in a fight (as moves,
class_acts.py) and between fights (as buttons on the Party sheet).
"""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

from sqlmodel import Session

from dndllm26.core.errors import ConflictError, ValidationError
from dndllm26.db.models import Character, Turn
from dndllm26.game.catalog import magic_of, normalise_resources, spell_slots
from dndllm26.game.path_pools import left, most, spend

SLOT_PRICE = {1: 2, 2: 3, 3: 5, 4: 6, 5: 7}  # in sorcery points
SLOT_FROM = {1: 2, 2: 3, 3: 5, 4: 7, 5: 9}  # the sorcerer level each comes with


def _slots(character: Character, sheet: dict[str, Any]) -> dict[str, int]:
    held = normalise_resources(character.character_class, character.level, sheet)["spell_slots"]
    return {key: int(value) for key, value in held.items()}


def _full(character: Character) -> dict[str, int]:
    return spell_slots(magic_of(character), character.level)


def lowest_slot(character: Character, sheet: dict[str, Any]) -> str | None:
    return next((key for key, count in sorted(_slots(character, sheet).items()) if count > 0), None)


def slots_to_sell(character: Character, sheet: dict[str, Any]) -> list[int]:
    """The slot levels a sorcerer can turn into points right now."""
    if character.character_class != "Sorcerer":
        return []
    room = most(character, "sorcery") - left(sheet, character, "sorcery")
    return [int(key) for key, count in sorted(_slots(character, sheet).items())
            if count > 0 and room > 0]  # fmt: skip


def slots_to_buy(character: Character, sheet: dict[str, Any]) -> list[int]:
    if character.character_class != "Sorcerer":
        return []
    points, slots, full = (
        left(sheet, character, "sorcery"), _slots(character, sheet), _full(character),
    )  # fmt: skip
    return [
        level for level, price in SLOT_PRICE.items()
        if character.level >= SLOT_FROM[level] and points >= price
        and slots.get(str(level), 0) < full.get(str(level), 0)
    ]  # fmt: skip


def _points(count: int) -> str:
    return f"{count} sorcery point{'s' if count != 1 else ''}"


def sell_slot(character: Character, sheet: dict[str, Any], level: int) -> str:
    if level not in slots_to_sell(character, sheet):
        raise ValidationError("There is no such slot to turn into points.")
    slots = _slots(character, sheet)
    slots[str(level)] -= 1
    sheet["spell_slots"] = slots
    gained = min(level, most(character, "sorcery") - left(sheet, character, "sorcery"))
    spend(sheet, character, "sorcery", -gained)
    return f"{character.name} turns a level {level} slot into {_points(gained)}."


def buy_slot(character: Character, sheet: dict[str, Any], level: int) -> str:
    if level not in slots_to_buy(character, sheet):
        raise ValidationError("There aren't the points for that slot.")
    spend(sheet, character, "sorcery", SLOT_PRICE[level])
    slots = _slots(character, sheet)
    slots[str(level)] += 1
    sheet["spell_slots"] = slots
    return f"{character.name} makes a level {level} slot from {_points(SLOT_PRICE[level])}."


def _from_slot(pool: str, action: str, line: str):
    """A trade of the lowest slot for one use of something."""

    def can(character: Character, sheet: dict[str, Any]) -> bool:
        return lowest_slot(character, sheet) is not None and (
            left(sheet, character, pool) < (1 if pool == "shape" else most(character, pool))
        )

    def trade(character: Character, sheet: dict[str, Any]) -> str:
        slot = lowest_slot(character, sheet)
        if slot is None or not can(character, sheet):
            raise ValidationError("There is nothing to trade.")
        slots = _slots(character, sheet)
        slots[slot] -= 1
        sheet["spell_slots"] = slots
        uses = sheet.setdefault("class_uses", {})
        uses[action] = left(sheet, character, pool) + 1
        return line.format(name=character.name, slot=slot)

    return can, trade


can_sing, sing = _from_slot(
    "inspiration", "bardic_inspiration",
    "{name} turns a level {slot} slot into one more use of Bardic Inspiration.",
)  # fmt: skip
can_grow, grow = _from_slot(
    "shape", "wild_shape", "{name} turns a level {slot} slot into a use of Wild Shape."
)


def can_shed(character: Character, sheet: dict[str, Any]) -> bool:
    slots, full = _slots(character, sheet), _full(character)
    return (
        left(sheet, character, "resurgence") > 0
        and left(sheet, character, "shape") > 0
        and slots.get("1", 0) < full.get("1", 0)
    )


def shed(character: Character, sheet: dict[str, Any], *, paid: bool = False) -> str:
    """A use of Wild Shape for a level 1 slot. A move from the fight panel has paid already."""
    if not paid:
        if not can_shed(character, sheet):
            raise ValidationError("There is nothing to trade.")
        spend(sheet, character, "resurgence")
        spend(sheet, character, "shape")
    slots = _slots(character, sheet)
    slots["1"] = slots.get("1", 0) + 1
    sheet["spell_slots"] = slots
    return f"{character.name} turns a use of Wild Shape into a level 1 slot."


def can_scheme(character: Character, sheet: dict[str, Any]) -> bool:
    return left(sheet, character, "cunning_magic") > 0 and _slots(character, sheet) != _full(
        character
    )


def scheme(character: Character, sheet: dict[str, Any]) -> str:
    """Magical Cunning: half the pact slots, or all of them at level 20."""
    if not can_scheme(character, sheet):
        raise ValidationError("There is nothing for the rite to bring back.")
    spend(sheet, character, "cunning_magic")
    slots, full = _slots(character, sheet), _full(character)
    for key, count in full.items():
        back = count if character.level >= 20 else (count + 1) // 2
        slots[key] = min(count, slots.get(key, 0) + back)
    sheet["spell_slots"] = slots
    return f"{character.name} whispers for a minute, and pact magic stirs again (Magical Cunning)."


Trade = Callable[[Character, dict[str, Any]], str]
TRADES: dict[str, tuple[str, int, Callable[[Character, dict[str, Any]], bool], Trade, str, str]] = {
    "font_of_inspiration": ("Bard", 5, can_sing, sing, "A slot into Inspiration",
                            "Your lowest spell slot for one use of Bardic Inspiration"),
    "wild_resurgence": ("Druid", 5, can_grow, grow, "A slot into Wild Shape",
                        "Your lowest spell slot, once you have no Wild Shapes left"),
    "resurgent_slot": ("Druid", 5, can_shed, shed, "A Wild Shape into a slot",
                       "Once a day, for a level 1 slot"),
    "magical_cunning": ("Warlock", 2, can_scheme, scheme, "Magical Cunning",
                        "Once a day, half your pact slots come back"),
}  # fmt: skip


def _shapes(character: Character, sheet: dict[str, Any]) -> list[dict[str, str]]:
    """A druid's beasts, as buttons: they're good for more than fights."""
    from dndllm26.game.beasts import shape_named
    from dndllm26.game.wild_shape import FORMS, STORY, can_become

    if held := sheet.get(STORY):
        now = shape_named(str(held.get("form"))).name.lower()
        return [{"key": "unshape", "label": "Back to your own shape",
                 "note": f"You are {'an' if now[0] in 'aeiou' else 'a'} {now}"}]  # fmt: skip
    return [{"key": f"become_{key}", "label": f"Become a {FORMS[key].name.lower()}" if FORMS[key].name[0] not in "AEIOU"
             else f"Become an {FORMS[key].name.lower()}", "note": FORMS[key].moves, "group": "shape"}
            for key in can_become(character, sheet)]  # fmt: skip


def _spare(character: Character, sheet: dict[str, Any]) -> list[dict[str, str]]:
    """Stroke of Luck and Tactical Mind put a failed check right by themselves. Whoever would rather have them in a
    fight says so."""
    what = {"Rogue": (20, "Stroke of Luck"), "Fighter": (2, "Second Wind")}.get(
        character.character_class
    )
    if what is None or character.level < what[0]:
        return []
    if sheet.get("keeps_luck"):
        return [{"key": "luck_use", "label": f"Use {what[1]} on failed checks, too", "note": "It's being kept for fights now"}]  # fmt: skip
    return [{"key": "luck_keep", "label": f"Keep {what[1]} for fights", "note": "Now it goes to the first failed check that it can put right"}]  # fmt: skip


def acts_for(character: Character) -> list[dict[str, str]]:
    """What the hero can do with their class's resources between fights, as buttons."""
    sheet = json.loads(character.resources_json or "{}")
    found = [
        {"key": key, "label": label, "note": note}
        for key, (klass, level, can, _do, label, note) in TRADES.items()
        if character.character_class == klass and character.level >= level and can(character, sheet)
    ]
    found += [
        {"key": f"sell_{level}", "label": f"Level {level} slot into points",
         "note": f"{level} sorcery point{'s' if level > 1 else ''}"}
        for level in slots_to_sell(character, sheet)
    ]  # fmt: skip
    found += [
        {"key": f"buy_{level}", "label": f"Points into a level {level} slot",
         "note": f"{SLOT_PRICE[level]} sorcery points"}
        for level in slots_to_buy(character, sheet)
    ]  # fmt: skip
    return found + _spare(character, sheet) + _shapes(character, sheet)


def perform(session: Session, campaign_id: int, character_id: int, act: str) -> Character:
    """Make one of these trades from the Party sheet."""
    from dndllm26.game.combat import active_encounter

    character = session.get(Character, character_id)
    if character is None or character.campaign_id != campaign_id:
        raise ConflictError("That hero is not in this campaign.")
    if active_encounter(session, campaign_id):
        raise ConflictError("In a fight, use the buttons there.")
    if act not in {one["key"] for one in acts_for(character)}:
        raise ConflictError(f"{character.name} can't do that right now.")
    sheet = json.loads(character.resources_json or "{}")
    kind, _under, level = act.partition("_")
    if act == "unshape" or kind == "become":
        from dndllm26.game.wild_shape import become, unshape

        line = unshape(character, sheet) if act == "unshape" else become(character, sheet, level)
    elif kind == "luck":
        sheet["keeps_luck"] = level == "keep"
        line = f"{character.name} {'keeps their luck for fights' if level == 'keep' else 'takes luck as it comes'}."
    elif kind == "sell" and level.isdigit():
        line = sell_slot(character, sheet, int(level))
    elif kind == "buy" and level.isdigit():
        line = buy_slot(character, sheet, int(level))
    else:
        line = TRADES[act][3](character, sheet)
    character.resources_json = json.dumps(sheet)
    session.add(character)
    session.add(Turn(campaign_id=campaign_id, speaker="System", content=line))
    session.commit()
    session.refresh(character)
    return character
