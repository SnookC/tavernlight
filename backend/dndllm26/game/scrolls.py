"""Spell scrolls.

A scroll holds one spell. In a fight, a spellcaster who can cast spells of the scroll's level can
read it as their action: the spell is cast without using a slot and the scroll crumbles to dust.
Casters (mages, priests, cultists) sometimes carry one, and a great foe's hoard may hold one.
"""

from __future__ import annotations

import json
import re

from dndllm26.db.models import Character
from dndllm26.game.catalog import COMBAT_ACTIONS, magic_class, spell_slots
from dndllm26.game.inventory import parse_entry
from dndllm26.game.spells import SPELLS

# Every spell can be on a scroll, save those that ride on a weapon and those cast in a blink.
SCROLLS: tuple[str, ...] = tuple(
    key
    for key, spell in SPELLS.items()
    if spell.level
    and not spell.power
    and spell.does != "smite"
    and (not spell.reaction or key == "shield")
)
PREFIX = "scroll_"
SCROLL_CARRIERS = frozenset({"mage", "priest", "cultist"})


def spell_level(spell: str) -> int:
    return int(COMBAT_ACTIONS[spell]["spell_level"])


def label(spell: str) -> str:
    return str(COMBAT_ACTIONS[spell]["label"])


def scroll_name(spell: str) -> str:
    """The inventory name: 'scroll of fireball'."""
    return f"scroll of {label(spell).casefold()}"


_BY_LABEL = {label(spell).casefold(): spell for spell in SCROLLS}
_NAMED = re.compile(r"^(?:spell )?scroll (?:of (?P<of>.+)|\((?P<paren>.+)\))$")


def scroll_action(action_id: str) -> str | None:
    """The spell a 'scroll_<spell>' action reads, or None."""
    if not action_id.startswith(PREFIX):
        return None
    spell = action_id[len(PREFIX) :]
    return spell if spell in SCROLLS else None


def spell_of_item(name: str) -> str | None:
    """The spell on a scroll, however the GM spelled it: 'scroll of fireball',
    'spell scroll of fireball' or 'spell scroll (fireball)'."""
    match = _NAMED.match(" ".join(name.casefold().split()))
    if not match:
        return None
    return _BY_LABEL.get((match.group("of") or match.group("paren") or "").strip())


# 2024: a scroll is worth twice what it costs to write one.
_WORTH = {
    0: 30,
    1: 50,
    2: 200,
    3: 300,
    4: 2_000,
    5: 3_000,
    6: 20_000,
    7: 25_000,
    8: 30_000,
    9: 100_000,
}


def scroll_worth(name: str) -> int:
    """What a spell scroll is worth in gold; 0 for anything else."""
    spell = spell_of_item(name)
    if spell is not None:
        return _WORTH[spell_level(spell)]
    from dndllm26.game.story_spells import EVERY_SPELL

    found = _NAMED.match(" ".join(name.casefold().split()))
    said = (found["of"] or found["paren"] or "").strip() if found else ""
    one = next((each for each in EVERY_SPELL.values() if each.name.casefold() == said), None)
    return _WORTH[one.level] if one else 0


def can_read(character: Character, spell: str) -> bool:
    """A spellcaster who can cast spells of this level (slots or not left today)."""
    from dndllm26.game.subclasses import subclass_of

    path = subclass_of(character.resources_json)
    if path == "thief" and character.level >= 13:
        return True  # Use Magic Device
    slots = spell_slots(magic_class(character.character_class, path), character.level)
    best = max((int(level) for level, count in slots.items() if count > 0), default=0)
    return best >= spell_level(spell)


def scrolls_in_pack(character: Character) -> dict[str, tuple[str, int]]:
    """Scrolls in the pack, by spell: the entry name and how many."""
    found: dict[str, tuple[str, int]] = {}
    for entry in json.loads(character.inventory_json or "[]"):
        parsed = parse_entry(entry)
        if parsed and (spell := spell_of_item(parsed[0])):
            found[spell] = (parsed[0], parsed[1])
    return found


def describe_scroll(name: str) -> str:
    spell = spell_of_item(name)
    if spell is None:
        return ""
    return (
        f"Spell scroll: a spellcaster who can cast level {spell_level(spell)} spells can read it "
        f"in a fight to cast {label(spell)} once, without using a slot."
    )
