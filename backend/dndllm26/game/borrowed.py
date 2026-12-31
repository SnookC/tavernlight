"""Shapes that spells lend, by the 2024 rules: Polymorph and True Polymorph on a friend or oneself,
Animal Shapes on the whole company, and Shapechange.

Whoever wears a borrowed shape keeps their hit points and their mind. Everything else is the creature's:
armour, attacks and body, with temporary hit points equal to the creature's own on top. Class features
wait until the shape is gone, and only Shapechange leaves a caster their spells. A Polymorph is over when
its temporary hit points are.

Wild Shape (wild_shape.py) is another matter: a druid stays a druid in it.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from typing import Any

from sqlalchemy.orm import object_session
from sqlmodel import Session, col, select

from dndllm26.db.models import Character, Combatant, Encounter, GameEvent
from dndllm26.game.beasts import BEASTS, SEEN, Beast, shape_named
from dndllm26.game.catalog import ability_modifier
from dndllm26.game.challenge import CHALLENGE
from dndllm26.game.damage_types import temper
from dndllm26.game.edges import conditions_of, helpless_hit, roll_swing, swing_edges
from dndllm26.game.elixirs import TEMP_HP
from dndllm26.game.path_fights import Scene, foe_saves
from dndllm26.game.spell_effects import Casting, marked_bonus
from dndllm26.game.spell_states import (
    add_state,
    attack_shift,
    defense,
    drop_state,
    key_of,
    sheet_of,
    strike,
    write,
)
from dndllm26.game.wild_shape import FORM, FORM_AC, RUN_UP, SHAPE, STORY, form_of

LENT = "lent_shape"  # on the fighter's sheet: which spell, whose, and when the breath is back
WORN = "polymorphed"  # the state that shows it

# What a caster has to know, and the button it gives in a fight. The sheep keeps its own.
TAUGHT_BY = {
    "beast_friend": "polymorph",
    "wild_friends": "animal_shapes",
    "another_shape": "shapechange",
    "any_friend": "true_polymorph",
}
FROM_PARENT = {parent: key for key, parent in TAUGHT_BY.items()}
KEEPS_MAGIC = "another_shape"
FRAIL = "beast_friend"  # over when the temporary hit points are
PREFIX = "into:"
_CASTERS = frozenset({"Bard", "Cleric", "Druid", "Sorcerer", "Warlock", "Wizard"})
MOST_BUTTONS = 3


def parent(key: str) -> str:
    """The spell on the caster's list that this button is cast from."""
    return TAUGHT_BY.get(key, key)


def lent(item: Combatant) -> dict[str, Any] | None:
    """What is known about the shape a spell has put on this fighter, or None."""
    if SHAPE not in conditions_of(item):
        return None
    held = sheet_of(item).get(LENT)
    return held if isinstance(held, dict) else None


def keeps_magic(item: Combatant) -> bool:
    held = lent(item)
    return held is None or held.get("spell") == KEEPS_MAGIC


# --- Which shapes ---------------------------------------------------------------------------------


def shapes_for(key: str, level: int, seen: Sequence[str] = ()) -> list[str]:
    """The shapes worth a button, the fiercest first and one with wings among them. Shapechange and True
    Polymorph take any creature of the caster's or the friend's level, but Shapechange only one that has
    been seen, and never a thing or one of the dead."""
    most = 4 if key == "wild_friends" else level
    found = {
        one: beast for one, beast in BEASTS.items()
        if beast.challenge <= most and beast.fights
        and (key != "wild_friends" or beast.size in {"tiny", "small", "medium", "large"})
    }  # fmt: skip
    if key in {"another_shape", "any_friend"}:
        for one in seen:
            shape = _creature(one, most)
            if shape is not None:
                found[f"{SEEN}{one}"] = shape
    order = sorted(found, key=lambda one: (-_worth(found[one]), found[one].name))
    first = order[: MOST_BUTTONS - 1]
    wings = next((one for one in order if found[one].flies and one not in first), None)
    if any(found[one].flies for one in first) or wings is None:
        return order[:MOST_BUTTONS]
    return [*first, wings]


def _worth(shape: Beast) -> float:
    """Its blows, its hide, and what it breathes."""
    from dndllm26.game.casting import _average

    fire = _average(shape.breath[0]) / 2 if shape.breath else 0
    extra = _average(shape.rider[0]) * shape.swings if shape.rider else 0
    return (shape.might + extra + fire) * (1 + shape.attack / 20) + shape.hp / 8


