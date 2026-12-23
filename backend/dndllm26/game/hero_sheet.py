"""A character sheet as a plain file: what a player would write on paper."""

from __future__ import annotations

import json

from sqlmodel import Session

from dndllm26.db.models import Character
from dndllm26.game.catalog import ability_modifier, proficiency_bonus
from dndllm26.game.magic_items import worn_bonuses
from dndllm26.game.spellcasting import spell_summary
from dndllm26.game.backgrounds import BACKGROUNDS, background_of
from dndllm26.game.feats import FEATS, feats_of
from dndllm26.game.fighting_styles import STYLES, style_of
from dndllm26.game.subclasses import subclass_name, subclass_of
from dndllm26.game.ancestry import ancestry_traits
from dndllm26.game.armor import speed_for, worn_label

ABILITY_NAMES = ("strength", "dexterity", "constitution", "intelligence", "wisdom", "charisma")


def _weapon_line(character: Character) -> str:
    from dndllm26.game.masteries import mastery_note
    from dndllm26.game.weapons import hero_damage, main_weapon

    name, _dice = main_weapon(character)
    magic = worn_bonuses(character)["damage"]
    bare = (
        "unarmed strike (Martial Arts)"
        if character.character_class == "Monk"
        else "whatever is at hand"
    )
    line = f"{name or bare} ({hero_damage(character, magic)})"
    note = mastery_note(character)
    return f"{line}; {note}" if note else line


def _trained_saves(character: Character) -> str:
    trained = [str(name).casefold() for name in json.loads(character.saves_json or "[]")]
    return ", ".join(
        f"{name.title()} "
        f"{ability_modifier(int(getattr(character, name))) + proficiency_bonus(character.level):+d}"
        for name in ABILITY_NAMES
        if name in trained
    )


def sheet_markdown(session: Session, character: Character) -> str:
    del session  # kept for symmetry with the other exports
    skills = json.loads(character.skills_json or "[]")
    magic_ac = worn_bonuses(character)["armor"]
    from dndllm26.game.skills import expertise_skills, passive_perception

    passive = passive_perception(
        character.character_class, character.level, int(character.wisdom), skills
    )
    expert = expertise_skills(character)
    lines = [
        f"# {character.name}",
        "",
        f"{character.ancestry} {character.character_class}, level {character.level}",
        "",
        *(
            [f"- Background: {BACKGROUNDS[background_of(character.resources_json)]['name']}"]
            if background_of(character.resources_json)
            else []
        ),
        *(
            [f"- {character.ancestry}: {'; '.join(ancestry_traits(character.ancestry))}"]
            if ancestry_traits(character.ancestry)
            else []
        ),
        *(
            [f"- Path: {subclass_name(subclass_of(character.resources_json))}"]
            if subclass_of(character.resources_json)
            else []
        ),
        *(
            [
                f"- Feats: {', '.join(FEATS[f]['name'] for f in feats_of(character.resources_json) if f in FEATS)}"
            ]
            if feats_of(character.resources_json)
            else []
        ),
        *(
            [f"- Fighting style: {STYLES[style_of(character.resources_json)]['name']}"]
            if style_of(character.resources_json) in STYLES
            else []
        ),
        f"- HP: {character.current_hp}/{character.max_hp}",
        f"- AC: {character.armor_class}"
        if not magic_ac
        else f"- AC: {character.armor_class + magic_ac} (with magic items)",
        f"- Armour: {worn_label(character)}",
        f"- Speed: {speed_for(character)} ft",
        f"- Weapon: {_weapon_line(character)}",
        f"- Proficiency bonus: +{proficiency_bonus(character.level)}",
        *(
            [f"- Saving throws (trained): {_trained_saves(character)}"]
            if _trained_saves(character)
            else []
        ),
        f"- Passive Perception: {passive}",
        "",
        "| Ability | Score | Modifier |",
        "|---|---|---|",
    ]
    for name in ABILITY_NAMES:
        score = int(getattr(character, name))
        lines.append(f"| {name.title()} | {score} | {ability_modifier(score):+d} |")
    lines += ["", "## Skills", "", ", ".join(skills) or "None", ""]
    if expert:
        lines += [f"Expertise (double proficiency): {', '.join(expert)}", ""]
    spells = spell_summary(character)
    if spells:
        lines += ["## Spells", "", spells.removeprefix("spells ").replace("; ", "\n\n"), ""]
    inventory = json.loads(character.inventory_json or "[]")
    lines += ["## Inventory", "", *(f"- {item}" for item in inventory or ["(empty)"]), ""]
    conditions = json.loads(character.conditions_json or "[]")
    lines += [f"Conditions: {', '.join(conditions) or 'none'}", ""]
    if character.backstory:
        lines += ["## Backstory", "", character.backstory.strip(), ""]
    return "\n".join(lines)
