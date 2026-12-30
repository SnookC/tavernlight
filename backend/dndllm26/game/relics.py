"""What magic items do in a fight that no spell does (2024 rules): the wand of wonder's surprises, a
staff broken over the knee, the rift a talisman opens, and every creature that comes out of a horn, a
bottle, a bag or a figurine.

The items and their charges are in treasury.py and wondrous.py; the powers' own numbers are with the
spells, in spells.py, marked `power`. spell_effects.cast hands them over to here.
"""

from __future__ import annotations

import json
from collections.abc import Iterator, Sequence
from contextlib import contextmanager

from sqlmodel import Session, select

from dndllm26.db.models import Character, Combatant, WorldState
from dndllm26.game.monsters import kind_of
from dndllm26.game.spell_effects import (
    Casting,
    cast,
    fits,
    harm,
    saves,
    standing_foes,
    take_hold,
    types_of,
)
from dndllm26.game.spell_states import (
    add_state,
    hold,
    key_of,
    sheet_of,
    strike,
    write,
)
from dndllm26.game.wondrous import FLASK, charges_left, lose

# power -> what comes, and how many.
CREATURES: dict[str, tuple[str, int]] = {
    "call_air": ("air_elemental", 1), "call_earth": ("earth_elemental", 1),
    "call_fire": ("fire_elemental", 1), "call_water": ("water_elemental", 1),
    "call_djinni": ("djinni", 1), "call_efreeti": ("efreeti", 1), "valhalla": ("berserker", 1),
    "staff_serpent": ("giant_constrictor", 1), "rat_swarm": ("swarm_of_rats", 1),
    "figurine_griffon": ("griffon", 1), "figurine_lions": ("lion", 2),
    "figurine_goat": ("giant_goat", 1), "figurine_elephant": ("elephant", 1),
    "figurine_steed": ("nightmare", 1), "figurine_dog": ("mastiff", 1),
    "figurine_owl": ("giant_owl", 1),
}  # fmt: skip
BAGS: dict[str, tuple[str, ...]] = {
    "gray": ("weasel", "giant_rat", "badger", "boar", "panther", "giant_badger", "dire_wolf",
             "giant_elk"),
    "rust": ("rat", "owl", "mastiff", "goat", "giant_goat", "giant_boar", "lion", "brown_bear"),
    "tan": ("jackal", "ape", "baboon", "axe_beak", "black_bear", "giant_weasel", "giant_hyena",
            "tiger"),
}  # fmt: skip
# What is lost for good if the creature falls.
BREAKS = {"staff_serpent": "staff of the python", "call_djinni": "ring of djinni summoning"}
PLANES = ("the Plane of Air", "the Plane of Earth", "the Plane of Fire", "the Plane of Water", "the Feywild",
          "the Shadowfell", "Arborea", "the Beastlands", "Mechanus", "Limbo", "the Abyss", "the Nine Hells",
          "the Astral Plane")  # fmt: skip
EFREETI = "efreeti"  # on the sheet: how often the bottle has been opened


@contextmanager
def _sheet_in_step(c: Casting) -> Iterator[Character]:
    """In a fight the fighter's copy of the sheet is the one that counts: work on that."""
    assert c.character is not None
    c.character.resources_json = c.caster.resources_json
    yield c.character
    c.caster.resources_json = c.character.resources_json
    c.session.add(c.character)


def _hurt_self(c: Casting, amount: int, why: str) -> None:
    """The item bites the hand that holds it."""
    from dndllm26.game.combat import _killed_outright, _stays_up, massive_damage_kills

    killed = massive_damage_kills(c.caster, amount)
    c.caster.current_hp = max(0, c.caster.current_hp - amount)
    c.events.append(f"{why} {c.caster.name} takes {amount}.")
    if killed:
        _killed_outright(c.session, c.encounter, c.caster, "a magic item", c.events)
    if c.caster.current_hp <= 0:
        _stays_up(c.session, c.caster, c.events)


def _roll(c: Casting, dice: str) -> int:
    return c.roll(dice).total


# --- Creatures --------------------------------------------------------------------------------


def add_foe(c: Casting, key: str) -> Combatant:
    """Something joins the other side."""
    from dndllm26.game.catalog import ENEMIES

    facts = ENEMIES[key]
    foe = Combatant(
        encounter_id=c.encounter.id, name=str(facts["name"]), side="enemy", lane=str(facts["lane"]),
        initiative=c.caster.initiative - 1, max_hp=int(facts["hp"]), current_hp=int(facts["hp"]),
        armor_class=int(facts["ac"]), dexterity_modifier=2, attack_bonus=int(facts["attack"]),
        damage_formula=str(facts["damage"]), resources_json=json.dumps({"enemy_key": key}),
    )  # fmt: skip
    c.session.add(foe)
    c.session.flush()
    c.everyone.append(foe)
    return foe


