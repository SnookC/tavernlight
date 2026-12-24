"""Spells that feats bring (Magic Initiate, Fey-Touched): a cantrip for any turn, or a spell once
a day without a slot. They're cast with the hero's best mental ability, as the feats allow."""

from __future__ import annotations

import json

from dndllm26.db.models import Character
from dndllm26.game.catalog import proficiency_bonus
from dndllm26.game.feats import GIFTS, MIND, feats_of
from dndllm26.game.scores import modifier

GIFT_PREFIX = "gift_"
USED = "gifts_used"
_SPELLS = frozenset(spell for spells in GIFTS.values() for spell, _free in spells)


def gift_action(action_id: str) -> str | None:
    """The spell a 'gift_<spell>' action casts, or None."""
    if not action_id.startswith(GIFT_PREFIX):
        return None
    spell = action_id[len(GIFT_PREFIX) :]
    return spell if spell in _SPELLS else None


def gifts(character: Character) -> dict[str, bool]:
    """{spell: whether it's free every turn} for what the hero can still cast today."""
    sheet = json.loads(character.resources_json or "{}")
    used = set(sheet.get(USED, []))
    return {
        spell: free
        for feat in feats_of(sheet)
        for spell, free in GIFTS.get(feat, ())
        if free or spell not in used
    }


def spend_gift(character: Character, spell: str) -> None:
    if gifts(character).get(spell):
        return  # a cantrip
    sheet = json.loads(character.resources_json or "{}")
    sheet[USED] = [*sheet.get(USED, []), spell]
    character.resources_json = json.dumps(sheet)


def gift_attack(character: Character) -> int:
    return proficiency_bonus(character.level) + max(modifier(character, name) for name in MIND)


def gift_dc(character: Character) -> int:
    return 8 + gift_attack(character)
