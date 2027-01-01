"""What casters' paths do in a fight by themselves: reactions as foes attack, near misses put right,
a druid's blows in beast form. path_fights.py asks here at each of its moments, so the fight engine
only has to know that one. Spells are looked after in path_magic.py, the moves a player chooses in
caster_acts.py.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from dndllm26.db.models import Character, Combatant
from dndllm26.game.damage_types import temper, temper_line
from dndllm26.game.dice import RandomSource, roll_formula
from dndllm26.game.edges import conditions_of
from dndllm26.game.monsters import kind_of
from dndllm26.game.path_choices import picks
from dndllm26.game.path_fights import (
    LEVEL,
    Scene,
    _react,
    _ready,
    first,
    foe_saves,
    knock_down,
    on_path,
    path_dc,
    pay,
    too_big,
    up,
)
from dndllm26.game.path_magic import ward_most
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
from dndllm26.game.subclasses import subclass_of
from dndllm26.game.wild_shape import form_of

STARS = ("archer", "chalice", "dragonstar")
TERRAIN_WARDS = {"arid": "fire", "polar": "cold", "temperate": "lightning", "tropical": "poison"}
STORM = frozenset({"cold", "lightning", "thunder"})
HEAVY_BLOW = 8  # what makes a blow worth halving once a day


def bardic_die(character: Character) -> str:
    from dndllm26.game.combat import bardic_die as by_level

    return by_level(character.level)


def _size(die: str) -> int:
    return int(die.partition("d")[2])


# --- As a fight begins ------------------------------------------------------------------------


def lands_ward(character: Character) -> str:
    """Nature's Ward: what a druid's land keeps off them."""
    if subclass_of(character.resources_json) != "land" or character.level < 10:
        return ""
    return TERRAIN_WARDS[picks(character, "terrain")[0]]


def resistances(character: Character) -> list[str]:
    """The kinds of damage a caster's path halves for good."""
    path, level = subclass_of(character.resources_json), character.level
    found = []
    if path == "draconic" and level >= 6:
        found += picks(character, "element")
    if path == "fiend" and level >= 10:
        found += picks(character, "resilience")
    if path == "celestial" and level >= 6:
        found.append("radiant")
    if (path == "aberrant" and level >= 6) or (path == "great_old_one" and level >= 10):
        found.append("psychic")
    if ward := lands_ward(character):
        found.append(ward)
    return found


def carried_in(character: Character) -> dict[str, Any]:
    """What a caster's path puts on the fighter's sheet as the fight begins."""
    found: dict[str, Any] = {}
    if tough := resistances(character):
        found["path_resist"] = tough
    if full := ward_most(character):
        found["ward_most"] = full
    if luck := most(character, "own_luck"):
        found["luck_most"] = luck
    return found


def tandem(scene: Scene) -> int:
    """Tandem Footwork: what a dancing bard adds to the party's initiative (0 for nothing). They
    keep their last die for themselves."""
    for item in scene.party():
        character = on_path(scene, item, "dance", 6)
        if character is None or left(sheet_of(item), character, "inspiration") < 2:
            continue
        pay(item, character, (("inspiration", 1),))
        lift = scene.d(bardic_die(character))
        scene.tell(f"{item.name} sets the pace: +{lift} initiative for the party "
                   "(Tandem Footwork).")  # fmt: skip
        return lift
    return 0


# --- A foe's attack ---------------------------------------------------------------------------


def evens_out(scene: Scene, target: Combatant, good: list[str]) -> None:
    """Trance of Order and Restore Balance: a foe's advantage is gone."""
    if not good:
        return
    if "trance" in conditions_of(target):
        good.clear()
        return
    for item in scene.party():
        character = on_path(scene, item, "clockwork")
        if character is None or not _ready(scene, item):
            continue
        if pay(item, character, (("balance", 1),)):
            _react(scene, item)
            scene.tell(f"{item.name} sets the scales straight: no advantage (Restore Balance).")
            good.clear()
            return


def flare(scene: Scene, target: Combatant) -> str:
    """Warding Flare: a cleric of the Light spoils an attack, a friend's from level 6."""
    for item in [target, *(one for one in scene.party() if one is not target)]:
        character = on_path(scene, item, "light", 3 if item is target else 6)
        if character is None or not _ready(scene, item):
            continue
        if not pay(item, character, (("flare", 1),)):
            continue
        _react(scene, item)
        line = f"Light bursts in the attacker's eyes ({item.name}'s Warding Flare)."
        if character.level >= 6:
            from dndllm26.game.spell_effects import give_vigor

            pool = give_vigor(target, scene.d(f"2d6+{max(0, modifier(character, 'wisdom'))}"))
            line = f"{line[:-1]}, and {target.name} has {pool} temporary HP."
        scene.tell(line)
        return "Warding Flare"
    return ""


