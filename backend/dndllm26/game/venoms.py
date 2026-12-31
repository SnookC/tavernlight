"""The poisons of the 2024 rules: what they cost, who sells them, and what they do.

One for a wound goes on a blade as a bonus action and works with the next cut. A powder is blown into
somebody's face. What has to be eaten or touched is for the story: "I slip truth serum into his wine."
A venomous beast that has been slain can be milked, with a poisoner's kit and a steady hand.
"""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from sqlmodel import Session, col, select

from dndllm26.db.models import Character, Combatant, Encounter, GameEvent, Turn, WorldState
from dndllm26.game.damage_types import temper
from dndllm26.game.dice import RandomSource, roll_formula

SHELF = "Poisons"
SHADY = "shady"  # a shop with something under the counter


@dataclass(frozen=True)
class Venom:
    name: str
    gold: int
    how: str  # injury, inhaled, contact or ingested
    dc: int
    text: str  # what it does, for the shelf and the storyteller
    dice: str = ""
    half: bool = False  # a save takes half
    sick: bool = False  # poisoned
    sleeps: str = ""  # "": never; "always", or "badly" when the save fails by 5 or more
    blinds: bool = False
    holds: bool = False  # paralyzed


def _v(name: str, gold: int, how: str, dc: int, text: str, **more: Any) -> Venom:
    return Venom(name, gold, how, dc, text, **more)


VENOMS: dict[str, Venom] = {
    one.name: one for one in (
        _v("serpent venom", 200, "injury", 11, "3d6 poison damage, half on a save", dice="3d6", half=True),
        _v("spider's sting", 200, "injury", 13, "poisoned for an hour, and asleep if the save fails by 5 or more",
           sick=True, sleeps="badly"),
        _v("wyvern poison", 1200, "injury", 14, "7d6 poison damage, half on a save", dice="7d6", half=True),
        _v("purple worm poison", 2000, "injury", 21, "10d6 poison damage, half on a save", dice="10d6", half=True),
        _v("malice", 250, "inhaled", 15, "poisoned and blinded for an hour", sick=True, blinds=True),
        _v("essence of ether", 300, "inhaled", 15, "asleep for 8 hours, or until hurt or shaken awake", sick=True,
           sleeps="always"),
        _v("burnt othur fumes", 500, "inhaled", 13, "3d6 poison damage, then 1d6 more each turn until three saves are made",
           dice="3d6"),
        _v("crawler mucus", 200, "contact", 13, "paralyzed for up to a minute", sick=True, holds=True),
        _v("oil of taggit", 400, "contact", 13, "unconscious for a day, or until hurt", sick=True, sleeps="always"),
        _v("assassin's blood", 150, "ingested", 10, "1d12 poison damage and a day of sickness, or half the damage",
           dice="1d12", half=True, sick=True),
        _v("truth serum", 150, "ingested", 11, "for an hour they can't knowingly tell a lie", sick=True),
        _v("pale tincture", 250, "ingested", 16, "1d6 poison damage a day that no healing touches, until seven saves are made",
           dice="1d6", sick=True),
        _v("torpor", 600, "ingested", 15, "sick and slow, at half speed, for 4d6 hours", sick=True),
        _v("midnight tears", 1500, "ingested", 17, "nothing at all until midnight, and then 9d6 poison damage, half on a save",
           dice="9d6", half=True),
    )
}  # fmt: skip
HOW = {
    "injury": "for a blade or an arrow: a bonus action in a fight, and it works with the next cut",
    "inhaled": "a powder: blow it in a foe's face in a fight",
    "contact": "to smear on something they will touch, in the story",
    "ingested": "for food or drink, in the story",
}
GOODS = tuple((one.name, one.gold * 100, SHELF, 1) for one in VENOMS.values())
USES = {
    one.name: f"{HOW[one.how][0].upper()}{HOW[one.how][1:]}. Constitution save, DC {one.dc}: {one.text}."
    for one in VENOMS.values()
}


# --- Who sells them -------------------------------------------------------------------------------