def _creature(key: str, most: float) -> Beast | None:
    from dndllm26.game.monsters import kind_of

    if key not in CHALLENGE or CHALLENGE[key] > most or kind_of(key) in {"construct", "undead"}:
        return None
    shape = shape_named(f"{SEEN}{key}")
    return None if any(shape.name == beast.name for beast in BEASTS.values()) else shape


def creatures_seen(session: Session, campaign_id: int) -> list[str]:
    """Every kind of creature this party has stood across from, or read up on."""
    fights = select(Encounter.id).where(Encounter.campaign_id == campaign_id)
    sheets = session.exec(
        select(Combatant.resources_json).where(
            col(Combatant.encounter_id).in_(fights), Combatant.side == "enemy"
        )
    ).all()
    read = session.exec(
        select(GameEvent.payload_json).where(
            GameEvent.campaign_id == campaign_id, GameEvent.event_type == "foe_studied"
        )
    ).all()
    found = [str(json.loads(sheet or "{}").get("enemy_key") or "") for sheet in (*sheets, *read)]
    return [key for key in dict.fromkeys(found) if key]


def about(shape: Beast) -> str:
    """The shape in a line, for the button."""
    parts = [f"{shape.hp} temporary HP", shape.text]
    if shape.rider:
        parts.append(f"{shape.rider[0]} {shape.rider[1]} on top")
    if shape.breath:
        parts.append(f"{shape.breath[3]} ({shape.breath[0]})")
    return ", ".join(part for part in parts if part)


def a(name: str) -> str:
    return f"{'an' if name[:1].upper() in 'AEIOU' else 'a'} {name.lower()}"


def buttons(
    button: dict[str, Any], key: str, character: Character, hero: Combatant,
    everyone: Sequence[Combatant],
) -> list[dict[str, Any]]:  # fmt: skip
    """The spell's button, once for each shape worth taking."""
    free = [item for item in everyone if can_change(item)]
    if key == "another_shape":
        free = [item for item in free if item is hero]
    if key == "wild_friends":
        free = [item for item in free if _willing(item, hero)]
    if not free:
        return []
    session = object_session(hero)
    seen: list[str] = []
    if session is not None and key in {"another_shape", "any_friend"}:
        seen = creatures_seen(session, character.campaign_id)  # type: ignore[arg-type]
    whom = {"another_shape": "You become", "wild_friends": "Your friends become"}
    made = []
    for shape in shapes_for(key, character.level, seen):
        form = shape_named(shape)
        made.append({
            **button,
            "id": f"{PREFIX}{key}:{shape}",
            "label": f"{button['label']}: {form.name}",
            "description": f"{whom.get(key, 'A friend, or you, will be')} {a(form.name)}: {about(form)}",
            **({"only_targets": [item.id for item in free]} if key.endswith("_friend") else {}),
        })  # fmt: skip
    return made


def can_change(item: Combatant) -> bool:
    return (
        item.side == "party" and item.character_id is not None and not item.defeated
        and item.current_hp > 0 and SHAPE not in conditions_of(item)
    )  # fmt: skip


def _willing(item: Combatant, caster: Combatant) -> bool:
    """Animal Shapes takes in whoever wants to: a caster would lose their spells by it."""
    session = object_session(item)
    who = session.get(Character, item.character_id) if session and item.character_id else None
    casts = who is not None and who.character_class in _CASTERS
    return item is not caster and can_change(item) and not casts


# --- Putting it on, and taking it off -------------------------------------------------------------


def lend(c: Casting, target: Combatant | None) -> list[Combatant]:
    """The spell takes hold. Returns whoever it changed."""
    form = shape_named(c.shape)
    if c.key == "wild_friends":
        whom = [item for item in c.everyone if _willing(item, c.caster)]
    elif c.key == "another_shape" or target is None or not can_change(target):
        whom = [c.caster] if can_change(c.caster) else []
    else:
        whom = [target]
    if whom:
        c.events.append(f"{c.caster.name} casts {c.spell.name}.")
    for one in whom:
        pool = put_on(one, c.shape, c.key, c.caster)
        c.events.append(f"{one.name} becomes {a(form.name)} (AC {form.ac}, {pool} temporary HP).")
    if not whom:
        c.events.append(f"{c.spell.name} finds nobody to change.")
    return whom


