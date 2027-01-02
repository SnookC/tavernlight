"""Spells outside fights: the GM sees each caster's spells and slots, and casting spends them.

Fights spend slots in the combat engine; this covers everything else.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
import re

from sqlmodel import Session, select

from dndllm26.db.models import Character, Turn
from dndllm26.game.catalog import CLASSES, COMBAT_ACTIONS, normalise_resources
from dndllm26.game.spell_lists import magic_known
from dndllm26.game.story_spells import EVERY_SPELL as SPELLS

_ORDINAL = {1: "1st", 2: "2nd", 3: "3rd"}


def _ordinal(level: int) -> str:
    return _ORDINAL.get(level, f"{level}th")


def known_spells(character: Character) -> list[tuple[str, int]]:
    """(name, level) for each spell the character has ready; cantrips are level 0."""
    return [(SPELLS[key].name, SPELLS[key].level) for key in magic_known(character)]


def _resources(character: Character) -> dict:
    return normalise_resources(
        character.character_class, character.level, json.loads(character.resources_json or "{}")
    )


def spell_summary(character: Character) -> str:
    spells = known_spells(character)
    if not spells:
        return ""
    listed = ", ".join(
        f"{name} ({'cantrip' if level == 0 else _ordinal(level)})" for name, level in spells
    )
    maximum = _resources_max(character)
    left = _resources(character).get("spell_slots", {})
    slots = ", ".join(
        f"{_ordinal(int(level))} {left.get(level, 0)}/{total}" for level, total in maximum.items()
    )
    return f"spells {listed}" + (f"; spell slots left {slots}" if slots else "; no spell slots")


def _resources_max(character: Character) -> dict[str, int]:
    from dndllm26.game.catalog import spell_slots

    return spell_slots(character.character_class, character.level)


_MAGIC = re.compile(
    r"\b(?:cast\w*|spells?|magic\w*|conjur\w*|invok\w*|incant\w*|enchant\w*|chant\w*|weav\w*|channel\w*|summon\w*|arcane|runes?|prayers?|pray\w*)\b",
    re.I,
)
_OF_MANY = frozenset("magic spell cast mass greater lesser".split())


def was_named(spell: str, said: str, told: str) -> bool:
    """Somebody has to have spoken of it. "I call upon the spirits of the earth" isn't Shield, whatever the list says."""
    text = f"{said} {told}".casefold().replace("’", "'")
    name = spell.casefold().replace("’", "'")
    for found in re.finditer(rf"\b{re.escape(name)}\b", text):
        # A shield may be a shield: near a word of magic, it's the spell.
        if " " in name or _MAGIC.search(text[max(0, found.start() - 60) : found.end() + 60]):
            return True
    words = [one[:5] for one in re.findall(r"[a-z]{4,}", name) if one not in _OF_MANY]
    # "She murmurs a prayer, and the wounds close": that's Cure Wounds, whoever tells it.
    return any(
        bool(_MAGIC.search(one))
        and bool({word[:5] for word in re.findall(r"[a-z]{4,}", one)} & set(words))
        for one in (said.casefold(), told.casefold())
    )


def spend_spells(
    session: Session, campaign_id: int, cast: tuple[str, ...], paid: Sequence[str] = (),
    *, said: str = "", told: str = "",
) -> None:  # fmt: skip
    """Spend a slot for each leveled spell the story says was cast; cantrips are free, and so is
    whatever the game has already taken the price of (`paid`). With the player's words and the scene
    at hand, only for spells that were really spoken of."""
    settled = {SPELLS[key].name.casefold() for key in paid if key in SPELLS}
    party = list(
        session.exec(
            select(Character).where(Character.campaign_id == campaign_id).order_by(Character.id)
        ).all()
    )
    for line in cast:
        who, colon, spell = line.partition(":")
        if not colon:
            who, spell = "", who
        spell = " ".join(spell.split()).strip(" .").casefold()
        who = " ".join(who.split()).casefold()
        if spell in settled or ((said or told) and not was_named(spell, said, told)):
            continue
        casters = [
            character
            for character in party
            if character.current_hp > 0
            and (not who or character.name.casefold() == who)
            and any(name.casefold() == spell for name, _level in known_spells(character))
        ]
        if not casters:
            continue
        caster = casters[0]
        name, level = next(
            (name, level) for name, level in known_spells(caster) if name.casefold() == spell
        )
        if level == 0:
            continue
        resources = _resources(caster)
        slots = resources.get("spell_slots", {})
        usable = sorted(int(key) for key, left in slots.items() if int(key) >= level and left > 0)
        if not usable:
            note = f"{caster.name} has no spell slot left for {name}."
        else:
            slot = str(usable[0])
            slots[slot] -= 1
            resources["spell_slots"] = slots
            caster.resources_json = json.dumps(resources)
            session.add(caster)
            note = f"{caster.name} casts {name} ({_ordinal(int(slot))}-level slot, {slots[slot]} left)."
        session.add(Turn(campaign_id=campaign_id, speaker="System", content=note))
        session.flush()


