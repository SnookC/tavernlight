"""Potions and oils that last a while, magic books, and what the passing hours do.

A potion's effect lasts until the next rest or until the time of day changes (an hour, by the
book). Potions of speed and invisibility are spent with the fight. Healing potions work at once.
"""

from __future__ import annotations

import json
from typing import Any

from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError, NotFoundError, ValidationError
from dndllm26.db.models import Character, Combatant, Turn
from dndllm26.game.dice import RandomSource, roll_formula
from dndllm26.game.inventory import apply_inventory_changes
from dndllm26.game.treasury import Item, carried, drunk, identify, pack_name

KEY = "elixirs"
TEMP_HP = "temp_hp"
HEROIC_HP = 10
QUAFF_PREFIX = "quaff_"
HEALING = {
    "healing potion": "2d4+2",
    "potion of greater healing": "4d4+4",
    "potion of superior healing": "8d4+8",
    "potion of supreme healing": "10d4+20",
}
# Potions that change a fight, and the condition each one brings to it.
FIGHT_CONDITIONS = {
    "potion of heroism": "blessed",
    "potion of invisibility": "hidden",
    "potion of speed": "hasted",
}
ONE_FIGHT = frozenset({"potion of speed", "potion of invisibility"})
BOOK_DAYS = 6
HIGHEST = 24


def slug(name: str) -> str:
    return name.replace(" ", "_")


def elixir_action(action_id: str) -> str | None:
    """The potion a 'quaff_<name>' action drinks, or None."""
    if not action_id.startswith(QUAFF_PREFIX):
        return None
    name = action_id[len(QUAFF_PREFIX) :].replace("_", " ")
    item = identify(name)
    return name if item and item.kind == "potion" and name not in HEALING else None


def elixirs_in_pack(character: Character) -> dict[str, int]:
    """{potion: how many} for potions worth drinking in a fight: not the healing ones, which have
    their own actions, nor the ones that only matter in the story."""
    working = {item.name for item in drunk(character)}
    return {
        name: count
        for name, count in carried(character)
        if (item := identify(name))
        and item.kind == "potion"
        and not item.story
        and name not in HEALING
        and name not in working
    }


def take_effect(resources: dict[str, Any], item: Item) -> None:
    """Write a drunk potion on the hero."""
    held = [str(name) for name in resources.get(KEY, []) if name != item.name]
    if any(ability for ability, _value in item.scores):
        held = [name for name in held if not (other := identify(name)) or not other.scores]
    resources[KEY] = [*held, item.name]
    if item.name == "potion of heroism":
        resources[TEMP_HP] = max(int(resources.get(TEMP_HP, 0)), HEROIC_HP)


def fight_conditions(character: Character) -> list[str]:
    """Conditions a hero brings into a fight from potions drunk beforehand."""
    return [
        FIGHT_CONDITIONS[item.name] for item in drunk(character) if item.name in FIGHT_CONDITIONS
    ]


def spend_fight_elixirs(resources: dict[str, Any]) -> bool:
    """Speed and invisibility don't outlast the fight."""
    held = resources.get(KEY, [])
    left = [name for name in held if name not in ONE_FIGHT]
    if len(left) == len(held):
        return False
    resources[KEY] = left
    return True


def wear_off(character: Character) -> str:
    """An hour is up. Returns the line for the story, or ''."""
    resources = json.loads(character.resources_json or "{}")
    if resources.pop("needled", False):  # a poisoned needle's hour
        states = json.loads(character.conditions_json or "[]")
        character.resources_json = json.dumps(resources)
        character.conditions_json = json.dumps([one for one in states if one != "poisoned"])
    held = [str(name) for name in resources.pop(KEY, [])]
    if not held:
        return ""
    character.resources_json = json.dumps(resources)
    return f"The {' and the '.join(held)} {'has' if len(held) == 1 else 'have'} worn off."


def soak(resources: dict[str, Any], damage: int) -> tuple[int, int]:
    """Temporary hit points take the damage first: (what gets through, what they took)."""
    pool = int(resources.get(TEMP_HP, 0))
    if pool <= 0 or damage <= 0:
        return damage, 0
    taken = min(pool, damage)
    if pool - taken:
        resources[TEMP_HP] = pool - taken
    else:
        resources.pop(TEMP_HP, None)
    return damage - taken, taken


def hours_pass(session: Session, campaign_id: int) -> None:
    """The time of day has moved on: potions wear off, and a ring of regeneration has done its
    work."""
    from dndllm26.game.magic_items import wears

    for character in session.exec(select(Character).where(Character.campaign_id == campaign_id)):
        said = wear_off(character)
        if (
            0 < character.current_hp < character.max_hp
            and (ring := wears(character, "mends")) is not None
        ):
            healed = character.max_hp - character.current_hp
            character.current_hp = character.max_hp
            said = f"{said} The {ring} has closed every wound (+{healed} HP).".strip()
        if said:
            session.add(character)
            session.add(
                Turn(campaign_id=campaign_id, speaker="System", content=f"{character.name}: {said}")
            )


