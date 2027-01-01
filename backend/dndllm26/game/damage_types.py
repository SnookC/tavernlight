"""Damage types: what a weapon or spell deals, and what each foe makes of it.

By the book: an immune foe takes nothing, a resistant one half, a vulnerable one double. A blow
with two types (Ice Storm's hail and frost) splits evenly between them. In the 2024 rules whoever
resists steel resists all steel, magic or not: it's the other kinds of harm that get through.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
import json

from dndllm26.db.models import Character
from dndllm26.game.spells import SPELLS
from dndllm26.game.monsters import immune_to, resists, weak_to
from dndllm26.game.weapons import MIND_BLADE, main_weapon, offhand_weapon

ACTION_TYPES: dict[str, tuple[str, ...]] = {
    **{key: spell.types for key, spell in SPELLS.items() if spell.types and spell.does != "smite"},
    "breath_weapon": ("fire",),
    "flurry_of_blows": ("bludgeoning",),
    "throw_acid": ("acid",),
    "pole_strike": ("bludgeoning",),
    "throw_alchemists_fire": ("fire",),
    "throw_holy_water": ("radiant",),
}  # fmt: skip
_BLUNT = frozenset(
    {"club", "greatclub", "light hammer", "mace", "quarterstaff", "warhammer", "flail", "maul",
     "sling", ""}
)  # fmt: skip
_SHARP = frozenset(
    {"sickle", "handaxe", "scimitar", "longsword", "battleaxe", "glaive", "halberd", "greataxe",
     "greatsword", "whip"}
)  # fmt: skip


def weapon_type(name: str) -> str:
    """Bludgeoning, slashing or piercing; bare hands are bludgeoning."""
    if name == MIND_BLADE:
        return "psychic"
    return "bludgeoning" if name in _BLUNT else "slashing" if name in _SHARP else "piercing"


def blow_types(
    action_id: str, character: Character | None, *, beast: bool = False
) -> tuple[str, ...]:
    """What this action deals: the spell's types, or those of the weapon in hand."""
    if action_id == "breath_weapon" and character is not None:
        from dndllm26.game.folk import lineage

        kind = lineage(character)
        return kind.resists if kind else ("fire",)
    if action_id in ACTION_TYPES:
        return ACTION_TYPES[action_id]
    if beast:
        return ("piercing",)
    if character is None:
        return ()
    if action_id == "offhand_attack":
        second = offhand_weapon(character)
        return (weapon_type(second[0]),) if second else ()
    return (weapon_type(main_weapon(character)[0]),)


_WET: ContextVar[bool] = ContextVar("under_water", default=False)


@contextmanager
def submerged(wet: bool) -> Iterator[None]:
    """While a round is played under water, everything there resists fire (waters.py)."""
    token = _WET.set(wet)
    try:
        yield
    finally:
        _WET.reset(token)


_WARDS: ContextVar[dict[str, tuple[str, ...]] | None] = ContextVar("wards", default=None)


@contextmanager
def warding(wards: dict[str, tuple[str, ...]]) -> Iterator[None]:
    """While a round is played with somebody in it who has come prepared (nemesis.py)."""
    token = _WARDS.set(wards)
    try:
        yield
    finally:
        _WARDS.reset(token)


def temper(key: str, damage: int, types: tuple[str, ...]) -> tuple[int, str]:
    """The damage that gets through, and one of '', 'immune', 'resists', 'vulnerable'."""
    if damage <= 0 or not types:
        return damage, ""
    immune, tough, weak = immune_to(key), resists(key), weak_to(key)
    if _WET.get() and "fire" not in tough:
        tough = (*tough, "fire")
    tough = (*tough, *(_WARDS.get() or {}).get(key, ()))
    through = 0
    for index, kind in enumerate(types):
        share = damage // len(types) + (index < damage % len(types))
        if kind in immune:
            continue
        if kind in tough:
            share //= 2
        if kind in weak:
            share *= 2
        through += share
    if through == damage:
        return damage, ""
    return through, "immune" if through == 0 else "vulnerable" if through > damage else "resists"


def _by_kind(foe: str, key: str, types: tuple[str, ...]) -> str:
    """Two kinds in one blow and only one of them slowed: say which."""
    shares = {kind: temper(key, 100, (kind,))[1] for kind in types}
    if len(set(shares.values())) < 2:
        return ""
    said = {
        "immune": "is immune to {0}, and none of that gets through",
        "resists": "resists {0}, and takes half of that",
        "vulnerable": "is vulnerable to {0}, and takes double of that",
    }
    parts = []
    for verdict, words in said.items():
        kinds = [kind for kind, one in shares.items() if one == verdict]
        if kinds:
            parts.append(words.format(" and ".join(kinds)))
    return f"{foe} {'; it '.join(parts)}."


def temper_line(foe: str, types: tuple[str, ...], verdict: str, key: str = "") -> str:
    """How the table hears it. With the foe's key, a mixed blow says which part was slowed."""
    if key and len(types) > 1 and verdict and (told := _by_kind(foe, key, types)):
        return told
    what = " and ".join(types)
    if verdict == "immune":
        return f"{foe} is immune to {what}: no damage."
    if verdict == "vulnerable":
        return f"{foe} is vulnerable to {what}: double damage."
    return f"{foe} resists {what}: half damage."


def known_defences(resources_json: str | None) -> bool:
    """True once the party has studied this foe."""
    try:
        return bool(json.loads(resources_json or "{}").get("studied"))
    except (TypeError, ValueError):
        return False