_UNDERWORLD = re.compile(
    r"\b(?:black market|thieves'? (?:guild|den|market)|smugglers?'?s?|underworld|poisoner(?:'s)?|assassins?'?|"
    r"fence(?:'s)? (?:shop|den|cellar|back room)|back[- ]alley (?:shop|dealer|apothecary)|under the counter|shady (?:shop|dealer))\b",
    re.I,
)  # fmt: skip


def knows_people(character: Character) -> bool:
    """Contacts of the right sort: a rogue, a criminal, or a poisoner by trade."""
    from dndllm26.game.backgrounds import background_of
    from dndllm26.game.feats import has_feat

    return (
        character.character_class == "Rogue"
        or background_of(character.resources_json) == "criminal"
        or has_feat(character, "poisoner")
        or "poisoner's kit" in character.inventory_json.casefold()
    )


def under_the_counter(session: Session, campaign_id: int, kinds: frozenset[str]) -> bool:
    """Whether this shop has poisons for these customers: the law is against it."""
    if not kinds & {"potions", "general", "magic"}:
        return False
    state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first()
    told = session.exec(
        select(Turn.content)
        .where(Turn.campaign_id == campaign_id, Turn.speaker == "DM")
        .order_by(col(Turn.id).desc())
        .limit(2)
    ).all()
    if _UNDERWORLD.search(" ".join([state.current_location if state else "", *told])):
        return True
    party = session.exec(select(Character).where(Character.campaign_id == campaign_id)).all()
    return bool(kinds & {"potions"}) and any(knows_people(one) for one in party)


# --- In a fight -------------------------------------------------------------------------------------

COAT, BLOW = "coat_", "blow_"
ON_BLADE = "venom"  # on the fighter's sheet: what is on the blade


def venom_action(action_id: str) -> Venom | None:
    """The poison that a fight button uses, or None."""
    for prefix, how in ((COAT, "injury"), (BLOW, "inhaled")):
        if action_id.startswith(prefix):
            found = VENOMS.get(action_id.removeprefix(prefix).replace("_", " "))
            return found if found and found.how == how else None
    return None


def slug(venom: Venom) -> str:
    return (COAT if venom.how == "injury" else BLOW) + venom.name.replace(" ", "_")


def for_a_fight(character: Character, hero: Combatant) -> list[tuple[Venom, int]]:
    """The poisons in the pack that a fight has a use for, with how many there are."""
    from dndllm26.game.edges import conditions_of
    from dndllm26.game.feat_fights import grip_of
    from dndllm26.game.treasury import carried

    cuts = grip_of(character).kind in {"piercing", "slashing"}
    dry = "coated" not in conditions_of(hero)
    return [
        (VENOMS[name], count) for name, count in carried(character)
        if name in VENOMS and (
            VENOMS[name].how == "inhaled" or (VENOMS[name].how == "injury" and cuts and dry)
        )
    ]  # fmt: skip


def buttons(character: Character, hero: Combatant, *, bonus_spent: bool) -> list[dict[str, Any]]:
    found = []
    for venom, count in for_a_fight(character, hero):
        blade = venom.how == "injury"
        if blade and bonus_spent:
            continue
        found.append({
            "id": slug(venom),
            "label": f"{'Poison the Blade' if blade else 'Blow a Powder'}: {venom.name[0].upper()}{venom.name[1:]}",
            "target_type": "self" if blade else "enemy",
            "requires_target": not blade,
            "description": (
                f"{'Your next cut or stab' if blade else 'Constitution save'}, DC {venom.dc}: {venom.text}"
                + (" · Bonus action: you still get your action" if blade else "")
            ),
            "resource": f"{count} in your pack",
            **({"bonus": True} if blade else {}),
        })  # fmt: skip
    return found


def dose_named(words: str, legal: set[str]) -> str:
    """The poison button that some typed words mean, or ""."""
    low = words.casefold().replace("’", "'")
    if not _USES_IT.search(low):
        return ""
    found = (slug(one) for name, one in VENOMS.items() if name in low)
    return next((button for button in found if button in legal), "")