def turns_hit(
    scene: Scene, foe: Combatant, target: Combatant, *, total: int, defense: int, natural: int
) -> bool:
    """Whether a caster's path makes a miss of a foe's hit."""
    if "unbreakable" in conditions_of(target) and first(foe, f"majesty_{target.id}"):
        bard = scene.sheet(target)
        if bard is not None and not foe_saves(scene, foe, "charisma", path_dc(bard, "charisma")):
            scene.tell(f"{foe.name} can't bring itself to strike {target.name} "
                       "(Unbreakable Majesty).")  # fmt: skip
            return True
    gap = total - defense + 1  # what has to come off for it to miss
    if natural != 20 and gap > 0 and _whittled(scene, target, gap):
        return True
    character = on_path(scene, target, "illusion", 10)
    if character is not None and _ready(scene, target):
        if pay(target, character, (("illusory_self", 1),)):
            _react(scene, target)
            scene.tell(f"The blow passes through a copy of {target.name} (Illusory Self).")
            return True
    return False


def _whittled(scene: Scene, target: Combatant, gap: int) -> bool:
    """Dice off a hit that only just lands: true when it isn't one any more."""
    mine = sheet_of(target)
    if "inspired" in conditions_of(target) and mine.get("inspired_by_valor"):
        die = str(mine.get("inspiration_die", "1d6"))
        if gap <= _size(die) // 2 + 1:
            lift = scene.d(die)
            drop_state(target, "inspired")
            gap -= lift
            scene.tell(f"{target.name} takes heart and twists aside (+{lift} AC, Combat "
                       "Inspiration)" + ("." if gap <= 0 else ", but not enough."))  # fmt: skip
            if gap <= 0:
                return True
    for item in scene.party():
        if not _ready(scene, item):
            continue
        offers = (
            ("lore", 3, "inspiration", bardic_die, "Cutting Words"),
            ("stars", 6, "omen", lambda _c: "1d6", "Cosmic Omen"),
            ("wild_magic", 6, "sorcery", lambda _c: "1d4", "Bend Luck"),
        )
        for path, level, pool, die_of, label in offers:
            character = on_path(scene, item, path, level)
            if character is None or (path == "stars" and sheet_of(item).get("omen") == "weal"):
                continue
            die = die_of(character)
            if gap > _size(die) // 2 + 1 or not pay(item, character, ((pool, 1),)):
                continue
            _react(scene, item)
            off = scene.d(die)
            gap -= off
            scene.tell(f"{item.name}'s {label} takes {off} off the roll"
                       + (": the blow misses." if gap <= 0 else ", not enough."))  # fmt: skip
            if gap <= 0:
                return True
    return False


def blunted(scene: Scene, foe: Combatant, target: Combatant, damage: int) -> int:
    """What casters' paths take off a blow that lands."""
    character = on_path(scene, target, "archfey", 10)
    if character is not None and damage >= HEAVY_BLOW and _ready(scene, target):
        if pay(target, character, (("beguile", 1),)):
            _react(scene, target)
            damage //= 2
            scene.tell(f"{target.name} turns half the blow aside (Beguiling Defenses).")
            if not foe_saves(scene, foe, "wisdom", path_dc(character, "charisma")):
                hurt, _verdict = temper(key_of(foe), damage, ("psychic",))
                strike(foe, hurt)
                scene.tell(f"{foe.name} feels it instead: {hurt} psychic damage"
                           + (", and it falls." if foe.defeated else "."))  # fmt: skip
    for item in scene.party():
        if damage < 4:
            break
        bard = on_path(scene, item, "lore")
        if bard is None or not _ready(scene, item):
            continue
        if pay(item, bard, (("inspiration", 1),)):
            _react(scene, item)
            off = scene.d(bardic_die(bard))
            scene.tell(f"{item.name}'s Cutting Words take {min(off, damage)} off the blow.")
            damage = max(0, damage - off)
    for item in scene.party():
        if damage < 4 or item is target:
            continue
        if on_path(scene, item, "abjuration", 6) and _ready(scene, item):
            sheet = sheet_of(item)
            ward = int(sheet.get("arcane_ward", sheet.get("ward_most", 0)))
            if ward <= 0:
                continue
            _react(scene, item)
            taken = min(ward, damage)
            sheet = sheet_of(item)
            sheet["arcane_ward"] = ward - taken
            write(item, sheet)
            scene.tell(f"{item.name}'s Arcane Ward leaps to {target.name} and takes {taken}.")
            damage -= taken
    return damage


