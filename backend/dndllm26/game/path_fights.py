"""What paths do in a fight: the blows they strengthen, the ones they turn aside, and what happens as
turns come round. Warriors' paths are worked out here; for casters' it asks caster_paths.py. The
moves a player chooses are in path_acts.py.

The fight engine (combat.py) calls these at fixed moments, for the hero and for companions alike:

- `blow` as a weapon hit is counted, `landed` once it has done its damage, `rescues` on a miss;
- `spoils`, `turned_aside`, `softened`, `answered` and `avenged` as a foe attacks;
- `hero_turn` and `foe_turn` as somebody's turn begins, `keeps_up` as somebody falls.

What happens once a turn is marked under TURN on the fighter and wiped when the hero's next turn
begins. What a path spends is counted in path_pools.py.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from typing import Any

from sqlmodel import Session

from dndllm26.db.models import Character, Combatant, Encounter
from dndllm26.game import bosses
from dndllm26.game.bosses import legendary_resistance
from dndllm26.game.catalog import proficiency_bonus
from dndllm26.game.damage_types import blow_types, temper, temper_line
from dndllm26.game.dice import RollResult, roll_formula
from dndllm26.game.edges import conditions_of
from dndllm26.game.elixirs import TEMP_HP
from dndllm26.game.enchantments import dice_only
from dndllm26.game.monsters import immune_to, resists, weak_to
from dndllm26.game.path_choices import picked
from dndllm26.game.path_moves import CUNNING
from dndllm26.game.path_pools import can_pay, pay_from
from dndllm26.game.scores import modifier
from dndllm26.game.spell_effects import give_vigor
from dndllm26.game.spell_states import (
    add_state,
    away,
    drop_state,
    hold,
    holds,
    key_of,
    sheet_of,
    strike,
    write,
)
from dndllm26.game.subclasses import subclass_of
from dndllm26.game.weapons import MIND_BLADE, VERSATILE, main_weapon, martial_arts_die

Roller = Callable[..., RollResult]
TURN = "path_turn"
LEVEL = "hero_level"
ACTED = "has_acted"
SNEAKY = frozenset({"sneak_attack", *CUNNING})
ELEMENTS = ("acid", "cold", "fire", "lightning", "thunder")
SPIRIT = frozenset({"necrotic", "psychic", "radiant"})
FEAR = ("frightened", "terrified")
# States that end as the hero's next turn begins.
UNTIL_NEXT_TURN = ("zealous", "footwork", "smite_guard", "vanished", "plant", "ill_luck",
                   "blink_ready")  # fmt: skip


@dataclass
class Scene:
    """The fight around whatever is happening: who's there, the dice, and where it's told."""

    session: Session
    encounter: Encounter
    everyone: list[Combatant]
    events: list[str]
    roll: Roller = roll_formula
    used: set[int] = field(default_factory=set)  # who has spent their reaction this round

    def sheet(self, item: Combatant) -> Character | None:
        return self.session.get(Character, item.character_id) if item.character_id else None

    def d(self, dice: str) -> int:
        return self.roll(dice).total

    def tell(self, line: str) -> None:
        self.events.append(line)

    def party(self) -> list[Combatant]:
        return [item for item in self.everyone if item.side == "party" and up(item)]

    def foes(self, lane: str = "") -> list[Combatant]:
        return [
            item for item in self.everyone
            if item.side == "enemy" and not item.defeated and not away(item)
            and lane in {"", item.lane}
        ]  # fmt: skip

    def swing(
        self, actor: Combatant, target: Combatant, how: str, *, more: str = ""
    ) -> None:  # fmt: skip
        """An attack outside the actor's own turn, or on top of it."""
        from dndllm26.game.combat import extra_attack

        extra_attack(
            self.session, self.encounter, actor, target, self.events, how=how, more=more,
            scene=self,
        )  # fmt: skip


def up(item: Combatant) -> bool:
    return not item.defeated and item.current_hp > 0


def on_path(scene: Scene, item: Combatant, path: str, level: int = 3) -> Character | None:
    """This fighter's sheet, if they're standing and that far along that path."""
    if item.side != "party" or not up(item) or subclass_of(item.resources_json) != path:
        return None
    character = scene.sheet(item)
    return character if character is not None and character.level >= level else None


# --- Marks and costs --------------------------------------------------------------------------


def marked(item: Combatant, mark: str) -> Any:
    return sheet_of(item).get(TURN, {}).get(mark)


def note_turn(item: Combatant, mark: str, value: object = True) -> None:
    sheet = sheet_of(item)
    sheet[TURN] = {**sheet.get(TURN, {}), mark: value}
    write(item, sheet)


def first(item: Combatant, mark: str) -> bool:
    """True the first time this turn, and marks it done."""
    if marked(item, mark):
        return False
    note_turn(item, mark)
    return True


def pay(item: Combatant, character: Character, *costs: Iterable[tuple[str, int]]) -> bool:
    """Spend the first of these costs the fighter can meet. False if they can't meet any."""
    sheet = sheet_of(item)
    for cost in costs:
        price = tuple(cost)
        if price and can_pay(sheet, character, price):
            pay_from(sheet, character, price)
            write(item, sheet)
            return True
    return False


