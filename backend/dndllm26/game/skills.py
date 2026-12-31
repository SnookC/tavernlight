"""Skill check bonuses as the rules have them, Expertise and Jack of All Trades included.

Rogues double their proficiency in two skills from level 1 and two more at level 6; bards in two
from level 2 and two more at level 9. Heroes don't pick: the game takes the skills such a hero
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
from dndllm26.game.dice import RandomSource, roll_formula
from dndllm26.game.magic_items import mastery, check_bonus
from dndllm26.game.scores import modifier

EXPERTISE_LEVELS = {"Rogue": ((1, 2), (6, 2)), "Bard": ((2, 2), (9, 2))}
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
    sheet = json.loads(character.resources_json or "{}")
    extra = [*sheet.get(EXTRA_EXPERTISE, [])]
    if (sheet.get("fated") or {}).get("throne"):  # the card of the Throne
        extra.append("Persuasion")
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
    from dndllm26.game.wild_shape import body_bonus

    body = body_bonus(character, ability)
    bonus = (modifier(character, ability) if body is None else body) + check_bonus(character)
    bonus += _glamour(character, ability)
    if character.character_class == "Bard" and character.level >= 2:
        bonus += proficiency_bonus(character.level) // 2
    return bonus


def skill_bonus(character: Character, skill: str, ability: str | None = None) -> int:
    """The bonus to a check with this skill (ability bonus plus training)."""
    ability_name = ability or SKILL_ABILITIES.get(skill, "wisdom")
    from dndllm26.game.wild_shape import body_bonus, story_shape

    body = body_bonus(character, ability_name)
    bonus = (modifier(character, ability_name) if body is None else body) + check_bonus(character)
    bonus += _glamour(character, ability_name) + _lore_of_faith(character, skill)
    proficiency = proficiency_bonus(character.level) + mastery(character)
    trained = {item.casefold(): item for item in _trained(character)}
    from dndllm26.game.bastions.house import drilled_skill

    if drilled := drilled_skill(character):  # a week with the bastion's trainer
        trained.setdefault(drilled.casefold(), drilled)
    if skill.casefold() in trained:
        skill = trained[skill.casefold()]
        bonus += proficiency * (2 if skill in expertise_skills(character) else 1)
    elif character.character_class == "Bard" and character.level >= 2:
        bonus += proficiency // 2
    from dndllm26.game.wondrous import item_skill_bonus

    total = bonus + item_skill_bonus(character, skill)
    beast = story_shape(character)  # a hawk sees like a hawk, whoever is in it
    return max(total, beast.skills.get(skill, total)) if beast else total


_PRETENDING = re.compile(
    r"\b(?:pretend\w*|disguis\w*|impersonat\w*|pos(?:e|es|ing) as|pass(?:es|ing)? (?:my|him|her)self off)\b",
    re.IGNORECASE,
)
_WALL_OR_WATER = re.compile(
    r"\b(?:climb\w*|scal(?:e|es|ing)|walls?|cliffs?|facade|across the (?:water|river|pond|lake|moat|canal)|"
    r"(?:over|on|along) the (?:water|river|pond|lake|moat|canal))\b", re.I,
)  # fmt: skip
_SCRAMBLING = re.compile(
    r"\b(?:climb\w*|swim\w*|jump\w*|leap\w*|vault\w*|scal(?:e|es|ing))\b", re.I
)


def feat_edge(character: Character, skill: str | None, action: str) -> str | None:
    """The feat that gives advantage on this check, for what the hero is doing."""
    from dndllm26.game.feats import has_feat
    from dndllm26.game.goods import gear_edge

    wanted = (skill or "").casefold()
    if (
        wanted in {"deception", "performance"}
        and has_feat(character, "actor")
        and _PRETENDING.search(action)
    ):
        return "Actor"
    if wanted == "athletics" and has_feat(character, "athlete") and _SCRAMBLING.search(action):
        return "Athlete"
    return (
        _path_edge(character, wanted, action)
        or _many_hands(character, wanted, action)
        or tool_edge(character, skill, action)
        or gear_edge(character, wanted, action)
    )


_HELPERS = re.compile(
    r"\b(?:two|three|four|five|six|seven|eight|nine|ten|a dozen|\d+|several|some|the|both|my|all (?:the|my)|a few|a couple of) "
    r"(?:\w+ )?(?:men|women|workers|hands|sailors|mules?|horses?|oxen|ox|donkeys?|villagers|farmers|friends|guards|"
    r"people|strangers|dockers|porters|brewers|miners|soldiers)\b", re.I,
)  # fmt: skip
_HEAVY = re.compile(
    r"\b(?:pull|push|lift|haul|heave|drag|move|roll|raise|shift|tow|carry|hold|force|break|ropes?)\w*\b",
    re.I,
)


def _many_hands(character: Character, wanted: str, action: str) -> str | None:
    """2024: somebody who helps gives advantage, and so does a crowbar where there's leverage."""
    if wanted != "athletics" or not _HEAVY.search(action):
        return None
    if re.search(r"\bcrowbar\b", action, re.I) and "crowbar" in character.inventory_json:
        return "A crowbar"
    return "Many hands" if _HELPERS.search(action) else None


