"""What the hero card and the Game Master are told about a hero's magic."""

from __future__ import annotations

import json

from dndllm26.db.models import Character
from dndllm26.game.attunement import attuned, most_items
from dndllm26.game.curios import button, fate_line
from dndllm26.game.elixirs import HEALING, KEY, TEMP_HP
from dndllm26.game.scores import boosted
from dndllm26.game.treasury import identify, describe, drunk, may_attune, pack_items
from dndllm26.game.wondrous import charges_left


def magic_card(character: Character) -> dict[str, object]:
    """Everything the screen needs: what each magic item is, and what the hero can do with it."""
    held = attuned(character)
    bound = {found.name for name in held if (found := identify(name))}
    resources = json.loads(character.resources_json or "{}")
    items: dict[str, dict[str, object]] = {}
    for item in pack_items(character):
        entry: dict[str, object] = {
            "note": describe(item.name),
            "rarity": item.rarity,
            "kind": item.kind,
        }
        if item.attune:
            entry["attuned"] = item.name in bound
            entry["barred"] = may_attune(character, item)
        if item.charges:
            entry["charges"] = charges_left(character, item.name)
            entry["most_charges"] = item.charges
        if item.kind == "potion":
            entry["use"] = "" if item.name in resources.get(KEY, []) else "drink"
            if item.name in HEALING and character.current_hp >= character.max_hp:
                entry["use"] = ""
        elif item.use:
            entry |= button(character, item)
        elif item.kind == "book":
            entry["use"] = "study"
        if item.curse and item.name in bound:
            entry["curse"] = item.curse
        items[item.name] = entry
    return {
        "attuned": held,
        "most": most_items(character),
        "items": items,
        "boosted": boosted(character),
        "working": [{"name": item.name, "note": item.note} for item in drunk(character)],
        "temp_hp": int(resources.get(TEMP_HP, 0) or 0),
    }


def magic_line(character: Character) -> str:
    """The magic a Game Master should remember this hero has, in one line."""
    held = {found.name for name in attuned(character) if (found := identify(name))}
    told = []
    for item in pack_items(character):
        if item.kind == "potion" and not item.story:
            continue
        if item.attune and item.name not in held:
            told.append(f"{item.name} (not attuned, so it does nothing yet)")
        else:
            told.append(f"{item.name} ({item.note})")
        if item.curse and item.name in held:
            told.append(f"the {item.name} is cursed: {item.curse}")
    told += [f"under a {item.name} ({item.note})" for item in drunk(character)]
    if fate := fate_line(character):
        told.append(fate)
    return "; ".join(dict.fromkeys(told))
