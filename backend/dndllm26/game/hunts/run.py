"""A hunt, from the board in the inn to the last fight.

In town there are three things to find out about a beast, and each of them is good for something later: what it eats, what it
minds, where it sleeps. Then come the days on its trail. Every day the hunters try one thing, and get nearer, or let it know
that they're there: a beast that knows it's hunted does some hunting of its own. When they have it, they choose the ground, and
make it ready. A beast with a name doesn't stay to be killed: at half its strength it breaks away and goes home, and there it
turns round.

The rolls are the rules' own checks. The fight is the game's fight; the beast is one of the book's, with a name."""

from __future__ import annotations

import json
import random
from collections.abc import Sequence
from typing import Any

from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError, NotFoundError, ValidationError
from dndllm26.db.models import Character, Combatant, Encounter
from dndllm26.game.dice import RandomSource, roll_formula
from dndllm26.game.evening.common import coins, hero_of, into_the_pack, keep, latest
from dndllm26.game.hunts.beasts import BEAST, BEASTS, EDGES, OWN, Beast
from dndllm26.game.journeys.lands import LAND
from dndllm26.game.journeys.travel import (
    _day,
    _kept_here,
    _moves_to,
    _party,
    _ready,
    _tell,
    _up,
    _where,
)

STATE = "hunt"
SHOWN = 5  # beasts on the board at a time
WARY = 5  # it can't know any better than this that it's hunted
WEAPONS = ("bludgeoning", "piercing", "slashing")
HELD_BY = frozenset(
    {
        "restrained",
        "grappled",
        "paralyzed",
        "stunned",
        "stunned_long",
        "sleeping",
        "entranced",
        "petrified",
    }
)
VENOM = ((18, "3d6"), (14, "2d6"), (7, "1d8"), (1, "1d4"))
LORE = {
    "beast": "Nature", "dragon": "Nature", "ooze": "Nature", "plant": "Nature", "humanoid": "History", "giant": "History",
    "undead": "Religion", "fiend": "Religion", "celestial": "Religion",
}  # what to study for each kind, by the 2024 rules; everything else is Arcana  # fmt: skip
ASKS = {
    "eats": ("What it eats", "Persuasion", "Talk to the people it's been to see"),
    "minds": ("What it minds", "", "Look it up, and buy an old hunter a drink"),
    "sleeps": ("Where it sleeps", "Investigation", "Put the sightings on a map"),
}
WAYS = {
    "track": ("Follow the tracks", "Survival"),
    "water": ("Wait where it comes to drink", "Stealth"),
    "height": ("Climb up and have a look", "Athletics"),
    "bait": ("Lay out something it likes", "Animal Handling"),
    "lair": ("Go straight to where it sleeps", "Stealth"),
}
GROUND = {
    "pit": ("Dig a pit, with stakes in it", "Athletics", "It starts the fight hurt"),
    "net": ("Hang nets between the trees", "Sleight of Hand", "It starts the fight held fast, until it tears loose"),
    "bane": ("Put something in its food", "Medicine", "It starts the fight poisoned"),
    "wind": ("Lie down out of its wind, and wait", "Stealth", "You start hidden, and it's taken by surprise"),
    "way": ("Block its way home", "Survival", "It can't break away when it's hurt"),
}  # fmt: skip
ENDS = {
    "smith": "Take it to somebody who can make something of it",
    "sell": "Sell it whole to a collector",
    "leave": "Leave it where it lies, and sit with it a while",
}


# --- What is written down -------------------------------------------------------------------------------


def read(session: Session, campaign_id: int) -> dict[str, Any]:
    """How it stands, with the last fight already counted."""
    state = {
        "hunt": None,
        "taken": {},
        "tried": {},
        "known": {},
        **latest(session, campaign_id, STATE),
    }
    if state["hunt"] and state["hunt"]["fight"]:
        _count_the_fight(session, state["hunt"])
    return state


def _put(session: Session, campaign_id: int, state: dict[str, Any]) -> None:
    keep(session, campaign_id, STATE, state, alone=True)


def _count_the_fight(session: Session, hunt: dict[str, Any]) -> None:
    """What the last fight has made of the hunt. Nothing is written: the next step writes it down."""
    fight = session.get(Encounter, hunt["fight"])
    if fight is not None and fight.status == "active":
        return
    beast = _prey(session, fight) if fight else None
    hunt["fight"] = 0
    if fight is None or beast is None:
        hunt["stage"], hunt["ready"] = "trail", []
        return
    left = beast.current_hp / max(1, beast.max_hp) * hunt["left"]
    sheet = json.loads(beast.resources_json or "{}")
    if fight.status == "victory" and not sheet.get("fled"):
        hunt["stage"], hunt["left"] = "won", 0
    elif fight.status == "victory":
        hunt["stage"], hunt["left"] = "wounded", max(0.05, left)
    else:  # it's the one that's left standing
        hunt["stage"], hunt["left"] = "trail", min(1.0, left + 0.5)
        hunt["near"], hunt["wary"], hunt["ready"] = max(0, hunt["near"] - 2), 3, []


