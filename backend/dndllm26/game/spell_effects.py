"""Casting a spell in a fight, for the hero and for companions alike.

`cast` works out one spell from its line in spells.py: attack rolls, saves, damage, healing, wards
and the states it leaves behind. Spells that go on (a sphere of fire, guardian spirits, a cloud)
are kept on the caster under STANDING, so that later turns can strike with them again.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

from sqlmodel import Session

from dndllm26.db.models import Character, Combatant, Encounter
from dndllm26.game.bosses import _foe_save_roll, legendary_resistance
from dndllm26.game.damage_types import temper
from dndllm26.game.dice import RollResult, roll_formula
from dndllm26.game.edges import conditions_of, helpless_hit, roll_swing, swing_edges
from dndllm26.game.elixirs import TEMP_HP
from dndllm26.game.enchantments import dice_only
from dndllm26.game.monsters import immune_to, kind_of, resists, weak_to
from dndllm26.game.spell_states import (
    CASTERS,
    IMAGES,
    KEEN,
    OUTSIDERS,
    WORSENS,
    add_state,
    attack_shift,
    away,
    defense,
    drop_state,
    hold,
    holds,
    immune_to_state,
    key_of,
    sheet_of,
    strike,
    write,
)
from dndllm26.game.spells import HAND_SPELLS, SPELLS, Spell, cantrip_steps
from dndllm26.game.upcast import merge_dice

Roller = Callable[..., RollResult]
STANDING = "standing"
STUCK = frozenset(
    {"restrained", "paralyzed", "sleeping", "entranced", "drowsy", "stunned_long", "petrifying"}
)
# The most hit points a foe may have left for the words that need no save.
STUN_HP, KILL_HP = 150, 100
NO_REPEAT_UP = frozenset({"witch_bolt"})  # a higher slot only strengthens the first blow


@dataclass
class Casting:
    """One spell being cast: who by, with what numbers, and where the story is told."""

    session: Session
    encounter: Encounter
    caster: Combatant
    character: Character | None
    everyone: list[Combatant]
    key: str
    events: list[str]
    extra: int = 0  # slot levels above the spell's own
    dc: int = 10
    attack: int = 0
    mod: int = 0
    level: int = 1
    roll: Roller = roll_formula
    acted: set[int] = field(default_factory=set)  # foes who have had their turn this round
    again: bool = False
    steady: bool = False  # a foe up close doesn't spoil the aim
    slot: int = 0  # the level of the slot it cost, or 0 for one that cost none
    steadfast: bool = False  # it lasts without being concentrated on
    full: bool = False  # its dice show their highest
    shot: int | None = None  # what the player's own attack roll came to
    faces: list[int] = field(default_factory=list)  # the player's own damage dice
    new_kind: str = ""  # the element a Transmuted Spell has turned to
    sought: bool = False  # a Seeking Spell goes round once
    dealt: int = 0  # the damage that got through
    item: str = ""  # the magic item it is cast from
    own_dice: str = ""  # the weapon's own damage, for a sword that fights by itself
    shape: str = ""  # what somebody is to be turned into

    def d(self, dice: str, rolled: int | None = None) -> int:
        """The spell's own dice: the player's roll if there was one, or all at their highest."""
        from dndllm26.game.path_magic import highest, reroll_low

        if self.full:
            return highest(dice)
        if rolled is None:
            shown = self.roll(dice)
            rolled, self.faces = shown.total, list(shown.rolls)
        if "empowered" in conditions_of(self.caster) and self.faces:
            drop_state(self.caster, "empowered")
            rolled += reroll_low(self, dice, self.faces)
        from dndllm26.game.feat_acts import adept_ones, steady_hands

        if self.spell.does == "heal":
            rolled += steady_hands(self.character, dice, self.faces, self.roll)
        elif self.faces:
            rolled += adept_ones(self.caster, self.spell.types, self.faces)
        return rolled

    @property
    def spell(self) -> Spell:
        return SPELLS[self.key]


def fits(key: str, foe: Combatant) -> bool:
    """Whether the spell can work on this foe at all."""
    from dndllm26.game.combat import _PEOPLE

    only = SPELLS[key].only
    kind, name = kind_of(key_of(foe)), key_of(foe)
    if only == "people":
        return name in _PEOPLE
    if only == "living":
        return kind != "undead"
    if only == "beast":
        return kind == "beast"
    if only == "armed":
        return name in _PEOPLE or name in {"skeleton", "wight"} or kind in {"giant", "construct"}
    if only == "caster":
        return name in CASTERS
    if only == "breathes":
        return kind not in {"construct", "elemental", "ooze", "plant", "undead"}
    if only == "water":
        return name == "water_elemental"
    if only == "elemental":
        return kind == "elemental"
    if only == "outsider":
        return kind in OUTSIDERS
    return True


# --- Dice -------------------------------------------------------------------------------------


def _more(dice: str, extra: str, times: int) -> str:
    if not extra or times <= 0:
        return dice
    if dice.startswith("="):
        return f"={int(dice[1:]) + int(extra.lstrip('=')) * times}"
    if extra.startswith("="):
        return merge_dice(dice, extra[1:] if times == 1 else str(int(extra[1:]) * times))
    for _ in range(times):
        dice = merge_dice(dice, extra) if dice else extra
    return dice


def spell_dice(key: str, level: int, extra: int = 0, mod: int = 0, *, again: bool = False) -> str:
    """The dice a casting rolls, with the slot, the hero's level and their ability counted."""
    spell = SPELLS[key]
    dice = spell.again_dice if again else spell.dice
    if spell.level == 0 and spell.does != "smite" and key != "eldritch_blast" and dice:
        count, _d, rest = dice.partition("d")
        dice = f"{int(count or 1) * cantrip_steps(level)}d{rest}"
    if not (again and key in NO_REPEAT_UP):
        dice = _more(dice, spell.up, extra)
    if spell.mod and mod and dice and not dice.startswith("="):
        dice = merge_dice(dice, f"{mod:+d}".lstrip("+")) if mod > 0 else f"{dice}{mod:+d}"
    return dice


def ray_count(key: str, level: int, extra: int) -> int:
    spell = SPELLS[key]
    if key == "eldritch_blast":
        return cantrip_steps(level)
    return spell.rays + (spell.more * extra if spell.rays > 1 else 0)


def reach_count(key: str, extra: int) -> int:
    """How many the spell can take in."""
    spell = SPELLS[key]
    return spell.catches + spell.more * extra


