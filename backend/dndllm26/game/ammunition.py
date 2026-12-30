"""Magic arrows, bolts and sling bullets (2024 rules): +1 to +3 to hit and damage, and the kind made to
kill one sort of creature. A missile that hits has spent its magic; one that misses is picked up again.
"""

from __future__ import annotations

import json
import re

from dndllm26.db.models import Character
from dndllm26.game.dice import RandomSource, roll_formula
from dndllm26.game.inventory import apply_inventory_changes

SHOOTS = {
    "longbow": "arrow", "shortbow": "arrow", "light crossbow": "bolt", "heavy crossbow": "bolt",
    "hand crossbow": "bolt", "sling": "sling bullet", "blowgun": "needle",
}  # fmt: skip
_KINDS = {
    "aberration": "aberrations?", "beast": "beasts?|animals?", "celestial": "celestials?|angels?",
    "construct": "constructs?", "dragon": "dragons?", "elemental": "elementals?", "humanoid": "humanoids?|men",
    "fey": "fey", "fiend": "fiends?|demons?|devils?", "giant": "giants?", "monstrosity": "monstrosit(?:y|ies)",
    "ooze": "oozes?", "plant": "plants?", "undead": "undead",
}  # fmt: skip
_MISSILE = r"(?P<missile>arrow|(?:crossbow )?bolt|(?:sling )?bullet|needle)s?"
_PLUS = re.compile(rf"^\+(?P<plus>[1-3]) {_MISSILE}$")
_ANY_KIND = "|".join(f"(?P<{kind}>{words})" for kind, words in _KINDS.items())
_SLAYING = (
    re.compile(rf"^{_MISSILE} of (?:{_ANY_KIND})[ -]slaying$"),
    re.compile(rf"^{_MISSILE} of slaying ?\(?,? ?(?:{_ANY_KIND})\)?$"),
    re.compile(rf"^(?:{_ANY_KIND})[ -]slaying {_MISSILE}$"),
)
SLAYING_DC, SLAYING_DICE = 17, "6d10"
WORTH_IT = 40  # nobody looses an arrow of slaying at something smaller than this


def missile(name: str) -> tuple[str, int, str] | None:
    """(what it is, its bonus, the kind it slays) for a magic missile, or None."""
    name = " ".join(name.casefold().split())
    if found := _PLUS.match(name):
        return _plain(found["missile"]), int(found["plus"]), ""
    for pattern in _SLAYING:
        if found := pattern.match(name):
            return _plain(found["missile"]), 0, next(kind for kind in _KINDS if found[kind])
    return None


def _plain(word: str) -> str:
    return {"crossbow bolt": "bolt", "bullet": "sling bullet"}.get(word, word)


def _quiver(character: Character) -> list[tuple[str, int, str]]:
    """The magic missiles in the pack that fit the weapon in hand: (name, bonus, kind)."""
    from dndllm26.game.treasury import carried
    from dndllm26.game.weapons import main_weapon

    wanted = SHOOTS.get(main_weapon(character)[0])
    if wanted is None:
        return []
    found = []
    for name, _count in carried(character):
        if (what := missile(name)) and what[0] == wanted:
            found.append((name, what[1], what[2]))
    return found


def best_shot(character: Character) -> int:
    """The bonus of the best magic missile that fits the weapon in hand."""
    return max((plus for _name, plus, _kind in _quiver(character)), default=0)


def shot_lands(
    character: Character, kind: str, foe: str, foe_max_hp: int, con_save: int,
    dice: RandomSource | None = None,
) -> tuple[int, list[str]]:  # fmt: skip
    """A shot hits: the magic in it is spent. Returns (more force damage, lines)."""
    quiver = _quiver(character)
    slayer = next((name for name, _plus, slays in quiver if slays and slays == kind), "")
    if slayer and foe_max_hp >= WORTH_IT:
        _use(character, slayer)
        harm = roll_formula(SLAYING_DICE, random_source=dice).total
        if roll_formula(f"1d20{con_save:+d}", random_source=dice).total >= SLAYING_DC:
            harm //= 2
        return harm, [f"The {slayer} was made for {foe}: {harm} force more."]
    plain = max(((plus, name) for name, plus, slays in quiver if not slays), default=None)
    if plain is not None:
        _use(character, plain[1])
    return 0, []


def _use(character: Character, name: str) -> None:
    character.inventory_json = json.dumps(
        apply_inventory_changes(json.loads(character.inventory_json or "[]"), [], [name]),
        ensure_ascii=False,
    )