def _prey(session: Session, fight: Encounter) -> Combatant | None:
    for one in session.exec(select(Combatant).where(Combatant.encounter_id == fight.id)).all():
        if one.side == "enemy" and json.loads(one.resources_json or "{}").get("hunt"):
            return one
    return None


def out(session: Session, campaign_id: int) -> bool:
    """On its trail, and not at home any more."""
    hunt = latest(session, campaign_id, STATE).get("hunt")
    return bool(hunt and hunt["stage"] != "town")


def place_out_there(session: Session, campaign_id: int) -> str:
    hunt = latest(session, campaign_id, STATE).get("hunt")
    if not hunt or hunt["stage"] == "town":
        return ""
    beast = BEAST[hunt["key"]]
    return f"On the trail of {beast.name}, {LAND[beast.land].said}"


# --- The board --------------------------------------------------------------------------------------------


def _cost(beast: Beast) -> int:
    from dndllm26.game.combat import ENEMY_COSTS

    return ENEMY_COSTS[beast.kind]


def _levels(session: Session, campaign_id: int) -> int:
    rows = session.exec(select(Character.level).where(Character.campaign_id == campaign_id)).all()
    return sum(rows) or 1


def _share(beast: Beast, levels: int, known: Sequence[str] = ()) -> float:
    """How it stands against this party, with its size and its edge counted: 1 is as strong as they are."""
    return _cost(beast) * _strength(beast, levels) * (1 if "minds" in known else 1.2) / levels


def _match(beast: Beast, levels: int, known: Sequence[str] = ()) -> str:
    share = _share(beast, levels, known)
    return (
        "easy" if share < 0.5 else "fair" if share <= 0.7 else "hard" if share <= 1.25 else "beyond"
    )


def on_the_board(session: Session, campaign_id: int, taken: dict[str, Any]) -> list[Beast]:
    """The nearest to what this party can face, and never an empty board."""
    levels = _levels(session, campaign_id)
    left = [one for one in BEASTS if one.key not in taken]
    return sorted(sorted(left, key=lambda one: abs(_share(one, levels) - 0.7))[:SHOWN], key=_cost)


def bounty(session: Session, campaign_id: int, beast: Beast) -> int:
    """Three jobs' pay, and more for a beast that's worse than the party."""
    from dndllm26.game.jobs import PAY, _round

    hero = hero_of(session, campaign_id)
    pay = PAY[min(20, max(1, hero.level if hero else 1)) - 1]
    worse = min(1.6, max(0.5, _share(beast, _levels(session, campaign_id))))
    return _round(3 * pay * worse)


def take(session: Session, campaign_id: int, key: str) -> str:
    hero = _ready(session, campaign_id)
    state = read(session, campaign_id)
    if state["hunt"]:
        raise ConflictError(f"One at a time. You're after {BEAST[state['hunt']['key']].name}.")
    if why := _kept_here(session, campaign_id):
        raise ConflictError(why)
    beast = BEAST.get(key)
    if beast is None or beast not in on_the_board(session, campaign_id, state["taken"]):
        raise ValidationError("That isn't on the board.")
    state["hunt"] = {
        "key": key, "stage": "town", "home": "", "pay": bounty(session, campaign_id, beast), "near": 0, "wary": 0, "days": 0,
        "ready": [], "tried": [], "left": 1.0, "fight": 0, "log": [],
    }  # fmt: skip
    _put(session, campaign_id, state)
    line = f"{hero.name} takes the notice down: {beast.name}, {beast.what}. There's {state['hunt']['pay']:,} gp on it."
    _tell(session, campaign_id, line)
    session.commit()
    return line


def _hunt(state: dict[str, Any], *stages: str) -> tuple[dict[str, Any], Beast]:
    hunt = state["hunt"]
    if not hunt:
        raise ConflictError("You aren't after anything.")
    if hunt["stage"] not in stages:
        raise ConflictError("Not now.")
    return hunt, BEAST[hunt["key"]]


def _known(state: dict[str, Any], key: str) -> list[str]:
    return list(state["known"].get(key, []))


def lore_for(beast: Beast) -> str:
    from dndllm26.game.monsters import kind_of

    return LORE.get(kind_of(beast.kind), "Arcana")


def _dc(beast: Beast) -> int:
    cost = _cost(beast)
    return 12 if cost < 7 else 14 if cost < 14 else 15 if cost < 22 else 17


def _best(session: Session, campaign_id: int, skill: str) -> Character:
    from dndllm26.game.plain_checks import check_bonus

    return max(_party(session, campaign_id), key=lambda one: check_bonus(one, skill))


def _roll(who: Character, skill: str, dc: int, dice: RandomSource | None, *, edge: bool = False) -> tuple[int, str]:  # fmt: skip
    """By how much it's made or missed, and how to say so."""
    from dndllm26.game.plain_checks import skill_check

    total, _natural, shown = skill_check(who, skill, dice, edge=edge)
    return total - dc, f"{who.name}: {shown} against {dc}"