def slips_away(scene: Scene, target: Combatant, before: int) -> None:
    """Misty Escape: gone before the next blow."""
    if target.current_hp * 2 > target.max_hp or before * 2 <= target.max_hp:
        return
    character = on_path(scene, target, "archfey", 6)
    if character is None or not _ready(scene, target) or target.lane != "front":
        return
    if pay(target, character, (("fey_steps", 1),)):
        _react(scene, target)
        target.lane = "back"
        drop_state(target, "restrained")
        add_state(target, "vanished")
        scene.tell(f"{target.name} is gone in silver mist, and nobody sees where (Misty Escape).")


def halves_weapons(item: Combatant) -> bool:
    """Avatar of Battle, Full of Stars: weapons, claws and fangs do half."""
    sheet = sheet_of(item)
    path, level = sheet.get("subclass"), int(sheet.get(LEVEL, 1))
    if "stoneskin" in conditions_of(item):
        return True
    if path == "war":
        return level >= 17
    return path == "stars" and level >= 14 and bool(set(STARS) & conditions_of(item))


# What each protective spell halves.
WARDED_FROM = {
    "insulated": frozenset({"acid", "cold", "fire", "lightning", "thunder"}),
    "fire_shield": frozenset({"cold"}),
    "life_aura": frozenset({"necrotic"}),
    "antivenom": frozenset({"poison"}),
}


def shrugs_off(item: Combatant, element: str) -> bool:
    """Whether a caster's path, or a friend's, halves this kind of damage."""
    sheet, states = sheet_of(item), conditions_of(item)
    return (
        element in sheet.get("path_resist", ())
        or ("seastorm" in states and int(sheet.get(LEVEL, 1)) >= 10 and element in STORM)
        or ("bulwark" in states and element == sheet.get("shelter"))
        or any(state in states and element in kinds for state, kinds in WARDED_FROM.items())
    )