def best_type(key: str, foe: Combatant, session: Session | None = None) -> tuple[str, ...]:
    """The element a caster would pick: what the foe is weak to, never what it shrugs off. They
    only know that of a foe they've studied; otherwise it's thunder, which few things resist."""
    spell = SPELLS[key]
    if not spell.choose:
        return spell.types
    name = key_of(foe)
    if not sheet_of(foe).get("studied"):
        return ("thunder",)
    weak = [kind for kind in spell.types if kind in weak_to(name)]
    fair = [kind for kind in spell.types if kind not in (*immune_to(name), *resists(name))]
    return ((weak or fair or list(spell.types))[0],)


def types_of(c: Casting, foe: Combatant) -> tuple[str, ...]:
    """What this casting deals to this foe, once the caster's path has had its say."""
    from dndllm26.game.path_magic import kinds

    return kinds(c, foe, best_type(c.key, foe))


def spell_line(key: str, level: int, extra: int = 0, mod: int = 0, *, again: bool = False) -> str:
    """The small print on a spell's button: dice, save, reach and whether it must be held."""
    spell = SPELLS[key]
    dice = spell_dice(key, level, extra, mod, again=again).lstrip("=")
    bits = [spell.text.rstrip(".")] if not again else []
    kinds = "any element" if spell.choose else " and ".join(spell.types)
    if dice:
        if spell.does == "heal":
            bits.append(f"{dice} HP")
        elif spell.does != "vigor":
            rays = ray_count(key, level, extra) if not again else 1
            bits.append(f"{f'{rays} × ' if rays > 1 else ''}{dice} {kinds} damage")
    if spell.save and spell.does != "word":
        saved = " for half" if spell.dice and spell.half and spell.does == "save" else ""
        bits.append(f"{spell.save.title()} save{saved}")
    if spell.does in {"save", "bolt"} and reach_count(key, extra) > 1:
        bits.append(f"up to {reach_count(key, extra)} foes")
    if spell.focus and not again:
        bits.append("concentration")
    if not spell.far:
        bits.append("up close")
    return " · ".join(bits)


# --- Who it reaches ---------------------------------------------------------------------------


def standing_foes(everyone: Sequence[Combatant]) -> list[Combatant]:
    return [
        item for item in everyone
        if item.side == "enemy" and not item.defeated and not away(item)
    ]  # fmt: skip


def _takes_in(c: Casting) -> int:
    """How many this casting can take in: a Twinned Spell one more, where a higher slot would."""
    twin = (
        c.spell.more
        if "twinned" in conditions_of(c.caster) and c.spell.rays == 1 and not c.again
        else 0
    )
    return reach_count(c.key, c.extra) + twin


def caught(c: Casting, target: Combatant | None) -> list[Combatant]:
    """The foes an area takes in: the one aimed at, then its neighbours. How many fit is the
    Dungeon Master's Guide's rule of thumb for fights without a grid."""
    foes = [foe for foe in standing_foes(c.everyone) if fits(c.key, foe)]
    if target is None:
        target = foes[0] if foes else None
    if target is None:
        return []
    if not c.spell.far and target.lane != "front":
        foes = [foe for foe in foes if foe.lane == target.lane or foe is target]
    near = sorted(
        (foe for foe in foes if foe is not target),
        key=lambda foe: (foe.lane != target.lane, foe.id or 0),
    )
    if not c.spell.far:
        near = [foe for foe in near if foe.lane == target.lane]
    return [target, *near][: 1 if c.again and c.spell.catches == 1 else _takes_in(c)]


def _shares(c: Casting) -> list[Combatant]:
    """Share Spells: a Beast Master's own wards fall on their beast too."""
    if c.level < 15 or sheet_of(c.caster).get("subclass") != "beast_master":
        return []
    return [
        item for item in c.everyone
        if sheet_of(item).get("beast") and sheet_of(item).get("of") == c.caster.id
        and item.current_hp > 0
    ]  # fmt: skip


def _friends(c: Casting, target: Combatant | None) -> list[Combatant]:
    party = [item for item in c.everyone if item.side == "party" and not item.defeated]
    if c.spell.who == "self":
        return [c.caster, *_shares(c)]
    if c.spell.who == "ally":
        first = target if target is not None and target.side == "party" else c.caster
        if c.key == "warding_bond" and first is c.caster:  # it takes two
            first = next((item for item in party if item is not c.caster), c.caster)
        rest = [item for item in party if item is not first]
        return [first, *rest][: _takes_in(c) if c.spell.more else 1]
    ordered = sorted(party, key=lambda item: item is not c.caster)
    return ordered[: _takes_in(c)]


# --- Harm and holds ---------------------------------------------------------------------------


def harm(c: Casting, foe: Combatant, amount: int, *, critical: bool = False) -> int:
    """Damage from the spell after the foe's defences. Returns what got through."""
    from dndllm26.game.combat import _add_condition, ignores_resistance, undead_fortitude

    types = types_of(c, foe)
    if amount and "fire" in types and "oiled" in conditions_of(foe):
        from dndllm26.game.flasks import OIL_BURNS

        drop_state(foe, "oiled")
        amount += OIL_BURNS
        c.events.append(f"The oil on {foe.name} goes up in flames ({OIL_BURNS} more).")
    through, verdict = temper(key_of(foe), amount, types)
    if verdict == "resists" and ignores_resistance(c.caster, c.key, types):
        through, verdict = amount, ""
    if verdict in {"immune", "vulnerable", "resists"}:
        from dndllm26.game.damage_types import temper_line

        c.events.append(temper_line(foe.name, types, verdict, key_of(foe)))
    strike(foe, through)
    c.dealt += through
    if foe.defeated and "radiant" not in types and undead_fortitude(
        foe, through, critical=critical
    ):  # fmt: skip
        foe.current_hp, foe.defeated = 1, False
        c.events.append(f"{foe.name} should be down, but staggers on.")
    if not foe.defeated and through:
        if {"fire", "acid"} & set(types):  # a troll can't knit a burned wound
            _add_condition(foe, "burned")
    return through


def saves(c: Casting, foe: Combatant, ability: str) -> bool:
    rolled = _foe_save_roll(foe, None, ability)
    withered = ability in {"strength", "constitution"} and "withered" in conditions_of(foe)
    if _off_balance(c, foe) or withered:
        rolled = min(rolled, _foe_save_roll(foe, None, ability))
    return rolled >= c.dc or legendary_resistance(foe, c.events)


def _off_balance(c: Casting, foe: Combatant) -> bool:
    """A foe that saves with disadvantage: struck by an Eldritch Knight, facing an Elder Champion,
    cast at by an Arcane Trickster it can't see, or rattled by a caster's path."""
    from dndllm26.game.path_magic import rattles

    mine = conditions_of(c.caster)
    if rattles(c, foe):
        return True
    if "unguarded" in conditions_of(foe):
        by = (holds(foe).get("unguarded") or {}).get("by")
        if by in {None, c.caster.id}:
            drop_state(foe, "unguarded")
            return True
    sneaky = sheet_of(c.caster).get("subclass") == "arcane_trickster" and c.level >= 9
    return ("elder" in mine and foe.lane == "front") or (
        sneaky and bool({"hidden", "invisible", "unseen"} & mine)
    )