def ask(session: Session, campaign_id: int, what: str, dice: RandomSource | None = None) -> str:
    """One of the three things, once a day each."""
    _ready(session, campaign_id)
    state = read(session, campaign_id)
    hunt, beast = _hunt(state, "town")
    if what not in ASKS:
        raise ValidationError("Nobody could tell you that.")
    if why := _kept_here(session, campaign_id):
        raise ConflictError(why)
    known, day = _known(state, beast.key), _day(session, campaign_id)
    if what in known:
        raise ConflictError("You know that already.")
    if [what, day] in hunt["tried"]:
        raise ConflictError("Not again today. Sleep on it.")
    hunt["tried"] = [*[one for one in hunt["tried"] if one[1] == day], [what, day]]
    skill = ASKS[what][1] or lore_for(beast)
    over, shown = _roll(_best(session, campaign_id, skill), skill, _dc(beast), dice)
    if over >= 0:
        state["known"] = {**state["known"], beast.key: [*known, what]}
        line = f"{ASKS[what][2]} ({shown}). {_told(beast, what)}"
    else:
        line = f"{ASKS[what][2]} ({shown}). {_NOTHING[what]}"
    _note(hunt, line)
    _tell(session, campaign_id, line)
    _put(session, campaign_id, state)
    session.commit()
    return line


_NOTHING = {
    "eats": "They all tell you about somebody else's cousin.",
    "minds": "The book has a very fine engraving, and it's of a different animal.",
    "sleeps": "The map's full of crosses by now, and what they make is a cross.",
}


def _told(beast: Beast, what: str) -> str:
    if what == "eats":
        return f"What {beast.name} eats: {beast.eats}."
    if what == "sleeps":
        return f"Where {beast.name} sleeps: {beast.sleeps}."
    return f"What {beast.name} minds: {beast.minds}."


def _note(hunt: dict[str, Any], line: str) -> None:
    hunt["log"] = [*hunt["log"], line][-10:]


# --- On its trail -------------------------------------------------------------------------------------------


def need(beast: Beast) -> int:
    """How near is near enough."""
    cost = _cost(beast)
    return 3 if cost < 7 else 4 if cost < 22 else 5


def set_out(session: Session, campaign_id: int) -> str:
    hero = _ready(session, campaign_id)
    state = read(session, campaign_id)
    hunt, beast = _hunt(state, "town")
    if why := _kept_here(session, campaign_id):
        raise ConflictError(why)
    hunt["home"], hunt["stage"] = _where(session, campaign_id), "trail"
    line = f"{hero.name} goes after {beast.name}, {LAND[beast.land].said}. {beast.signs[0]}"
    _note(hunt, line)
    _put(session, campaign_id, state)
    _moves_to(session, campaign_id, place_out_there(session, campaign_id))
    _tell(session, campaign_id, line)
    session.commit()
    return line


def _odds(beast: Beast, known: Sequence[str], way: str) -> tuple[int, bool]:
    """(the DC, whether it's with advantage) for one of the ways to get nearer."""
    base = _dc(beast)
    if way == "bait":
        return (base, True) if "eats" in known else (base + 4, False)
    return {"track": base, "water": base + 1, "height": base, "lair": base + 1}[way], False


def step(session: Session, campaign_id: int, way: str, dice: RandomSource | None = None) -> str:
    """One day on its trail, and the night after it."""
    from dndllm26.game.clock import advance_clock

    _ready(session, campaign_id)
    state = read(session, campaign_id)
    hunt, beast = _hunt(state, "trail")
    known = _known(state, beast.key)
    if way not in WAYS or (way == "lair" and "sleeps" not in known):
        raise ValidationError("You don't know how you'd do that.")
    dc, edge = _odds(beast, known, way)
    who = _best(session, campaign_id, WAYS[way][1])
    over, shown = _roll(who, WAYS[way][1], dc, dice, edge=edge)
    hunt["days"] += 1
    said = _day_told(session, campaign_id, state, hunt, beast, way, over, who, dice)
    line = f"Day {hunt['days']}. {WAYS[way][0]} ({shown}). {said}"
    _tell(session, campaign_id, line)
    _note(hunt, line)
    advance_clock(session, campaign_id, "evening")
    if hunt["near"] >= need(beast):
        hunt["near"], hunt["stage"] = need(beast), "ground"
        there = f"{beast.signs[2]} You've found it, and it hasn't found you."
        _tell(session, campaign_id, there)
        _note(hunt, there)
        line = f"{line} {there}"
        _put(session, campaign_id, state)
    elif _comes_by_night(session, campaign_id, hunt, beast, dice):
        there = f"In the night there's no sound at all, and that's what wakes you. {beast.name} has been following you for some time."
        _tell(session, campaign_id, there)
        _note(hunt, there)
        line = f"{line} {there}"
        _begin(session, campaign_id, state, hunt, caught=True)
    else:
        _put(session, campaign_id, state)
        _night(session, campaign_id)
    session.commit()
    return line