def superiority_die(character: Character) -> str:
    return f"1d{12 if character.level >= 18 else 10 if character.level >= 10 else 8}"


def spend_superiority(item: Combatant, character: Character) -> str:
    """The die a maneuver rolls, now spent, or '' when there is none."""
    if pay(item, character, (("superiority", 1),)):
        return superiority_die(character)
    if character.level >= 15 and first(item, "relentless"):
        return "1d8"
    return ""


def has_superiority(item: Combatant, character: Character) -> bool:
    return can_pay(sheet_of(item), character, (("superiority", 1),)) or (
        character.level >= 15 and not marked(item, "relentless")
    )


def psi_die(character: Character) -> str:
    level = character.level
    return f"1d{12 if level >= 17 else 10 if level >= 11 else 8 if level >= 5 else 6}"


def rage_dice(character: Character) -> int:
    return 4 if character.level >= 16 else 3 if character.level >= 9 else 2


def path_dc(character: Character, ability: str) -> int:
    return 8 + proficiency_bonus(character.level) + modifier(character, ability)


def foe_saves(scene: Scene, foe: Combatant, ability: str, dc: int) -> bool:
    return bosses._foe_save_roll(foe, None, ability) >= dc or legendary_resistance(
        foe, scene.events
    )


def too_big(foe: Combatant) -> bool:
    from dndllm26.game.combat import shove_dc

    return shove_dc(foe) is None


def best_element(foe: Combatant, kinds: Sequence[str]) -> tuple[str, ...]:
    """What hurts a foe most, once the party has studied it; otherwise the first that comes."""
    key = key_of(foe)
    if not sheet_of(foe).get("studied"):
        return (kinds[-1],)
    weak = [kind for kind in kinds if kind in weak_to(key)]
    fair = [kind for kind in kinds if kind not in (*immune_to(key), *resists(key))]
    return ((weak or fair or list(kinds))[0],)


def knock_down(scene: Scene, foe: Combatant, line: str) -> None:
    add_state(foe, "prone")
    scene.tell(line)


# --- A weapon hit -----------------------------------------------------------------------------


def _more(
    scene: Scene, foe: Combatant, dice: str, label: str, types: tuple[str, ...], critical: bool
) -> int:
    """More dice on a hit: rolled, doubled on a critical, and past the foe's defences."""
    amount = scene.d(dice)
    if critical and not dice.startswith("="):
        amount += scene.d(dice_only(dice))
    through, verdict = temper(key_of(foe), max(0, amount), types)
    if verdict:
        scene.tell(temper_line(foe.name, types, verdict, key_of(foe)))
    kind = f" {types[0]}" if len(types) == 1 else ""
    scene.tell(f"{label} adds {through}{kind} damage.")
    return through


def blow(
    scene: Scene,
    actor: Combatant,
    character: Character | None,
    foe: Combatant,
    *,
    action: str,
    critical: bool,
    so_far: int,
    rider: str = "",
) -> int:
    """What the attacker's path adds to a weapon hit, already past the foe's defences. Dice that
    are counted are kept when the blow so far fells the foe anyway."""
    states = conditions_of(actor)
    if character is None:
        return 0
    from dndllm26.game.class_fights import class_blow

    from dndllm26.game.folk_fights import folk_blow

    own = class_blow(
        scene, actor, character, foe, action=action, critical=critical, rider=rider
    )  # fmt: skip
    own += folk_blow(scene, actor, character, foe, critical=critical, rider=rider)
    if "wild_shape" in states:
        from dndllm26.game.caster_paths import beast_blow

        return own + beast_blow(scene, actor, character, foe, critical=critical)
    return own + _path_blow(
        scene, actor, character, foe, action=action, critical=critical, so_far=so_far + own,
        rider=rider,
    )  # fmt: skip