def coat(actor: Combatant, venom: Venom, events: list[str]) -> None:
    from dndllm26.game.spell_states import add_state, sheet_of, write

    write(actor, {**sheet_of(actor), ON_BLADE: venom.name})
    add_state(actor, "coated")
    events.append(f"{actor.name} coats the blade with {venom.name}.")


def on_the_blade(actor: Combatant) -> Venom | None:
    """What the blade is coated with, wiped off by the asking. None for a common poison."""
    from dndllm26.game.spell_states import sheet_of, write

    sheet = sheet_of(actor)
    name = sheet.pop(ON_BLADE, None)
    if name:
        write(actor, sheet)
    return VENOMS.get(str(name or ""))


def takes_hold(
    venom: Venom, foe: Combatant, events: list[str], dice: RandomSource | None = None
) -> int:
    """The foe makes its save. Returns the damage, past its resistances; the states are laid on it."""
    from dndllm26.game.bosses import foe_save_bonus
    from dndllm26.game.spell_states import add_state, key_of, sheet_of, write

    key, title = key_of(foe), f"{venom.name[0].upper()}{venom.name[1:]}"
    if temper(key, 10, ("poison",))[1] == "immune":
        events.append(f"{title} does nothing to {foe.name}.")
        return 0
    save = roll_formula("1d20", random_source=dice).total + foe_save_bonus(foe, "constitution")
    made = save >= venom.dc
    hurt = 0
    if venom.dice and (venom.half or not made):
        rolled = roll_formula(venom.dice, random_source=dice).total
        hurt = temper(key, rolled // 2 if made else rolled, ("poison",))[0]
    marks = []
    if not made:
        if venom.sick:
            add_state(foe, "poisoned")
            marks.append("poisoned")
        if venom.sleeps == "always" or (venom.sleeps == "badly" and save <= venom.dc - 5):
            add_state(foe, "sleeping")
            marks.append("asleep")
        if venom.blinds:
            add_state(foe, "blinded")
            marks.append("blinded")
        if venom.name == "burnt othur fumes":
            write(foe, {**sheet_of(foe), "fumes": 0})
            marks.append("choking")
    told = [f"{hurt} poison damage"] if hurt else []
    told += [f"it is {' and '.join(marks)}"] if marks else []
    events.append(
        f"{title}, Constitution save {save} against DC {venom.dc}: "
        + (", ".join(told) if told else f"{foe.name} shakes it off")
        + "."
    )
    return hurt


def fumes(foe: Combatant, events: list[str], dice: RandomSource | None = None) -> bool:
    """Burnt othur fumes go on until three saves are made. True if they finish the foe."""
    from dndllm26.game.bosses import foe_save_bonus
    from dndllm26.game.spell_states import key_of, sheet_of, write

    sheet = sheet_of(foe)
    if "fumes" not in sheet:
        return False
    save = roll_formula("1d20", random_source=dice).total + foe_save_bonus(foe, "constitution")
    if save >= VENOMS["burnt othur fumes"].dc:
        sheet["fumes"] += 1
        if sheet["fumes"] >= 3:
            sheet.pop("fumes")
            events.append(f"{foe.name} breathes freely again.")
        write(foe, sheet)
        return False
    hurt = temper(key_of(foe), roll_formula("1d6", random_source=dice).total, ("poison",))[0]
    foe.current_hp = max(0, foe.current_hp - hurt)
    foe.defeated = foe.current_hp == 0
    events.append(
        f"{foe.name} chokes on the fumes ({hurt} poison damage)"
        + (" and falls." if foe.defeated else ".")
    )
    return foe.defeated


# --- In the story ----------------------------------------------------------------------------------

_USES_IT = re.compile(
    r"\b(?:put|puts|pour\w*|slip\w*|mix\w*|add\w*|smear\w*|coat\w*|rub\w*|spread\w*|blow\w*|drop\w*|drip\w*|stir\w*|spik\w*|"
    r"lac(?:e|es|ing)|dose|use|using|give|feed|sprinkle\w*|paint\w*|brush\w*|poison)\b", re.I,
)  # fmt: skip
_ASKS = re.compile(
    r"\?\s*$|\b(?:buy|sell|price|cost|how much|would|could|if i)\b|\bask\w* (?:about|for)\b", re.I
)


def used_in_words(session: Session, campaign_id: int, action: str) -> str:
    """ "I slip truth serum into his wine": the dose is gone, and the save is rolled, for when it gets
    where it should. Returns the line, or ""."""
    from dndllm26.game.combat import active_encounter
    from dndllm26.game.inventory import apply_inventory_changes
    from dndllm26.game.treasury import carried

    said = re.sub(r"[\"“][^\"”]*[\"”]", " ", action.replace("’", "'"))
    low = said.casefold()
    venom = next(
        (one for name, one in VENOMS.items() if re.search(rf"\b{re.escape(name)}\b", low)), None
    )
    if venom is None or not _USES_IT.search(said) or _ASKS.search(said):
        return ""
    if active_encounter(session, campaign_id):
        return ""
    party = session.exec(
        select(Character).where(Character.campaign_id == campaign_id).order_by(Character.id)
    ).all()
    owner = next(
        (one for one in party if any(name == venom.name for name, _n in carried(one))), None
    )
    if owner is None:
        return f"Nobody in the party has any {venom.name}."
    owner.inventory_json = json.dumps(
        apply_inventory_changes(json.loads(owner.inventory_json or "[]"), [], [venom.name])
    )
    session.add(owner)
    level = max((one.level for one in party), default=1)
    sure = 1 if level < 5 else 3 if level < 11 else 5
    natural = roll_formula("1d20").total
    made = natural + sure >= venom.dc
    end = "They fight it off" + (", with half the harm." if venom.half else ".")
    if venom.name == "midnight tears" and not made:
        end = "Nothing happens. Until midnight."
    return (
        f"{owner.name} uses a dose of {venom.name}. If it gets where it should: Constitution save {natural} + {sure} = "
        f"{natural + sure} against DC {venom.dc}. "
        + (end if made or venom.name == "midnight tears" else f"It works: {venom.text}.")
    )


# --- Milking the dead ------------------------------------------------------------------------------

HARVEST, HARVEST_DC = "venom_harvest", 20
_MILKS = re.compile(
    r"\b(?:harvest|extract|milk|collect|draw|drain|take|gather|squeeze)\w*\b[^.!?]{0,60}\b(?:venom|poison)\b|"
    r"\b(?:venom|poison) (?:glands?|sacs?)\b", re.I,
)  # fmt: skip
# Which dead creature gives which dose; any other venomous one gives a basic poison.
GIVES = {
    "wyvern": "wyvern poison", "purple_worm": "purple worm poison", "venomous_snake": "serpent venom",
    "giant_venomous_snake": "serpent venom", "couatl": "serpent venom", "spirit_naga": "serpent venom",
    "guardian_naga": "serpent venom", "medusa": "serpent venom", "giant_spider": "spider's sting",
    "phase_spider": "spider's sting", "spider": "spider's sting", "ettercap": "spider's sting", "drider": "spider's sting",
}  # fmt: skip


def _venomous(key: str) -> bool:
    from dndllm26.game.monsters import MONSTERS, kind_of

    one = MONSTERS.get(key)
    if key in GIVES:
        return True
    if one is None or kind_of(key) in {"humanoid", "construct", "undead"}:
        return False
    return any("poison" in str(part) for part in (one.rider, one.sting, one.toxin and "poison"))


def dead_and_venomous(session: Session, campaign_id: int) -> tuple[int, str] | None:
    """(the fallen creature's id, its key) from the last fight, as long as it hasn't been milked."""
    from dndllm26.game.combat import enemy_key

    fight = session.exec(
        select(Encounter)
        .where(Encounter.campaign_id == campaign_id)
        .order_by(col(Encounter.id).desc())
    ).first()
    if fight is None or fight.status != "victory":
        return None
    since = session.exec(
        select(Turn.id).where(
            Turn.campaign_id == campaign_id,
            Turn.speaker == "Player",
            Turn.created_at > fight.updated_at,
        )
    ).all()
    done = {
        json.loads(one).get("foe")
        for one in session.exec(
            select(GameEvent.payload_json).where(
                GameEvent.campaign_id == campaign_id, GameEvent.event_type == HARVEST
            )
        ).all()
    }
    if len(since) > 4:
        return None
    for foe in session.exec(
        select(Combatant).where(Combatant.encounter_id == fight.id, Combatant.side == "enemy")
    ).all():
        if not foe.defeated or foe.id in done:
            continue
        # A lone hero's wyvern may fight with a lesser creature's numbers: it's a wyvern all the same.
        named = re.sub(r"\W+", "_", foe.name.casefold()).strip("_")
        key = named if named in GIVES else enemy_key(foe)
        if _venomous(key):
            return int(foe.id or 0), key
    return None


def milks(action: str) -> bool:
    return bool(_MILKS.search(action)) and not action.rstrip().endswith("?")


def harvest_ahead(session: Session, campaign_id: int, action: str) -> str:
    """The hero goes to work on a dead wyvern: which one is written down, for the roll. Returns a line when it can't be
    done. No commit."""
    from dndllm26.game.campaigns import add_event

    if not milks(action) or (found := dead_and_venomous(session, campaign_id)) is None:
        return ""
    party = session.exec(select(Character).where(Character.campaign_id == campaign_id)).all()
    if not any("poisoner's kit" in one.inventory_json.casefold() for one in party):
        return "It takes a poisoner's kit to get venom out of a dead creature."
    add_event(session, campaign_id, HARVEST, {"foe": found[0], "key": found[1], "open": True})
    return ""


def _open_harvest(session: Session, campaign_id: int) -> GameEvent | None:
    last = session.exec(
        select(GameEvent)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == HARVEST)
        .order_by(col(GameEvent.id).desc())
    ).first()
    return last if last is not None and json.loads(last.payload_json).get("open") else None