def put_on(item: Combatant, shape: str, spell: str, caster: Combatant) -> int:
    """The shape itself. Returns the temporary hit points on top."""
    form, sheet = shape_named(shape), sheet_of(item)
    sheet[FORM], sheet[FORM_AC], sheet[RUN_UP] = shape, form.ac, True
    sheet[LENT] = {"spell": spell, "by": caster.id}
    # One that was put on before the fight has been through something already.
    pool = int(sheet.get(TEMP_HP, 0) or 0)
    sheet[TEMP_HP] = pool if pool and sheet.get(STORY) else max(pool, form.hp)
    write(item, sheet)
    add_state(item, SHAPE)
    add_state(item, WORN)
    return sheet[TEMP_HP]


def take_off(item: Combatant, events: list[str]) -> None:
    """The borrowed shape is gone, with whatever is left of its temporary hit points."""
    sheet = sheet_of(item)
    held = sheet.pop(LENT, None)
    if not isinstance(held, dict):
        return
    for flag in (FORM, FORM_AC, RUN_UP, TEMP_HP, STORY):
        sheet.pop(flag, None)
    write(item, sheet)
    drop_state(item, SHAPE)
    drop_state(item, WORN)
    events.append(f"{item.name} is back in their own shape.")
    _lets_go(item, held)


def _lets_go(item: Combatant, held: dict[str, Any]) -> None:
    """Nobody has to hold on to a spell that is over."""
    session = object_session(item)
    if session is None:
        return
    caster = session.get(Combatant, held.get("by"))
    if caster is None:
        return
    sheet = sheet_of(caster)
    if (sheet.get("concentrating") or {}).get("spell") == held.get("spell"):
        sheet.pop("concentrating")
        write(caster, sheet)
        session.add(caster)


def worn_through(item: Combatant, events: list[str]) -> None:
    """A Polymorph is over when its temporary hit points are."""
    held = lent(item)
    if held and held.get("spell") == FRAIL and not sheet_of(item).get(TEMP_HP):
        events.append(f"The {_name(item)} can take no more.")
        take_off(item, events)


def _name(item: Combatant) -> str:
    form = form_of(item)
    return form.name.lower() if form else "shape"


def body_save(item: Combatant) -> int | None:
    """What a borrowed body adds to a Constitution save."""
    form = form_of(item) if lent(item) else None
    return ability_modifier(form.scores[2]) if form else None


# --- Fighting in it -------------------------------------------------------------------------------


def strikes(scene: Scene, actor: Combatant, target: Combatant, rolled: int | None = None) -> None:
    """All its blows, one after another. `rolled` is the player's own d20, for the first."""
    from dndllm26.game.caster_paths import beast_landed
    from dndllm26.game.gear_fights import cover
    from dndllm26.game.mercy import stayed
    from dndllm26.game.path_acts import in_reach

    form = form_of(actor)
    if form is None:
        return
    for swing in range(form.swings):
        if form_of(actor) is not form or actor.current_hp <= 0:
            return
        if target.defeated:
            rest = scene.foes() if form.flies else in_reach(scene.foes())
            if not rest:
                return
            target = min(rest, key=lambda foe: foe.current_hp)
        good, bad = swing_edges(actor, target, scene.everyone, melee=True)
        shot = roll_swing(form.attack, good, bad, roll=scene.roll)
        natural = shot.rolls[0]
        if rolled is not None and swing == 0:
            natural = rolled
            if bool(good) != bool(bad):
                other = scene.d("1d20")
                natural = max(rolled, other) if good else min(rolled, other)
        total = natural + form.attack + attack_shift(actor, target, scene.roll)
        aim = defense(target, target.armor_class) + cover(target, melee=True)
        for state in ("sapped", "hidden"):
            drop_state(actor, state)
        if natural == 1 or (natural != 20 and total < aim):
            scene.tell(f"{actor.name}, the {form.name.lower()}, misses {target.name}.")
            continue
        sure = natural == 20 or helpless_hit(target, melee=True)
        dice = form.also[0] if swing and form.also else form.damage
        hurt = _hurts(scene, target, dice, form.kind, sure) + marked_bonus(
            actor, target, scene.roll
        )
        if form.venom:
            hurt += _hurts(scene, target, form.venom, "poison", sure)
        if form.rider:
            hurt += _hurts(scene, target, *form.rider, sure)
        strike(target, hurt)
        scene.tell(
            f"{actor.name}, the {form.name.lower()}, hits {target.name} for {hurt} damage"
            + (" (critical)" if sure else "")
            + (", and it falls." if target.defeated else ".")
        )
        stayed(scene.session, scene.encounter.campaign_id, target, scene.events, melee=True)
        beast_landed(scene, actor, target)