def _path_blow(
    scene: Scene, actor: Combatant, character: Character, foe: Combatant, *, action: str,
    critical: bool, so_far: int, rider: str,
) -> int:  # fmt: skip
    states = conditions_of(actor)
    path, level = subclass_of(actor.resources_json), character.level
    weapon = blow_types(action if action != "weapon_attack" else "", character)
    needed = so_far < foe.current_hp
    raging = "raging" in states
    total = 0

    def more(dice: str, label: str, types: tuple[str, ...] = weapon) -> None:
        nonlocal total
        total += _more(scene, foe, dice, label, types, critical)

    if path == "berserker" and raging and "reckless" in states and first(actor, "frenzy"):
        more(f"{rage_dice(character)}d6", "Frenzy")
    elif path == "zealot" and raging and first(actor, "fury"):
        more(f"1d6+{level // 2}", "Divine Fury", best_element(foe, ("necrotic", "radiant")))
    elif path == "gloom_stalker" and needed and not marked(actor, "dread"):
        if pay(actor, character, (("dread", 1),)):
            note_turn(actor, "dread")
            note_turn(actor, "dread_now")
            more("2d8" if level >= 11 else "2d6", "Dreadful Strike", ("psychic",))
    elif path == "fey_wanderer" and first(actor, "dreadful"):
        more("1d6" if level >= 11 else "1d4", "Dreadful Strikes", ("psychic",))
    elif path == "hunter" and foe.current_hp < foe.max_hp:
        if picked(character, "colossus_slayer") and first(actor, "colossus"):
            more("1d8", "Colossus Slayer")
    elif path == "psi_warrior" and needed and not marked(actor, "psi_strike"):
        if pay(actor, character, (("psi", 1),)):
            note_turn(actor, "psi_strike")
            note_turn(actor, "psi_now")
            mind = max(0, modifier(character, "intelligence"))
            more(f"{psi_die(character)}+{mind}", "Psionic Strike", ("force",))
    elif path == "mercy" and action == "flurry_of_blows" and needed and not marked(actor, "harm"):
        if pay(actor, character, (("mercy", 1),), (("focus", 1),)):
            note_turn(actor, "harm")
            note_turn(actor, "harm_now")
            more(_wise_die(character), "Hand of Harm", ("necrotic",))
    elif path == "elements" and level >= 17 and "attuned" in states and first(actor, "epitome"):
        more(martial_arts_die(level), "Elemental Epitome", best_element(foe, ELEMENTS))
    elif path == "assassin" and action in SNEAKY and not sheet_of(foe).get(ACTED):
        more(f"={level}", "Assassinate")
    if rider not in _maneuvers():
        rider = ""
    if rider and rider != "sweeping_attack" and (die := spend_superiority(actor, character)):
        note_turn(actor, "rider_now", die)
        more(die, _label(rider))
    elif rider == "sweeping_attack" and (die := spend_superiority(actor, character)):
        note_turn(actor, "rider_now", die)
    if (feint := marked(actor, "feint")) and feint[0] == foe.id:
        note_turn(actor, "feint", None)
        more(feint[1], "The feint")
    if (
        path == "assassin"
        and level >= 17
        and action in SNEAKY
        and not sheet_of(foe).get(ACTED)
        and not foe_saves(scene, foe, "constitution", path_dc(character, "dexterity"))
    ):
        scene.tell(f"Death Strike: {foe.name} never saw it coming, and the damage doubles.")
        total += so_far + total
    return total


def _wise_die(character: Character) -> str:
    wise = modifier(character, "wisdom")
    return f"{martial_arts_die(character.level)}{wise:+d}" if wise else martial_arts_die(
        character.level
    )  # fmt: skip


def _maneuvers() -> dict[str, tuple[str, str]]:
    from dndllm26.game.path_moves import MANEUVERS

    return MANEUVERS


def _label(key: str) -> str:
    from dndllm26.game.path_moves import MANEUVERS

    return MANEUVERS[key][0]


def landed(
    scene: Scene,
    actor: Combatant,
    character: Character | None,
    foe: Combatant,
    *,
    action: str,
    total: int,
    rider: str = "",
) -> None:
    """What a weapon hit sets off once its damage is done. `total` is what the attack rolled."""
    from dndllm26.game.caster_paths import beast_landed, hurled
    from dndllm26.game.class_fights import class_landed
    from dndllm26.game.feat_acts import feat_landed
    from dndllm26.game.folk_fights import folk_landed

    states = conditions_of(actor)
    if character is None:
        return
    feat_landed(scene, actor, character, foe)
    hurled(scene, actor, character, foe)
    class_landed(scene, actor, character, foe, rider=rider)
    folk_landed(scene, actor, character, foe, rider=rider)
    if "wild_shape" in states:
        beast_landed(scene, actor, foe)
        return
    path, level = subclass_of(actor.resources_json), character.level
    alive = not foe.defeated
    if rider in _maneuvers():
        _rider(scene, actor, character, foe, rider, total)
    if path == "bear" and level >= 14 and "raging" in states and _melee(actor) and alive:
        if "prone" not in conditions_of(foe) and not too_big(foe):
            knock_down(scene, foe, f"{actor.name} bowls {foe.name} over like a ram.")
    elif path == "world_tree" and level >= 10 and alive and "prone" not in conditions_of(foe):
        if _rooted(character) and not foe_saves(
            scene, foe, "constitution", path_dc(character, "strength")
        ):
            knock_down(scene, foe, f"Roots burst from the blow, and {foe.name} goes down.")
    elif path == "psi_warrior" and marked(actor, "psi_now"):
        note_turn(actor, "psi_now", None)
        if (
            level >= 7 and alive and not too_big(foe) and "prone" not in conditions_of(foe)
            and not foe_saves(scene, foe, "strength", path_dc(character, "intelligence"))
        ):  # fmt: skip
            knock_down(scene, foe, f"The force throws {foe.name} to the ground.")
    elif path == "open_hand" and action == "flurry_of_blows" and alive:
        _open_hand(scene, actor, character, foe)
    elif path == "mercy" and marked(actor, "harm_now"):
        note_turn(actor, "harm_now", None)
        if level >= 6 and alive and "poison" not in immune_to(key_of(foe)):
            hold(foe, "poisoned", lasts="turn", label="Hand of Harm")
            scene.tell(f"{foe.name} is poisoned by the touch.")
    elif path == "eldritch_knight" and level >= 10 and alive:
        hold(foe, "unguarded", by=actor.id, label="Eldritch Strike")
    elif path == "gloom_stalker" and marked(actor, "dread_now"):
        note_turn(actor, "dread_now", None)
        if level >= 11:
            _stalkers_flurry(scene, actor, character, foe)
    elif path == "hunter":
        _hunt(scene, actor, character, foe, action)
    elif path == "soulknife" and level >= 17 and action in SNEAKY and alive:
        _rend_mind(scene, actor, character, foe)


