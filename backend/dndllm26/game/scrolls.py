"""Spell scrolls.

A scroll holds one spell. In a fight, a spellcaster who can cast spells of the scroll's level can
read it as their action: the spell is cast without using a slot and the scroll crumbles to dust.
Casters (mages, priests, cultists) sometimes carry one, and a great foe's hoard may hold one.
"""

from __future__ import annotations

import json
import re

from dndllm26.db.models import Character
from dndllm26.game.catalog import COMBAT_ACTIONS, normalise_resources
from dndllm26.game.inventory import parse_entry

# Spells that can turn up on scrolls (no weapon-based or self-centred class spells).
SCROLLS: tuple[str, ...] = (
    "magic_missile",
    "cure_wounds",
    "healing_word",
    "guiding_bolt",
    "burning_hands",
    "thunderwave",
    "sleep",
    "shield",
    "scorching_ray",
    "web",
    "hold_person",
    "shatter",
    "fireball",
    "lightning_bolt",
    "hypnotic_pattern",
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


def can_read(character: Character, spell: str) -> bool:
    """A spellcaster who can cast spells of this level (slots or not left today)."""
    slots = normalise_resources(character.character_class, character.level, {}).get(
        "spell_slots", {}
    )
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