def feature_summary(character: Character) -> str:
    """Class features that aren't spells, with uses left, for the GM."""
    features = feature_list(character)
    return f"class features {', '.join(features)}" if features else ""


def feature_list(character: Character, *, on_sheet: bool = False) -> list[str]:
    """The hero's class features, path, style, mastery, background and feats, one per line. The
    Party sheet has cards for the class and the path, so there (`on_sheet`) they're left out."""
    from dndllm26.game.class_features import class_notes

    features = [] if on_sheet else [*_from_class(character), *class_notes(character)]
    features += _from_folk(character) if not on_sheet else []
    return features + _from_the_rest(character, on_sheet)


def _from_folk(character: Character) -> list[str]:
    from dndllm26.game.ancestry import RELENTLESS_FLAG
    from dndllm26.game.folk import trait_lines

    spent = _resources(character).get(RELENTLESS_FLAG)
    return [
        "Relentless Endurance (used until a long rest)"
        if spent and trait.startswith("Relentless") else trait
        for trait in trait_lines(character)
    ]  # fmt: skip


def _from_class(character: Character) -> list[str]:
    resources = _resources(character)
    features = []
    for action in CLASSES.get(character.character_class, {}).get("actions", []):
        entry = COMBAT_ACTIONS.get(action, {})
        if action == "weapon_attack":
            continue
        if int(entry.get("min_level") or 1) > character.level:
            continue
        uses = resources.get("class_uses", {}).get(action)
        features.append(f"{entry['label']}" + (f" ({uses} left)" if uses is not None else ""))
    from dndllm26.game.paths import features_at
    from dndllm26.game.subclasses import SUBCLASSES, subclass_of

    path = subclass_of(resources)
    paths = SUBCLASSES.get(character.character_class, {})
    if path in paths:
        features.insert(0, f"{paths[path]['name']} ({paths[path]['summary']})")
        features[1:1] = [
            f"{name} ({text.rstrip('.')})"
            for _level, name, text in features_at(path, character.level)
        ]
    if character.character_class == "Bard" and character.level >= 2:
        features.append("Jack of All Trades (half proficiency on untrained checks)")
    return features


def _from_the_rest(character: Character, on_sheet: bool) -> list[str]:
    resources = _resources(character)
    features: list[str] = []
    from dndllm26.game.feats import feat_lines, feat_names

    from dndllm26.game.fighting_styles import STYLES, style_of

    style = style_of(resources)
    if style in STYLES:
        features.append(f"{STYLES[style]['name']} style ({STYLES[style]['summary']})")
    from dndllm26.game.backgrounds import past_info

    from dndllm26.game.masteries import mastery_note
    from dndllm26.game.saves import passive_save_features

    if note := mastery_note(character):
        features.append(note)
    features.extend(passive_save_features(character))
    from dndllm26.game.skills import expertise_skills

    if expert := expertise_skills(character):
        features.append(f"Expertise (double proficiency): {', '.join(expert)}")
    past = past_info(resources)
    if past:
        features.append(f"background {past['name']}")
    taken = feat_names(resources)
    if taken:
        features.append(f"feats {', '.join(taken)}")
    if not on_sheet:
        features.extend(feat_lines(character))
    return features