def _friend(c: Casting, key: str, count: int = 1) -> list[Combatant]:
    """Creatures step out and fight at the bearer's side, with the numbers in the book."""
    from dndllm26.game.allies import _join
    from dndllm26.game.catalog import ENEMIES
    from dndllm26.game.monsters import MONSTERS
    from dndllm26.game.upcast import merge_dice

    facts = ENEMIES[key]
    more = MONSTERS[key].rider if key in MONSTERS else None
    damage = merge_dice(str(facts["damage"]), more[0]) if more else str(facts["damage"])
    come = []
    for number in range(1, count + 1):
        name = f"{facts['name']} {number}" if count > 1 else str(facts["name"])
        sheet = {
            "creature": key, "swings": int(facts.get("attacks", 1)),
            "deals": more[1] if more else "slashing", "called_by": c.key,
            **({"breaks": BREAKS[c.key]} if c.key in BREAKS else {}),
        }  # fmt: skip
        ally = _join(
            c.session, c.encounter, c.caster, name=name, hp=int(facts["hp"]), most=int(facts["hp"]),
            ac=int(facts["ac"]), attack=int(facts["attack"]), damage=damage, sheet=sheet,
        )  # fmt: skip
        come.append(ally)
        c.everyone.append(ally)
    return come


def _worthy(c: Casting) -> bool:
    """The brass horn asks for all simple weapons, the bronze for medium armour, the iron for all
    martial weapons; the silver asks nothing."""
    from dndllm26.game.armor import training_of
    from dndllm26.game.weapons import proficient_with

    if c.character is None or c.item.startswith("silver"):
        return True
    if c.item.startswith("bronze"):
        return "medium" in training_of(c.character)
    if c.item.startswith("iron"):
        return proficient_with(c.character, "greatsword")
    return True  # every class but none knows its simple weapons


def call(c: Casting) -> list[Combatant]:
    """Summon what the item summons. Returns those who came as friends."""
    if c.key == "flask_release":
        return _let_out(c)
    if c.key == "call_efreeti":
        return _open_bottle(c)
    if c.key == "fuzzy_beast":
        table = BAGS[c.item.split()[0] if c.item.split()[0] in BAGS else "gray"]
        key, count = table[_roll(c, "1d8") - 1], 1
    else:
        key, count = CREATURES[c.key]
    if c.key == "valhalla":
        count = c.extra + 1
        if not _worthy(c):
            for _one in range(count):
                add_foe(c, key)
            c.events.append(f"{count} warriors answer the horn, look {c.caster.name} over, find nobody "
                            "worth following, and draw their axes.")  # fmt: skip
            return []
    if c.key == "figurine_steed" and _roll(c, "1d10") == 1:
        c.events.append("The figurine swells into a horse of smoke and coal, looks at "
                        f"{c.caster.name}, and goes its own way.")  # fmt: skip
        return []
    come = _friend(c, key, count)
    names = come[0].name if count == 1 else f"{count} {come[0].name.rsplit(' ', 1)[0]}s"
    c.events.append(f"{names} {'fights' if count == 1 else 'fight'} at {c.caster.name}'s side.")
    return come


def _open_bottle(c: Casting) -> list[Combatant]:
    """Efreeti Bottle: it attacks on a 1, grants a wish on a 10, and otherwise serves three times."""
    sheet = sheet_of(c.caster)
    opened = int(sheet.get(EFREETI, 0)) + 1
    mood = _roll(c, "1d10") if opened == 1 else 5
    write(c.caster, {**sheet, EFREETI: opened})
    if mood == 1:
        add_foe(c, "efreeti")
        c.events.append(
            "Smoke, a flash of fire, and an efreeti who has waited a long time to kill somebody."
        )
    elif mood == 10:
        c.events.append("The efreeti bows. 'One wish. Say it when the noise is over.' "
                        "(Cast Wish, whenever you're ready.)")  # fmt: skip
        own = sheet_of(c.caster)
        fate = dict(own.get("fated") or {})
        write(c.caster, {**own, "fated": {**fate, "wishes": int(fate.get("wishes") or 0) + 1}})
    elif opened > 3:
        c.events.append(
            "The efreeti pours out, laughs, and is gone for good. The bottle is only a bottle."
        )
    if mood in {1, 10} or opened > 3:
        with _sheet_in_step(c) as character:
            lose(character, "efreeti bottle")
        write(c.caster, {key: value for key, value in sheet_of(c.caster).items() if key != EFREETI})
        return []
    come = _friend(c, "efreeti")
    c.events.append(
        f"Smoke, a flash of fire, and an efreeti who fights for {c.caster.name}, for now."
    )
    return come