def _melee(actor: Combatant) -> bool:
    from dndllm26.game.combat import strikes_up_close

    return strikes_up_close(actor)


def _rooted(character: Character) -> bool:
    from dndllm26.game.feat_fights import HEAVY
    from dndllm26.game.weapons import RANGED

    name = main_weapon(character)[0]
    return name not in RANGED and (name in HEAVY or name in VERSATILE)


def _open_hand(scene: Scene, monk: Combatant, character: Character, foe: Combatant) -> None:
    add_state(foe, "jolted")  # no parting swing
    if character.level >= 17:
        hold(foe, "quivering", by=monk.id, label="Quivering Palm")
    if too_big(foe) or "prone" in conditions_of(foe):
        return
    if foe_saves(scene, foe, "dexterity", path_dc(character, "wisdom")):
        scene.tell(f"{foe.name} keeps its feet.")
    else:
        knock_down(scene, foe, f"{monk.name} sweeps {foe.name}'s legs away: it falls prone.")


def _stalkers_flurry(
    scene: Scene, actor: Combatant, character: Character, foe: Combatant
) -> None:  # fmt: skip
    other = next((item for item in scene.foes(foe.lane) if item is not foe), None)
    if other is not None:
        scene.swing(actor, other, "strikes on out of the dark (Sudden Strike)")
        return
    if up(foe) and not foe_saves(scene, foe, "wisdom", path_dc(character, "wisdom")):
        hold(foe, "frightened", lasts="turn", label="Mass Fear")
        scene.tell(f"{foe.name} looks for shapes in the dark, frightened.")


def _hunt(
    scene: Scene, actor: Combatant, character: Character, foe: Combatant, action: str
) -> None:  # fmt: skip
    others = [item for item in scene.foes(foe.lane) if item is not foe]
    mine = "marked" in conditions_of(foe) and (holds(foe).get("marked") or {}).get("by") in {
        None, actor.id,
    }  # fmt: skip
    if character.level >= 11 and mine and others and first(actor, "superior_prey"):
        hurt, _verdict = temper(key_of(others[0]), scene.d("1d6"), ("force",))
        strike(others[0], hurt)
        scene.tell(
            f"The mark burns {others[0].name} too, for {hurt}"
            + (", and it falls." if others[0].defeated else ".")
        )
    others = [item for item in others if up(item)]
    if action == "weapon_attack" and others and picked(character, "horde_breaker"):
        if first(actor, "horde"):
            scene.swing(actor, others[0], "turns on the next one (Horde Breaker)")


def _rend_mind(scene: Scene, actor: Combatant, character: Character, foe: Combatant) -> None:
    if main_weapon(character)[0] != MIND_BLADE or "stunned_long" in conditions_of(foe):
        return
    if not pay(actor, character, (("rend", 1),), (("psi", 3),)):
        return
    dc = path_dc(character, "dexterity")
    if foe_saves(scene, foe, "wisdom", dc):
        scene.tell(f"{foe.name}'s mind holds against the blade.")
        return
    hold(foe, "stunned_long", lasts="save", dc=dc, ability="wisdom", label="Rend Mind")
    scene.tell(f"The blade tears through {foe.name}'s mind: it stands stunned.")


def _rider(
    scene: Scene, actor: Combatant, character: Character, foe: Combatant, rider: str, total: int
) -> None:
    """What a maneuver does to whoever it hits."""
    die = marked(actor, "rider_now")
    note_turn(actor, "rider_now", None)
    if not die:
        return
    ability = "strength" if modifier(character, "strength") >= modifier(
        character, "dexterity") else "dexterity"  # fmt: skip
    dc = path_dc(character, ability)
    if rider == "sweeping_attack":
        beside = [item for item in scene.foes(foe.lane) if item is not foe]
        other = next((item for item in beside if total >= item.armor_class), None)
        if other is None:
            scene.tell("The sweep finds nobody else.")
            return
        types = blow_types("", character)
        hurt, _verdict = temper(key_of(other), scene.d(die), types)
        strike(other, hurt)
        scene.tell(
            f"The blow sweeps on into {other.name} for {hurt}"
            + (", and it falls." if other.defeated else ".")
        )
        return
    if foe.defeated:
        return
    if rider == "distracting_strike":
        add_state(foe, "distracted")
        scene.tell(f"{foe.name} is caught looking the wrong way.")
    elif rider in {"trip_attack", "pushing_attack"}:
        if too_big(foe):
            scene.tell(f"{foe.name} is far too big to budge.")
        elif foe_saves(scene, foe, "strength", dc):
            scene.tell(f"{foe.name} stands its ground.")
        elif rider == "trip_attack":
            knock_down(scene, foe, f"{foe.name} goes down hard.")
        else:
            foe.lane = "back"
            scene.tell(f"{foe.name} is driven to the back lane.")
    elif foe_saves(scene, foe, "wisdom", dc):
        scene.tell(f"{foe.name} isn't impressed.")
    elif rider == "menacing_attack":
        hold(foe, "frightened", lasts="turn", label="Menacing Attack")
        scene.tell(f"{foe.name} is frightened.")
    elif rider == "goading_attack":
        hold(foe, "challenged", lasts="turn", by=actor.id, label="Goading Attack")
        scene.tell(f"{foe.name} has eyes only for {actor.name}.")


