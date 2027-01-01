"""Suggested moves that fit the hero, the hour and whoever is there.

The helper model reads the scene, not the character sheet. So it tells a fighter to cast Fireball,
hands her a bow she hasn't got, or has her question a man she killed a moment ago. Such a button is
worse than none: the ones left are topped up from the scene."""

from __future__ import annotations

import re
from collections.abc import Iterable

from dndllm26.game.delves.told import goes_somewhere
from dndllm26.game.combat import normalise_npc_identity
from dndllm26.game.spells import SPELLS
from dndllm26.game.types import CharacterSnapshot, WorldSnapshot

_NOT_A_MOVE = re.compile(
    r"^(?:will|would|do|does|did|is|are|can|could|should|what|who|how|why|where|when|which)\b.*\?$|"
    r"^(?:the|a|an|he|she|they|it|there|his|her|their|your|suddenly|meanwhile)\b",
    re.I,
)
_YOU = re.compile(r"^you (?:can |could |may |might |try to )?(?=[a-z])", re.I)
_TALK = re.compile(
    r"\b(?:ask|tell|question|persuade|convince|talk (?:to|with)|speak (?:to|with)|thank|greet|confront|"
    r"interrogate|press|bargain with|haggle with|warn|threaten|charm|flirt with|reassure|comfort)\s+(?P<who>.+)",
    re.I,
)
_ELSEWHERE = re.compile(
    r"\b(?:go|return|head|back|find|seek|visit|look for|search for|send (?:word|for)|ride|travel|walk to|track down|"
    r"write to|call for)\b", re.I,
)  # fmt: skip
_REMAINS = re.compile(r"\b(?:body|corpse|remains|dead|spirit|ghost|grave|about|over|what)\b", re.I)
_CASTS = re.compile(r"\b(?:cast|use|try|prepare|weave|channel)\b", re.I)
_A_SPELL = re.compile(r"\b(?:a|your|some|any) (?:\w+ )?(?:spells?|cantrips?|magic|sorcery)\b", re.I)
_TENDS = re.compile(
    r"\b(?:bandage|bind|tend(?: to)?|dress|treat|patch up|see to|heal|clean) (?:your(?:self| (?:own )?(?:wounds?|"
    r"injur(?:y|ies)|cuts?|bruises?|arm|leg|side|shoulder)))\b", re.I,
)  # fmt: skip
_HANDLED = (
    r"\b(?:draw|ready|raise|fire|loose|shoot|nock|swing|lower|sheathe|lift|use|grip|unsheathe|throw|brandish|"
    r"aim|hide|drop|with|strap on|unsling|bang|tap)\b[^.]{0,12}\byour (?:\w+ )?"
)
# What the hand is said to hold, and what in the pack will do for it.
_GEAR = {
    "sword": r"sword|rapier|scimitar|blade|katana|sabre|saber|falchion",
    "bow": r"\bbow|longbow|shortbow|crossbow",
    "crossbow": r"crossbow",
    "axe": r"axe|halberd",
    "dagger": r"dagger|knife|dirk|stiletto",
    "shield": r"shield",
    "staff": r"staff|stave",
    "hammer": r"hammer|maul",
    "mace": r"mace|morningstar",
    "spear": r"spear|pike|trident|javelin|lance",
    "wand": r"wand",
    "lute": r"lute|instrument",
    "lockpicks": r"lockpick|thieves' tools|picks",
}
_HOLDS = re.compile(_HANDLED + rf"(?P<what>{'|'.join(_GEAR)})s?\b", re.I)
_WAITS_FOR = {
    "night": re.compile(
        r"\b(?:wait|rest|sleep|hide|lie low|stay)\b.*\b(?:nightfall|night to fall|dark(?:ness)?(?: falls)?|"
        r"until night|till night|sunset|dusk)\b", re.I,
    ),
    "morning": re.compile(
        r"\b(?:wait|rest|sleep|hide|lie low|stay)\b.*\b(?:dawn|daybreak|sunrise|first light|until morning|till morning)\b",
        re.I,
    ),
}  # fmt: skip
_SPELL_NAMES = sorted(
    {re.sub(r"['’]", "'", spell.name) for spell in SPELLS.values()}, key=len, reverse=True
)
_NAMED_SPELL = re.compile(rf"\b(?P<name>{'|'.join(re.escape(one) for one in _SPELL_NAMES)})\b")


