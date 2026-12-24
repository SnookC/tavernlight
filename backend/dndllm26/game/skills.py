"""Skill check bonuses as the rules have them, Expertise and Jack of All Trades included.

Rogues double their proficiency in two skills from level 1 and two more at level 6; bards in two
from level 3 and two more at level 10. Heroes don't pick: the game takes the skills such a hero
would (Stealth and Perception for rogues, Persuasion and Performance for bards), then the rest of
their trained skills in order. From level 2 a bard adds half proficiency to checks they're not
trained in (Jack of All Trades).
"""

from __future__ import annotations

import json
import re
from collections.abc import Sequence

from dndllm26.db.models import Character
from dndllm26.game.catalog import SKILL_ABILITIES, ability_modifier, proficiency_bonus
from dndllm26.game.magic_items import check_bonus
from dndllm26.game.scores import modifier

EXPERTISE_LEVELS = {"Rogue": ((1, 2), (6, 2)), "Bard": ((3, 2), (10, 2))}
FAVOURITES = {
    "Rogue": ("Stealth", "Perception", "Sleight of Hand", "Acrobatics", "Investigation"),
    "Bard": ("Persuasion", "Performance", "Deception", "Insight"),
}


def _trained(character: Character) -> list[str]:
    return [str(skill) for skill in json.loads(character.skills_json or "[]")]


def expertise_from(character_class: str, level: int, trained: list[str]) -> list[str]:
    count = sum(number for at, number in EXPERTISE_LEVELS.get(character_class, ()) if level >= at)
    if not count:
        return []
    order = [s for s in FAVOURITES.get(character_class, ()) if s in trained]
    order += [s for s in trained if s not in order]
    return order[:count]


def expertise_skills(character: Character) -> list[str]:
    from dndllm26.game.feats import EXTRA_EXPERTISE

    trained = _trained(character)
    own = expertise_from(character.character_class, character.level, trained)
    extra = json.loads(character.resources_json or "{}").get(EXTRA_EXPERTISE, [])
    return [*own, *(name for name in extra if name in trained and name not in own)]


def passive_perception(
    character_class: str,
    level: int,
    wisdom: int,
    trained: list[str],
    expert: Sequence[str] = (),
) -> int:
    bonus = ability_modifier(wisdom)
    proficiency = proficiency_bonus(level)
    if "Perception" in trained:
        bonus += proficiency * (
            2
            if "Perception" in expertise_from(character_class, level, trained)
            or "Perception" in expert
            else 1
        )
    elif character_class == "Bard" and level >= 2:
        bonus += proficiency // 2
    return 10 + bonus


def ability_check_bonus(character: Character, ability: str) -> int:
    """A plain ability check (no skill): a bard's Jack of All Trades still helps."""
    bonus = modifier(character, ability) + check_bonus(character)
    if character.character_class == "Bard" and character.level >= 2:
        bonus += proficiency_bonus(character.level) // 2
    return bonus


def skill_bonus(character: Character, skill: str, ability: str | None = None) -> int:
    """The bonus to a check with this skill (ability bonus plus training)."""
    ability_name = ability or SKILL_ABILITIES.get(skill, "wisdom")
    bonus = modifier(character, ability_name) + check_bonus(character)
    proficiency = proficiency_bonus(character.level)
    trained = {item.casefold(): item for item in _trained(character)}
    if skill.casefold() in trained:
        skill = trained[skill.casefold()]
        bonus += proficiency * (2 if skill in expertise_skills(character) else 1)
    elif character.character_class == "Bard" and character.level >= 2:
        bonus += proficiency // 2
    from dndllm26.game.wondrous import item_skill_bonus

    return bonus + item_skill_bonus(character, skill)


_PRETENDING = re.compile(
    r"\b(?:pretend\w*|disguis\w*|impersonat\w*|pos(?:e|es|ing) as|pass(?:es|ing)? (?:my|him|her)self off)\b",
    re.IGNORECASE,
)
_SCRAMBLING = re.compile(
    r"\b(?:climb\w*|swim\w*|jump\w*|leap\w*|vault\w*|scal(?:e|es|ing))\b", re.I
)


def feat_edge(character: Character, skill: str | None, action: str) -> str | None:
    """The feat that gives advantage on this check, for what the hero is doing."""
    from dndllm26.game.feats import has_feat

    wanted = (skill or "").casefold()
    if wanted in {"deception", "performance"} and has_feat(character, "actor"):
        return "Actor" if _PRETENDING.search(action) else None
    if wanted == "athletics" and has_feat(character, "athlete"):
        return "Athlete" if _SCRAMBLING.search(action) else None
    return None


RELIABLE_TALENT_LEVEL = 7


def reliable_talent(character: Character | None, skill: str | None) -> bool:
    """A rogue of level 7 or more treats a d20 below 10 as a 10 on checks with trained skills."""
    if character is None or not skill or character.character_class != "Rogue":
        return False
    if character.level < RELIABLE_TALENT_LEVEL:
        return False
    return skill.casefold() in {item.casefold() for item in _trained(character)}


def skill_sheet(character: Character) -> dict[str, object]:
    """Every skill's bonus and the Expertise skills, for the hero card."""
    return {
        "bonuses": {skill: skill_bonus(character, skill) for skill in SKILL_ABILITIES},
        "expertise": expertise_skills(character),
    }


TOOL_WORDS = ("lock", "pick", "trap", "disarm", "thieves")
TOOL_ITEMS = ("thieves' tools", "thieves tools", "lockpicks", "lock picks", "lockpick")
TOOL_TRAINED = frozenset({"Rogue"})


def tool_bonus(character: Character, skill: str | None, action: str) -> int:
    """Thieves' tools: a trained rogue carrying them adds proficiency to picking locks and
    disarming traps (even when the GM calls it a Dexterity or Sleight of Hand check)."""
    if character.character_class not in TOOL_TRAINED:
        return 0
    text = f"{skill or ''} {action}".casefold()
    if not any(word in text for word in TOOL_WORDS):
        return 0
    pack = " ".join(str(item).casefold() for item in json.loads(character.inventory_json or "[]"))
    if not any(item in pack for item in TOOL_ITEMS):
        return 0
    if (skill or "").casefold() in {"sleight of hand"} and "Sleight of Hand" in _trained(character):
        return 0  # already counted through the skill
    return proficiency_bonus(character.level)