def smite_landed(scene: Scene, actor: Combatant, character: Character | None) -> None:
    """What a Divine Smite brings paladins sworn to Glory or Devotion."""
    if character is None:
        return
    path = subclass_of(actor.resources_json)
    if path == "glory" and pay(actor, character, (("channel", 1),)):
        friends = scene.party()
        share, left_over = divmod(scene.d("2d8") + character.level, len(friends))
        for index, friend in enumerate(
            sorted(friends, key=lambda item: item.current_hp / max(1, item.max_hp))
        ):
            give_vigor(friend, share + (index < left_over))
        scene.tell(
            f"Inspiring Smite: {share} temporary HP"
            + (" each." if len(friends) > 1 else f" for {actor.name}.")
        )
    if path == "devotion" and character.level >= 15:
        for friend in scene.party():
            add_state(friend, "smite_guard")
        scene.tell("The light of the smite shields the party: +2 AC (Smite of Protection).")


def rescues(
    scene: Scene,
    actor: Combatant,
    character: Character | None,
    foe: Combatant,
    *,
    total: int,
    defense: int,
    natural: int,
) -> bool:
    """Whether the attacker's path, or a friend's, turns a miss into a hit."""
    from dndllm26.game.caster_paths import nudged

    from dndllm26.game.feat_acts import fate_lifts

    if natural == 1:
        return False
    gap = defense - total
    return (
        _own_rescue(scene, actor, character, total=total, defense=defense)
        or nudged(scene, actor, foe, total=total, defense=defense, natural=natural)
        or (gap > 0 and fate_lifts(actor, gap, scene.events, scene.roll) >= gap)
    )


def _own_rescue(
    scene: Scene, actor: Combatant, character: Character | None, *, total: int, defense: int
) -> bool:
    if character is None:
        return False
    path, gap = subclass_of(actor.resources_json), defense - total
    if "legend" in conditions_of(actor) and first(actor, "legend"):
        scene.tell(f"{actor.name}'s blow lands after all (Living Legend).")
        return True
    if path == "battle_master" and picked(character, "precision_attack"):
        size = int(superiority_die(character)[2:])
        if gap <= size // 2 + 1 and (die := spend_superiority(actor, character)):
            lift = scene.d(die)
            scene.tell(
                f"Precision Attack adds {lift}"
                + (": the blow lands after all." if lift >= gap else ", not quite enough.")
            )
            return lift >= gap
    if path == "soulknife" and character.level >= 9 and main_weapon(character)[0] == MIND_BLADE:
        if can_pay(sheet_of(actor), character, (("psi", 1),)):
            lift = scene.d(psi_die(character))
            if lift >= gap:
                pay(actor, character, (("psi", 1),))
                scene.tell(f"The blade bends in flight (Homing Strikes, +{lift}) and lands.")
                return True
    return False


# --- A foe's attack ---------------------------------------------------------------------------


def _ready(scene: Scene, item: Combatant) -> bool:
    """Still has a reaction this round, and the wits to use it."""
    return (
        (item.id or id(item)) not in scene.used
        and not marked(item, "reacted")
        and not {"paralyzed", "sleeping", "stunned", "entranced"} & conditions_of(item)
    )


def _react(scene: Scene, item: Combatant) -> None:
    scene.used.add(item.id or id(item))
    note_turn(item, "reacted")  # it counts for the foes' turns that follow too


def spoils(scene: Scene, foe: Combatant, target: Combatant) -> str:
    """A reaction that puts a foe's attack at disadvantage: its name, or ''."""
    if on_path(scene, target, "gloom_stalker", 15) and _ready(scene, target):
        _react(scene, target)
        scene.tell(f"{target.name} is a shadow among shadows (Shadowy Dodge).")
        return "Shadowy Dodge"
    from dndllm26.game.caster_paths import flare

    return flare(scene, target)