def _day_told(session: Session, campaign_id: int, state: dict[str, Any], hunt: dict[str, Any], beast: Beast, way: str, over: int, who: Character, dice: RandomSource | None) -> str:  # fmt: skip
    before = hunt["near"]
    if over >= 0:
        hunt["near"] += 2 if way in {"bait", "lair"} or over >= 5 else 1
        if way == "water":
            hunt["wary"] = max(0, hunt["wary"] - 1)
        more = ""
        if way == "height":
            fresh = [one for one in ASKS if one not in _known(state, beast.key)]
            if fresh:
                state["known"] = {
                    **state["known"],
                    beast.key: [*_known(state, beast.key), fresh[0]],
                }
                more = f" And from up here you see something else. {_told(beast, fresh[0])}"
        if before < need(beast) - 1 <= hunt["near"] < need(beast):
            return f"{beast.signs[1]}{more}"
        return f"{_NEARER[way]}{more}"
    if way == "height":
        if over <= -5:
            hurt = roll_formula(f"{max(1, who.level // 3)}d6", random_source=dice).total
            who.current_hp = max(1, who.current_hp - hurt)
            session.add(who)
            return f"The view is of the ground, and it's getting nearer. {who.name} falls, and loses {hurt} hit points."
        return "There's a fine view, of the next hill."
    if way == "bait" and over > -5:
        return "In the morning it's gone, and so's whatever took it."
    hunt["wary"] = min(WARY, hunt["wary"] + (2 if way == "lair" else 1))
    return _FARTHER[way]


_NEARER = {
    "track": "You lose it at a stream, and find it on the other side. The edges of the print are still damp.",
    "water": "Something comes down to drink, in the dark, and takes its time. You don't move until it's gone, and then you know which way it went.",
    "height": "There: a line through the green, as if somebody had drawn a finger along it. You know where it ends.",
    "bait": "It takes the lot. It isn't careful about how it goes home, on a full stomach.",
    "lair": "You go round the wind, and round again, and come out much closer than anybody ought to be.",
}
_FARTHER = {
    "track": "You've gone in a ring. There are your own footprints, and on top of them there are others.",
    "water": "A twig breaks. Everything stops, and looks at the bush that you're in.",
    "bait": "It hasn't touched it. It has gone all the way round it, twice, and then all the way round your tent.",
    "lair": "It isn't at home. It's behind you, a long way off, and it lets you know it.",
}


def _comes_by_night(session: Session, campaign_id: int, hunt: dict[str, Any], beast: Beast, dice: RandomSource | None) -> bool:  # fmt: skip
    if hunt["wary"] < 2:
        return False
    return roll_formula("1d20", random_source=dice).total <= 2 * hunt["wary"]


def _night(session: Session, campaign_id: int) -> None:
    """A fire, a meal, and a night's sleep. Whatever else walks here is keeping out of its way."""
    from dndllm26.game.clock import advance_clock
    from dndllm26.game.progression import rest_party

    advance_clock(session, campaign_id, "evening")
    rest_party(session, campaign_id, "long", 0, in_a_move=True, broken=True)
    session.flush()


# --- The ground ---------------------------------------------------------------------------------------------


