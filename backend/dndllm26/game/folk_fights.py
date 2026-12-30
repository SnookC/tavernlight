"""What a hero's folk does in a fight: the giants' gifts, an orc's rush, an aasimar's light.
path_fights.py and class_fights.py ask here at the same moments as for paths and classes."""

from __future__ import annotations

from typing import Any

from dndllm26.db.models import Character, Combatant
from dndllm26.game.catalog import proficiency_bonus
from dndllm26.game.damage_types import temper
from dndllm26.game.edges import conditions_of
from dndllm26.game.feats import feats_of
from dndllm26.game.folk import born_resistances, folk_of, lineage_key
from dndllm26.game.path_choices import picks
from dndllm26.game.path_fights import (
    Scene,
    _more,
    _react,
    _ready,
    best_element,
    first,
    foe_saves,
    knock_down,
    note_turn,
    pay,
    too_big,
)
from dndllm26.game.scores import modifier
from dndllm26.game.spell_effects import give_vigor
from dndllm26.game.spell_states import add_state, drop_state, hold, key_of, strike
from dndllm26.game.weapons import main_entry

HOLY = ("necrotic", "radiant")
GIFT = (("giant", 1),)
RIDERS = frozenset({"fires_burn", "frosts_chill", "hills_tumble"})
REVEALED = "revealed"  # Celestial Revelation is up
OF_GIANTS = {
    "fires_burn": "fire", "frosts_chill": "frost", "hills_tumble": "hill", "clouds_jaunt": "cloud",
}  # fmt: skip


def carried_in(character: Character) -> dict[str, Any]:
    """What a hero's birth puts on the fighter's sheet as the fight begins."""
    tough = sorted(born_resistances(character))
    return {"folk": folk_of(character), **({"path_resist": tough} if tough else {})}


def offers(key: str, character: Character) -> bool | None:
    """Whether a move of this folk is there to be made, None for any other move."""
    if key in OF_GIANTS:
        return lineage_key(character) == OF_GIANTS[key]
    return None


def folk_blow(
    scene: Scene, actor: Combatant, character: Character, foe: Combatant, *, critical: bool,
    rider: str,
) -> int:  # fmt: skip
    """What a hero's birth adds to a weapon hit."""
    total = 0
    if REVEALED in conditions_of(actor) and first(actor, REVEALED):
        bonus = proficiency_bonus(character.level)
        total += _more(scene, foe, f"={bonus}", "Celestial Revelation", best_element(foe, HOLY),
                       False)  # fmt: skip
    if rider in {"fires_burn", "frosts_chill"} and pay(actor, character, GIFT):
        burns = rider == "fires_burn"
        total += _more(
            scene, foe, "1d10" if burns else "1d6",
            "Fire's Burn" if burns else "Frost's Chill", ("fire",) if burns else ("cold",),
            critical,
        )  # fmt: skip
    return total


def folk_landed(
    scene: Scene, actor: Combatant, character: Character, foe: Combatant, *, rider: str
) -> None:  # fmt: skip
    if foe.defeated:
        return
    if (
        "tavern_brawler" in feats_of(actor.resources_json) and not main_entry(character)
        and foe.lane == "front" and not too_big(foe)
        and picks(character, "brawling") != ["stay_close"] and first(actor, "brawler")
    ):  # fmt: skip
        foe.lane = "back"
        scene.tell(f"The blow sends {foe.name} reeling to the back lane (Tavern Brawler).")
    if rider == "frosts_chill" and "slowed" not in conditions_of(foe):
        add_state(foe, "slowed")
    if rider == "hills_tumble" and pay(actor, character, GIFT):
        if too_big(foe):
            scene.tell(f"{foe.name} is far too big to tumble.")
        else:
            knock_down(scene, foe, "Hill's Tumble")


def toughed_out(scene: Scene, target: Combatant, damage: int) -> int:
    """Stone's Endurance takes the edge off a hard blow."""
    character = scene.sheet(target)
    if (
        character is None or damage < 6 or lineage_key(character) != "stone"
        or not _ready(scene, target) or not pay(target, character, GIFT)
    ):  # fmt: skip
        return damage
    _react(scene, target)
    off = max(1, scene.d("1d12") + modifier(character, "constitution"))
    scene.tell(f"{target.name} stands like stone: {min(off, damage)} less.")
    return max(0, damage - off)


