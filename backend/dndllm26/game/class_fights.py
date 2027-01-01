"""What classes do in a fight by themselves, level by level: Brutal Strikes, Blessed Strikes, Radiant
Strikes, a rogue's bag of tricks. path_fights.py asks here at the same moments as it does for paths.
The moves a player chooses are in class_acts.py, the list of features in class_features.py.
"""

from __future__ import annotations

from typing import Any

from dndllm26.db.models import Character, Combatant
from dndllm26.game.damage_types import blow_types, temper
from dndllm26.game.dice import RandomSource, roll_formula
from dndllm26.game.edges import conditions_of
from dndllm26.game.path_choices import picked, picks
from dndllm26.game.path_fights import (
    LEVEL,
    Scene,
    _more,
    _react,
    _ready,
    best_element,
    first,
    foe_saves,
    knock_down,
    marked,
    note_turn,
    path_dc,
    pay,
    too_big,
)
from dndllm26.game.path_moves import BRUTAL
from dndllm26.game.path_pools import left, most, spend
from dndllm26.game.scores import modifier
from dndllm26.game.spell_states import (
    add_state,
    drop_state,
    hold,
    key_of,
    sheet_of,
    strike,
    write,
)
from dndllm26.game.weapons import is_ranged, martial_arts_die

KLASS, TRAITS = "hero_class", "traits"
HOLY = ("necrotic", "radiant")
WILD = ("cold", "fire", "lightning", "thunder")
SPITE = ("necrotic", "psychic", "radiant")


# --- As a fight begins ------------------------------------------------------------------------


def traits_of(character: Character) -> list[str]:
    """Always-on gifts the fight engine looks up on the fighter: Invocations, Metamagic, and what
    a high level brings."""
    klass, level = character.character_class, character.level
    found = [*picks(character, "invocations"), *picks(character, "metamagic")]
    for name, owner, at in (
        ("elusive", "Rogue", 18), ("relentless_hunter", "Ranger", 13),
        ("precise_hunter", "Ranger", 17), ("foe_slayer", "Ranger", 20),
        ("studied_attacks", "Fighter", 13), ("deflects_energy", "Monk", 13),
        ("apotheosis", "Sorcerer", 20),
    ):  # fmt: skip
        if klass == owner and level >= at:
            found.append(name)
    return found


def has_trait(item: Combatant, trait: str) -> bool:
    return trait in sheet_of(item).get(TRAITS, ())


def carried_in(character: Character) -> dict[str, Any]:
    """What the class puts on the fighter's sheet as the fight begins."""
    found: dict[str, Any] = {KLASS: character.character_class, TRAITS: traits_of(character)}
    if tries := most(character, "indomitable"):
        found["second_try"] = {"name": "Indomitable", "pool": "indomitable", "most": tries,
                               "bonus": character.level}  # fmt: skip
    if character.character_class == "Monk" and character.level >= 14:
        found["second_try"] = {"name": "Disciplined Survivor", "pool": "focus", "bonus": 0}
    return found


def rouse(scene: Scene) -> None:
    """What comes back as initiative is rolled."""
    for item in scene.party():
        character = scene.sheet(item)
        if character is None:
            continue
        klass, level, sheet = character.character_class, character.level, sheet_of(item)
        if klass == "Monk":
            _find_focus(scene, item, character)
        elif klass == "Barbarian" and level >= 15 and not left(sheet, character, "rage"):
            if pay(item, character, (("persistence", 1),)):
                _refill(item, "rage", most(character, "rage"))
                scene.tell(f"{item.name}'s rages all come back (Persistent Rage).")
        elif klass == "Bard" and level >= 18 and left(sheet, character, "inspiration") < 2:
            _refill(item, "bardic_inspiration", 2)
            scene.tell(f"{item.name} has two uses of Inspiration (Superior Inspiration).")
        elif klass == "Druid" and level >= 20 and not left(sheet, character, "shape"):
            _refill(item, "wild_shape", 1)
            scene.tell(f"{item.name} feels the wild again (Archdruid).")


def _refill(item: Combatant, action: str, count: int) -> None:
    sheet = sheet_of(item)
    sheet.setdefault("class_uses", {})[action] = count
    write(item, sheet)