def _let_out(c: Casting) -> list[Combatant]:
    from dndllm26.game.catalog import ENEMIES

    sheet = sheet_of(c.caster)
    key = str(sheet.pop(FLASK, ""))
    write(c.caster, sheet)
    if key not in ENEMIES:
        c.events.append("The flask is empty.")
        return []
    come = _friend(c, key)
    c.events.append(
        f"{come[0].name} pours out of the flask, bound to obey {c.caster.name} for an hour."
    )
    return come


def after_the_fight(session: Session, everyone: Sequence[Combatant]) -> None:
    """A staff whose snake died is broken, a ring whose djinni died is only a ring, and a knight or a
    golem that fell is gone. Whoever drew the Comet and still stands has earned it."""
    from dndllm26.game.curios import RETINUE

    for item in everyone:
        sheet = sheet_of(item)
        if (sheet.get("fated") or {}).get("comet") == "waiting" and item.current_hp > 0 and any(
            one.side == "enemy" and one.defeated for one in everyone
        ):  # fmt: skip
            sheet["fated"] = {**sheet["fated"], "comet": "won"}
            write(item, sheet)
            session.add(item)
            if item.character_id and (hero := session.get(Character, item.character_id)):
                hero.resources_json = item.resources_json
                session.add(hero)
        if sheet.get("serves") and (item.defeated or item.current_hp <= 0):
            master = next((one for one in everyone if one.id == sheet.get("of")), None)
            if master is not None:
                own = sheet_of(master)
                kept = [one for one in own.get(RETINUE) or [] if one["name"] != sheet["serves"]]
                write(master, {**own, RETINUE: kept})
                session.add(master)
                if master.character_id and (hero := session.get(Character, master.character_id)):
                    hero.resources_json = master.resources_json
                    session.add(hero)
        broken = sheet.get("breaks")
        if not broken or (item.current_hp > 0 and not item.defeated):
            continue
        master = next((one for one in everyone if one.id == sheet.get("of")), None)
        character = session.get(Character, master.character_id) if master else None
        if character is None or master is None:
            continue
        character.resources_json = master.resources_json
        lose(character, str(broken))
        master.resources_json = character.resources_json
        session.add_all([character, master])


# --- Powers with a rule of their own ----------------------------------------------------------


def unleash(c: Casting, target: Combatant | None) -> list[Combatant]:
    """Carry out a power that is like no spell. Returns those it took hold of."""
    if c.key == "wonder":
        _wonder(c, target)
    elif c.key == "retributive_strike":
        _break_staff(c)
    elif c.key == "choking_dust":
        return _choke(c)
    elif c.key in {"pure_rebuke", "ultimate_end"} and target is not None:
        _open_rift(c, target)
    elif c.key == "flask_trap" and target is not None:
        _into_the_flask(c, target)
    return []


def _open_rift(c: Casting, foe: Combatant) -> None:
    """A rift opens under it: gone on a failed save, 4d6 psychic on a made one."""
    hated = {"fiend", "undead"} if c.key == "pure_rebuke" else {"celestial"}
    made = saves(c, foe, "dexterity") and (
        kind_of(key_of(foe)) not in hated or saves(c, foe, "dexterity")
    )
    if made:
        hurt = harm(c, foe, _roll(c, "4d6"))
        c.events.append(
            f"A burning rift opens under {foe.name}, which claws its way clear for {hurt}."
        )
        return
    strike(foe, foe.current_hp)
    c.events.append(
        f"A burning rift opens under {foe.name}. It falls, the ground closes, and nothing is left."
    )


def _into_the_flask(c: Casting, foe: Combatant) -> None:
    if saves(c, foe, "wisdom"):
        c.events.append(f"{foe.name} feels the pull of the flask, and holds on.")
        return
    write(c.caster, {**sheet_of(c.caster), FLASK: key_of(foe)})
    foe.current_hp, foe.defeated = 0, True
    c.events.append(
        f"{foe.name} stretches, screams, and is gone into the flask. The stopper turns by itself."
    )