def thunders_back(scene: Scene, foe: Combatant, target: Combatant) -> None:
    """Storm's Thunder answers whoever hurt a goliath of the storm."""
    character = scene.sheet(target)
    if (
        character is None or foe.defeated or target.current_hp <= 0
        or lineage_key(character) != "storm" or not _ready(scene, target)
        or not pay(target, character, GIFT)
    ):  # fmt: skip
        return
    _react(scene, target)
    hurt, _verdict = temper(key_of(foe), scene.d("1d8"), ("thunder",))
    strike(foe, hurt)
    scene.tell(f"Thunder answers for {target.name}: {hurt} to {foe.name}"
               + (", and it falls." if foe.defeated else "."))  # fmt: skip


def radiates(scene: Scene, item: Combatant, character: Character) -> None:
    """Inner Radiance sears the foes beside an aasimar as each of their turns begins."""
    if "inner_radiance" not in conditions_of(item) or item.lane != "front":
        return
    bonus = proficiency_bonus(character.level)
    burned = []
    for foe in scene.foes():
        if foe.lane == "front" and not foe.defeated:
            hurt, _verdict = temper(key_of(foe), bonus, ("radiant",))
            strike(foe, hurt)
            burned.append(foe.name + (" (falls)" if foe.defeated else ""))
    if burned:
        scene.tell(f"{item.name}'s light sears {', '.join(burned)}: {bonus} each.")


# --- The moves ------------------------------------------------------------------------------------


def _jaunt(scene: Scene, hero: Combatant, _character, _target, _total) -> None:
    hero.lane = "back" if hero.lane == "front" else "front"
    drop_state(hero, "restrained")
    scene.tell(f"{hero.name} is suddenly in the {hero.lane} lane (Cloud's Jaunt).")


def _grow(scene: Scene, hero: Combatant, _character, _target, _total) -> None:
    add_state(hero, "large_form")
    scene.tell(f"{hero.name} grows to the size of an ogre.")


def _rush(scene: Scene, hero: Combatant, character: Character, _target, _total) -> None:
    pool = give_vigor(hero, proficiency_bonus(character.level))
    note_turn(hero, "rushed")
    scene.tell(f"{hero.name} feels the rush: {pool} temporary HP.")


def _charge(scene: Scene, hero: Combatant, _character, _target, _total) -> None:
    note_turn(hero, "rushed", None)
    hero.lane = "back" if hero.lane == "front" else "front"
    scene.tell(f"{hero.name} rushes to the {hero.lane} lane.")


def _wings(scene: Scene, hero: Combatant, _character, _target, _total) -> None:
    add_state(hero, "flying")
    scene.tell(f"Spectral wings lift {hero.name} into the air.")


def _reveal(scene: Scene, hero: Combatant, character: Character, what: str) -> None:
    add_state(hero, REVEALED)
    if what == "wings":
        add_state(hero, "flying")
        scene.tell(f"Wings of light open on {hero.name}'s back.")
    elif what == "light":
        add_state(hero, "inner_radiance")
        scene.tell(f"Light pours from {hero.name}'s eyes and mouth.")
    else:
        dc = 8 + proficiency_bonus(character.level) + modifier(character, "charisma")
        shaken = []
        for foe in scene.foes():
            if foe.lane == "front" and not foe_saves(scene, foe, "charisma", dc):
                hold(foe, "frightened", by=hero.id, lasts="turn", label="Necrotic Shroud")
                shaken.append(foe.name)
        scene.tell(f"{hero.name}'s eyes go dark and flightless wings unfold (Charisma save, DC "
                   f"{dc}): " + (f"{', '.join(shaken)} shrink{'s' if len(shaken) == 1 else ''} "
                                 "back." if shaken else "nobody flinches."))  # fmt: skip


def _hands(scene: Scene, hero: Combatant, _character, target, total) -> None:
    patient = target or hero
    healed = min(patient.max_hp - patient.current_hp, max(1, total))
    patient.current_hp += healed
    patient.death_successes = patient.death_failures = 0
    scene.tell(f"{hero.name}'s hands glow: {healed} HP to {patient.name}.")


FOLK_ACTS: dict[str, Any] = {
    "clouds_jaunt": _jaunt, "large_form": _grow, "adrenaline_rush": _rush,
    "orcish_charge": _charge, "draconic_flight": _wings, "healing_hands": _hands,
    "heavenly_wings": lambda s, h, c, _t, _n: _reveal(s, h, c, "wings"),
    "inner_radiance": lambda s, h, c, _t, _n: _reveal(s, h, c, "light"),
    "necrotic_shroud": lambda s, h, c, _t, _n: _reveal(s, h, c, "shroud"),
}  # fmt: skip


def folk_dice(key: str, character: Character) -> str:
    return f"{proficiency_bonus(character.level)}d4" if key == "healing_hands" else ""