def _find_focus(scene: Scene, monk: Combatant, character: Character) -> None:
    """Uncanny Metabolism, and Perfect Focus from level 15."""
    full, now = most(character, "focus"), left(sheet_of(monk), character, "focus")
    if full and now * 2 <= full and pay(monk, character, (("metabolism", 1),)):
        _refill(monk, "flurry_of_blows", full)
        healed = min(monk.max_hp - monk.current_hp,
                     scene.d(martial_arts_die(character.level)) + character.level)  # fmt: skip
        monk.current_hp += healed
        scene.tell(f"{monk.name} breathes in: every Focus point is back"
                   + (f", and {healed} HP" if healed else "") + " (Uncanny Metabolism).")  # fmt: skip
    elif character.level >= 15 and now < 4:
        _refill(monk, "flurry_of_blows", 4)
        scene.tell(f"{monk.name} has 4 Focus points (Perfect Focus).")


# --- A weapon hit -----------------------------------------------------------------------------


def class_blow(
    scene: Scene,
    actor: Combatant,
    character: Character,
    foe: Combatant,
    *,
    action: str,
    critical: bool,
    rider: str,
) -> int:
    """What the attacker's class adds to a weapon hit, or a beast's."""
    klass, level = character.character_class, character.level
    beast = "wild_shape" in conditions_of(actor)
    total = 0

    def more(dice: str, label: str, types: tuple[str, ...]) -> None:
        nonlocal total
        total += _more(scene, foe, dice, label, types, critical)

    if rider in BRUTAL:
        types = blow_types(action if action != "weapon_attack" else "", character)
        more("2d10" if level >= 17 else "1d10", "Brutal Strike", types)
    if klass == "Cleric" and level >= 7 and picked(character, "divine_strike"):
        if first(actor, "divine_strike"):
            more("2d8" if level >= 14 else "1d8", "Divine Strike", best_element(foe, HOLY))
    if klass == "Druid" and level >= 7 and picked(character, "primal_strike"):
        if first(actor, "primal_strike"):
            more("2d8" if level >= 15 else "1d8", "Primal Strike", best_element(foe, WILD))
    if klass == "Paladin" and level >= 11 and not is_ranged(character):
        more("1d8", "Radiant Strikes", ("radiant",))
    if klass == "Warlock" and not beast and not is_ranged(character):
        if has_trait(actor, "lifedrinker") and first(actor, "lifedrinker"):
            more("1d6", "Lifedrinker", best_element(foe, SPITE))
            _drink(scene, actor, character)
        if rider == "eldritch_smite":
            total += _eldritch_smite(scene, actor, character, foe, critical=critical)
    return total


def _drink(scene: Scene, warlock: Combatant, character: Character) -> None:
    """Lifedrinker spends a hit die on a warlock who needs it."""
    sheet = sheet_of(warlock)
    dice = int(sheet.get("hit_dice", character.level))
    if warlock.current_hp * 2 > warlock.max_hp or dice <= 0:
        return
    sheet["hit_dice"] = dice - 1
    write(warlock, sheet)
    healed = min(
        warlock.max_hp - warlock.current_hp,
        max(1, scene.d("1d8") + modifier(character, "constitution")),
    )
    warlock.current_hp += healed
    scene.tell(f"{warlock.name} drinks in {healed} HP (Lifedrinker, a hit die).")


def _eldritch_smite(
    scene: Scene, warlock: Combatant, character: Character, foe: Combatant, *, critical: bool
) -> int:
    from dndllm26.game.casting import SLOT_SPENT
    from dndllm26.game.catalog import normalise_resources, slot_for

    sheet = sheet_of(warlock)
    slots = normalise_resources(character.character_class, character.level, sheet)["spell_slots"]
    slot = slot_for(slots, "1")
    if slot is None or sheet.get(SLOT_SPENT):
        return 0
    slots[slot] -= 1
    sheet["spell_slots"] = slots
    sheet[SLOT_SPENT] = True
    write(warlock, sheet)
    note_turn(warlock, "smitten")
    return _more(scene, foe, f"{1 + int(slot)}d8", "Eldritch Smite", ("force",), critical)


def class_landed(
    scene: Scene, actor: Combatant, character: Character, foe: Combatant, *, rider: str
) -> None:
    """What a hit sets off once its damage is done."""
    drop_state(foe, "sized_up")
    if marked(actor, "stunning"):
        _stunning(scene, actor, character, foe)
    if rider in BRUTAL and not foe.defeated:
        _brutal(scene, actor, character, foe, rider)
    if marked(actor, "smitten"):
        note_turn(actor, "smitten", None)
        if not foe.defeated and not too_big(foe) and "prone" not in conditions_of(foe):
            knock_down(scene, foe, f"{foe.name} is hammered to the ground.")