def turned_aside(
    scene: Scene, foe: Combatant, target: Combatant, *, total: int, defense: int, natural: int
) -> bool:
    """A hit that misses after all: casters' tricks first, then Glorious Defense, where a paladin's
    presence turns the blow and they strike back."""
    from dndllm26.game.caster_paths import turns_hit

    if turns_hit(scene, foe, target, total=total, defense=defense, natural=natural):
        return True
    if natural == 20:
        return False
    from dndllm26.game.feat_acts import fate_lifts

    over = total - defense + 1
    if fate_lifts(target, over, scene.events, scene.roll, why="against the blow") >= over:
        return True
    for item in scene.party():
        character = on_path(scene, item, "glory", 15)
        if character is None or not _ready(scene, item):
            continue
        lift = max(1, modifier(character, "charisma"))
        if total >= defense + lift or not pay(item, character, (("defense", 1),)):
            continue
        _react(scene, item)
        scene.tell(f"{item.name} throws glory in the way, and the blow misses {target.name}.")
        if foe.lane == "front" or not _melee(item):
            scene.swing(item, foe, "strikes back (Glorious Defense)")
        return True
    return False


def softened(
    scene: Scene, foe: Combatant, target: Combatant, damage: int, *, melee: bool
) -> int:  # fmt: skip
    """What reactions take off a blow that lands. Returns what's left of it."""
    from dndllm26.game.caster_paths import blunted
    from dndllm26.game.class_fights import deflected
    from dndllm26.game.folk_fights import toughed_out

    damage = toughed_out(scene, target, deflected(scene, foe, target, damage))
    if damage < 4:  # not worth a die
        return damage
    character = on_path(scene, target, "battle_master")
    if (
        character is not None and melee and _ready(scene, target) and picked(character, "parry")
        and (die := spend_superiority(target, character))
    ):  # fmt: skip
        _react(scene, target)
        off = max(1, scene.d(die) + max(modifier(character, "strength"),
                                        modifier(character, "dexterity")))  # fmt: skip
        scene.tell(f"{target.name} parries: {min(off, damage)} less.")
        damage = max(0, damage - off)
    if damage and on_path(scene, target, "hunter", 15) and _ready(scene, target):
        _react(scene, target)
        scene.tell(f"{target.name} rolls with it and takes half (Superior Hunter's Defense).")
        damage //= 2
    for item in [target, *(one for one in scene.party() if one is not target)]:
        if damage < 4:
            break
        character = on_path(scene, item, "psi_warrior")
        if character is None or not _ready(scene, item):
            continue
        if pay(item, character, (("psi", 1),)):
            _react(scene, item)
            off = max(1, scene.d(psi_die(character)) + modifier(character, "intelligence"))
            who = "it" if item is target else f"the blow on {target.name}"
            scene.tell(f"{item.name}'s will catches {who}: {min(off, damage)} less.")
            damage = max(0, damage - off)
    return blunted(scene, foe, target, damage)


def answered(scene: Scene, foe: Combatant, target: Combatant, *, hit: bool, melee: bool) -> None:
    """A blow back at a foe that has just struck, or missed."""
    from dndllm26.game.folk_fights import thunders_back

    if hit:
        thunders_back(scene, foe, target)
    if not melee or foe.defeated or not up(target):
        return
    if hit and on_path(scene, target, "hunter", 7):
        character = scene.sheet(target)
        if character is not None and picked(character, "multiattack_defense"):
            hold(foe, "fended", by=target.id, label="Multiattack Defense")
    if not _ready(scene, target) or not _melee(target):
        return
    if hit and on_path(scene, target, "berserker", 10):
        _react(scene, target)
        scene.swing(target, foe, "strikes back in fury (Retaliation)")
        return
    character = on_path(scene, target, "battle_master")
    if not hit and character is not None and picked(character, "riposte"):
        if die := spend_superiority(target, character):
            _react(scene, target)
            scene.swing(target, foe, "strikes back (Riposte)", more=die)


def avenged(scene: Scene, foe: Combatant) -> None:
    """Soul of Vengeance: the foe under the vow has attacked, and pays for it."""
    if foe.defeated or "vowed" not in conditions_of(foe):
        return
    by = (holds(foe).get("vowed") or {}).get("by")
    paladin = next((item for item in scene.party() if item.id == by), None)
    if (
        paladin is not None
        and on_path(scene, paladin, "vengeance", 15)
        and _ready(scene, paladin)
        and (foe.lane == "front" or not _melee(paladin))
    ):
        _react(scene, paladin)
        scene.swing(paladin, foe, "makes it pay (Soul of Vengeance)")


# --- Turns ------------------------------------------------------------------------------------


def on_rage(
    scene: Scene, actor: Combatant, character: Character | None, *, wolf: bool = False
) -> None:  # fmt: skip
    """What a path makes of a Rage as it begins."""
    path = subclass_of(actor.resources_json)
    if character is None:
        return
    note_turn(actor, "raged")
    if path == "bear" and wolf:
        add_state(actor, "wolf_rage")
        scene.tell(f"{actor.name} howls, and the pack closes in: friends have advantage.")
    if path == "world_tree":
        pool = give_vigor(actor, character.level)
        scene.tell(f"Sap rises in {actor.name}: {pool} temporary HP (Vitality of the Tree).")
    if path == "berserker" and character.level >= 6:
        for state in FEAR:
            drop_state(actor, state)