def use_item(
    session: Session,
    campaign_id: int,
    character_id: int,
    name: str,
    *,
    choice: str = "",
    dice: RandomSource | None = None,
) -> str:
    """Drink a potion, study a magic book, draw a card... between fights. Returns the line for the
    story."""
    from dndllm26.game.combat import active_encounter

    character = session.get(Character, character_id)
    if character is None or character.campaign_id != campaign_id:
        raise NotFoundError("That hero is not in this party.")
    if active_encounter(session, campaign_id):
        raise ConflictError("Use it from the fight's own actions.")
    if character.current_hp <= 0:
        raise ConflictError(f"{character.name} is in no state for that.")
    wanted = pack_name(character, name)
    if not wanted:
        raise ValidationError(f"{character.name} isn't carrying that.")
    item = identify(wanted)
    if item is not None and item.use:
        return _use_curio(session, campaign_id, character, item, choice, dice)
    if item is None or item.kind not in {"potion", "book"}:
        raise ValidationError("There's nothing to drink or study there.")
    line = (
        _study(session, campaign_id, character, wanted, item)
        if item.kind == "book"
        else _drink(character, wanted, item, dice)
    )
    character.inventory_json = json.dumps(
        apply_inventory_changes(json.loads(character.inventory_json or "[]"), [], [wanted])
    )
    session.add(character)
    session.add(Turn(campaign_id=campaign_id, speaker="System", content=line))
    session.flush()
    from dndllm26.game.armor import sync_armor_class

    sync_armor_class(session, campaign_id, commit=False)
    session.commit()
    session.refresh(character)
    return line


def _use_curio(
    session: Session, campaign_id: int, character: Character, item: Item, choice: str,
    dice: RandomSource | None,
) -> str:  # fmt: skip
    """Cards, beans, patches and golems (curios.py). What comes up may want a fight."""
    from dndllm26.game.armor import sync_armor_class
    from dndllm26.game.combat import start_encounter
    from dndllm26.game.curios import use
    from dndllm26.game.progression import _require_idle

    _require_idle(session, campaign_id)
    line, foes = use(session, character, item, choice, dice)
    session.add(character)
    session.add(Turn(campaign_id=campaign_id, speaker="System", content=line))
    session.flush()
    sync_armor_class(session, campaign_id, commit=False)
    session.commit()
    if foes:
        encounter = start_encounter(session, campaign_id, foes, picked=True)
        if "avatar_of_death" in foes:
            for fighter in session.exec(
                select(Combatant).where(
                    Combatant.encounter_id == encounter.id, Combatant.side == "enemy"
                )
            ):
                from dndllm26.game.catalog import proficiency_bonus

                fighter.max_hp = fighter.current_hp = max(1, character.max_hp // 2)
                sheet = json.loads(fighter.resources_json or "{}")
                sheet["swings"] = (proficiency_bonus(character.level) + 1) // 2
                fighter.resources_json = json.dumps(sheet)
                session.add(fighter)
        session.commit()
    session.refresh(character)
    return line


def _drink(character: Character, name: str, item: Item, dice: RandomSource | None) -> str:
    if item.name in HEALING:
        if character.current_hp >= character.max_hp:
            raise ConflictError(f"{character.name} isn't hurt.")
        healed = min(
            character.max_hp - character.current_hp,
            roll_formula(HEALING[item.name], random_source=dice).total,
        )
        character.current_hp += healed
        return f"{character.name} drinks the {name} (+{healed} HP)."
    if item.name == "potion of poison":
        return _poisoned(character, dice)
    resources = json.loads(character.resources_json or "{}")
    if item.name in resources.get(KEY, []):
        raise ConflictError(f"The last {name} is still working.")
    take_effect(resources, item)
    character.resources_json = json.dumps(resources)
    return f"{character.name} {taken(name)}: {item.note}."


def taken(name: str) -> str:
    """How a potion or an oil is used: one sort of oil goes on the blade, the others on the skin."""
    if name == "oil of sharpness":
        return "rubs the oil into their weapon"
    return f"covers themselves in the {name}" if name.startswith("oil") else f"drinks the {name}"


def _poisoned(character: Character, dice: RandomSource | None) -> str:
    """4d6 poison, and a Constitution save (DC 13) or poisoned."""
    from dndllm26.game.magic_items import immune, resisted, save_bonus
    from dndllm26.game.scores import modifier

    if "poison" in immune(character):
        return f"{character.name} drinks the poison, and it does nothing at all."
    hurt = roll_formula("4d6", random_source=dice).total
    hurt = hurt // 2 if "poison" in resisted(character) else hurt
    character.current_hp = max(1, character.current_hp - hurt)
    lift = modifier(character, "constitution") + save_bonus(character)
    if roll_formula(f"1d20{lift:+d}", random_source=dice).total < 13:
        states = set(json.loads(character.conditions_json or "[]")) | {"poisoned"}
        character.conditions_json = json.dumps(sorted(states))
        return f"{character.name} drinks it. It's poison: {hurt} damage, and it isn't done yet (poisoned)."
    return f"{character.name} drinks it. It's poison: {hurt} damage."


def _study(session: Session, campaign_id: int, character: Character, name: str, item: Item) -> str:
    from dndllm26.game.clock import sleep_until_morning
    from dndllm26.game.progression import _safe_to_rest

    assert item.study is not None
    if not _safe_to_rest(session, campaign_id):
        raise ConflictError("Six days of study need a safe roof: an inn, a temple, a home, a town.")
    ability, amount = item.study
    before = int(getattr(character, ability))
    after = max(before, min(HIGHEST, before + amount))
    setattr(character, ability, after)
    for _ in range(BOOK_DAYS):
        sleep_until_morning(session, campaign_id)
    return (
        f"{character.name} spends six days with the {name}. {ability.title()} {before} → {after}, "
        "for good. The pages go blank."
    )