def _brutal(
    scene: Scene, actor: Combatant, character: Character, foe: Combatant, rider: str
) -> None:  # fmt: skip
    effects = {rider, *({"brutal_hobble"} if character.level >= 17 else ())}
    if "brutal_drive" in effects:
        if too_big(foe):
            scene.tell(f"{foe.name} is far too big to budge.")
        elif foe.lane == "front":
            foe.lane = "back"
            scene.tell(f"{foe.name} is driven to the back lane.")
    if "brutal_hobble" in effects:
        add_state(foe, "slowed")
        add_state(foe, "jolted")
        scene.tell(f"{foe.name} is hobbled: it can neither run nor step away.")
    if "brutal_stagger" in effects:
        hold(foe, "staggered", label="Staggering Blow")
        add_state(foe, "jolted")
        scene.tell(f"{foe.name} staggers: disadvantage on its next save.")
    if "brutal_sunder" in effects:
        hold(foe, "sundered", by=actor.id, label="Sundering Blow")
        scene.tell(f"{foe.name}'s guard is broken: +5 to a friend's next attack on it.")


def _stunning(scene: Scene, monk: Combatant, character: Character, foe: Combatant) -> None:
    """Stunning Strike: the turn's first hit, for a Focus point."""
    note_turn(monk, "stunning", None)
    if foe.defeated or not pay(monk, character, (("focus", 1),)):
        return
    if foe_saves(scene, foe, "constitution", path_dc(character, "wisdom")):
        hold(foe, "lit", label="Stunning Strike")
        scene.tell(f"{foe.name} rides out the blow, but it's off balance: advantage on the next "
                   "attack against it.")  # fmt: skip
        return
    add_state(foe, "stunned")
    scene.tell(f"{foe.name} is stunned and will lose its next turn.")


def missed(scene: Scene, actor: Combatant, foe: Combatant) -> None:
    """Studied Attacks: a miss teaches a fighter where to strike next."""
    if has_trait(actor, "studied_attacks") and not foe.defeated:
        hold(foe, "sized_up", by=actor.id, label="Studied Attacks")


def turns_a_miss(scene: Scene, actor: Combatant, character: Character | None, action: str) -> bool:
    """Stroke of Luck, kept for a blow that matters: a Sneak Attack."""
    if character is None or character.character_class != "Rogue" or character.level < 20:
        return False
    if not action.startswith(("sneak", "cunning")):
        return False
    if not pay(actor, character, (("stroke", 1),)):
        return False
    scene.tell(f"{actor.name}'s blow finds the gap after all (Stroke of Luck).")
    return True


# --- A foe's attack ---------------------------------------------------------------------------


def slippery(target: Combatant, good: list[str]) -> None:
    """Elusive: nobody ever has advantage against a rogue of level 18."""
    if good and has_trait(target, "elusive"):
        if not {"paralyzed", "sleeping", "stunned", "entranced"} & conditions_of(target):
            good.clear()


def deflected(scene: Scene, foe: Combatant, target: Combatant, damage: int) -> int:
    """Deflect Attacks: a monk's hands turn a blow, and may send it back."""
    character = scene.sheet(target)
    if (
        character is None or character.character_class != "Monk" or character.level < 3
        or damage <= 0 or not _ready(scene, target)
    ):  # fmt: skip
        return damage
    _react(scene, target)
    dex = modifier(character, "dexterity")
    off = scene.d("1d10") + dex + character.level
    if off < damage:
        scene.tell(f"{target.name} turns the blow with bare hands: {off} less (Deflect Attacks).")
        return damage - off
    scene.tell(f"{target.name} stops the blow dead with bare hands (Deflect Attacks).")
    if left(sheet_of(target), character, "focus") < 2:  # the last point is kept
        return 0
    pay(target, character, (("focus", 1),))
    if foe_saves(scene, foe, "dexterity", path_dc(character, "wisdom")):
        scene.tell(f"{foe.name} ducks its own strength coming back.")
        return 0
    die = martial_arts_die(character.level)[1:]
    hurt, _verdict = temper(key_of(foe), scene.d(f"2{die}") + max(0, dex), ("bludgeoning",))
    strike(foe, hurt)
    scene.tell(f"{target.name} sends it back at {foe.name} for {hurt}"
               + (", and it falls." if foe.defeated else "."))  # fmt: skip
    return 0