def hero_turn(scene: Scene, item: Combatant) -> None:
    """As a hero's or companion's turn begins."""
    from dndllm26.game.caster_paths import turn_begins
    from dndllm26.game.class_fights import turn_begins as class_turn
    from dndllm26.game.folk_fights import radiates

    character = scene.sheet(item)
    if character is None or not up(item):
        return
    turn_begins(scene, item)
    class_turn(scene, item, character)
    radiates(scene, item, character)
    path, level = subclass_of(item.resources_json), character.level
    states = conditions_of(item)
    if path == "world_tree" and "raging" in states:
        friends = [one for one in scene.party() if one is not item]
        if friends:
            friend = min(friends, key=lambda one: (
                int(sheet_of(one).get(TEMP_HP, 0) or 0), one.current_hp / max(1, one.max_hp)))  # fmt: skip
            pool = give_vigor(friend, scene.d(f"{rage_dice(character)}d6"))
            scene.tell(f"The Tree lends {friend.name} strength: {pool} temporary HP.")
    if path == "champion" and level >= 10 and character.role == "protagonist":
        sheet = sheet_of(item)
        if not sheet.get("inspiration"):
            sheet["inspiration"] = True
            write(item, sheet)
            scene.tell(f"{item.name} feels inspired (Heroic Warrior).")
    healing = 0
    if path == "champion" and level >= 18 and item.current_hp * 2 <= item.max_hp:
        healing = 5 + max(0, modifier(character, "constitution"))
    if "elder" in states:
        healing += 10
    healed = min(healing, item.max_hp - item.current_hp)
    if healed > 0:
        item.current_hp += healed
        scene.tell(f"{item.name} regains {healed} HP.")
    shaken = [state for state in FEAR if state in states]
    if path == "psi_warrior" and level >= 10 and shaken:
        if pay(item, character, (("psi", 1),)):
            for state in shaken:
                drop_state(item, state)
            scene.tell(f"{item.name} shuts the fear out (Guarded Mind).")


def foe_turn(scene: Scene, foe: Combatant) -> bool:
    """As a foe's turn begins. True if it falls."""
    sheet = sheet_of(foe)
    sheet[ACTED] = True
    write(foe, sheet)
    drop_state(foe, "fended")
    if away(foe):
        return False
    for item in scene.party():
        states = conditions_of(item)
        character = scene.sheet(item)
        if character is None:
            continue
        if (
            foe.lane == "back" and "raging" in states
            and on_path(scene, item, "world_tree", 6) and _ready(scene, item)
        ):  # fmt: skip
            _react(scene, item)
            if foe_saves(scene, foe, "strength", path_dc(character, "strength")):
                scene.tell(f"{foe.name} tears free of the branches.")
            else:
                foe.lane = "front"
                add_state(foe, "slowed")
                scene.tell(f"Branches drag {foe.name} to the front line.")
        if "nimbus" in states and foe.lane == "front":
            burn = modifier(character, "charisma") + proficiency_bonus(character.level)
            hurt, _verdict = temper(key_of(foe), max(1, burn), ("radiant",))
            strike(foe, hurt)
            scene.tell(
                f"{item.name}'s light burns {foe.name} for {hurt}"
                + (", and it falls." if foe.defeated else ".")
            )
            if foe.defeated:
                return True
        if "avenger" in states and foe.lane == "front" and "awed" not in conditions_of(foe):
            add_state(foe, "awed")
            dc = path_dc(character, "charisma")
            if not foe_saves(scene, foe, "wisdom", dc):
                hold(foe, "frightened", lasts="save", dc=dc, ability="wisdom",
                     label="Avenging Angel")  # fmt: skip
                scene.tell(f"{foe.name} quails before {item.name}'s wings.")
    return False


def keeps_up(scene: Scene, target: Combatant) -> None:
    """Undying Sentinel, Rage of the Gods, Searing Vengeance: a felling blow that doesn't."""
    from dndllm26.game.caster_paths import vengeance

    from dndllm26.game.class_fights import rages_on

    if target.current_hp > 0 or target.defeated or target.side != "party":
        return
    if rages_on(scene, target):
        return
    character = scene.sheet(target)
    if (
        character is not None
        and subclass_of(target.resources_json) == "ancients"
        and character.level >= 15
        and pay(target, character, (("undying", 1),))
    ):
        target.current_hp = min(target.max_hp, 3 * character.level)
        scene.tell(f"{target.name} won't fall: {target.current_hp} HP (Undying Sentinel).")
        return
    for item in scene.party():
        zealot = on_path(scene, item, "zealot", 14)
        if zealot is None or "raging" not in conditions_of(item) or not _ready(scene, item):
            continue
        if pay(item, zealot, (("rage", 1),)):
            _react(scene, item)
            target.current_hp = min(target.max_hp, zealot.level)
            scene.tell(
                f"{item.name}'s god refuses to let {target.name} go: {target.current_hp} HP."
            )
            return
    vengeance(scene, target)


