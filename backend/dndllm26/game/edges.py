"""Advantage and disadvantage on attacks: two dice, the better or the worse kept.

By the book (2024): conditions on either side tilt an attack. Any advantage and any disadvantage
cancel out, however many of each there are. Hits on someone paralyzed or asleep are critical when
struck from up close.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Sequence

from dndllm26.db.models import Combatant
from dndllm26.game.dice import RandomSource, RollResult, roll_formula
from dndllm26.game.monsters import keys_where, kind_of

# Conditions on the target that give whoever attacks it advantage.
TARGET_OPEN = {
    "blinded": "Blinded",
    "restrained": "Restrained",
    "paralyzed": "Paralyzed",
    "stunned": "Stunned",
    "sleeping": "Asleep",
    "exposed": "Outlined in light",
    "opened": "Knocked open",
    "reckless": "Reckless",
    "stunned_long": "Stunned",
    "petrifying": "Turning to stone",
    "dancing": "Dancing",
    "lit": "Lit up",
}
# Conditions on the attacker that give them disadvantage.
ACTOR_SPOILED = {
    "poisoned": "Poisoned",
    "frightened": "Frightened",
    "terrified": "Terrified",
    "prone": "On the ground",
    "restrained": "Restrained",
    "blinded": "Blinded",
    "sapped": "Reeling",
    "hindered": "Hindered",
    "cursed": "Cursed",
    "scalded": "Scalded",
    "nightmare": "Terrified",
    "petrifying": "Turning to stone",
    "dancing": "Dancing",
    "abjured": "Cowering",
}
# Wards on the target that spoil every attack on them.
TARGET_WARDED = {
    "blurry": "Blurred", "invisible": "Can't see them", "unseen": "Can't see them",
    "foresight": "Foresight", "holy_aura": "Holy Aura", "shadowed": "Can't see them",
    "vanished": "Can't see them", "natures_veil": "Can't see them",
}  # fmt: skip
VEILS = ("blurry", "invisible", "unseen", "shadowed", "vanished", "natures_veil")
ACTOR_FAVORED = {
    "invisible": "Unseen", "unseen": "Unseen", "foresight": "Foresight", "shadowed": "Unseen",
    "zealous": "Zeal", "vanished": "Unseen", "natures_veil": "Unseen",
}  # fmt: skip
OUTSIDERS = frozenset({"aberration", "celestial", "elemental", "fey", "fiend", "undead"})
HELPLESS = frozenset({"paralyzed", "sleeping"})
PACK = frozenset({"wolf", "dire_wolf", "kobold"}) | keys_where("pack")
# People without darkvision: in the dark they're as lost as the hero.
DAY_EYES = frozenset(
    {"bandit", "bandit_captain", "cultist", "guard", "mage", "priest", "thug", "veteran"}
)  # fmt: skip


def conditions_of(item: Combatant) -> set[str]:
    try:
        return set(json.loads(item.conditions_json or "[]"))
    except (TypeError, ValueError):
        return set()


def _key(item: Combatant) -> str:
    try:
        return str(json.loads(item.resources_json or "{}").get("enemy_key") or "")
    except (TypeError, ValueError):
        return ""


def sees_by_night(item: Combatant) -> bool:
    """Most monsters see in the dark; ordinary people don't."""
    key = _key(item)
    if not key:
        return "in_darkness" not in conditions_of(item)
    if key in DAY_EYES:
        return False
    return not (kind_of(key) == "humanoid" and key in _human_folk())


def _human_folk() -> frozenset[str]:
    from dndllm26.game.monsters import MONSTERS

    return frozenset(
        key
        for key, monster in MONSTERS.items()
        if monster.kind == "humanoid" and monster.people and key not in {"drow", "duergar"}
    )


def _grips(actor: Combatant, target: Combatant) -> bool:
    """A Grappler hits whoever they hold more easily."""
    try:
        mine = json.loads(actor.resources_json or "{}")
        theirs = json.loads(target.resources_json or "{}")
    except (TypeError, ValueError):
        return False
    return "grappler" in mine.get("feats", []) and theirs.get("grappled_by") == actor.name