def vengeance(scene: Scene, target: Combatant) -> bool:
    """Searing Vengeance: light bursts from a warlock or their fallen friend. True if they're up."""
    for item in [target, *(one for one in scene.party() if one is not target)]:
        character = scene.sheet(item)
        if (
            character is None or character.level < 14
            or subclass_of(item.resources_json) != "celestial"
            or not pay(item, character, (("vengeance", 1),))
        ):  # fmt: skip
            continue
        target.current_hp = max(1, target.max_hp // 2)
        target.death_successes = target.death_failures = 0
        drop_state(target, "prone")
        burn = scene.d("2d8") + max(0, modifier(character, "charisma"))
        parts = []
        for foe in scene.foes():
            hurt, _verdict = temper(key_of(foe), burn, ("radiant",))
            strike(foe, hurt)
            if not foe.defeated:
                hold(foe, "blinded", lasts="turn", label="Searing Vengeance")
            parts.append(f"{foe.name} {hurt}{' and falls' if foe.defeated else ''}")
        scene.tell(f"Light bursts from {target.name}, back up with {target.current_hp} HP "
                   f"(Searing Vengeance): {', '.join(parts) or 'nobody near'}.")  # fmt: skip
        return True
    return False


# --- The party's attacks ----------------------------------------------------------------------


def nudged(
    scene: Scene, actor: Combatant, foe: Combatant, *, total: int, defense: int, natural: int
) -> bool:
    """Whether a caster's path, the attacker's or a friend's, turns a miss into a hit."""
    if natural == 1 or actor.side != "party":
        return False
    gap = defense - total
    if "trance" in conditions_of(actor) and 0 < natural < 10 and gap <= 10 - natural:
        scene.tell(f"Order holds: {actor.name}'s {natural} counts as a 10.")
        return True
    own = on_path(scene, actor, "lore", 14)
    if own is not None and left(sheet_of(actor), own, "inspiration"):
        lift = scene.d(bardic_die(own))
        if lift >= gap:
            pay(actor, own, (("inspiration", 1),))
            scene.tell(f"{actor.name} finds a little more (Peerless Skill, +{lift}), and it hits.")
            return True
    for item in scene.party():
        if not _ready(scene, item) and item is not actor:
            continue
        offers = (
            ("stars", 6, "omen", "1d6", "Cosmic Omen"),
            ("wild_magic", 6, "sorcery", "1d4", "Bend Luck"),
        )
        for path, level, pool, die, label in offers:
            character = on_path(scene, item, path, level)
            if character is None or gap > _size(die) // 2 + 1:
                continue
            if path == "stars" and sheet_of(item).get("omen") == "woe":
                continue
            if not _ready(scene, item) or not pay(item, character, ((pool, 1),)):
                continue
            _react(scene, item)
            lift = scene.d(die)
            gap -= lift
            scene.tell(f"{item.name}'s {label} adds {lift}"
                       + (": it hits after all." if gap <= 0 else ", not quite enough."))  # fmt: skip
            if gap <= 0:
                return True
        cleric = on_path(scene, item, "war")
        if cleric is not None and gap <= 10 and pay(item, cleric, (("divinity", 1),)):
            if item is not actor:
                _react(scene, item)
            scene.tell(f"{item.name}'s god guides the blow (Guided Strike, +10): it hits.")
            return True
    return False


def hurled(
    scene: Scene, warlock: Combatant, character: Character | None, foe: Combatant
) -> None:  # fmt: skip
    """Hurl Through Hell, on the first hit after it was called."""
    if character is None or "hellbound" not in conditions_of(warlock) or foe.defeated:
        return
    drop_state(warlock, "hellbound")
    if foe_saves(scene, foe, "charisma", path_dc(character, "charisma")):
        scene.tell(f"{foe.name} catches a glimpse of hell and holds on to this world.")
        return
    if kind_of(key_of(foe)) == "fiend":
        scene.tell(f"{foe.name} has seen hell before.")
    else:
        hurt, _verdict = temper(key_of(foe), scene.d("8d10"), ("psychic",))
        strike(foe, hurt)
        scene.tell(f"The ground opens under {foe.name}. It comes back a moment later, {hurt} "
                   "psychic damage the worse" + (", and falls." if foe.defeated else "."))  # fmt: skip
    if not foe.defeated:
        add_state(foe, "stunned")


# --- Beast form -------------------------------------------------------------------------------


def beast_types(hero: Combatant, foe: Combatant) -> tuple[str, ...]:
    """What a beast's blow deals; the Moon's own can choose radiance from level 6."""
    form, sheet = form_of(hero), sheet_of(hero)
    usual = (form.kind,) if form else ("piercing",)
    if sheet.get("subclass") == "moon" and int(sheet.get(LEVEL, 1)) >= 6:
        if temper(key_of(foe), 100, ("radiant",))[0] >= temper(key_of(foe), 100, usual)[0]:
            return ("radiant",)
    return usual


def beast_blow(
    scene: Scene, hero: Combatant, character: Character, foe: Combatant, *, critical: bool
) -> int:  # fmt: skip
    """What comes on top of a beast's hit: venom, and the moonlight of Lunar Form."""
    form, total = form_of(hero), 0

    def more(dice: str, kind: str, label: str) -> None:
        nonlocal total
        amount = scene.d(dice) + (scene.d(dice) if critical else 0)
        through, verdict = temper(key_of(foe), amount, (kind,))
        if verdict:
            scene.tell(temper_line(foe.name, (kind,), verdict))
        scene.tell(f"{label} adds {through} {kind} damage.")
        total += through

    if form is not None and form.venom and first(hero, "venom"):
        more(form.venom, "poison", "Venom")
    if subclass_of(hero.resources_json) == "moon" and character.level >= 14:
        if first(hero, "lunar"):
            more("2d10", "radiant", "Lunar Form")
    return total


def beast_landed(scene: Scene, hero: Combatant, foe: Combatant) -> None:
    """Down goes the foe, or into the jaws; and a run-up is worth something once."""
    form = form_of(hero)
    if form is None or foe.defeated:
        return
    sheet, name = sheet_of(hero), form.name.lower()
    charges = bool(form.charge) and bool(sheet.pop("run_up", False))
    if charges:
        write(hero, sheet)
        if form.charge != "0":
            hurt, _verdict = temper(key_of(foe), scene.d(form.charge), (form.kind,))
            strike(foe, hurt)
            scene.tell(
                f"The {name}'s run-up adds {hurt}{', and ' + foe.name + ' falls' if foe.defeated else ''}."
            )
        if foe.defeated:
            return
    states = conditions_of(foe)
    if (form.topples or charges) and "prone" not in states and not too_big(foe):
        knock_down(scene, foe, f"The {name} bears {foe.name} to the ground.")
    if form.grabs and "grappled" not in states and not too_big(foe):
        add_state(foe, "grappled")
        scene.tell(f"The {name} holds on to {foe.name}.")


# --- Turns ------------------------------------------------------------------------------------


def turn_begins(scene: Scene, item: Combatant) -> None:
    """A surge of wild magic that heals a little each turn."""
    if "knitting" not in conditions_of(item):
        return
    healed = min(5, item.max_hp - item.current_hp)
    if healed > 0:
        item.current_hp += healed
        scene.tell(f"Wild magic knits {item.name}'s wounds: {healed} HP.")


def inspired(
    scene: Scene, bard: Combatant, character: Character, friend: Combatant | None
) -> None:  # fmt: skip
    """What a bard's path makes of a Bardic Inspiration as it's given."""
    path = subclass_of(bard.resources_json)
    if path == "valor" and friend is not None:
        sheet = sheet_of(friend)
        sheet["inspired_by_valor"] = True
        write(friend, sheet)
    if path == "dance" and scene.foes("front") and character.level >= 3:
        foe = min(scene.foes("front"), key=lambda item: item.current_hp)
        fists(scene, bard, character, foe)


def fists(scene: Scene, bard: Combatant, character: Character, foe: Combatant) -> None:
    """Agile Strikes: an unarmed blow that hits as hard as the Inspiration die."""
    from dndllm26.game.catalog import proficiency_bonus
    from dndllm26.game.edges import roll_swing, swing_edges
    from dndllm26.game.spell_states import defense

    dex = modifier(character, "dexterity")
    good, bad = swing_edges(bard, foe, scene.everyone, melee=True)
    shot = roll_swing(proficiency_bonus(character.level) + dex, good, bad, roll=scene.roll)
    natural = shot.rolls[0]
    if natural == 1 or (natural != 20 and shot.total < defense(foe, foe.armor_class)):
        scene.tell(f"{bard.name} whirls past {foe.name} with a kick that misses.")
        return
    die = bardic_die(character)
    amount = scene.d(die) + (scene.d(die) if natural == 20 else 0) + max(0, dex)
    hurt, _verdict = temper(key_of(foe), amount, ("bludgeoning",))
    strike(foe, hurt)
    scene.tell(f"{bard.name} whirls into {foe.name} for {hurt} (Agile Strikes)"
               + (", and it falls." if foe.defeated else "."))  # fmt: skip


# --- Saves ------------------------------------------------------------------------------------


def evades(item: Combatant, party: Sequence[Combatant]) -> bool:
    """Leading Evasion: in the same lane as a bard who has learned to lead the dance."""
    for bard in party:
        sheet = sheet_of(bard)
        if (
            sheet.get("subclass") == "dance" and int(sheet.get(LEVEL, 1)) >= 14 and up(bard)
            and bard.lane == item.lane
            and not {"paralyzed", "sleeping", "stunned", "entranced"} & conditions_of(bard)
        ):  # fmt: skip
            return True
    return False


def lucky_save(item: Combatant, short: int, *, dice: RandomSource | None = None) -> int:
    """Dark One's Own Luck on a save that falls `short` by this much. Returns what it adds."""
    sheet = sheet_of(item)
    used = sheet.setdefault("path_used", {})
    if short > 8 or int(sheet.get("luck_most", 0)) <= int(used.get("own_luck", 0)):
        return 0
    used["own_luck"] = int(used.get("own_luck", 0)) + 1
    write(item, sheet)
    return roll_formula("1d10", random_source=dice).total


def spell_proof(item: Combatant) -> bool:
    """Spell Resistance: an abjurer of level 14."""
    sheet = sheet_of(item)
    return sheet.get("subclass") == "abjuration" and int(sheet.get(LEVEL, 1)) >= 14


# --- Checks in the story ----------------------------------------------------------------------


def lifts(
    character: Character, total: int, dc: int | None, *, dice: RandomSource | None = None
) -> tuple[int, str]:
    """A die on a check that only just fails, from the hero's own path: (what it adds, its name)."""
    import json

    path, level = subclass_of(character.resources_json), character.level
    if dc is None or total >= dc:
        return 0, ""
    gap, sheet = dc - total, json.loads(character.resources_json or "{}")
    offers = {
        "lore": (14, "inspiration", bardic_die(character), "Peerless Skill"),
        "fiend": (6, "own_luck", "1d10", "Dark One's Own Luck"),
        "wild_magic": (6, "sorcery", "1d4", "Bend Luck"),
        "stars": (6, "omen", "1d6", "Cosmic Omen"),
    }
    if path not in offers:
        return 0, ""
    at, pool, die, label = offers[path]
    if level < at or not left(sheet, character, pool):
        return 0, ""
    if path == "stars" and sheet.get("omen") == "woe":
        return 0, ""
    if path != "lore" and gap > _size(die) * 2 // 3:
        return 0, ""  # a poor chance: the die is kept
    lift = roll_formula(die, random_source=dice).total
    if path == "lore" and lift < gap:
        return 0, ""  # Peerless Skill costs nothing when it isn't enough
    spend(sheet, character, pool)
    character.resources_json = json.dumps(sheet)
    return lift, label