def shrugs(item: Combatant, element: str) -> bool:
    """Whether this fighter's path, or a rage it shapes, halves this kind of damage."""
    from dndllm26.game.caster_paths import shrugs_off
    from dndllm26.game.feat_acts import shadowy

    sheet, states = sheet_of(item), conditions_of(item)
    path, level = sheet.get("subclass"), int(sheet.get(LEVEL, 1))
    raging = "raging" in states
    return (
        (path == "bear" and raging and element not in SPIRIT | {"force"})
        or (path == "zealot" and raging and level >= 14 and element in SPIRIT)
        or (path == "psi_warrior" and level >= 10 and element == "psychic")
        or ("attuned" in states and level >= 17 and element in ELEMENTS)
        or (bool(sheet.get("warding")) and element in SPIRIT)
        or shrugs_off(item, element)
        or (element not in {"psychic", "radiant"} and shadowy(item))
    )


def fearless(item: Combatant) -> bool:
    """Mindless Rage."""
    sheet = sheet_of(item)
    return (
        sheet.get("subclass") == "berserker"
        and int(sheet.get(LEVEL, 1)) >= 6
        and "raging" in conditions_of(item)
    )


def twist_fear(scene: Scene, foe: Combatant) -> None:
    """Beguiling Twist: a terror that fails is thrown back."""
    for item in scene.party():
        character = on_path(scene, item, "fey_wanderer", 7)
        if character is None or not _ready(scene, item):
            continue
        _react(scene, item)
        dc = path_dc(character, "wisdom")
        if not foe_saves(scene, foe, "wisdom", dc):
            hold(foe, "frightened", lasts="save", dc=dc, ability="wisdom",
                 label="Beguiling Twist")  # fmt: skip
            scene.tell(f"{item.name} turns the terror back on {foe.name}.")
        return


# --- As a fight begins ------------------------------------------------------------------------


def starting_sheet(
    character: Character, party: Sequence[Character], *, dark: bool
) -> dict[str, Any]:
    """What the fighter carries into the fight because of paths, their own or a friend's."""
    from dndllm26.game.caster_paths import carried_in
    from dndllm26.game.class_fights import carried_in as class_brings
    from dndllm26.game.feat_acts import carried_in as feats_bring
    from dndllm26.game.folk_fights import carried_in as folk_brings

    found: dict[str, Any] = {
        LEVEL: character.level, **carried_in(character), **class_brings(character),
    }  # fmt: skip
    born, learned = folk_brings(character), feats_bring(character)
    tough = {
        *found.get("path_resist", []), *born.pop("path_resist", []),
        *learned.pop("path_resist", []),
    }  # fmt: skip
    found |= {**born, **learned, **({"path_resist": sorted(tough)} if tough else {})}
    found["con_mod"] = modifier(character, "constitution")
    if dark:
        found["dark"] = True
    if any(
        subclass_of(one.resources_json) == "ancients" and one.level >= 7 and one.current_hp > 0
        for one in party
    ):
        found["warding"] = True
    return found


def initiative_twice(character: Character) -> bool:
    return subclass_of(character.resources_json) in {"champion", "assassin"}


def initiative_lift(character: Character) -> int:
    if subclass_of(character.resources_json) != "gloom_stalker":
        return 0
    return max(0, modifier(character, "wisdom"))


def sees_by_path(character: Character) -> bool:
    """Darkvision from a path: owls' eyes, Umbral Sight, Shadow Arts."""
    path = subclass_of(character.resources_json)
    return (
        path in {"gloom_stalker", "shadow"}
        or (path == "bear" and character.level >= 6)
        or (path == "divination" and character.level >= 10)  # The Third Eye
        or (character.character_class == "Ranger" and character.level >= 18)  # Feral Senses
        or picked(character, "devils_sight")
    )


def pay_any(item: Combatant, character: Character, key: str) -> bool:
    """Spend what a move costs."""
    from dndllm26.game.path_moves import MOVES

    move = MOVES[key]
    if not move.cost:
        return True
    if move.path == "battle_master" and move.level == 3:
        return has_superiority(item, character)  # the die itself is spent as it's rolled
    return pay(item, character, move.cost, move.or_else)


def vow_passes(scene: Scene, fallen: Combatant) -> None:
    """When the foe under a vow falls, the vow takes the next one."""
    if "vowed" not in conditions_of(fallen) or not fallen.defeated:
        return
    by = (holds(fallen).get("vowed") or {}).get("by")
    drop_state(fallen, "vowed")
    heir = max(scene.foes(), key=lambda foe: foe.current_hp, default=None)
    paladin = next((item for item in scene.party() if item.id == by), None)
    if heir is not None and paladin is not None:
        hold(heir, "vowed", by=by, label="Vow of Enmity")
        scene.tell(f"{paladin.name}'s vow passes to {heir.name}.")


def wipe_turn(everyone: Sequence[Combatant]) -> None:
    """The hero's turn has come round: once-a-turn things are ready, short-lived states end."""
    for item in everyone:
        sheet = sheet_of(item)
        if sheet.pop(TURN, None) is not None:
            write(item, sheet)
        for state in UNTIL_NEXT_TURN:
            drop_state(item, state)