def _path_edge(character: Character, wanted: str, action: str) -> str | None:
    """What the hero's path is good at: advantage on some checks (paths.py)."""
    from dndllm26.game.subclasses import subclass_of

    from dndllm26.game.armor import worn_armor

    path = subclass_of(character.resources_json)
    if (
        character.character_class == "Monk" and character.level >= 9 and _WALL_OR_WATER.search(action)
        and wanted in {"athletics", "acrobatics"} and not worn_armor(character)
    ):  # fmt: skip
        return "Acrobatic Movement"
    if path == "champion" and wanted == "athletics":
        return "Remarkable Athlete"
    if path == "dance" and wanted == "performance":
        return "Dazzling Footwork"
    if path == "trickery" and wanted == "stealth":
        return "Blessing of the Trickster"
    if path == "glory" and wanted in {"athletics", "acrobatics"}:
        return "Peerless Athlete"
    if path == "thief" and wanted in {"athletics", "acrobatics"} and _SCRAMBLING.search(action):
        return "Second-Story Work"
    if path == "assassin" and character.level >= 9 and _PRETENDING.search(action):
        return "Infiltration Expertise" if wanted in {"deception", "performance"} else None
    return None


def _glamour(character: Character, ability: str) -> int:
    """Otherworldly Glamour: a Fey Wanderer adds Wisdom to Charisma checks (at least +1)."""
    from dndllm26.game.subclasses import subclass_of

    if ability != "charisma" or subclass_of(character.resources_json) != "fey_wanderer":
        return 0
    return max(1, modifier(character, "wisdom"))


def _lore_of_faith(character: Character, skill: str) -> int:
    """A Thaumaturge's or Magician's Wisdom on what they've studied (at least +1)."""
    from dndllm26.game.path_choices import picked

    wanted = skill.casefold()
    if wanted in {"arcana", "religion"} and picked(character, "thaumaturge"):
        return max(1, modifier(character, "wisdom"))
    if wanted in {"arcana", "nature"} and picked(character, "magician"):
        return max(1, modifier(character, "wisdom"))
    return 0


def psi_knack(
    character: Character,
    skill: str | None,
    total: int,
    dc: int | None,
    *,
    dice: RandomSource | None = None,
) -> int:
    """Psi-Bolstered Knack: a psionic die on a failed check with a trained skill, spent only if it
    makes the difference. Returns what it adds (0 for nothing)."""
    from dndllm26.game.path_fights import psi_die
    from dndllm26.game.path_pools import left, spend
    from dndllm26.game.subclasses import subclass_of

    if (
        dc is None or total >= dc or not skill or character.level < 3
        or subclass_of(character.resources_json) != "soulknife"
        or skill.casefold() not in {name.casefold() for name in _trained(character)}
    ):  # fmt: skip
        return 0
    sheet = json.loads(character.resources_json or "{}")
    if left(sheet, character, "psi") <= 0:
        return 0
    lift = roll_formula(psi_die(character), random_source=dice).total
    if total + lift < dc:
        return 0
    spend(sheet, character, "psi")
    character.resources_json = json.dumps(sheet)
    return lift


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


# Not "I pick his pockets": that's fingers, not tools.
_TOOL_WORK = re.compile(
    r"\b(?:(?:un|pad)?lock\w*|traps?|disarm\w*|thieves['’]? tools?|clicking|tumblers?)\b", re.I
)
TOOL_ITEMS = ("thieves' tools", "thieves tools", "lockpicks", "lock picks", "lockpick")
TOOL_TRAINED = frozenset({"Rogue"})
TOOL_PASTS = frozenset({"criminal", "wayfarer"})  # 2024: these backgrounds bring the tools


def _knows_the_tools(character: Character) -> bool:
    from dndllm26.game.backgrounds import background_of, own_tool

    return (
        character.character_class in TOOL_TRAINED
        or background_of(character.resources_json) in TOOL_PASTS
        or own_tool(character.resources_json) == "thieves"
    )


def _has_the_tools(character: Character) -> bool:
    pack = " ".join(str(item).casefold() for item in json.loads(character.inventory_json or "[]"))
    return any(item in pack for item in TOOL_ITEMS)


def tool_edge(character: Character, skill: str | None, action: str) -> str | None:
    """2024: whoever is trained with the tool and in the skill has advantage."""
    if (skill or "").casefold() != "sleight of hand" or not _TOOL_WORK.search(action):
        return None
    trained = "Sleight of Hand" in _trained(character)
    known = _knows_the_tools(character) and _has_the_tools(character)
    return "Thieves' Tools" if trained and known else None


def tools_missing(character: Character, skill: str | None, action: str) -> str:
    """What a player ought to know who picks a lock with a hairpin."""
    if (skill or "").casefold() != "sleight of hand" or not _TOOL_WORK.search(action):
        return ""
    if not _knows_the_tools(character) or _has_the_tools(character):
        return ""
    return (
        f"{character.name} has no thieves' tools here. With a set (25 gp in the Market) this check "
        f"would be {proficiency_bonus(character.level):+d} better."
    )


def tool_bonus(character: Character, skill: str | None, action: str) -> int:
    """Thieves' tools: a trained rogue carrying them adds proficiency to picking locks and
    disarming traps (even when the GM calls it a Dexterity or Sleight of Hand check)."""
    if not _knows_the_tools(character) or not _TOOL_WORK.search(f"{skill or ''} {action}"):
        return 0
    if not _has_the_tools(character):
        return 0
    if (skill or "").casefold() in {"sleight of hand"} and "Sleight of Hand" in _trained(character):
        return 0  # already counted through the skill; both together give advantage (tool_edge)
    return proficiency_bonus(character.level)