def hands(hunt: dict[str, Any]) -> int:
    """How many things there's time for, before it lifts its head."""
    return max(1, 3 - hunt["wary"] // 2)


def _why_not(ground: str, known: Sequence[str], beast: Beast) -> str:
    from dndllm26.game.monsters import immune_to

    if ground == "bane" and "eats" not in known:
        return "You don't know what it eats"
    if ground == "bane" and "poison" in immune_to(beast.kind):
        return "Poison does nothing to it"
    if ground == "way" and "sleeps" not in known:
        return "You don't know where it sleeps"
    return ""


def make_ready(session: Session, campaign_id: int, what: str, dice: RandomSource | None = None) -> str:  # fmt: skip
    """One of the things to do before it lifts its head."""
    _ready(session, campaign_id)
    state = read(session, campaign_id)
    hunt, beast = _hunt(state, "ground")
    known, done = _known(state, beast.key), [one[0] for one in hunt["ready"]]
    if what == "rest":
        if "rest" in done:
            raise ConflictError("You've slept.")
        hunt["ready"].append(["rest", True])
        hunt["wary"] = min(WARY, hunt["wary"] + 1)
        _put(session, campaign_id, state)
        _night(session, campaign_id)
        line = "You sleep first, in turns, without a fire. In the morning it's still there, and it's looking about."
    else:
        if what not in GROUND:
            raise ValidationError("Nobody's ever tried that.")
        if what in done:
            raise ConflictError("That's been tried.")
        if len([one for one in done if one != "rest"]) >= hands(hunt):
            raise ConflictError("There's no time for more. It's lifting its head.")
        if why := _why_not(what, known, beast):
            raise ConflictError(f"{why}.")
        label, skill, good = GROUND[what]
        over, shown = _roll(_best(session, campaign_id, skill), skill, _dc(beast), dice)
        hunt["ready"].append([what, over >= 0])
        line = f"{label} ({shown}). {_DONE[what] if over >= 0 else _SPOILED[what]}"
    _note(hunt, line)
    _tell(session, campaign_id, line)
    _put(session, campaign_id, state)
    session.commit()
    return line


_DONE = {
    "pit": "It's a good deep one, and you've put the turf back so well that you nearly find it yourselves.",
    "net": "They hang in the leaves like something a spider thought of, after a hard week.",
    "bane": "It smells delicious. You wash your hands three times.",
    "wind": "The wind's in your faces, and the light's behind you. An ant walks over your hand, and you let it.",
    "way": "Three trees, a cart, and a good deal of rope. Whoever wants to go home will have to go round by the sea.",
}
_SPOILED = {
    "pit": "There's rock, a foot down. It's a nice wide foot.",
    "net": "You've caught two of your own party, and a pigeon.",
    "bane": "You drop the bottle. The grass goes black, and so does your opinion of the plan.",
    "wind": "The wind changes. It has no interest in your plans at all.",
    "way": "It's got a second way out. You find it just as you're tying the last knot on the first.",
}


# --- The fight -----------------------------------------------------------------------------------------------


def begin(session: Session, campaign_id: int) -> str:
    _ready(session, campaign_id)
    state = read(session, campaign_id)
    hunt, beast = _hunt(state, "ground", "lair")
    line = (
        f"{_up(beast.name)} turns round. There's nowhere left to go home to."
        if hunt["stage"] == "lair"
        else f"Now. {_up(beast.name)} lifts {OWN.get(beast.key, 'its')} head."
    )
    _tell(session, campaign_id, line)
    _note(hunt, line)
    _begin(session, campaign_id, state, hunt)
    session.commit()
    return line


def _begin(session: Session, campaign_id: int, state: dict[str, Any], hunt: dict[str, Any], *, caught: bool = False) -> None:  # fmt: skip
    from dndllm26.game.combat import start_encounter

    beast = BEAST[hunt["key"]]
    hunt["at_bay"], hunt["caught"] = hunt["stage"] == "lair", caught
    hunt["facing"] = True
    if caught:
        hunt["ready"] = []
    _put(session, campaign_id, state)
    opening: list[str] = []
    fight = start_encounter(session, campaign_id, [beast.kind], [beast.name], opening, picked=True)
    hunt["fight"], hunt["facing"] = fight.id, False
    _put(session, campaign_id, state)
    if opening:
        _tell(session, campaign_id, " ".join(opening))


def quarry(session: Session, campaign_id: int) -> tuple[list[str], list[str]] | None:
    """Whom the fight that's starting is against, when the hunters have started it."""
    hunt = latest(session, campaign_id, STATE).get("hunt")
    if not hunt or not hunt.get("facing"):
        return None
    beast = BEAST[hunt["key"]]
    return [beast.kind], [beast.name]


def lain_in_wait(session: Session, campaign_id: int) -> bool:
    hunt = latest(session, campaign_id, STATE).get("hunt")
    return bool(hunt and hunt.get("facing") and ["wind", True] in hunt["ready"])


def _strength(beast: Beast, levels: int) -> float:
    """An old one is bigger than its kind, and grows with those who come for it."""
    return min(1.15, max(1.0, levels / _cost(beast)))


def takes_the_field(session: Session, encounter: Encounter, fighters: Sequence[Combatant]) -> list[str]:  # fmt: skip
    """The beast as it is: what it has over its kind, unless somebody's found out what it minds, and whatever the
    hunters have made ready. No commit."""
    state = {"known": {}, **latest(session, encounter.campaign_id, STATE)}
    hunt = state.get("hunt")
    foe = next((one for one in fighters if one.side == "enemy"), None)
    if not hunt or not hunt.get("facing") or foe is None:
        return []
    from dndllm26.game.nemesis import _more
    from dndllm26.game.spell_states import hold, sheet_of, write

    beast, cost, told = BEAST[hunt["key"]], _cost(BEAST[hunt["key"]]), []
    minded = "minds" in _known(state, beast.key)
    size = _strength(beast, _levels(session, encounter.campaign_id))
    if beast.edge == "old" and not minded:
        size *= 1.25
    foe.max_hp = round(foe.max_hp * size)
    foe.current_hp = max(1, round(foe.max_hp * hunt["left"]))
    sheet = sheet_of(foe) | {
        "hunt": True,
        "cornered": bool(hunt["at_bay"] or ["way", True] in hunt["ready"]),
    }
    if minded:
        told.append(f"You know what {beast.name} minds, and you've come with it: {beast.minds}.")
    else:
        told.append(
            f"{beast.name}: {EDGES[beast.edge].said[0].lower()}{EDGES[beast.edge].said[1:]}."
        )
        if beast.edge == "hide":
            foe.armor_class += 3
        elif beast.edge == "swift":
            foe.initiative += 10
            foe.attack_bonus += 1
        elif beast.edge == "venom":
            foe.damage_formula = _more(
                foe.damage_formula, next(dice for least, dice in VENOM if cost >= least)
            )
        elif beast.edge == "ward":
            sheet["wards"] = [*sheet.get("wards", []), *WEAPONS]
        elif beast.edge == "wits":
            sheet["will"] = 4
    write(foe, sheet)
    good = {one for one, made in hunt["ready"] if made}
    dc = _dc(beast) + 1
    if "pit" in good:
        hurt = max(3, round(foe.max_hp * 0.12))
        foe.current_hp = max(1, foe.current_hp - hurt)
        told.append(f"The ground opens under it: {hurt} damage from the stakes.")
    if "net" in good:
        hold(foe, "restrained", lasts="save", dc=dc, ability="strength", label="the nets")
        told.append("The nets come down, and it's held fast.")
    if "bane" in good:
        hold(foe, "poisoned", lasts="save", dc=dc, ability="constitution", label="what it ate")
        told.append("What it ate doesn't agree with it: it's poisoned.")
    if hunt["caught"]:
        foe.initiative += 10
        told.append("It chose the ground, and not you.")
    if hunt["at_bay"]:
        foe.attack_bonus += 1
        told.append("It's cornered, and there's nothing worse than that (+1 to hit).")
    session.add(foe)
    return told


def breaks_away(session: Session, encounter: Encounter, events: list[str]) -> bool:
    """At half its strength a beast with a name goes home, if nothing holds it. True when the fight is over with that."""
    from dndllm26.game.combat import _combatants, _finish_victory
    from dndllm26.game.feat_acts import parting_shots
    from dndllm26.game.path_fights import Scene
    from dndllm26.game.spell_states import conditions_of, sheet_of, write

    everyone = _combatants(session, encounter.id or 0)
    foe = next((one for one in everyone if one.side == "enemy" and sheet_of(one).get("hunt")), None)
    if foe is None or foe.defeated or foe.current_hp * 2 > foe.max_hp:
        return False
    if sheet_of(foe).get("cornered") or HELD_BY & conditions_of(foe):
        return False
    scene = Scene(session, encounter, everyone, events, roll_formula)
    stopped = parting_shots(scene, [foe])
    session.add_all(everyone)
    if encounter.status != "active":
        return True
    if foe.defeated or foe.current_hp <= 0:
        return False
    if stopped:
        sheet = sheet_of(foe) | {"cornered": True}
        write(foe, sheet)
        session.add(foe)
        events.append(
            f"{foe.name} turns to go, and gets nowhere: the blow holds. It'll have to be here."
        )
        return False
    write(foe, sheet_of(foe) | {"fled": True})
    foe.defeated = True
    session.add(foe)
    events.append(f"{foe.name} has had enough, breaks away, and leaves a trail of blood that a child could follow.")  # fmt: skip
    _finish_victory(session, encounter, events)
    return True


def follow(session: Session, campaign_id: int, when: str, dice: RandomSource | None = None) -> str:
    """The blood on the leaves: at once, as everybody is, or in the morning, when the beast has slept too."""
    _ready(session, campaign_id)
    state = read(session, campaign_id)
    hunt, beast = _hunt(state, "wounded")
    if when not in {"now", "morning"}:
        raise ValidationError("Now, or in the morning.")
    if when == "morning":
        _put(session, campaign_id, state)
        _night(session, campaign_id)
        hunt["left"] = min(0.8, hunt["left"] + 0.25)
        hunt["days"] += 1
    edge = when == "now" or "sleeps" in _known(state, beast.key)
    over, shown = _roll(_best(session, campaign_id, "Survival"), "Survival", _dc(beast) - 2, dice, edge=edge)  # fmt: skip
    first = (
        "You go after it at once"
        if when == "now"
        else "You sleep, and so does it. In the morning you follow the blood"
    )
    if over >= 0:
        hunt["stage"], hunt["ready"] = "lair", []
        line = f"{first} ({shown}). This is where it lives: {beast.sleeps}. It's in there. You can hear it breathing."
    else:
        hunt["left"] = min(0.8, hunt["left"] + 0.1)
        line = f"{first} ({shown}). The blood stops at a stream. You'll have to look for where it starts again."
    _note(hunt, line)
    _tell(session, campaign_id, line)
    _put(session, campaign_id, state)
    session.commit()
    return line


# --- Afterwards ------------------------------------------------------------------------------------------------


def _worth(session: Session, campaign_id: int, hunt: dict[str, Any]) -> int:
    return int(hunt["pay"] * 1.5) // 5 * 5


def finish(session: Session, campaign_id: int, how: str) -> str:
    """What becomes of it, and home."""
    from dndllm26.game.deeds import award_deeds
    from dndllm26.game.hoard import pick_treasure

    hero = _ready(session, campaign_id)
    state = read(session, campaign_id)
    hunt, beast = _hunt(state, "won")
    if how not in ENDS:
        raise ValidationError("That's no way to end it.")
    party = _party(session, campaign_id)
    if how == "smith":
        level = max(one.level for one in party)
        item = pick_treasure(party, random.Random(f"{campaign_id}:{beast.key}:{level}"))
        into_the_pack(hero, item)
        said = f"A week later somebody knocks, with a parcel. There's a card in it: MADE FROM WHAT YOU BROUGHT. It's {item}."
    elif how == "sell":
        gold = _worth(session, campaign_id, hunt)
        coins(hero, gold)
        said = f"The collector walks round it with a tape measure, and weeps a little. {gold:,} gp."
    else:
        from dndllm26.game.bonds import moved
        from dndllm26.game.inspiration import _set

        for one in party:
            _set(one, True)
            session.add(one)
        said = "Nobody says much. Somebody puts a stone on it, and then everybody does. You've got Heroic Inspiration, all of you."
        for one in party:
            if one.role != "protagonist" and one.id is not None:
                moved(session, campaign_id, one.id, 1, f"You sat with {beast.name}, and didn't say anything.")  # fmt: skip
    into_the_pack(hero, beast.trophy)
    coins(hero, hunt["pay"])
    session.add(hero)
    home, days = hunt["home"], hunt["days"]
    state["taken"] = {
        **state["taken"],
        beast.key: {"how": how, "day": _day(session, campaign_id), "days": days},
    }
    state["hunt"] = None
    _put(session, campaign_id, state)
    _night(session, campaign_id)
    _moves_to(session, campaign_id, home)
    line = f"{beast.end} {said} At {home} they pay you the {hunt['pay']:,} gp, and take the notice down. You keep {beast.trophy}."  # fmt: skip
    _tell(session, campaign_id, line)
    award_deeds(session, campaign_id)
    session.commit()
    return line


def give_up(session: Session, campaign_id: int) -> str:
    hero = _ready(session, campaign_id)
    state = read(session, campaign_id)
    hunt, beast = _hunt(state, "town", "trail", "ground", "wounded", "lair")
    home, out_there = hunt["home"], hunt["stage"] != "town"
    state["hunt"] = None
    _put(session, campaign_id, state)
    line = f"{hero.name} pins the notice back on the board. {_up(beast.name)} is still out there."
    if out_there:
        _night(session, campaign_id)
        _moves_to(session, campaign_id, home)
    _tell(session, campaign_id, line)
    session.commit()
    return line


# --- For the storyteller and the screen ---------------------------------------------------------------------


def line_for(session: Session, campaign_id: int) -> str:
    state = read(session, campaign_id)
    hunt = state["hunt"]
    if not hunt:
        return ""
    beast = BEAST[hunt["key"]]
    known = " ".join(_told(beast, one) for one in _known(state, beast.key))
    whom = f"{beast.name}, {beast.what}"
    if hunt["stage"] == "town":
        return f"The party means to hunt {whom}. It's far away, {LAND[beast.land].said}, and won't be met in town. {known}"  # fmt: skip
    how = {
        "trail": f"They're on its trail, day {hunt['days'] + 1}, and haven't seen it yet.",
        "ground": "They've found it, it hasn't noticed them, and they're making the ground ready.",
        "wounded": "It's hurt, and has broken away. There's blood on the leaves.",
        "lair": f"They stand before the place where it sleeps, and it's in there: {beast.sleeps}.",
        "won": "It's dead. They're standing beside it.",
    }[hunt["stage"]]
    return (
        f"The party is hunting {whom}, {LAND[beast.land].said}. {how} {known} Only the game says when they get nearer, when it's there "
        "and when there's a fight: tell of the country, the signs and the waiting, and don't let them find, fight or kill it by "
        "themselves. Nobody leaves for a town until the game says so."
    )


def _notice(session: Session, campaign_id: int, beast: Beast) -> dict[str, Any]:
    levels = _levels(session, campaign_id)
    return {
        "key": beast.key, "name": beast.name, "what": beast.what, "told": beast.told, "land": LAND[beast.land].said,
        "pay": bounty(session, campaign_id, beast), "match": _match(beast, levels),
    }  # fmt: skip


def view(session: Session, campaign_id: int) -> dict[str, Any] | None:
    state = read(session, campaign_id)
    if hero_of(session, campaign_id) is None:
        return None
    walls = [{"name": BEAST[key].name, "trophy": BEAST[key].trophy, "how": one["how"], "day": one["day"], "days": one["days"]}
             for key, one in state["taken"].items() if key in BEAST]  # fmt: skip
    hunt, why = state["hunt"], _kept_here(session, campaign_id)
    from dndllm26.game.progression import party_rations

    base: dict[str, Any] = {
        "hunt": None,
        "board": [],
        "wall": walls,
        "why": why,
        "all": len(BEASTS),
        "rations": party_rations(session, campaign_id),
        "mouths": len(_party(session, campaign_id)),
    }
    if not hunt:
        if why:
            return base if walls else None
        return base | {"board": [_notice(session, campaign_id, one) for one in on_the_board(session, campaign_id, state["taken"])]}  # fmt: skip
    beast, day = BEAST[hunt["key"]], _day(session, campaign_id)
    known, stage, dc = _known(state, beast.key), hunt["stage"], _dc(beast)
    choices: list[dict[str, Any]] = []
    if stage == "town":
        for key, (_title, skill, label) in ASKS.items():
            if key not in known:
                tried = [key, day] in hunt["tried"]
                choices.append({"do": "ask", "what": key, "label": label, "how": f"{skill or lore_for(beast)}, DC {dc}",
                                "can": not tried and not why, "note": "Not again today" if tried else ""})  # fmt: skip
    elif stage == "trail":
        for key, (label, skill) in WAYS.items():
            if key == "lair" and "sleeps" not in known:
                continue
            at, edge = _odds(beast, known, key)
            choices.append({"do": "step", "what": key, "label": label, "how": f"{skill}, DC {at}{', with advantage' if edge else ''}",
                            "can": True, "note": _GAIN[key]})  # fmt: skip
    elif stage == "ground":
        done = {one[0] for one in hunt["ready"]}
        time = len(done - {"rest"}) < hands(hunt)
        for key, (label, skill, good) in GROUND.items():
            if key in done:
                continue
            no = _why_not(key, known, beast)
            choices.append({"do": "ready", "what": key, "label": label, "how": f"{skill}, DC {dc}", "can": time and not no,
                            "note": no or (good if time else "There's no time for more")})  # fmt: skip
        if "rest" not in done:
            choices.append({"do": "ready", "what": "rest", "label": "Sleep first", "how": "", "can": True, "note": "A long rest, and it gets warier"})  # fmt: skip
    elif stage == "wounded":
        choices = [
            {"do": "follow", "what": "now", "label": "Follow the blood now", "how": f"Survival, DC {dc - 2}, with advantage", "can": True,
             "note": "It hasn't slept, and neither have you"},
            {"do": "follow", "what": "morning", "label": "Follow it in the morning", "how": f"Survival, DC {dc - 2}{', with advantage' if 'sleeps' in known else ''}", "can": True,
             "note": "A long rest for you, and a quarter of its strength for it"},
        ]  # fmt: skip
    elif stage == "won":
        notes = {
            "smith": "A magic item that suits you", "sell": f"{_worth(session, campaign_id, hunt):,} gp on top of the bounty",
            "leave": "Heroic Inspiration for everybody, and your friends won't forget it",
        }  # fmt: skip
        choices = [{"do": "finish", "what": key, "label": label, "how": "", "can": True, "note": notes[key]} for key, label in ENDS.items()]  # fmt: skip
    return base | {"hunt": {
        "key": beast.key, "name": beast.name, "what": beast.what, "told": beast.told, "land": LAND[beast.land].said, "ground": beast.land,
        "stage": stage, "near": hunt["near"], "need": need(beast), "wary": hunt["wary"], "days": hunt["days"], "pay": hunt["pay"],
        "left": round(hunt["left"] * 100), "log": hunt["log"][-5:], "choices": choices, "match": _match(beast, _levels(session, campaign_id), known),
        "known": [{"key": key, "title": ASKS[key][0], "text": getattr(beast, key) if key in known else ""} for key in ASKS],
        "edge": EDGES[beast.edge].said, "rid": "minds" in known,
        "ready": [{"key": key, "made": made, "text": GROUND[key][2] if key in GROUND else "You've slept"} for key, made in hunt["ready"]],
        "fight": bool(hunt["fight"]),
    }}  # fmt: skip


_GAIN = {
    "track": "Nearer, and a good roll counts double",
    "water": "Nearer, and it forgets about you a little",
    "height": "Nearer, and you may learn something about it",
    "bait": "Much nearer. It goes better when you know what it eats",
    "lair": "Much nearer. If it goes wrong, it knows you very well",
}


def told_of(session: Session, campaign_id: int) -> str:
    """For the last page."""
    taken = [BEAST[key] for key in read(session, campaign_id)["taken"] if key in BEAST]
    if not taken:
        return ""
    if len(taken) == len(BEASTS):
        return "The hunts: every beast that had a name. There's nothing left on the board but the pins."
    return f"The hunts: {', '.join(one.name for one in taken)}."


def hunted(session: Session, campaign_id: int) -> dict[str, int]:
    """For the deeds."""
    taken = latest(session, campaign_id, STATE).get("taken", {})
    return {
        "beasts": len(taken),
        "left": sum(one["how"] == "leave" for one in taken.values()),
        "greatest": max((_cost(BEAST[key]) for key in taken if key in BEAST), default=0),
    }


def go(session: Session, campaign_id: int, do: str, what: str = "", dice: RandomSource | None = None) -> dict[str, Any]:  # fmt: skip
    if do == "take":
        return {"note": take(session, campaign_id, what)}
    if do == "ask":
        return {"note": ask(session, campaign_id, what, dice)}
    if do == "set_out":
        return {"note": set_out(session, campaign_id)}
    if do == "step":
        return {"note": step(session, campaign_id, what, dice)}
    if do == "ready":
        return {"note": make_ready(session, campaign_id, what, dice)}
    if do == "fight":
        return {"note": begin(session, campaign_id)}
    if do == "follow":
        return {"note": follow(session, campaign_id, what, dice)}
    if do == "finish":
        return {"note": finish(session, campaign_id, what)}
    if do == "give_up":
        return {"note": give_up(session, campaign_id)}
    raise NotFoundError("Nobody hunts like that.")