def _challenger(actor: Combatant) -> int | None:
    """Who a foe under Compelled Duel has to fight."""
    try:
        return json.loads(actor.resources_json or "{}")["holds"]["challenged"]["by"]
    except (TypeError, ValueError, KeyError):
        return None


def _sheet(item: Combatant) -> dict:
    try:
        return dict(json.loads(item.resources_json or "{}"))
    except (TypeError, ValueError):
        return {}


def _held_by(item: Combatant, state: str) -> int | None:
    """Who laid this state on the fighter."""
    facts = (_sheet(item).get("holds") or {}).get(state) or {}
    return facts.get("by")


def _path_edges(
    actor: Combatant, target: Combatant, everyone: Sequence[Combatant],
    mine: set[str], theirs: set[str],
) -> tuple[list[str], list[str]]:  # fmt: skip
    """What paths bring to an attack: an assassin's first strike, a paladin's vow, the pack
    behind a wolf-hearted barbarian (paths.py)."""
    from dndllm26.game.gear_fights import edges_from_gear

    good, bad = edges_from_gear(actor, target)
    if "ill_luck" in theirs and actor.side == "enemy":
        bad.append("Ill luck")
    if "fended" in mine and _held_by(actor, "fended") == target.id:
        bad.append("Multiattack Defense")
    if "taunted" in mine and _held_by(actor, "taunted") != target.id:
        bad.append("Taunting Step")
    if "read" in mine and _held_by(actor, "read") == target.id:
        bad.append("Clairvoyant Combatant")
    if actor.side != "party":
        return good, bad
    if "read" in theirs and _held_by(target, "read") == actor.id:
        good.append("Clairvoyant Combatant")
    if "sized_up" in theirs and _held_by(target, "sized_up") == actor.id:
        good.append("Studied Attacks")
    if "marked" in theirs and _held_by(target, "marked") == actor.id:
        if "precise_hunter" in _sheet(actor).get("traits", ()):
            good.append("Precise Hunter")
    if _sheet(actor).get("mounted") and in_melee(actor, target):
        from dndllm26.game.feat_acts import LARGE
        from dndllm26.game.monsters import HUGE

        if _key(target) not in LARGE | HUGE:
            good.append("Mounted")
    if "poised" in mine:
        good.append(str(((_sheet(actor).get("holds") or {}).get("poised") or {}).get("label")))
    if target.lane == "front" and any(
        "duplicity" in conditions_of(item)
        and (item is actor or int(_sheet(item).get("hero_level", 1)) >= 17)
        for item in everyone
    ):
        good.append("Invoke Duplicity")
    if "wild_shape" in mine and _runs_in_packs(actor) and target.lane == "front" and any(
        item is not actor and item.side == "party" and item.lane == "front" and item.current_hp > 0
        for item in everyone
    ):  # fmt: skip
        good.append("Pack Tactics")
    if "vowed" in theirs and _held_by(target, "vowed") == actor.id:
        good.append("Vow of Enmity")
    if target.lane == "front" and any(
        item is not actor and item.side == "party" and item.current_hp > 0
        and "wolf_rage" in conditions_of(item)
        for item in everyone
    ):  # fmt: skip
        good.append("The pack")
    if "avenger" in mine and {"frightened", "fleeing"} & theirs:
        good.append("Avenging Angel")
    sheet = _sheet(actor)
    if sheet.get("subclass") == "assassin" and not _sheet(target).get("has_acted"):
        good.append("Assassinate")
    feint = (sheet.get("path_turn") or {}).get("feint")
    if feint and feint[0] == target.id:
        good.append("Feint")
    return good, bad


def _runs_in_packs(actor: Combatant) -> bool:
    from dndllm26.game.wild_shape import form_of

    form = form_of(actor)
    return form is not None and form.pack


def in_melee(actor: Combatant, target: Combatant) -> bool:
    """Close enough to strike by hand."""
    return actor.lane == "front" and target.lane == "front"


def crowded(actor: Combatant, everyone: Sequence[Combatant]) -> bool:
    """A foe is close enough to spoil this one's aim."""
    return actor.lane == "front" and any(
        item.side != actor.side
        and item.lane == "front"
        and not item.defeated
        and item.current_hp > 0
        and not (HELPLESS | {"stunned", "entranced"}) & conditions_of(item)
        for item in everyone
    )