def rages_on(scene: Scene, target: Combatant) -> bool:
    """Relentless Rage: a Constitution save to stay up, harder each time."""
    character = scene.sheet(target)
    if (
        character is None or character.character_class != "Barbarian" or character.level < 11
        or "raging" not in conditions_of(target)
    ):  # fmt: skip
        return False
    from dndllm26.game.catalog import proficiency_bonus

    sheet = sheet_of(target)
    dc = int(sheet.get("relentless_dc", 10))
    sheet["relentless_dc"] = dc + 5
    write(target, sheet)
    save = scene.d("1d20") + modifier(character, "constitution")
    save += proficiency_bonus(character.level)
    if save < dc:
        scene.tell(f"{target.name}'s rage isn't enough this time ({save} vs DC {dc}).")
        return False
    target.current_hp = min(target.max_hp, 2 * character.level)
    target.death_successes = target.death_failures = 0
    scene.tell(f"{target.name} is too angry to die: {target.current_hp} HP (Relentless Rage, "
               f"{save} vs DC {dc}).")  # fmt: skip
    return True


# --- Turns and saves --------------------------------------------------------------------------


def turn_begins(scene: Scene, item: Combatant, character: Character) -> None:
    """Self-Restoration: a monk shakes one thing off each turn."""
    if character.character_class != "Monk" or character.level < 10:
        return
    ail = next((state for state in ("poisoned", "frightened", "terrified")
                if state in conditions_of(item)), None)  # fmt: skip
    if ail:
        drop_state(item, ail)
        scene.tell(f"{item.name} breathes out, and is no longer {ail} (Self-Restoration).")


def second_try(
    item: Combatant, bonus: int, dc: int, events: list[str], *, dice: RandomSource | None = None,
    short: int = 0,
) -> bool:  # fmt: skip
    """Indomitable and Disciplined Survivor: a failed save rolled again, once. One that only just
    falls `short` may be lifted by the Boon of Fate first."""
    from dndllm26.game.feat_acts import fate_lifts

    if short > 0 and fate_lifts(
        item, short, events, lambda die: roll_formula(die, random_source=dice)
    ) >= short:  # fmt: skip
        return True
    sheet = sheet_of(item)
    held = sheet.get("second_try")
    if not held or bonus + int(held["bonus"]) + 20 < dc:
        return False
    if held["pool"] == "focus":
        uses = sheet.setdefault("class_uses", {})
        points = int(uses.get("flurry_of_blows", sheet.get(LEVEL, 1)))
        if points <= 0:
            return False
        uses["flurry_of_blows"] = points - 1
    else:
        used = sheet.setdefault("path_used", {})
        if int(used.get(held["pool"], 0)) >= int(held["most"]):
            return False
        used[held["pool"]] = int(used.get(held["pool"], 0)) + 1
    write(item, sheet)
    total = roll_formula("1d20", random_source=dice).total + bonus + int(held["bonus"])
    events.append(
        f"{item.name} refuses to give in and tries again ({held['name']}): "
        + ("it works." if total >= dc else "no luck.")
    )
    return total >= dc


# --- Checks in the story ----------------------------------------------------------------------


def mighty(character: Character, ability: str, skill: str | None, total: int) -> int:
    """Indomitable Might: a Strength check never comes to less than the score. Returns what's
    missing (0 for nothing)."""
    from dndllm26.game.scores import score

    if character.character_class != "Barbarian" or character.level < 18:
        return 0
    if ability.casefold() != "strength" and (skill or "").casefold() not in {
        "athletics", "shove", "grapple",
    }:  # fmt: skip
        return 0
    return max(0, score(character, "strength") - total)


def lifts(
    character: Character, total: int, dc: int | None, natural: int, *,
    dice: RandomSource | None = None,
) -> tuple[int, str]:  # fmt: skip
    """What a class does about a check that fails: (what it adds, its name)."""
    import json

    if dc is None or total >= dc:
        return 0, ""
    sheet, klass, level = (
        json.loads(character.resources_json or "{}"), character.character_class, character.level,
    )  # fmt: skip
    if sheet.get("keeps_luck"):
        return 0, ""  # the player would rather have it in a fight
    if klass == "Rogue" and level >= 20 and total - natural + 20 >= dc:
        if left(sheet, character, "stroke"):
            spend(sheet, character, "stroke")
            character.resources_json = json.dumps(sheet)
            return 20 - natural, "Stroke of Luck"
    if klass == "Fighter" and level >= 2:
        uses = sheet.get("class_uses", {})
        lift = roll_formula("1d10", random_source=dice).total
        if int(uses.get("second_wind", 0)) > 0 and total + lift >= dc:
            uses["second_wind"] = int(uses["second_wind"]) - 1
            sheet["class_uses"] = uses
            character.resources_json = json.dumps(sheet)
            return lift, "Tactical Mind"
    return 0, ""