def _choke(c: Casting) -> list[Combatant]:
    """Everyone who breathes saves, the thrower too, or can do nothing until they get their breath."""
    from dndllm26.game.combat import _add_condition, _hero_save, _save_total

    held = []
    for foe in standing_foes(c.everyone):
        if not fits(c.key, foe):
            continue
        if saves(c, foe, "constitution"):
            c.events.append(f"{foe.name} holds its breath.")
            continue
        hold(
            foe,
            "choking",
            lasts="save",
            dc=c.dc,
            ability="constitution",
            label=c.spell.name,
            by=c.caster.id,
        )
        held.append(foe)
    if held:
        c.events.append(
            f"{', '.join(foe.name for foe in held)}: sneezing, choking, and good for nothing else."
        )
    for friend in c.everyone:
        if (
            friend.side != "party"
            or friend.defeated
            or friend.current_hp <= 0
            or not friend.character_id
        ):
            continue
        if _save_total(*_hero_save(c.session, friend, "constitution", "poison"), None) >= c.dc:
            continue
        _add_condition(friend, "paralyzed")
        write(friend, {**sheet_of(friend), "paralyzed_dc": c.dc})
        c.events.append(f"{friend.name} breathes it in too, and can only sneeze.")
    return held


def _break_staff(c: Casting) -> None:
    """Retributive Strike: a flip of a coin between another plane and the middle of the blast."""
    with _sheet_in_step(c) as character:
        charges = charges_left(character, c.item) + 1
        lose(character, c.item)
    c.events.append(f"{c.caster.name} breaks the {c.item}. {charges} charges go off at once.")
    each = 6 if c.item == "staff of the magi" else 4
    c.dc = 17
    for foe in standing_foes(c.everyone):
        whole = each * charges
        hurt = harm(c, foe, whole // 2 if saves(c, foe, "dexterity") else whole)
        c.events.append(
            f"The blast hits {foe.name} for {hurt}" + (" and finishes it." if foe.defeated else ".")
        )
    if _roll(c, "1d2") == 1:
        _hurt_self(c, 16 * charges, "And there is nowhere to stand.")
        return
    plane = PLANES[_roll(c, f"1d{len(PLANES)}") - 1]
    state = _world(c)
    if state is not None:
        state.current_location = plane[0].upper() + plane[1:]
        c.session.add(state)
    c.events.append(f"It throws {c.caster.name} clear, out of the world altogether, into {plane}.")
    for foe in standing_foes(c.everyone):  # left behind, with nobody to fight
        hold(foe, "banished", by=None, label=c.spell.name)
    write(c.caster, {**sheet_of(c.caster), "elsewhere": True})


def _world(c: Casting) -> WorldState | None:
    return c.session.exec(
        select(WorldState).where(WorldState.campaign_id == c.encounter.campaign_id)
    ).first()


_NOTHING = (
    (40, 36, "Heavy rain falls for a minute, on this spot and nowhere else."),
    (64, 61, "Grass springs up all around, waist high and very green."),
    (68, 65, "Something nobody was looking at is no longer there."),
    (77, 73, "Leaves sprout from {foe}. They suit it."),
)


def _wonder(c: Casting, target: Combatant | None) -> None:
    """Wand of Wonder: 1d100, and live with it."""
    foes = standing_foes(c.everyone)
    foe = target if target is not None and target.side == "enemy" else (foes[0] if foes else None)
    fate = _roll(c, "1d100")
    for most, least, line in _NOTHING:
        if least <= fate <= most:
            c.events.append(line.format(foe=foe.name if foe else "a fence post"))
            return
    if fate <= 20:
        _as_spell(
            c,
            ("darkness", "faerie_fire", "fireball", "slow", "stinking_cloud")[
                (_roll(c, "1d10") - 1) // 2
            ],
            foe,
        )
    elif fate <= 25:
        add_state(c.caster, "reckless")
        c.events.append(f"{c.caster.name} stands open-mouthed, sure that something wonderful just happened. "
                        "Nothing did.")  # fmt: skip
    elif fate <= 30:
        _as_spell(c, "gust_of_wind", foe)
    elif fate <= 35:
        _hurt_self(c, _roll(c, "1d6"), "The wand thinks something unkind, loudly.")
    elif fate <= 45:
        _as_spell(
            c,
            "fog_cloud",
            foe,
            said="Six hundred butterflies, each the size of a plate, fill the air.",
        )
    elif fate <= 50:
        _as_spell(c, "lightning_bolt", foe)
    elif fate <= 55:
        grown = foe or c.caster
        add_state(grown, "enlarged")
        c.events.append(f"{grown.name} grows to twice the size: its blows deal 1d4 more.")
    elif fate <= 60:
        _stray_beast(c, foe)
    elif fate <= 72:
        add_state(c.caster, "shrunken")
        c.events.append(f"{c.caster.name} shrinks to half the size: weapon blows deal 1d4 less.")
    elif fate <= 82:
        _as_spell(c, "blinding_flare", foe, said="Coloured light bursts from the wand.")
    elif fate <= 87:
        _as_spell(c, "invisibility", c.caster)
    elif fate <= 92:
        _spray_gems(c, foes)
    elif fate <= 97:
        _as_spell(c, "polymorph", foe)
    else:
        _as_spell(c, "flesh_to_stone", foe)


def _as_spell(c: Casting, key: str, target: Combatant | None, said: str = "") -> None:
    """The wand casts it, and nobody has to concentrate on what the wand does."""
    if said:
        c.events.append(said)
    c.key, c.steadfast = key, True
    cast(c, target)
    c.key = "wonder"


def _stray_beast(c: Casting, foe: Combatant | None) -> None:
    """A rhinoceros, an elephant or a rat that is nobody's friend."""
    from dndllm26.game.catalog import ENEMIES

    which = _roll(c, "1d4")
    if which > 2:
        c.events.append("A rat appears, looks round, and leaves.")
        return
    beast = ENEMIES["rhinoceros" if which == 1 else "elephant"]
    hurt = _roll(c, str(beast["damage"]))
    name = str(beast["name"])
    if foe is None or _roll(c, "1d2") == 1:
        _hurt_self(
            c, hurt, f"A {name.lower()} appears, takes fright and charges the nearest person."
        )
        return
    through = harm(c, foe, hurt)
    c.events.append(
        f"A {name.lower()} appears, takes fright and runs over {foe.name} for {through}."
    )


def _spray_gems(c: Casting, foes: list[Combatant]) -> None:
    gems = 10 * _roll(c, "1d4")
    struck = foes[:3]
    for foe in struck:
        harm(c, foe, gems // max(1, len(struck)))
    if c.character is not None:
        from dndllm26.game.inventory import apply_inventory_changes

        c.character.inventory_json = json.dumps(
            apply_inventory_changes(
                json.loads(c.character.inventory_json or "[]"), [f"{gems} gp"], []
            )
        )
        c.session.add(c.character)
    whom = ", ".join(foe.name for foe in struck) or "the far wall"
    c.events.append(
        f"{gems} small gems fly out of the wand and rattle off {whom}. Swept up, they're worth {gems} gp."
    )


# --- What comes with using it -----------------------------------------------------------------


def aftermath(c: Casting) -> None:
    """One time in five, a horn of blasting bursts."""
    if c.key != "horn_blast" or _roll(c, "1d100") > 20:
        return
    with _sheet_in_step(c) as character:
        lose(character, c.item or "horn of blasting")
    _hurt_self(c, _roll(c, "10d6"), "The horn bursts.")


def drinks(c: Casting, foe: Combatant, dice: str) -> int:
    """Rod of Lordly Might, Drain Life: a Constitution save, or 4d6 more, half of it the bearer's."""
    if saves(c, foe, "constitution"):
        c.events.append(f"{foe.name} keeps its life to itself.")
        return 0
    amount = _roll(c, dice)
    from dndllm26.game.damage_types import temper

    through, _verdict = temper(key_of(foe), amount, types_of(c, foe))
    gained = min(through // 2, c.caster.max_hp - c.caster.current_hp)
    if gained > 0:
        c.caster.current_hp += gained
        c.events.append(f"{c.caster.name} drinks in {gained} HP.")
    return through


def thunderclap(c: Casting, foe: Combatant) -> None:
    """Hammer of Thunderbolts: everyone near where it lands saves too."""
    near = [one for one in standing_foes(c.everyone) if one is not foe and one.lane == foe.lane]
    dazed = [
        one for one in near[: c.spell.catches - 1]
        if not saves(c, one, "constitution") and take_hold(c, one)
    ]  # fmt: skip
    if dazed:
        c.events.append(f"The thunderclap stuns {', '.join(one.name for one in dazed)} too.")


__all__ = ["CREATURES", "after_the_fight", "aftermath", "call", "drinks", "thunderclap", "unleash"]
