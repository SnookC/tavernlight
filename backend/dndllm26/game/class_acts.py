"""What the moves of whole classes do once chosen from the fight panel: trades of slots and points,
Abjure Foes, Nature's Veil, a sorcerer's Metamagic. The table of moves is in path_moves.py, what
classes do by themselves in class_fights.py.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from dndllm26.db.models import Character, Combatant
from dndllm26.game.between import (
    buy_slot,
    can_grow,
    can_sing,
    grow,
    sell_slot,
    shed,
    sing,
    slots_to_buy,
    slots_to_sell,
)
from dndllm26.game.class_fights import has_trait
from dndllm26.game.damage_types import temper
from dndllm26.game.edges import conditions_of
from dndllm26.game.path_fights import (
    Scene,
    best_element,
    foe_saves,
    marked,
    note_turn,
    path_dc,
)
from dndllm26.game.path_moves import METAMAGIC
from dndllm26.game.scores import modifier
from dndllm26.game.spell_effects import give_vigor
from dndllm26.game.spell_states import (
    add_state,
    drop_state,
    hold,
    key_of,
    sheet_of,
    strike,
    write,
)

BENDING = {
    "quickened_spell": "quickened", "heightened_spell": "heightened",
    "twinned_spell": "twinned", "empowered_spell": "empowered",
}  # fmt: skip
ALONE = ("quickened", "heightened", "twinned")  # one of these a spell; Empowered goes with any


def _state(state: str, line: str):
    def lay(scene: Scene, hero: Combatant, _character, _target, _total) -> None:
        add_state(hero, state)
        scene.tell(line.format(hero=hero.name))

    return lay


def _lane(line: str, mark: str):
    def go(scene: Scene, hero: Combatant, _character, _target, _total) -> None:
        note_turn(hero, mark, None)
        hero.lane = "back" if hero.lane == "front" else "front"
        drop_state(hero, "restrained")
        scene.tell(line.format(hero=hero.name, lane=hero.lane))

    return go


def _trade(deal):
    def go(scene: Scene, hero: Combatant, character: Character, _target, _total) -> None:
        sheet = sheet_of(hero)
        line = deal(character, sheet)
        write(hero, sheet)
        scene.tell(line)

    return go


def _by_level(deal):
    """A trade at the slot level the player picked."""

    def go(scene: Scene, hero: Combatant, character: Character, _target, level: int) -> None:
        sheet = sheet_of(hero)
        line = deal(character, sheet, level)
        write(hero, sheet)
        scene.tell(line)

    return go


def _abjure(scene, hero, character, _target, _total) -> None:
    dc = path_dc(character, "charisma")
    shaken = []
    foes = sorted(scene.foes(), key=lambda foe: -foe.current_hp)
    for foe in foes[: max(1, modifier(character, "charisma"))]:
        if not foe_saves(scene, foe, "wisdom", dc):
            hold(foe, "abjured", by=hero.id, label="Abjure Foes")
            shaken.append(foe.name)
    who = " and ".join(shaken) if len(shaken) < 3 else f"{', '.join(shaken[:-1])} and {shaken[-1]}"
    scene.tell(
        f"{hero.name} holds up their oath (Wisdom save, DC {dc}): "
        + (f"{who} cower{'s' if len(shaken) == 1 else ''}." if shaken else "nobody gives way.")
    )


def _burn(scene, hero, character, target, total) -> None:
    dc = path_dc(character, "wisdom")
    made = foe_saves(scene, target, "constitution", dc)
    kind = best_element(target, ("necrotic", "radiant"))
    hurt, _verdict = temper(key_of(target), total // 2 if made else total, kind)
    strike(target, hurt)
    scene.tell(f"A divine spark burns {target.name} for {hurt} {kind[0]} damage"
               + (" (half)" if made else "")
               + (", and it falls." if target.defeated else "."))  # fmt: skip


def _tireless(scene, hero, _character, _target, total) -> None:
    pool = give_vigor(hero, max(1, total))
    scene.tell(f"{hero.name} finds a second wind: {pool} temporary HP (Tireless).")


def _veil(scene, hero, _character, _target, _total) -> None:
    hold(hero, "natures_veil", lasts="turn", label="Nature's Veil")
    scene.tell(f"{hero.name} fades into leaf and shadow.")


CLASS_ACTS: dict[str, Any] = {
    "instinctive_pounce": _lane("{hero} charges into the {lane} lane.", "raged"),
    "font_of_inspiration": _trade(sing),
    "divine_intervention": _state(
        "intervening", "{hero} calls, and something answers: the next cleric spell is free."
    ),
    "wild_resurgence": _trade(grow),
    "resurgent_slot": _trade(lambda character, sheet: shed(character, sheet, paid=True)),
    "tactical_shift": _lane("{hero} shifts to the {lane} lane.", "winded"),
    "superior_defense": _state("proof", "{hero} settles into a stance nothing gets through."),
    "abjure_foes": _abjure,
    "tireless": _tireless,
    "natures_veil": _veil,
    "quickened_spell": _state("quickened", "{hero} quickens the next spell."),
    "heightened_spell": _state("heightened", "{hero} leans on the next spell: hard to resist."),
    "twinned_spell": _state("twinned", "{hero} splits the next spell in two."),
    "empowered_spell": _state("empowered", "{hero} feeds the next spell."),
    "sorcery_incarnate": _state(
        "innate_sorcery", "Magic wakes in {hero}: spell attacks have advantage (Innate Sorcery)."
    ),
    "slot_to_points": _by_level(sell_slot),
    "points_to_slot": _by_level(buy_slot),
    "divine_spark_burn": _burn,
    "one_with_shadows": _state("invisible", "{hero} is one with the shadows."),
}


def class_offers(
    key: str, character: Character, hero: Combatant, everyone: Sequence[Combatant]
) -> bool | None:
    """Whether a class's move makes sense right now; None when it isn't one of these."""
    sheet, states = sheet_of(hero), conditions_of(hero)
    if key == "twinned_spell" and not _any_to_twin(character):
        return False
    if key in METAMAGIC:
        return _can_bend(key, hero)
    if key.startswith("brutal_"):
        return True
    if key == "instinctive_pounce":
        return bool(marked(hero, "raged")) and "restrained" not in states
    if key == "tactical_shift":
        return bool(marked(hero, "winded")) and "restrained" not in states
    if key == "font_of_inspiration":
        return can_sing(character, sheet)
    if key == "wild_resurgence":
        return can_grow(character, sheet)
    if key == "resurgent_slot":
        from dndllm26.game.between import can_shed

        return can_shed(character, sheet)
    if key == "slot_to_points":
        return bool(slots_to_sell(character, sheet))
    if key == "points_to_slot":
        return bool(slots_to_buy(character, sheet))
    if key == "sorcery_incarnate":
        return int(sheet.get("class_uses", {}).get("innate_sorcery", 2)) <= 0
    if key == "eldritch_smite":
        from dndllm26.game.between import lowest_slot
        from dndllm26.game.casting import SLOT_SPENT

        ready = lowest_slot(character, sheet) is not None and not sheet.get(SLOT_SPENT)
        return has_trait(hero, "eldritch_smite") and ready
    if key == "one_with_shadows":
        return has_trait(hero, "one_with_shadows") and bool(sheet.get("dark"))
    if key in {"cunning_daze", "cunning_obscure", "cunning_knock_out"}:
        return True
    return None


def _any_to_twin(character: Character) -> bool:
    from dndllm26.game.spell_lists import spells_of
    from dndllm26.game.spells import SPELLS

    return any(SPELLS[key].more and SPELLS[key].rays == 1 for key in spells_of(character))


def _can_bend(key: str, hero: Combatant) -> bool:
    states = conditions_of(hero)
    if not has_trait(hero, key):
        return False
    if BENDING[key] not in ALONE:
        return True
    bent = sum(state in states for state in ALONE)
    level = int(sheet_of(hero).get("hero_level", 1))
    return bent < (2 if level >= 7 and "innate_sorcery" in states else 1)


def bends_free(key: str, hero: Combatant) -> bool:
    """Arcane Apotheosis: during Innate Sorcery, one Metamagic a turn costs nothing."""
    return (
        key in METAMAGIC and has_trait(hero, "apotheosis")
        and "innate_sorcery" in conditions_of(hero) and not marked(hero, "bent_free")
    )  # fmt: skip


def levels_for(key: str, character: Character, hero: Combatant) -> list[int]:
    """The slot levels a trade can be made at."""
    if key == "slot_to_points":
        return slots_to_sell(character, sheet_of(hero))
    if key == "points_to_slot":
        return slots_to_buy(character, sheet_of(hero))
    return []


def class_dice(key: str, character: Character) -> str:
    if key == "tireless":
        return f"1d8+{max(1, modifier(character, 'wisdom'))}"
    if key == "divine_spark_burn":
        from dndllm26.game.combat import spark_dice

        return spark_dice(character)
    return ""