def harvesting(session: Session, campaign_id: int) -> str:
    """The poison that the hero is after just now, or ""."""
    event = _open_harvest(session, campaign_id)
    return GIVES.get(str(json.loads(event.payload_json)["key"]), "basic poison") if event else ""


def settle_harvest(
    session: Session, campaign_id: int, gained: Sequence[str], outcome: str, margin: int
) -> tuple[list[str], str]:
    """After the scene: (what it still gives, the line). On a success one dose; by 5 short the venom is in the hero."""
    from dndllm26.game.inventory import apply_inventory_changes

    event = _open_harvest(session, campaign_id)
    if event is None or not outcome:
        return list(gained), ""
    facts = json.loads(event.payload_json)
    event.payload_json = json.dumps({**facts, "open": False})
    session.add(event)
    kept = [item for item in gained if not re.search(r"\b(?:venom|poison)\b", item, re.I)]
    hero = session.exec(
        select(Character).where(
            Character.campaign_id == campaign_id, Character.role == "protagonist"
        )
    ).first()
    if hero is None:
        return kept, ""
    dose = GIVES.get(str(facts["key"]), "basic poison")
    if "success" in outcome:
        hero.inventory_json = json.dumps(
            apply_inventory_changes(json.loads(hero.inventory_json or "[]"), [dose], [])
        )
        session.add(hero)
        return kept, f"{hero.name} has a dose of {dose}."
    if margin <= -5:
        venom = VENOMS.get(dose)
        hurt = roll_formula(venom.dice if venom and venom.dice else "1d4").total
        hero.current_hp = max(1, hero.current_hp - hurt)
        session.add(hero)
        return kept, (
            f"The gland bursts: the venom gets into a cut. {hero.name} takes {hurt} poison damage. "
            f"HP {hero.current_hp}/{hero.max_hp}."
        )
    return kept, "The gland is torn, and the venom is lost."