def take_hold(c: Casting, foe: Combatant, state: str = "") -> bool:
    """Lay the spell's state on a foe. False when it can't take."""
    spell = c.spell
    state = state or spell.state
    if not state or foe.defeated:
        return False
    if immune_to_state(foe, state):
        c.events.append(f"{foe.name} isn't touched by {spell.name}.")
        return False
    if state == "driven":
        if foe.lane == "front":
            foe.lane = "back"
            c.events.append(f"{foe.name} is driven to the back lane.")
        return True
    if state == "pulled":
        if foe.lane != "front":
            foe.lane = "front"
            c.events.append(f"{foe.name} is dragged into the front lane.")
        return True
    if state in {"laughing", "commanded"}:
        add_state(foe, "prone")
    facts: dict[str, object] = {"label": spell.name, "by": c.caster.id}
    if spell.lasts:
        facts |= {"lasts": spell.lasts, "dc": c.dc, "ability": spell.save or "constitution"}
    if spell.prick:
        facts["prick"] = _more(spell.prick, spell.up if c.key == "acid_arrow" else "", c.extra)
        if c.key == "searing_smite":
            facts["prick"] = _more(spell.prick, spell.up, c.extra)
    if c.key == "conjure_elemental":
        facts["prick"] = _more(spell.prick, spell.up, c.extra)
        facts["types"] = list(types_of(c, foe))
    if (foe.id or 0) in c.acted:
        facts["fresh"] = True
    hold(foe, state, **facts)
    return True


def _listed(parts: Sequence[str]) -> str:
    return parts[0] if len(parts) == 1 else f"{', '.join(parts[:-1])} and {parts[-1]}"


def _names(foes: Sequence[Combatant]) -> str:
    return _listed([foe.name for foe in foes])


# Names that read as many things: "Burning Hands hit", not "hits".
MANY = frozenset({"burning_hands", "arms_of_hadar", "spirit_guardians", "black_tentacles",
                  "conjure_animals", "conjure_woodland_beings"})  # fmt: skip


def _tell_harm(c: Casting, hurt: Sequence[tuple[Combatant, int, bool]]) -> None:
    """'Vex's Fireball hits Ogre for 28 and Orc for 14 (half) fire damage. Orc falls.'"""
    clear = [foe for foe, amount, _half in hurt if amount <= 0]
    struck = [(foe, amount, half) for foe, amount, half in hurt if amount > 0]
    if struck:
        kinds = " and ".join(types_of(c, struck[0][0]))
        parts = [
            f"{foe.name} for {amount}{' (half)' if half else ''}" for foe, amount, half in struck
        ]
        fallen = [foe for foe, _amount, _half in struck if foe.defeated]
        c.events.append(
            f"{c.caster.name}'s {c.spell.name} {'hit' if c.key in MANY else 'hits'} "
            f"{_listed(parts)} {kinds} damage."
            + (f" {_names(fallen)} fall{'s' if len(fallen) == 1 else ''}." if fallen else "")
        )
    if clear:
        c.events.append(
            f"{_names(clear)} get{'s' if len(clear) == 1 else ''} clear of "
            f"{c.caster.name}'s {c.spell.name}."
        )


STATE_LINES = {
    "restrained": "held fast", "blinded": "blinded", "baned": "shaken by the bane",
    "prone": "thrown to the ground", "sleeping": "fast asleep",
    "entranced": "lost in the colours", "drowsy": "sagging with sleep",
    "paralyzed": "frozen in place", "frightened": "frightened", "fleeing": "running in terror",
    "maddened": "mad-eyed, and turning on friends", "swayed": "listening, weapons lowered",
    "sheep": "bleating: on four hooves and covered in wool", "banished": "gone from this world",
    "enclosed": "shut in a shimmering sphere", "confused": "confused",
    "sluggish": "slowed to a crawl", "exposed": "outlined in light", "laughing":
    "helpless with laughter", "commanded": "grovelling", "retching": "retching",
    "poisoned": "poisoned", "stunned_long": "stunned", "stunned": "stunned",
    "weakened": "weakened", "cursed": "cursed", "dancing": "dancing", "petrifying":
    "stiffening to stone", "phantom": "clawing at something that isn't there",
    "nightmare": "face to face with its worst fear", "challenged": "bound to the duel",
    "muddled": "muddled", "silenced": "silenced", "scalded": "scalded", "searing": "on fire",
    "corroding": "dripping with acid", "deafened": "deafened", "withered": "withered",
}  # fmt: skip


def _tell_states(c: Casting, held: Sequence[Combatant]) -> None:
    told = STATE_LINES.get(c.spell.state)
    if held and told:
        c.events.append(f"{_names(held)} {'is' if len(held) == 1 else 'are'} {told}.")


# --- The kinds of spell -----------------------------------------------------------------------