def swing_edges(
    actor: Combatant,
    target: Combatant,
    everyone: Sequence[Combatant],
    *,
    melee: bool,
    ranged: bool = False,
    blurred: bool = False,
    shot: bool = False,
) -> tuple[list[str], list[str]]:
    """What gives this attack advantage, and what gives it disadvantage, each named."""
    mine, theirs = conditions_of(actor), conditions_of(target)
    good = [label for state, label in TARGET_OPEN.items() if state in theirs]
    bad = [label for state, label in ACTOR_SPOILED.items() if state in mine]
    good += [label for state, label in ACTOR_FAVORED.items() if state in mine]
    bad += [label for state, label in TARGET_WARDED.items() if state in theirs]
    if "good_ward" in theirs and _key(actor) and kind_of(_key(actor)) in OUTSIDERS:
        bad.append("Warded against its kind")
    if "challenged" in mine and _challenger(actor) not in {None, target.id}:
        bad.append("Bound to a duel")
    if "hidden" in mine:
        good.append("Hidden")
    if "distracted" in theirs and actor.side == "party":
        good.append("Help")
    if "prone" in theirs:
        (good if melee else bad).append("Prone" if melee else "Prone, from afar")
    if _key(actor) in PACK and any(
        other is not actor
        and other.side == actor.side
        and not other.defeated
        and other.current_hp > 0
        and _key(other) in PACK
        for other in everyone
    ):
        good.append("Pack")
    if "grappled" in theirs and _grips(actor, target):
        good.append("Grappler")
    if "in_darkness" in mine and "in_darkness" not in theirs:
        if actor.side == "party" and not sees_by_night(target):
            pass  # both are fighting blind: it evens out
        else:
            bad.append("In the dark")
    if "in_darkness" in theirs and sees_by_night(actor):
        good.append("In the dark")
    if "hidden" in theirs:
        bad.append("Can't see them")
    if "dodging" in theirs:
        bad.append("Dodging")
    if blurred:
        bad.append("Blurred")
    if shot and _sheet(actor).get("windy"):  # a weapon's shot or throw, not a spell
        bad.append("Strong wind")
    if "under_water" in mine and (shot or (melee and _sheet(actor).get("slowed_by_water"))):
        bad.append("Under water")
    if ranged and crowded(actor, everyone):
        bad.append("Shooting in melee")
    more, less = _path_edges(actor, target, everyone, mine, theirs)
    if "boon_truesight" in _sheet(actor).get("feats", ()):  # nothing hides from truesight
        veils = {*(TARGET_WARDED[state] for state in VEILS), "In the dark", "Can't see them"}
        bad = [label for label in bad if label not in veils]
    return [*good, *more], [*bad, *less]


def roll_swing(
    bonus: int,
    good: Sequence[str],
    bad: Sequence[str],
    *,
    dice: RandomSource | None = None,
    roll: Callable[..., RollResult] = roll_formula,
) -> RollResult:
    """The attack roll: one d20, or two when it's tilted one way. `roll` is what rolls a die."""
    formula = f"1d20{bonus:+d}" if bonus else "1d20"
    first = roll("1d20", random_source=dice).total
    if bool(good) == bool(bad):
        return RollResult(formula, [first], bonus, first + bonus)
    second = roll("1d20", random_source=dice).total
    kept = max(first, second) if good else min(first, second)
    return RollResult(formula, [kept], bonus, kept + bonus)


def helpless_hit(target: Combatant, *, melee: bool) -> bool:
    """A blow struck up close at someone paralyzed or asleep is a critical hit."""
    return melee and bool(HELPLESS & conditions_of(target))


def edge_line(good: Sequence[str], bad: Sequence[str]) -> str:
    if good and bad:
        return f"Advantage ({', '.join(good)}) and disadvantage ({', '.join(bad)}) cancel out"
    if good:
        return f"Advantage: {', '.join(good)}"
    if bad:
        return f"Disadvantage: {', '.join(bad)}"
    return ""