def _somebody(names: Iterable[str]) -> list[str]:
    """The names alone: "Old Tom - ferryman" and "Mara, keeper of the gate" are Old Tom and Mara."""
    found: list[str] = []
    for raw in names:
        name = normalise_npc_identity(re.split(r"\s+[-–—]\s+", raw)[0]).strip()
        if name[:1].isupper():
            found.append(name)
    return found


def _called(name: str) -> re.Pattern[str]:
    words = [one for one in name.split() if len(one) > 2 and one[:1].isupper()]
    parts = [re.escape(name), *(re.escape(one) for one in words if one not in _TITLES)]
    return re.compile(rf"\b(?:{'|'.join(parts)})\b")


_TITLES = frozenset(
    "Old Young Lady Lord Captain Sergeant Master Mistress Brother Sister Father Mother King Queen Prince Princess "
    "Sir Dame The Big Little Granny Uncle Aunt Doctor Mayor Guard Widow Baron Baroness Count Countess Duke Duchess".split()
)


def _makes_no_sense(
    choice: str, here: str, hero: CharacterSnapshot | None, world: WorldSnapshot
) -> bool:
    if _NOT_A_MOVE.search(choice):
        return True
    if (talk := _TALK.search(choice)) and not _ELSEWHERE.search(choice[: talk.start("who")]):
        to = talk["who"]
        if any(
            re.search(rf"^(?:the |that |this )?(?:\w+ )?{re.escape(kind)}s?\b", to, re.I)
            for kind in world.lying_here
        ):
            return not re.search(r"\b(?:body|corpse|remains|spirit|ghost|bodies)\b", to, re.I)
        slain = _somebody(one for one in world.fallen_foes if one.endswith("(slain)"))
        for name in slain:
            if (at := _called(name).match(to)) and not _REMAINS.match(to[at.end() :].lstrip(" 's")):
                return True
            if _called(name).match(to):
                return not re.search(r"\b(?:body|corpse|remains|spirit|ghost)\b", to, re.I)
        for name in _somebody(world.npcs):
            if _called(name).match(to) and not _called(name).search(here):
                return True
    if hero is None:
        return False
    if _CASTS.search(choice):
        if (spell := _NAMED_SPELL.search(choice)) and re.search(
            rf"\bcast\b.*{re.escape(spell['name'])}", choice, re.I
        ):
            if spell["name"].casefold() not in hero.spells.casefold():
                return True
        elif not hero.spells and _A_SPELL.search(choice):
            return True
    if held := _HOLDS.search(choice):
        fits = re.compile(_GEAR[held["what"].casefold()], re.I)
        if not any(fits.search(item) for item in hero.inventory):
            return True
    if _TENDS.search(choice) and hero.current_hp >= hero.max_hp and not hero.conditions:
        return True
    hour = world.clock.rsplit(", ", 1)[-1].casefold()
    return any(when in hour and waits.search(choice) for when, waits in _WAITS_FOR.items())


def sensible(
    choices: Iterable[str],
    *,
    scene: str,
    hero: CharacterSnapshot | None,
    world: WorldSnapshot,
    before: str = "",
) -> list[str]:
    """The suggestions this hero could really act on. `before`: the last scene, if nobody has
    gone anywhere since."""
    here = f"{before}\n{scene}"
    kept: list[str] = []
    for raw in choices:
        choice = _YOU.sub("", raw.strip())
        choice = choice[:1].upper() + choice[1:]
        if world.delve_room is not None and not goes_somewhere(choice, world.delve_room):
            continue
        if choice and not _makes_no_sense(choice, here, hero, world):
            kept.append(choice)
    return kept