def _hurts(scene: Scene, foe: Combatant, dice: str, kind: str, critical: bool) -> int:
    amount = scene.d(dice)
    if critical and "d" in dice:
        amount += scene.d(dice.partition("+")[0].partition("-")[0])
    return temper(key_of(foe), max(0, amount), (kind,))[0]


def breath_ready(actor: Combatant) -> bool:
    form, held = form_of(actor), lent(actor)
    return bool(form and form.breath and held and not held.get("wait"))


def breathe(scene: Scene, actor: Combatant) -> None:
    """A dragon's breath, from whoever happens to be the dragon."""
    form = form_of(actor)
    if form is None or form.breath is None:
        return
    dice, dc, again, how, lane = form.breath
    caught = scene.foes(lane or "") or scene.foes()
    amount = scene.d(dice)
    parts = []
    for foe in caught:
        saved = foe_saves(scene, foe, form.breath_save, dc)
        hurt, _verdict = temper(
            key_of(foe), amount // 2 if saved else amount, (form.breath_kind or "fire",)
        )
        strike(foe, hurt)
        parts.append(f"{foe.name} {hurt}" + (" and falls" if foe.defeated else ""))
    how = how.removesuffix(" over the party").removesuffix(" into the party")
    scene.tell(f"{actor.name} {how} ({amount}): {', '.join(parts) or 'nobody is caught in it'}.")
    wait = 1
    while again is not None and wait < 10 and scene.d("1d6") < again:
        wait += 1
    sheet = sheet_of(actor)
    sheet[LENT] = {**sheet[LENT], "wait": 99 if again is None else wait}
    write(actor, sheet)


def another_round(item: Combatant) -> None:
    """The fire gathers again."""
    held = lent(item)
    if held and held.get("wait"):
        sheet = sheet_of(item)
        sheet[LENT] = {**held, "wait": int(held["wait"]) - 1}
        write(item, sheet)


def takes_turn(scene: Scene, actor: Combatant, target: Combatant) -> None:
    """A companion in a borrowed shape knows what to do with it."""
    if breath_ready(actor) and len(scene.foes()) > 1:
        breathe(scene, actor)
        return
    strikes(scene, actor, target)


# --- The hero's own buttons -----------------------------------------------------------------------


def _strike(scene, hero, _character, target, total) -> None:
    form = form_of(hero)
    if target is not None and form is not None:
        strikes(scene, hero, target, total - form.attack)


def _breathe(scene, hero, _character, _target, _total) -> None:
    breathe(scene, hero)


def _off(scene, hero, _character, _target, _total) -> None:
    take_off(hero, scene.events)


SHAPE_ACTS: dict[str, Any] = {
    "shape_strike": _strike, "shape_breath": _breathe, "shape_off": _off,
}  # fmt: skip
# All that is left to do for somebody who is a beast by a spell.
AS_A_BEAST = (
    "shape_strike", "shape_breath", "move_lane", "dodge", "help", "study", "disengage", "hide",
    "improvise", "demand_surrender", "surrender", "flee", "shape_off",
)  # fmt: skip


def shape_offers(key: str, hero: Combatant) -> bool:
    if lent(hero) is None:
        return False
    return breath_ready(hero) if key == "shape_breath" else True


def shape_dice(key: str, hero: Combatant) -> str:
    form = form_of(hero)
    if form is None or key == "shape_off":
        return ""
    if key == "shape_strike":
        return f"1d20{form.attack:+d}"
    return ""


def shape_blurb(key: str, hero: Combatant) -> str:
    """What the blow or the breath does, for the button."""
    form = form_of(hero)
    if form is None:
        return ""
    if key == "shape_breath" and form.breath:
        dice, dc, _again, _how, lane = form.breath
        whom = "The foes in front" if lane else "Every foe"
        return (
            f"{whom}: {dice} {form.breath_kind or 'fire'}, half on a {form.breath_save.title()} save "
            f"(DC {dc})"
        )
    if key == "shape_strike":
        rider = f" and {form.rider[0]} {form.rider[1]}" if form.rider else ""
        return f"{form.text}{rider}"
    return ""