def _attack(
    c: Casting, target: Combatant, landed: bool | None, natural: int
) -> tuple[list[Combatant], int]:
    """Spell attacks, ray by ray. The first roll may be the player's own. Returns who was held
    and how much damage got through."""
    from dndllm26.game.path_magic import potent, rescued
    from dndllm26.game.path_magic import struck as struck_by

    spell, held, dealt = c.spell, [], 0
    rays = 1 if c.again else ray_count(c.key, c.level, c.extra)
    dice = c.own_dice or spell_dice(c.key, c.level, c.extra, c.mod, again=c.again)
    if c.key == "eldritch_blast" and c.mod > 0 and _agonizes(c):
        dice = merge_dice(dice, str(c.mod))  # Agonizing Blast
    struck: set[int] = set()
    melee = not spell.far or c.key in HAND_SPELLS
    for ray in range(rays):
        if target.defeated or (c.key == "steel_wind_strike" and target.id in struck):
            left = [
                foe for foe in standing_foes(c.everyone)
                if c.key != "steel_wind_strike" or foe.id not in struck
            ]  # fmt: skip
            if not left:
                break
            target = left[0]
        struck.add(target.id or 0)
        if ray or landed is None:
            good, bad = swing_edges(
                c.caster, target, c.everyone, melee=melee, ranged=not melee and not c.steady
            )
            if "innate_sorcery" in conditions_of(c.caster):
                good.append("Innate Sorcery")
            shot = roll_swing(c.attack + attack_shift(c.caster, target, c.roll), good, bad,
                              roll=c.roll)  # fmt: skip
            natural, total = shot.rolls[0], shot.total
            hit = natural == 20 or (natural != 1 and total >= defense(target, target.armor_class))
        else:
            hit, total = landed, c.shot if c.shot is not None else defense(target, 0)
        if not hit:
            hit = rescued(c, target, total, defense(target, target.armor_class), natural)
        drop_state(target, "lit")
        if not hit:
            if potent(c):
                through = harm(c, target, max(1, c.d(dice) // 2))
                c.events.append(
                    f"{c.caster.name}'s {spell.name} only grazes {target.name} for {through}"
                    + (", and it falls." if target.defeated else ".")
                )
            elif c.key == "acid_arrow":
                through = harm(c, target, max(1, c.roll(dice).total // 2))
                c.events.append(
                    f"The arrow bursts wide of {target.name}, but splashes it for {through}."
                )
            elif rays > 1:
                c.events.append(f"A {_ray_word(c.key)} misses {target.name}.")
            else:
                c.events.append(f"{c.caster.name}'s {spell.name} misses {target.name}.")
            continue
        if not dice:  # iron bands: they only have to reach
            if take_hold(c, target):
                held.append(target)
                _tell_states(c, [target])
            continue
        critical = natural == 20 or helpless_hit(target, melee=melee)
        amount = c.d(dice)
        if critical:
            amount += c.d(dice_only(dice))
            c.events.append("Critical hit!")
        amount += _path_bonus(c, target) if not ray else 0
        amount += marked_bonus(c.caster, target, c.roll)
        through = harm(c, target, max(1, amount), critical=critical)
        dealt += through
        c.events.append(
            f"{c.caster.name} hits {target.name} with {spell.name} for {through} damage"
            + (", and drops it." if target.defeated else ".")
        )
        if not target.defeated:
            struck_by(c, target)
        if target.defeated:
            dark_blessing(c.caster, c.character, c.events)
        elif spell.state and not c.again and take_hold(c, target):
            held.append(target)
    return held, dealt


def _agonizes(c: Casting) -> bool:
    from dndllm26.game.path_choices import picked

    return c.character is not None and picked(c.character, "agonizing_blast")


def dark_blessing(caster: Combatant, character: Character | None, events: list[str]) -> None:
    """Dark One's Blessing: a fiend's warlock draws strength from a foe they fell."""
    from dndllm26.game.scores import modifier
    from dndllm26.game.subclasses import subclass_of

    if subclass_of(caster.resources_json) != "fiend" or character is None:
        return
    pool = give_vigor(caster, max(1, modifier(character, "charisma") + character.level))
    events.append(f"Dark One's Blessing: {caster.name} has {pool} temporary HP.")


def _ray_word(key: str) -> str:
    return {"eldritch_blast": "beam", "scorching_ray": "ray"}.get(key, "blow")


def _path_bonus(c: Casting, target: Combatant | None) -> int:
    """What the caster's path adds to a spell's damage, once a casting."""
    from dndllm26.game.path_magic import more_damage

    return more_damage(c, types_of(c, target) if target is not None else c.spell.types)


def marked_bonus(caster: Combatant, target: Combatant, roll: Roller = roll_formula) -> int:
    """Hex and Hunter's Mark: a die more each time the one who laid it hits."""
    if "marked" not in conditions_of(target):
        return 0
    by = (holds(target).get("marked") or {}).get("by")
    die = "1d10" if "foe_slayer" in sheet_of(caster).get("traits", ()) else "1d6"
    return roll(die).total if by in {None, caster.id} else 0


def _save_spell(c: Casting, target: Combatant | None, total: int | None) -> list[Combatant]:
    """Foes save, or suffer. Returns those the spell took hold of."""
    from dndllm26.game.path_magic import potent

    spell = c.spell
    if spell.field == "hound":
        c.events.append(f"An unseen hound takes its place at {c.caster.name}'s side.")
        return []
    foes = caught(c, target)
    dice = spell_dice(c.key, c.level, c.extra, c.mod, again=c.again)
    if c.key == "toll_the_dead" and foes and foes[0].current_hp < foes[0].max_hp:
        dice, total = dice.replace("d8", "d12"), None
    damage = 0
    if dice:
        damage = max(1, c.d(dice, total) + _path_bonus(c, foes[0] if foes else None))
    elif not c.again:
        c.events.append(f"{c.caster.name} casts {spell.name}.")
    failed: list[Combatant] = []
    hurt: list[tuple[Combatant, int, bool]] = []
    half = spell.half or potent(c)
    for foe in foes:
        made = bool(spell.save) and saves(c, foe, spell.save)
        if not made:
            failed.append(foe)
        dealt = 0 if made and not half else damage // 2 if made else damage
        if not dice:
            if made:
                c.events.append(f"{foe.name} shakes off {spell.name}.")
            continue
        hurt.append((foe, harm(c, foe, dealt) if dealt else 0, made and half))
    _tell_harm(c, hurt)
    if not spell.state or (c.again and c.key not in {"eyebite", "sunbeam", "gust_of_wind"}):
        return failed if not spell.state else []
    held = [foe for foe in failed if not foe.defeated and take_hold(c, foe)]
    _tell_states(c, held)
    return held


def _bolt(c: Casting, target: Combatant | None, total: int | None) -> list[Combatant]:
    """Damage with no roll to hit and no save."""
    foes = caught(c, target)
    dice = spell_dice(c.key, c.level, c.extra, c.mod, again=c.again)
    damage = max(1, c.d(dice, total) + _path_bonus(c, foes[0] if foes else None))
    _tell_harm(c, [(foe, harm(c, foe, damage), False) for foe in foes])
    if c.spell.state:
        return [foe for foe in foes if not foe.defeated and take_hold(c, foe)]
    return []


def _heal(c: Casting, target: Combatant | None, total: int | None) -> None:
    from dndllm26.game.path_magic import highest
    from dndllm26.game.subclasses import heal_bonus, subclass_of

    spell = c.spell
    dice = spell_dice(c.key, c.level, c.extra, c.mod, again=c.again)
    more = heal_bonus(subclass_of(c.caster.resources_json), c.key, int(spell.level) + c.extra)
    amount = c.d(dice, total) + more
    pool = amount if c.key == "mass_heal" else None
    if spell.who == "party":
        party = [item for item in c.everyone if item.side == "party" and not item.defeated]
        hurt = sorted(party, key=lambda item: item.current_hp / max(1, item.max_hp))
        patients = hurt[: reach_count(c.key, 0)]
    else:
        patients = [target if target is not None and target.side == "party" else c.caster]
    for patient in patients:
        give = min(pool, patient.max_hp - patient.current_hp) if pool is not None else amount
        if pool is None and "hopeful" in conditions_of(patient):
            give = highest(dice) + more  # Beacon of Hope
        healed = min(patient.max_hp - patient.current_hp, max(0, give))
        if pool is not None:
            pool -= healed
        if healed <= 0 and len(patients) > 1:
            continue
        patient.current_hp += healed
        patient.death_successes = patient.death_failures = 0
        if healed > 0 and patient.character_id:
            from dndllm26.game.feat_acts import fortified

            healed += fortified(patient, c.session.get(Character, patient.character_id))
        c.events.append(
            f"{patient.name} is already whole ({spell.name})."
            if healed <= 0
            else f"{c.caster.name} recovers {healed} HP ({spell.name})."
            if patient is c.caster
            else f"{c.caster.name} restores {healed} HP to {patient.name} ({spell.name})."
        )
    if c.key == "heal":
        _mend(patients[0])


def _mend(patient: Combatant) -> list[str]:
    """End what Lesser Restoration can end."""
    ended = [
        state for state in ("poisoned", "blinded", "paralyzed", "deafened")
        if state in conditions_of(patient)
    ]  # fmt: skip
    for state in ended:
        drop_state(patient, state)
    return ended


def give_vigor(item: Combatant, amount: int) -> int:
    """Temporary hit points don't add up: the bigger pool counts."""
    sheet = sheet_of(item)
    pool = max(int(sheet.get(TEMP_HP, 0) or 0), amount)
    sheet[TEMP_HP] = pool
    write(item, sheet)
    return pool


DANCES = 4  # attacks a dancing sword makes before it comes back to the hand
LENT = "lent_hp"  # what Aid or a feast has added to a hero's maximum until a long rest


def _lend(c: Casting, friend: Combatant, amount: int) -> None:
    """Aid raises the most HP a friend can have, and their HP with it."""
    friend.max_hp += amount
    friend.current_hp += amount
    friend.defeated = False
    sheet = sheet_of(friend)
    character = c.session.get(Character, friend.character_id) if friend.character_id else None
    if character is not None:
        character.max_hp += amount
        sheet[LENT] = int(sheet.get(LENT, 0) or 0) + amount
        c.session.add(character)
    write(friend, sheet)


def _vigor(c: Casting, target: Combatant | None) -> None:
    amount = c.roll(spell_dice(c.key, c.level, c.extra, 0)).total
    if c.key == "aid":
        friends = _friends(c, target)
        for friend in friends:
            _lend(c, friend, amount)
        c.events.append(f"{_names(friends)} ha{'s' if len(friends) == 1 else 've'} {amount} more "
                        "HP until a long rest (Aid).")  # fmt: skip
        return
    if c.key == "false_life" and "fiendish_vigor" in sheet_of(c.caster).get("traits", ()):
        amount = max(amount, 12)
    friends = _friends(c, target)
    for friend in friends:
        give_vigor(friend, amount)
    if c.spell.state == "frost_armor":
        hold(c.caster, "frost_armor", amount=5 * (1 + c.extra), label=c.spell.name)
    c.events.append(f"{_names(friends)} gain{'s' if len(friends) == 1 else ''} {amount} temporary "
                    f"HP ({c.spell.name}).")  # fmt: skip


def _ward(c: Casting, target: Combatant | None) -> list[Combatant]:
    """A state laid with no roll: on friends, or a mark on a foe."""
    spell = c.spell
    if spell.state == "polymorphed":
        from dndllm26.game.borrowed import lend

        return lend(c, target)
    if spell.who == "enemy":
        if target is None:
            return []
        if c.key == "maze":
            take_hold(c, target)
            _tell_states(c, [target])
        else:
            hold(target, spell.state, by=c.caster.id, label=spell.name)
            c.events.append(f"{c.caster.name} lays {spell.name} on {target.name}.")
            if c.key == "hunters_mark" and sheet_of(c.caster).get("subclass") == "hunter":
                _hunters_lore(c, target)
        return [target]
    friends = _friends(c, target)
    if spell.state == "defending" and "defending" in conditions_of(c.caster):
        drop_state(c.caster, "defending")
        c.events.append(f"{c.caster.name} turns the sword back to the attack.")
        return []
    for friend in friends:
        add_state(friend, spell.state)
        sheet = sheet_of(friend)
        if spell.state == "keen":
            slot = spell.level + c.extra
            steps = (
                (slot >= 3) + (slot >= 6) if c.key == "magic_weapon" else (slot >= 5) + (slot >= 7)
            )
            sheet[KEEN] = {
                "bonus": 1 + steps,
                "die": f"{1 + steps}d4" if c.key == "elemental_weapon" else "",
            }
            if c.key in BLADES_OF_FIRE:
                sheet[KEEN] = {"bonus": 0, "die": BLADES_OF_FIRE[c.key]}
        if spell.state == "mirrored":
            sheet[IMAGES] = 3
        write(friend, sheet)
        if spell.state == "heroic":
            hold(friend, "heroic", amount=max(1, c.mod), label=spell.name)
            give_vigor(friend, max(1, c.mod))
        if spell.state == "elementals":
            hold(friend, "elementals", dice=f"{2 + c.extra}d8", label=spell.name, by=c.caster.id)
        if spell.state == "bonded":
            hold(friend, "bonded", label=spell.name, by=c.caster.id)
        if spell.state == "antivenom" and "poisoned" in conditions_of(friend):
            drop_state(friend, "poisoned")
            c.events.append(f"The poison leaves {friend.name}.")
        if spell.state == "shillelagh" and c.character is not None:
            from dndllm26.game.staff_magic import staff_numbers

            friend.attack_bonus, friend.damage_formula = staff_numbers(c.character)
    c.events.append(
        f"{c.caster.name} casts {spell.name}"
        + ("" if friends == [c.caster] else f" on {_names(friends)}")
        + "."
    )
    return friends


def _hunters_lore(c: Casting, foe: Combatant) -> None:
    """A Hunter knows what the foe under their mark is made of."""
    from dndllm26.game.combat import foe_notes

    sheet = sheet_of(foe)
    if sheet.get("studied"):
        return
    sheet["studied"] = True
    write(foe, sheet)
    c.events.append(f"{c.caster.name} reads it like a trail (Hunter's Lore): {foe_notes(foe)}")


BLADES_OF_FIRE = {"burning_blade": "1d6", "rod_blade": "2d6"}
# What a foe's spell can leave on a hero, and Dispel Magic takes away again.
FROM_A_SPELL = ("charmed", "frightened", "paralyzed", "restrained", "blinded", "deafened", "stunned",
                "slowed", "sluggish", "cursed", "confused", "silenced", "terrified")  # fmt: skip


def _word(c: Casting, target: Combatant | None, total: int | None) -> list[Combatant]:
    """Spells with a rule of their own."""
    caster, events = c.caster, c.events
    if c.key == "misty_step":
        caster.lane = "back" if caster.lane == "front" else "front"
        drop_state(caster, "restrained")
        events.append(
            f"{caster.name} vanishes in silver mist and steps out in the {caster.lane} lane."
        )
    elif c.key == "lesser_restoration":
        patient = target if target is not None and target.side == "party" else caster
        ended = _mend(patient)
        events.append(
            f"{caster.name} lays a hand on {patient.name}: no longer {' or '.join(ended)}."
            if ended
            else f"{patient.name} has nothing for {c.spell.name} to mend."
        )
    elif c.key == "dispel_magic":
        patient = target if target is not None and target.side == "party" else caster
        ended = [state for state in FROM_A_SPELL if state in conditions_of(patient)]
        for state in ended:
            drop_state(patient, state)
        events.append(
            f"{caster.name} breaks the magic on {patient.name}: no longer {_listed(ended)}."
            if ended
            else f"There is no foe's magic on {patient.name} to break."
        )
    elif c.key == "spare_the_dying":
        patient = target if target is not None and target.side == "party" else caster
        if patient.current_hp > 0:
            events.append(f"{patient.name} isn't dying.")
        else:
            patient.death_successes, patient.death_failures = 3, 0
            events.append(f"{caster.name} touches {patient.name}, who is stable now.")
    elif c.key == "power_word_heal":
        patient = target if target is not None and target.side == "party" else caster
        patient.current_hp = patient.max_hp
        patient.death_successes = patient.death_failures = 0
        for state in ("frightened", "paralyzed", "poisoned", "stunned", "prone"):
            drop_state(patient, state)
        events.append(f"{caster.name} speaks a word, and {patient.name} is whole again.")
    elif c.key == "power_word_kill" and target is not None:
        if target.current_hp <= KILL_HP:
            strike(target, target.current_hp)
            events.append(f"{caster.name} speaks a word, and {target.name} falls dead.")
        else:
            hurt = harm(c, target, total if total is not None else c.roll(c.spell.dice).total)
            events.append(f"{target.name} reels under the word for {hurt} damage.")
    elif c.key == "power_word_stun" and target is not None:
        if target.current_hp > STUN_HP:
            events.append(f"{target.name} is too strong for the word.")
            return []
        hold(target, "stunned_long", lasts="save", dc=c.dc, ability="constitution",
             label=c.spell.name, by=caster.id)  # fmt: skip
        events.append(f"{caster.name} speaks a word, and {target.name} stands stunned.")
    elif c.key == "divine_word":
        _divine_word(c)
    return []


def _divine_word(c: Casting) -> None:
    c.events.append(f"{c.caster.name} utters a word the world remembers.")
    for foe in standing_foes(c.everyone):
        if saves(c, foe, "charisma"):
            continue
        if foe.current_hp <= 20:
            strike(foe, foe.current_hp)
            c.events.append(f"{foe.name} falls dead.")
        elif foe.current_hp <= 40 or kind_of(key_of(foe)) in OUTSIDERS:
            if kind_of(key_of(foe)) in OUTSIDERS:
                hold(foe, "banished", by=c.caster.id, label=c.spell.name)
                c.events.append(f"{foe.name} is thrown back where it came from.")
            elif foe.current_hp <= 30:
                hold(foe, "stunned_long", lasts="save", dc=c.dc, ability="charisma",
                     label=c.spell.name)  # fmt: skip
                c.events.append(f"{foe.name} is stunned.")
            else:
                hold(foe, "blinded", label=c.spell.name)
                c.events.append(f"{foe.name} is struck blind.")


# --- The whole casting ------------------------------------------------------------------------


def cast(
    c: Casting,
    target: Combatant | None,
    *,
    landed: bool | None = None,
    natural: int = 0,
    total: int | None = None,
) -> None:
    """Cast the spell. The hero's own roll comes in as `landed` and `natural` (an attack) or as
    `total` (damage or healing dice); left out, the dice are rolled here."""
    from dndllm26.game.combat import _end_concentration, begin_concentration

    from dndllm26.game.path_magic import after_cast, at_full

    spell = c.spell
    lasts_alone = c.steadfast or not spell.focus
    c.full = at_full(c)
    if not lasts_alone and not c.again:
        _end_concentration(
            c.caster, c.everyone, c.events, "{spell} ends as {name} turns to a new spell."
        )
    held: list[Combatant] = []
    dealt = 0
    if spell.does == "attack" and c.again and c.key == "witch_bolt" and target is not None:
        dealt = harm(c, target, c.roll(spell.again_dice).total)
        c.events.append(f"Lightning crackles between {c.caster.name} and {target.name}: {dealt}.")
    elif spell.does == "attack" and target is not None:
        held, dealt = _attack(c, target, landed, natural)
        if c.key == "ice_knife":
            _burst(c, target)
        if c.key == "vampiric_touch" and dealt:
            healed = min(dealt // 2, c.caster.max_hp - c.caster.current_hp)
            c.caster.current_hp += healed
            if healed:
                c.events.append(f"{c.caster.name} drinks in {healed} HP.")
    elif spell.does == "save":
        held = _save_spell(c, target, total)
    elif spell.does == "bolt":
        held = _bolt(c, target, total)
    elif spell.does == "heal":
        _heal(c, target, total)
    elif spell.does == "vigor":
        _vigor(c, target)
    elif spell.does == "ward":
        held = _ward(c, target)
    elif spell.does == "word":
        held = _word(c, target, total)
    elif spell.does == "summon" and spell.power:
        from dndllm26.game.relics import call

        held = call(c)
    elif spell.does == "summon" and c.character is not None:
        from dndllm26.game.servants import summon

        ally = summon(c.session, c.caster, c.character, c.key, spell.level + c.extra)
        c.events.append(f"{c.caster.name} calls, and {ally.name} fights at their side.")
        held = [ally]
    elif spell.does == "power":
        from dndllm26.game.relics import unleash

        held = unleash(c, target)
    if c.key == "conjure_celestial" and not c.again:
        _lights_up(c)
    if spell.power:
        from dndllm26.game.relics import aftermath

        aftermath(c)
    if c.again:
        for item in c.everyone:
            c.session.add(item)
        return
    _keep_going(c, target, landed)
    if not lasts_alone and (held or spell.again or spell.field):
        begin_concentration(
            c.caster, spell.name, spell.state, held, c.everyone, c.events, spell=c.key
        )
    if spell.state != "sanctuary":
        drop_ward(c.caster, spell)
    after_cast(c, target)
    for item in c.everyone:
        c.session.add(item)


def _lights_up(c: Casting) -> None:
    """Conjure Celestial's healing light finds the friend who needs it most."""
    party = [item for item in c.everyone if item.side == "party" and not item.defeated]
    patient = min(party, key=lambda item: item.current_hp / max(1, item.max_hp), default=None)
    if patient is None or patient.current_hp >= patient.max_hp:
        return
    dice = _more("4d12", "1d12", c.extra)
    healed = min(patient.max_hp - patient.current_hp, c.roll(dice).total + max(0, c.mod))
    patient.current_hp += healed
    patient.death_successes = patient.death_failures = 0
    c.events.append(f"The light gives {patient.name} {healed} HP back.")


def drop_ward(caster: Combatant, spell: Spell | None) -> None:
    """Sanctuary and Invisibility end when whoever wears them attacks or casts at a foe."""
    if spell is None or spell.does in {"attack", "save", "bolt", "smite"} or spell.who == "enemy":
        for state in ("sanctuary", "invisible", "vanished"):
            if state in conditions_of(caster):
                drop_state(caster, state)


def _burst(c: Casting, target: Combatant) -> None:
    """Ice Knife's shard explodes, hit or miss."""
    dice = _more("2d6", "1d6", c.extra)
    cold = c.roll(dice).total
    foes = [target, *(foe for foe in standing_foes(c.everyone)
                      if foe is not target and foe.lane == target.lane)][:2]  # fmt: skip
    parts = []
    for foe in foes:
        if foe.defeated:
            continue
        if saves(c, foe, "dexterity"):
            parts.append(f"{foe.name} ducks")
            continue
        through, _verdict = temper(key_of(foe), cold, ("cold",))
        strike(foe, through)
        parts.append(f"{foe.name} {through}" + (" and falls" if foe.defeated else ""))
    if parts:
        c.events.append(f"The shard bursts ({cold} cold): {', '.join(parts)}.")


def _keep_going(c: Casting, target: Combatant | None, landed: bool | None) -> None:
    """Remember a spell that strikes again on later turns."""
    spell = c.spell
    if not (spell.again or spell.field or c.key in {"hex", "hunters_mark"}):
        return
    if c.key == "witch_bolt" and (target is None or target.defeated or landed is False):
        return
    if spell.power and not spell.again:
        return
    sheet = sheet_of(c.caster)
    zone = [foe.id for foe in caught(c, target)] if spell.field else []
    sheet.setdefault(STANDING, {})[c.key] = {
        "dc": c.dc, "attack": c.attack, "mod": c.mod, "extra": c.extra, "level": c.level,
        "foes": zone or ([target.id] if target is not None else []),
        **({"dice": c.own_dice, "left": DANCES - 1} if c.own_dice else {}),
    }  # fmt: skip
    write(c.caster, sheet)


def standing_spells(caster: Combatant) -> dict[str, dict]:
    return dict(sheet_of(caster).get(STANDING, {}))


def end_standing(caster: Combatant, key: str) -> None:
    sheet = sheet_of(caster)
    if key in sheet.get(STANDING, {}):
        sheet[STANDING].pop(key)
        if not sheet[STANDING]:
            sheet.pop(STANDING)
        write(caster, sheet)


def again_target(caster: Combatant, key: str, everyone: Sequence[Combatant]) -> list[int] | None:
    """Foes a standing spell can strike this turn: None for any, [] for none at all."""
    foes = standing_foes(everyone)
    if key in {"witch_bolt", "heat_metal"}:  # bound to the one it began on
        bound = standing_spells(caster).get(key, {}).get("foes", [])
        return [foe.id or 0 for foe in foes if foe.id in bound]
    if key in {"hex", "hunters_mark"}:
        marked = any(
            "marked" in conditions_of(foe)
            and (holds(foe).get("marked") or {}).get("by") == caster.id
            for foe in foes
        )
        return [] if marked or not foes else None
    return None if foes or SPELLS[key].does == "heal" else []


def strike_again(
    c: Casting,
    target: Combatant | None,
    *,
    landed: bool | None = None,
    natural: int = 0,
    total: int | None = None,
) -> None:
    """Use a standing spell again: no slot."""
    c.again = True
    if c.key in {"hex", "hunters_mark"} and target is not None:
        hold(target, "marked", by=c.caster.id, label=c.spell.name)
        sheet = sheet_of(c.caster)
        if held := sheet.get("concentrating"):
            held["targets"] = [target.id]
            write(c.caster, sheet)
        c.events.append(f"{c.caster.name} moves {c.spell.name} to {target.name}.")
        return
    cast(c, target, landed=landed, natural=natural, total=total)
    if c.key == "dancing_blade":
        _dances_on(c)


def _dances_on(c: Casting) -> None:
    """After its fourth attack a dancing sword flies back to the hand."""
    sheet = sheet_of(c.caster)
    facts = sheet.get(STANDING, {}).get(c.key)
    if not facts:
        return
    facts["left"] = int(facts.get("left", 1)) - 1
    write(c.caster, sheet)
    if facts["left"] <= 0:
        end_standing(c.caster, c.key)
        c.events.append(f"The sword has danced enough, and slaps back into {c.caster.name}'s hand.")


# Storm of Vengeance, turn by turn: the dice, what they are, and who gets off with half.
STORM = (("4d6", "acid", ""), ("10d6", "lightning", "dexterity"), ("2d6", "bludgeoning", ""),
         ("1d6", "cold", ""))  # fmt: skip


def _storm(c: Casting, foe: Combatant) -> bool:
    """What the storm brings this turn. True if the foe falls."""
    sheet = sheet_of(foe)
    turn = int(sheet.get("in_the_storm", 0))
    write(foe, {**sheet, "in_the_storm": turn + 1})
    dice, kind, save = STORM[min(turn, len(STORM) - 1)]
    amount = c.roll(dice).total
    if save and saves(c, foe, save):
        amount //= 2
    through, _verdict = temper(key_of(foe), amount, (kind,))
    strike(foe, through)
    what = {"acid": "Acid rain burns", "lightning": "Lightning strikes",
            "bludgeoning": "Hail batters", "cold": "Freezing wind bites"}[kind]  # fmt: skip
    c.events.append(
        f"{what} {foe.name} for {through}." + (f" {foe.name} falls." if foe.defeated else "")
    )
    return bool(foe.defeated)


def field_harm(make: Callable[..., Casting], foe: Combatant, everyone: list[Combatant]) -> bool:
    """At a foe's turn: guardian spirits, clouds and walls of fire. True if it falls.

    `make(caster, key, facts)` builds the casting that laid the field."""
    for caster in everyone:
        if caster.side != "party" or caster.current_hp <= 0:
            continue
        for key, facts in standing_spells(caster).items():
            where = SPELLS[key].field
            if not where:
                continue
            zone = facts.get("foes", [])
            if where == "aura" and foe.lane != "front":
                continue
            if where == "hound" and foe is not next(
                (one for one in standing_foes(everyone) if one.lane == "front"), None
            ):
                continue
            if where == "lingers" and foe.id not in zone:
                continue
            c = make(caster, key, facts)
            spell = c.spell
            if where == "storm":
                if _storm(c, foe):
                    return True
                continue
            if not spell.dice:  # ice and heaving ground: it's only the fall
                if spell.save and not saves(c, foe, spell.save) and take_hold(c, foe):
                    c.events.append(f"{foe.name} loses its footing again ({spell.name}).")
                continue
            damage = max(1, c.roll(spell_dice(key, c.level, c.extra, c.mod)).total)
            made = bool(spell.save) and saves(c, foe, spell.save)
            dealt = 0 if made and not spell.half else damage // 2 if made else damage
            _tell_harm(c, [(foe, harm(c, foe, dealt) if dealt else 0, made)])
            if where == "lingers" and not STUCK & conditions_of(foe):
                sheet = sheet_of(caster)
                sheet[STANDING][key]["foes"] = [one for one in zone if one != foe.id]
                write(caster, sheet)
            if foe.defeated:
                return True
    return False


# --- Smites -----------------------------------------------------------------------------------


def smite_dice(key: str, foe: Combatant, extra: int) -> str:
    """The dice a smite adds to the weapon's own (none for those that only leave a state)."""
    dice = _more(SPELLS[key].dice, SPELLS[key].up, extra) if SPELLS[key].dice else ""
    if key == "true_strike":  # extra is the caster's cantrip step here
        return f"{extra}d6" if extra else ""
    if key == "divine_smite" and kind_of(key_of(foe)) in {"undead", "fiend"}:
        dice = merge_dice(dice, "1d8")
    return dice


def smite_lands(c: Casting, foe: Combatant, *, critical: bool) -> int:
    """The magic in a smite as the weapon hits: extra damage already past the foe's defences.
    What it leaves behind is laid by smite_after, once the blow itself is counted."""
    from dndllm26.game.combat import ignores_resistance

    extra = cantrip_steps(c.level) - 1 if c.key == "true_strike" else c.extra
    dice = smite_dice(c.key, foe, extra)
    if not dice:
        return 0
    if c.key == "drain_life":
        from dndllm26.game.relics import drinks

        return drinks(c, foe, dice)
    amount = c.roll(dice).total + (c.roll(dice_only(dice)).total if critical else 0)
    through, verdict = temper(key_of(foe), amount, c.spell.types)
    if verdict == "resists" and ignores_resistance(c.caster, c.key, c.spell.types):
        return amount
    return through


def smite_after(c: Casting, foe: Combatant) -> None:
    """The state a smite lays, and the thorns or lightning that spill over to a neighbour."""
    from dndllm26.game.combat import _end_concentration, begin_concentration

    spell = c.spell
    if spell.focus:
        _end_concentration(
            c.caster, c.everyone, c.events, "{spell} ends as {name} turns to a new spell."
        )
    if c.key == "hail_of_thorns":
        _splash(c, foe, _more("1d10", "1d10", c.extra), 2, itself=True)
    if c.key == "lightning_arrow":
        _splash(c, foe, _more("2d8", "1d8", c.extra), 2, itself=False)
    if c.key == "thunderbolt_throw":
        from dndllm26.game.relics import thunderclap

        thunderclap(c, foe)
    if not spell.state or foe.defeated:
        return
    if c.key == "banishing_smite" and foe.current_hp > 50:
        return
    if c.key != "banishing_smite" and spell.save and saves(c, foe, spell.save):
        c.events.append(f"{foe.name} shakes off {spell.name}.")
        return
    if take_hold(c, foe):
        _tell_states(c, [foe])
        if spell.focus:
            begin_concentration(
                c.caster, spell.name, spell.state, [foe], c.everyone, c.events, spell=c.key
            )


def _splash(c: Casting, foe: Combatant, dice: str, count: int, *, itself: bool) -> None:
    near = [item for item in standing_foes(c.everyone) if item is not foe and item.lane == foe.lane]
    foes = [*([foe] if itself and not foe.defeated else []), *near][:count]
    if not foes:
        return
    damage = c.roll(dice).total
    parts = []
    for item in foes:
        made = saves(c, item, "dexterity")
        through, _verdict = temper(key_of(item), damage // 2 if made else damage, c.spell.types)
        strike(item, through)
        parts.append(f"{item.name} {through}" + (" and falls" if item.defeated else ""))
        c.session.add(item)
    c.events.append(f"{c.spell.name} bursts ({damage}): {', '.join(parts)}.")


# --- Reactions --------------------------------------------------------------------------------


def retort(target: Combatant, attacker: Combatant, events: list[str], roll: Roller) -> None:
    """Fire Shield and Armor of Agathys answer a blow struck up close."""
    if attacker.lane != "front" or attacker.defeated:
        return
    states = conditions_of(target)
    if "fire_shield" in states:
        hurt, _verdict = temper(key_of(attacker), roll("2d8").total, ("fire",))
        strike(attacker, hurt)
        events.append(f"Flames lash back at {attacker.name} for {hurt} (Fire Shield).")
    if "frost_armor" in states:
        cold = int((holds(target).get("frost_armor") or {}).get("amount", 5))
        hurt, _verdict = temper(key_of(attacker), cold, ("cold",))
        strike(attacker, hurt)
        events.append(f"Frost bites {attacker.name} for {hurt} (Armor of Agathys).")
        if not sheet_of(target).get(TEMP_HP):
            drop_state(target, "frost_armor")
            events.append(f"The frost on {target.name} shatters.")


def image_takes_it(target: Combatant, events: list[str], roll: Roller) -> bool:
    """Mirror Image: a die for each copy, and a 3 or better means the blow found a copy."""
    sheet = sheet_of(target)
    images = int(sheet.get(IMAGES, 0)) if "mirrored" in conditions_of(target) else 0
    if images <= 0 or not any(roll("1d6").total >= 3 for _ in range(images)):
        return False
    sheet[IMAGES] = images - 1
    write(target, sheet)
    if images == 1:
        drop_state(target, "mirrored")
    events.append(f"The blow bursts one of {target.name}'s mirror images.")
    return True


def concentration_states(state: str) -> set[str]:
    """What ends with a spell that is no longer held: its state and what it grew into."""
    return {state, WORSENS.get(state, state)}
