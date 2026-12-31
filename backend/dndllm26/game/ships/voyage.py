"""A ship of the hero's own: bought in a harbour, loaded, sailed from port to port, mended, and sometimes lost.

One ship at a time. The game sails her: days, wind, wages, what happens on the way, and what the cargo fetches.
The storyteller tells of it and never moves her."""

from __future__ import annotations

import json
import random
import re
from typing import Any

from sqlmodel import Session, col, select

from dndllm26.core.errors import ConflictError, NotFoundError, ValidationError
from dndllm26.db.models import Character, Encounter, GameEvent, Turn, WorldState
from dndllm26.game.dice import RandomSource, roll_formula
from dndllm26.game.evening.common import coins, hero_of, into_the_pack, keep, latest
from dndllm26.game.ships.events import EVENT, EVENTS, Choice, Effect
from dndllm26.game.ships.sea import (
    GOOD,
    GOODS,
    HOME,
    HULL,
    HULLS,
    PORT,
    PORTS,
    WAGE,
    distance,
    price,
    spot,
)

STATE = "ship"
LOG = "ship_log"  # what was won and lost, for the deeds and the last page
SOLD_FOR = 0.5  # of the price, for a ship without a scratch
REPAIR = 20  # gp for a hit point, by the book
YARD = 10  # hit points in a day
TIERS = ((17, 8), (11, 4), (5, 2), (1, 1))  # a name opens warehouses
HAGGLE_DC = 13
EVENTFUL = 5  # or less on a d20, once a day
LEG = 6  # days at most between two looks at the chart
CREW_START, CREW_MOST = 6, 10
MUTINY = 2
MATES = (
    ("Hettie Brack", "first mate, has buried two captains and liked one of them"),
    ("Old Skerry", "first mate, can smell land, and says so"),
    ("Tomas Vane", "first mate, reads poetry to the compass"),
    ("Big Ansa", "first mate, sings the orders"),
    ("Little Corin", "first mate, six foot nine, afraid of crabs"),
    ("Yusra Tamm", "first mate, never raises her voice, has never had to"),
)
NAMES = (
    "the Second Thoughts", "the Merry Widow", "the Unpaid Bill", "the Patience of Saints", "the Grey Goose", "the Good Intentions", "the Late Arrival",
    "the Morning Star", "the Kind Regards", "the Dancing Bear",
)  # fmt: skip
HARBOUR = re.compile(
    r"\b(?:harbou?rs?|ports?|docks?|dockside|quays?|quayside|wharf|wharves|pier|shipyard|seaport|marina|boatyard|landing)\b", re.I
)  # fmt: skip


# --- What is written down ------------------------------------------------------------------------------


def read(session: Session, campaign_id: int) -> dict[str, Any] | None:
    state = latest(session, campaign_id, STATE)
    return state if state.get("hull") else None


def _put(session: Session, campaign_id: int, state: dict[str, Any]) -> None:
    keep(session, campaign_id, STATE, state, alone=True)


def _logged(session: Session, campaign_id: int, what: str, **facts: Any) -> None:
    from dndllm26.game.campaigns import add_event

    add_event(session, campaign_id, LOG, {"what": what, "day": _day(session, campaign_id), **facts})
    session.flush()


def _tell(session: Session, campaign_id: int, line: str) -> None:
    session.add(Turn(campaign_id=campaign_id, speaker="System", content=line))


def _day(session: Session, campaign_id: int) -> int:
    from dndllm26.game.clock import current_time

    return current_time(session, campaign_id)[0]


def _where(session: Session, campaign_id: int) -> str:
    state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first()
    return state.current_location if state else ""


def _moves_to(session: Session, campaign_id: int, place: str) -> None:
    from dndllm26.game.campaigns import get_or_create_world_state

    state = get_or_create_world_state(session, campaign_id)
    state.current_location = place
    session.add(state)
    session.flush()


def port_name(state: dict[str, Any], key: str) -> str:
    if key != HOME:
        return PORT[key].name
    home = state["home"]
    return home[0].lower() + home[1:] if home.startswith(("The ", "A ", "An ")) else home


def harbour_of(state: dict[str, Any], key: str) -> str:
    """How the story writes the place down: "The harbour at Port Amber"."""
    return state["home"] if key == HOME else f"The harbour at {PORT[key].name}"


def at_a_harbour(session: Session, campaign_id: int) -> bool:
    from dndllm26.game.progression import settled

    return bool(HARBOUR.search(_where(session, campaign_id))) and settled(session, campaign_id)


def aboard(session: Session, campaign_id: int) -> bool:
    state = read(session, campaign_id)
    return bool(state and state.get("voyage"))


def place_at_sea(session: Session, campaign_id: int) -> str:
    state = read(session, campaign_id)
    return f"Aboard {state['name']}, at sea" if state and state.get("voyage") else ""


_BY_MAGIC = re.compile(r"\b(?:teleport\w*|portals?|recall|wakes? up in|back home)\b", re.I)


def in_port(session: Session, campaign_id: int, before: str, place: str, told: str) -> str:
    """Ashore, over the sea: "The harbor" is the one at the Isle of Bells still, and so is the market."""
    state = read(session, campaign_id)
    if state is None or state.get("voyage") or state["port"] == HOME or not place:
        return place
    port = PORT[state["port"]].name
    plain = port.removeprefix("the ").removeprefix("The ").casefold()
    if plain not in before.casefold() or plain in place.casefold() or _BY_MAGIC.search(told):
        return place
    return f"{place}, {port[0].upper()}{port[1:]}"


def _by_the_ship(session: Session, campaign_id: int, state: dict[str, Any]) -> bool:
    """Whether the hero stands where she's tied up."""
    if state.get("voyage"):
        return False
    here = _where(session, campaign_id).casefold()
    if state["port"] == HOME:
        return (
            state["home"].casefold() in here
            or at_a_harbour(session, campaign_id)
            and not any(one.name.removeprefix("the ").casefold() in here for one in PORTS)
        )
    # Over the sea there's one harbour, whatever the story calls it.
    port = PORT[state["port"]].name.removeprefix("the ").removeprefix("The ").casefold()
    return port in here or bool(HARBOUR.search(here))


def _tier(hero: Character) -> int:
    return next(times for least, times in TIERS if hero.level >= least)


def _ready(session: Session, campaign_id: int) -> Character:
    from dndllm26.game.combat import active_encounter
    from dndllm26.game.progression import _require_idle, playable_campaign

    playable_campaign(session, campaign_id)
    _require_idle(session, campaign_id)
    if active_encounter(session, campaign_id):
        raise ConflictError("Not in the middle of a fight.")
    hero = hero_of(session, campaign_id)
    if hero is None or hero.current_hp <= 0:
        raise ConflictError("The hero needs to be on their feet for this.")
    return hero


def _pays(session: Session, hero: Character, gold: int) -> None:
    from dndllm26.game.market import purse_copper

    if purse_copper(hero) < gold * 100:
        raise ConflictError(f"That's {gold:,} gp, and {hero.name} hasn't got it.")
    coins(hero, -gold)
    session.add(hero)


def _purse(hero: Character) -> int:
    from dndllm26.game.market import purse_copper

    return purse_copper(hero) // 100


# --- In a harbour ---------------------------------------------------------------------------------------


def buy(session: Session, campaign_id: int, hull: str, name: str = "") -> str:
    hero = _ready(session, campaign_id)
    if read(session, campaign_id) is not None:
        raise ConflictError("One ship is as much as one captain can be on.")
    if hull not in HULL:
        raise ValidationError("Nobody builds those.")
    if not at_a_harbour(session, campaign_id):
        raise ConflictError("Ships are sold in a harbour.")
    line = becomes_hers(session, campaign_id, hero, hull, name, HULL[hull].price)
    session.commit()
    return line


def becomes_hers(session: Session, campaign_id: int, hero: Character, hull: str, name: str, gold: int) -> str:  # fmt: skip
    """Paid for, named, with a mate aboard. No commit."""
    kind = HULL[hull]
    _pays(session, hero, gold)
    dice = random.Random(f"ship:{campaign_id}:{_day(session, campaign_id)}")
    name = _named(name) or dice.choice(NAMES)
    mate, about = dice.choice(MATES)
    _put(session, campaign_id, {
        "hull": hull, "name": name, "home": _where(session, campaign_id), "port": HOME, "hp": kind.hp, "crew": CREW_START, "cargo": [],
        "voyage": None, "mate": mate, "about": about, "seen": [], "voyages": 0,
    })  # fmt: skip
    _logged(session, campaign_id, "bought", hull=hull, name=name)
    line = f"{hero.name} buys a {kind.name} for {gold:,} gp, and calls her {name}. {mate} comes with her: {about}."
    _tell(session, campaign_id, line)
    from dndllm26.game.deeds import award_deeds

    award_deeds(session, campaign_id)
    return line


def _named(name: str) -> str:
    name = " ".join(name.split()).strip(' ."“”')[:40]
    if not name:
        return ""
    return name if name.casefold().startswith("the ") else f"the {name}"


def rename(session: Session, campaign_id: int, name: str) -> str:
    _ready(session, campaign_id)
    state = _hers(session, campaign_id)
    new = _named(name)
    if not new:
        raise ValidationError("She has to be called something.")
    old, state["name"] = state["name"], new
    _put(session, campaign_id, state)
    session.commit()
    return f"{_up(old)} is {new} now. The crew says that it's bad luck, and paints it on anyway."


def _hers(session: Session, campaign_id: int, *, docked: bool = False) -> dict[str, Any]:
    state = read(session, campaign_id)
    if state is None:
        raise ConflictError("The hero has no ship.")
    if docked and state.get("voyage"):
        raise ConflictError("Not out here.")
    if docked and not _by_the_ship(session, campaign_id, state):
        raise ConflictError(f"{_up(state['name'])} lies at {port_name(state, state['port'])}. Go there first.")  # fmt: skip
    return state


def _up(text: str) -> str:
    return text[:1].upper() + text[1:]


def worth(state: dict[str, Any] | None) -> int:
    """What she'd fetch, and what's in her hold."""
    if state is None:
        return 0
    hull = HULL[state["hull"]]
    return round(hull.price * SOLD_FOR * state["hp"] / hull.hp) + sum(
        int(one["paid"]) for one in state["cargo"]
    )


def sell_her(session: Session, campaign_id: int) -> str:
    hero = _ready(session, campaign_id)
    state = _hers(session, campaign_id, docked=True)
    if state["cargo"]:
        raise ConflictError("There's still cargo in the hold.")
    gold = worth(state)
    coins(hero, gold)
    session.add(hero)
    _put(session, campaign_id, {})
    _logged(session, campaign_id, "sold her", name=state["name"], gold=gold)
    line = f"{hero.name} sells {state['name']} for {gold:,} gp, and doesn't look back until the corner."
    _tell(session, campaign_id, line)
    session.commit()
    return line


def repair(session: Session, campaign_id: int, points: int = 0) -> str:
    """20 gp for a hit point, by the book, and a day for every ten of them."""
    hero = _ready(session, campaign_id)
    state = _hers(session, campaign_id, docked=True)
    broken = HULL[state["hull"]].hp - state["hp"]
    if not broken:
        raise ConflictError("There isn't a scratch on her.")
    points = min(broken, points or broken)
    _pays(session, hero, points * REPAIR)
    days = max(1, round(points / YARD))
    state["hp"] += points
    _put(session, campaign_id, state)
    line = f"{_up(state['name'])} is up on the slip for {_days(days)}: {points} hit points for {points * REPAIR:,} gp."
    _tell(session, campaign_id, line)
    _pass(session, campaign_id, days)
    session.commit()
    return line


def shore_leave(session: Session, campaign_id: int) -> str:
    """Three days ashore, on the captain."""
    hero = _ready(session, campaign_id)
    state = _hers(session, campaign_id, docked=True)
    hull = HULL[state["hull"]]
    if state["crew"] >= CREW_MOST:
        raise ConflictError("They couldn't be happier.")
    cost = hull.crew * WAGE * 3
    _pays(session, hero, cost)
    state["crew"] = min(CREW_MOST, state["crew"] + 3)
    _put(session, campaign_id, state)
    line = f"Three days ashore for the crew of {state['name']}, and {cost:,} gp in their pockets. Most of them come back with their own shoes."
    _tell(session, campaign_id, line)
    _pass(session, campaign_id, 3)
    session.commit()
    return line


def _days(count: int) -> str:
    return "a day" if count == 1 else f"{count} days"


def _pass(session: Session, campaign_id: int, days: int) -> None:
    """Days go by, with a bunk and three meals in each."""
    from dndllm26.game.clock import sleep_until_morning
    from dndllm26.game.progression import rest_party

    if days <= 0:
        return
    rest_party(session, campaign_id, "long", 0, downtime=True, in_a_move=True, nights=days)
    for _night in range(days - 1):
        sleep_until_morning(session, campaign_id)


# --- Cargo ----------------------------------------------------------------------------------------------


def _load(state: dict[str, Any]) -> int:
    return sum(int(one["count"]) for one in state["cargo"])


def _dealt(state: dict[str, Any], week: int, way: str, good: str) -> int:
    done = state.get("dealt") or {}
    if done.get("port") != state["port"] or done.get("week") != week:
        return 0
    return int(done.get(f"{way}:{good}", 0))


def _deal(state: dict[str, Any], week: int, way: str, good: str, count: int) -> None:
    done = state.get("dealt") or {}
    if done.get("port") != state["port"] or done.get("week") != week:
        done = {"port": state["port"], "week": week}
    done[f"{way}:{good}"] = int(done.get(f"{way}:{good}", 0)) + count
    state["dealt"] = done


def load(session: Session, campaign_id: int, good: str, count: int) -> str:
    hero = _ready(session, campaign_id)
    state = _hers(session, campaign_id, docked=True)
    if good not in GOOD or count < 1:
        raise ValidationError("Nobody on the quay has any of that.")
    week = _day(session, campaign_id) // 7
    left = GOOD[good].most * _tier(hero) - _dealt(state, week, "bought", good)
    if count > left:
        raise ConflictError(f"There are only {max(0, left)} half tons of {GOOD[good].name} to be had here this week.")  # fmt: skip
    if _load(state) + count > HULL[state["hull"]].tons:
        raise ConflictError("The hold won't take that.")
    each = price(campaign_id, state["port"], week, good)
    _pays(session, hero, each * count)
    mine = next((one for one in state["cargo"] if one["good"] == good), None)
    if mine:
        mine["count"], mine["paid"] = mine["count"] + count, mine["paid"] + each * count
    else:
        state["cargo"].append({"good": good, "count": count, "paid": each * count})
    _deal(state, week, "bought", good, count)
    _put(session, campaign_id, state)
    session.commit()
    return f"{_tons(count)} of {GOOD[good].name} for {each * count:,} gp."


def _tons(halves: int) -> str:
    if halves == 1:
        return "Half a ton"
    return f"{halves // 2}{' and a half' if halves % 2 else ''} ton{'s' if halves > 2 else ''}"


def unload(session: Session, campaign_id: int, dice: RandomSource | None = None) -> dict[str, Any]:
    done = _unload(session, campaign_id, _ready(session, campaign_id), dice)
    session.commit()
    return done


def _in_her_port(session: Session, campaign_id: int, state: dict[str, Any]) -> bool:
    """Over the sea the whole of the island counts: the brothers' monastery as much as the quay."""
    if state.get("voyage"):
        return False
    return state["port"] != HOME or _by_the_ship(session, campaign_id, state)


def _unload(session: Session, campaign_id: int, hero: Character, dice: RandomSource | None = None, *, ashore: bool = False) -> dict[str, Any]:  # fmt: skip
    """Sell all that this port will take, in one long morning of talking. No commit."""
    from dndllm26.game.plain_checks import skill_check

    state = _hers(session, campaign_id, docked=not ashore)
    if not state["cargo"]:
        raise ConflictError("The hold is empty.")
    week = _day(session, campaign_id) // 7
    if (state.get("dealt") or {}).get("port") == state["port"] and state["dealt"].get("haggled") is not None and state["dealt"]["week"] == week:  # fmt: skip
        better, shown = state["dealt"]["haggled"], "yesterday's handshake still holds"
    else:
        total, _natural, shown = skill_check(hero, "Persuasion", dice)
        better = 0.1 if total >= HAGGLE_DC + 7 else 0.05 if total >= HAGGLE_DC else -0.05
        shown = f"{shown} against {HAGGLE_DC}"
    gold = paid = 0
    left, sold = [], []
    for one in state["cargo"]:
        good = GOOD[one["good"]]
        room = good.most * _tier(hero) - _dealt(state, week, "sold", good.key)
        count = min(int(one["count"]), max(0, room))
        if _dealt(state, week, "bought", good.key):  # it was on this very quay a moment ago
            count = 0
        if count:
            cost = round(one["paid"] * count / one["count"])
            got = round(price(campaign_id, state["port"], week, good.key) * count * (1 + better))
            gold, paid = gold + got, paid + cost
            _deal(state, week, "sold", good.key, count)
            sold.append({"good": good.name, "count": count, "got": got, "paid": cost})
            one["count"], one["paid"] = one["count"] - count, one["paid"] - cost
        if one["count"] > 0:
            left.append(one)
    if not sold:
        raise ConflictError("Nobody here wants any more of it this week.")
    state["cargo"] = left
    _deal(state, week, "sold", "nothing", 0)
    state["dealt"]["haggled"] = better
    _put(session, campaign_id, state)
    coins(hero, gold)
    session.add(hero)
    _logged(session, campaign_id, "traded", gold=gold, paid=paid, port=state["port"])
    what = ", ".join(f"{_tons(one['count']).lower()} of {one['good']}" for one in sold)
    line = (
        f"At {port_name(state, state['port'])} {hero.name} sells {what} for {gold:,} gp ({shown}): "
        f"{'a profit of' if gold >= paid else 'a loss of'} {abs(gold - paid):,} gp."
    )
    _tell(session, campaign_id, line)
    from dndllm26.game.deeds import award_deeds

    award_deeds(session, campaign_id)
    return {"note": line, "sold": sold, "gold": gold, "profit": gold - paid}


def _fetches(campaign_id: int, state: dict[str, Any], week: int) -> int:
    """What all of her cargo would bring here, before any haggling."""
    return sum(price(campaign_id, state["port"], week, one["good"]) * int(one["count"]) for one in state["cargo"])  # fmt: skip


_SELLS = re.compile(r"\b(?:sell|unload|offload|trade|deal|agreed|sold|i accept)\b", re.I)
_WOULD_BUY = re.compile(r"\b(?:i(?:'ll| will|'d| would| can)? (?:take|buy|offer|pay|give)|we(?:'ll| will|'d| would)? (?:take|buy|offer|pay|give))\b", re.I)  # fmt: skip


def sell_in_words(session: Session, campaign_id: int, said: str, last_scene: str) -> tuple[str, int]:  # fmt: skip
    """ "I sell the brothers my copper": at the price of the day, by the game's own scales. Returns the line for
    the GM and the gold, or ("", 0). No commit."""
    from dndllm26.game.deals import _UNSURE

    state = read(session, campaign_id)
    if state is None or not state["cargo"] or not _in_her_port(session, campaign_id, state):
        return "", 0
    words = {
        word for one in state["cargo"] for word in re.findall(r"[a-z]{4,}", GOOD[one["good"]].name)
    }
    hers = re.compile(rf"\b(?:cargo|hold|goods|load|wares|{'|'.join(sorted(words))})\b", re.I)
    for one in re.split(r"(?<=[.!?])\s+", said):
        if one.rstrip().endswith("?") or _UNSURE.search(one) or not (yes := _SELLS.search(one)):
            continue
        plain_yes = yes[0].casefold() not in {"sell", "unload", "offload", "trade"}
        offered = hers.search(last_scene) and _WOULD_BUY.search(last_scene.replace("’", "'"))
        if hers.search(one) or plain_yes and offered:
            hero = hero_of(session, campaign_id)
            if hero is None or hero.current_hp <= 0:
                return "", 0
            try:
                done = _unload(session, campaign_id, hero, ashore=True)
            except ConflictError:
                return "", 0
            return str(done["note"]), int(done["gold"])
    return "", 0


# --- Under sail -----------------------------------------------------------------------------------------


def set_sail(session: Session, campaign_id: int, to: str, dice: RandomSource | None = None) -> str:
    hero = _ready(session, campaign_id)
    state = _hers(session, campaign_id, docked=True)
    if to not in (HOME, *PORT) or to == state["port"]:
        raise ValidationError("That isn't on the chart.")
    hull = HULL[state["hull"]]
    if state["hp"] * 4 < hull.hp:
        raise ConflictError("She'd go down before the harbour light. Have her mended first.")
    miles = distance(state["port"], to)
    state["voyage"] = {
        "from": state["port"], "to": to, "miles": miles, "left": miles, "days": 0, "event": None, "fight": 0, "log": [], "sailed": _day(session, campaign_id),
        "owed": 0,
    }  # fmt: skip
    line = f"{_up(state['name'])} leaves {port_name(state, state['port'])} for {port_name(state, to)}: {miles} miles, {_about(miles, hull.miles)} with a fair wind."
    _tell(session, campaign_id, line)
    _put(session, campaign_id, state)
    _moves_to(session, campaign_id, place_at_sea(session, campaign_id))
    session.add(hero)
    session.commit()
    return line


def _about(miles: int, a_day: int) -> str:
    return f"about {_days(max(1, round(miles / a_day)))}"


def _note(state: dict[str, Any], line: str) -> None:
    state["voyage"]["log"] = [*state["voyage"]["log"], line][-12:]


def sail_on(session: Session, campaign_id: int, dice: RandomSource | None = None) -> str:
    """Till something happens, or land comes up."""
    hero = _ready(session, campaign_id)
    state = read(session, campaign_id)
    if state is None or not state.get("voyage"):
        raise ConflictError("The hero isn't at sea.")
    voyage = state["voyage"]
    if voyage["fight"]:
        _after_the_boarding(session, campaign_id, state, hero)
        if read(session, campaign_id) is None:
            session.commit()
            return "The sea has closed over her."
    if voyage["event"]:
        raise ConflictError("First things first.")
    hull, days, winds = HULL[state["hull"]], 0, []
    while days < LEG and voyage["left"] > 0:
        days += 1
        wind = roll_formula("1d6", random_source=dice).total
        winds.append(wind)
        voyage["left"] = max(0, voyage["left"] - round(hull.miles * (0.4 if wind == 1 else 1.5 if wind == 6 else 1)))  # fmt: skip
        if voyage["left"] and roll_formula("1d20", random_source=dice).total <= EVENTFUL:
            voyage["event"] = _something(state, hero, dice)
            if voyage["event"]:
                break
    voyage["days"] += days
    fair = sum(winds) / len(winds)
    _note(state, f"{_up(_days(days))} of {'good wind' if fair >= 4.5 else 'light airs' if fair < 2.5 else 'fair sailing'}: {_miles(voyage)}.")  # fmt: skip
    _wages(session, state, hero, days)
    _put(session, campaign_id, state)
    _pass(session, campaign_id, days)
    if voyage["left"] <= 0:
        _lands(session, campaign_id, state, hero)
    elif voyage["event"]:
        found = EVENT[voyage["event"]]
        _tell(session, campaign_id, f"Day {voyage['days']} aboard {state['name']}. {found.told}")
    session.commit()
    return voyage["log"][-1]


def _miles(voyage: dict[str, Any]) -> str:
    return f"{voyage['left']} miles to go" if voyage["left"] else "and land ahead"


def _something(state: dict[str, Any], hero: Character, dice: RandomSource | None) -> str:
    if state["crew"] <= MUTINY and "mutiny" not in state["seen"][-6:]:
        return "mutiny"
    flies = state["hull"] == "airship"
    fresh = [
        one.key for one in EVENTS
        if one.key not in state["seen"][-14:] and hero.level >= one.level and (one.air or not flies)
    ]  # fmt: skip
    return fresh[(dice or random).randint(1, len(fresh)) - 1] if fresh else ""


def _wages(session: Session, state: dict[str, Any], hero: Character, days: int) -> None:
    due = HULL[state["hull"]].crew * WAGE * days
    if _purse(hero) >= due:
        coins(hero, -due)
        session.add(hero)
        state["voyage"]["owed"] += due
        return
    state["crew"] = max(0, state["crew"] - 2)
    _note(state, f"There's no money for the wages ({due:,} gp), and everybody knows it.")


def choose(session: Session, campaign_id: int, way: int, dice: RandomSource | None = None) -> str:
    """The captain decides."""
    from dndllm26.game.plain_checks import skill_check
    from dndllm26.game.saves import story_save

    hero = _ready(session, campaign_id)
    state = read(session, campaign_id)
    voyage = (state or {}).get("voyage")
    if state is None or not voyage or not voyage["event"]:
        raise ConflictError("There's nothing to decide just now.")
    happening = EVENT[voyage["event"]]
    if not 0 <= way < len(happening.choices):
        raise ValidationError("That isn't one of the ways to go about it.")
    chosen: Choice = happening.choices[way]
    effect, shown = chosen.good, ""
    if chosen.skill:
        if chosen.skill == "Wisdom":
            party = list(session.exec(select(Character).where(Character.campaign_id == campaign_id)).all())  # fmt: skip
            total, _why = story_save(hero, party, "wisdom", "charmed", dice)
            shown = f"Wisdom save {total}"
        else:
            total, _natural, shown = skill_check(hero, chosen.skill, dice, edge=_old_salt(hero))
        shown = f" ({shown} against {chosen.dc})"
        if total < chosen.dc:
            effect = chosen.bad or chosen.good
    state["seen"] = [*state["seen"], happening.key][-20:]
    voyage["event"] = None
    line = f"{chosen.label}{shown}. {effect.said}{_happens(session, campaign_id, state, hero, effect, dice)}"
    if read(session, campaign_id) is None:
        session.commit()
        return line
    _note(state, line)
    _tell(session, campaign_id, line)
    _put(session, campaign_id, state)
    if effect.fight:
        _boarded(session, campaign_id, state, hero, effect)
    session.commit()
    return line


def _old_salt(hero: Character) -> bool:
    """2024: trained with the tool and in the skill is advantage. A sailor knows a ship."""
    from dndllm26.game.backgrounds import background_of

    return background_of(hero.resources_json) == "sailor"


def _happens(session: Session, campaign_id: int, state: dict[str, Any], hero: Character, effect: Effect, dice: RandomSource | None) -> str:  # fmt: skip
    hull, voyage, told = HULL[state["hull"]], state["voyage"], []
    if effect.days > 0:
        voyage["days"] += effect.days
        _wages(session, state, hero, effect.days)
        _put(session, campaign_id, state)
        _pass(session, campaign_id, effect.days)
        told.append(f"{_up(_days(effect.days))} lost.")
    elif effect.days < 0:
        voyage["left"] = max(10, voyage["left"] + effect.days * hull.miles)
        told.append(f"{_up(_days(-effect.days))} won.")
    if effect.hull:
        dealt = roll_formula(effect.hull, random_source=dice).total
        if dealt < hull.threshold:  # the book's damage threshold: a scratch is no damage at all
            told.append(
                f"She takes it ({dealt} damage, and it takes {hull.threshold} to hurt her)."
            )
        else:
            state["hp"] = max(0, state["hp"] - dealt)
            told.append(f"The ship takes {dealt} damage: {state['hp']} of {hull.hp}.")
    if effect.cargo and state["cargo"]:
        lost = 0
        for one in state["cargo"]:
            gone = min(int(one["count"]), max(1, round(one["count"] * effect.cargo / 100)))
            one["paid"] = round(one["paid"] * (one["count"] - gone) / one["count"])
            one["count"] -= gone
            lost += gone
        state["cargo"] = [one for one in state["cargo"] if one["count"] > 0]
        told.append(f"{_tons(lost)} of cargo gone.")
    if effect.gold:
        gold = 25 * _tier(hero) * abs(effect.gold) * (2 if hero.level >= 11 else 1)
        gold = min(gold, _purse(hero)) if effect.gold < 0 else gold
        coins(hero, gold if effect.gold > 0 else -gold)
        told.append(f"{gold:,} gp {'the richer' if effect.gold > 0 else 'the poorer'}.")
    if effect.hurt:
        hurt = min(roll_formula(effect.hurt, random_source=dice).total, max(0, hero.current_hp - 1))
        hero.current_hp -= hurt
        told.append(f"{hero.name} takes {hurt} damage.")
    if effect.crew:
        state["crew"] = max(0, min(CREW_MOST, state["crew"] + effect.crew))
    if effect.find:
        told.append(_found(session, campaign_id, hero, effect.find))
    session.add(hero)
    if state["hp"] <= 0:
        told.append(_goes_down(session, campaign_id, state, hero, dice))
    return "".join(f" {one}" for one in told if one)


def _found(session: Session, campaign_id: int, hero: Character, kind: str) -> str:
    from dndllm26.game.charts import new_map
    from dndllm26.game.hoard import pick_treasure

    if kind == "map":
        item = new_map(session, campaign_id, random.Random())
        into_the_pack(hero, item)
        return f"{hero.name} has a {item} now."
    party = list(session.exec(select(Character).where(Character.campaign_id == campaign_id)).all())
    item = pick_treasure(party)
    into_the_pack(hero, item)
    return f"{hero.name} finds {_a(item)}."


def _a(item: str) -> str:
    return (
        item
        if item.startswith("+") or item.endswith("s")
        else f"{'an' if item[0] in 'aeiou' else 'a'} {item}"
    )


def _boarded(session: Session, campaign_id: int, state: dict[str, Any], hero: Character, effect: Effect) -> None:  # fmt: skip
    from dndllm26.game.combat import start_encounter
    from dndllm26.game.stories.shape import Foe, muster

    party = [
        one for one in session.exec(select(Character).where(Character.campaign_id == campaign_id)).all() if one.current_hp > 0
    ]  # fmt: skip
    key, count = muster(Foe(effect.fight, "", boss=effect.boss), sum(one.level for one in party), len(party))  # fmt: skip
    opening: list[str] = []
    fight = start_encounter(session, campaign_id, [key] * count, [], opening, picked=True)
    state["voyage"]["fight"] = fight.id
    state["voyage"]["foes"] = effect.fight
    _put(session, campaign_id, state)
    if shots := _ballistas(session, fight, HULL[state["hull"]].guns):
        opening.append(shots)
    if opening:
        _tell(session, campaign_id, " ".join(opening))


def _ballistas(session: Session, fight: Encounter, guns: int) -> str:
    """One bolt from each of them before anybody is on deck: +6 to hit and 3d10, by the book. The last foe
    standing is for the hero."""
    from dndllm26.db.models import Combatant

    said = []
    for _gun in range(guns):
        foes = [
            one for one in session.exec(
                select(Combatant).where(Combatant.encounter_id == fight.id, Combatant.side == "enemy")
            ).all() if not one.defeated
        ]  # fmt: skip
        if not foes:
            break
        mark = min(foes, key=lambda one: one.current_hp)
        if roll_formula("1d20+6").total < mark.armor_class:
            continue
        dealt = roll_formula("3d10").total
        mark.current_hp = max(0 if len(foes) > 1 else 1, mark.current_hp - dealt)
        mark.defeated = mark.current_hp <= 0
        session.add(mark)
        session.flush()
        said.append(f"{mark.name} for {dealt}{', who goes overboard' if mark.defeated else ''}")
    if not guns:
        return ""
    return f"The ballista{'s speak' if guns > 1 else ' speaks'} first: {'; '.join(said) if said else 'nothing but splinters and water'}."


def _after_the_boarding(session: Session, campaign_id: int, state: dict[str, Any], hero: Character) -> None:  # fmt: skip
    """What a fight on her deck has cost, or won."""
    voyage = state["voyage"]
    fight = session.get(Encounter, voyage["fight"])
    voyage["fight"] = 0
    if fight is None:
        return
    if fight.status == "victory":
        state["crew"] = min(CREW_MOST, state["crew"] + 1)
        line = "The deck's your own again."
        if voyage.get("foes") == "raiders":
            prize = 50 * _tier(hero) * (2 if hero.level >= 11 else 1)
            coins(hero, prize)
            session.add(hero)
            line = f"What they had aboard is yours: {prize:,} gp."
        _note(state, line)
        _tell(session, campaign_id, line)
    else:
        before = _load(state)
        for one in state["cargo"]:
            half = one["count"] // 2
            one["paid"] = round(one["paid"] * half / one["count"]) if one["count"] else 0
            one["count"] = half
        state["cargo"] = [one for one in state["cargo"] if one["count"] > 0]
        state["crew"] = max(0, state["crew"] - 2)
        gone = before - _load(state)
        line = f"They take what they came for{f': {_tons(gone).lower()} of cargo' if gone else ', and find the hold empty'}. The crew won't look at you."
        _note(state, line)
        _tell(session, campaign_id, line)
    _put(session, campaign_id, state)


def _goes_down(session: Session, campaign_id: int, state: dict[str, Any], hero: Character, dice: RandomSource | None) -> str:  # fmt: skip
    """At nothing she sinks, with all that's in her."""
    from dndllm26.game.exhaustion import add_exhaustion
    from dndllm26.game.gm_memory import rule_fact
    from dndllm26.game.saves import story_save

    near = min(
        (state["voyage"]["from"], state["voyage"]["to"]),
        key=lambda one: abs(distance(state["voyage"]["from"], one) - (state["voyage"]["miles"] - state["voyage"]["left"])),
    )  # fmt: skip
    _put(session, campaign_id, {})
    _logged(session, campaign_id, "lost her", name=state["name"])
    total, _why = story_save(hero, [hero], "constitution", "cold", dice)
    if total < 15:
        add_exhaustion(session, hero, cause="a shipwreck")
    shore = f"A beach near {port_name(state, near)}"
    _moves_to(session, campaign_id, shore)
    rule_fact(session, campaign_id, f"{_up(state['name'])}, the hero's ship, went down on the way to {port_name(state, state['voyage']['to'])}, cargo and all. {state['mate']} got the crew into the boats.")  # fmt: skip
    line = (
        f"{_up(state['name'])} goes down, slowly, by the bow, with everything that's in her. {state['mate']} gets the crew into the boats. "
        f"{hero.name} comes to on {shore[0].lower() + shore[1:]}, with a mouth full of sand"
        + (f", and worn out (Constitution save {total} against 15)." if total < 15 else ".")
    )
    _tell(session, campaign_id, line)
    return line


def _lands(session: Session, campaign_id: int, state: dict[str, Any], hero: Character) -> None:
    from dndllm26.game.deeds import award_deeds
    from dndllm26.game.gm_memory import rule_fact

    voyage = state["voyage"]
    state["port"], state["voyage"] = voyage["to"], None
    state["voyages"] += 1
    been = state.setdefault("been", [])
    if voyage["to"] not in been:
        been.append(voyage["to"])
    _put(session, campaign_id, state)
    _moves_to(session, campaign_id, harbour_of(state, state["port"]))
    where = port_name(state, state["port"])
    look = "Home. The same gulls, the same smells, and somebody on the quay who owes you a drink." if state["port"] == HOME else PORT[state["port"]].look  # fmt: skip
    _tell(session, campaign_id, f"After {_days(voyage['days'])} at sea {state['name']} ties up at {where}. {look} The wages came to {voyage['owed']:,} gp.")  # fmt: skip
    _logged(session, campaign_id, "landed", port=state["port"], days=voyage["days"])
    if state["port"] != HOME:
        rule_fact(session, campaign_id, f"{where}: {look}")
    award_deeds(session, campaign_id)


# --- Told and shown -------------------------------------------------------------------------------------


def _mood(crew: int) -> str:
    return next(
        said for least, said in ((9, "would sail off the edge for you"), (7, "is singing"), (5, "is content"), (3, "is grumbling"), (0, "has begun to talk in corners"))
        if crew >= least
    )  # fmt: skip


def line_for(session: Session, campaign_id: int) -> str:
    state = read(session, campaign_id)
    if state is None:
        return ""
    hull, name = HULL[state["hull"]], state["name"]
    hers = f"The hero owns {name}, {_a(hull.name)}. {state['mate']} is her {state['about']}. The crew {_mood(state['crew'])}."
    voyage = state.get("voyage")
    if voyage:
        return (
            f"{hers} She's at sea, day {voyage['days']}, from {port_name(state, voyage['from'])} to {port_name(state, voyage['to'])}, "
            f"{voyage['left']} miles to go. Only the game sails her: she doesn't arrive, turn back, sink or meet another ship until the game says so. "
            "Tell of life aboard."
        )
    where = port_name(state, state["port"])
    look = f" {PORT[state['port']].look}" if state["port"] in PORT and _by_the_ship(session, campaign_id, state) else ""  # fmt: skip
    hold = ""
    if state["cargo"] and _in_her_port(session, campaign_id, state):
        what = ", ".join(
            f"{_tons(int(one['count'])).lower()} of {GOOD[one['good']].name}"
            for one in state["cargo"]
        )
        gold = _fetches(campaign_id, state, _day(session, campaign_id) // 7)
        hold = (
            f" In her hold, from another port: {what}, which fetches about {gold:,} gp in this port, and every buyer here knows that. Whoever wants it "
            "offers about that much, no other sum; the coins are counted when the hero says that they sell."
        )
    return f"{hers} She lies at {where}.{look}{hold} Only the game sails her."


def view(session: Session, campaign_id: int) -> dict[str, Any] | None:
    """Her card; or, in a harbour, what's for sale there."""
    hero = hero_of(session, campaign_id)
    if hero is None:
        return None
    state = read(session, campaign_id)
    if state is None:
        gold = _purse(hero)
        if not at_a_harbour(session, campaign_id):
            from dndllm26.game.progression import settled

            if gold < HULLS[0].price or not settled(session, campaign_id):
                return None
            return {"owned": False, "gold": gold, "for_sale": [], "say": "I go to the harbour."}
        return {
            "owned": False, "gold": gold, "say": "",
            "for_sale": [
                {"key": one.key, "name": one.name, "price": one.price, "miles": one.miles, "crew": one.crew, "wages": one.crew * WAGE, "tons": one.tons / 2,
                 "hp": one.hp, "guns": one.guns, "pitch": one.pitch}
                for one in HULLS
            ],
        }  # fmt: skip
    hull, voyage, week = HULL[state["hull"]], state.get("voyage"), _day(session, campaign_id) // 7
    here = _by_the_ship(session, campaign_id, state)
    seen = {
        "owned": True, "name": state["name"], "hull": hull.name, "key": hull.key, "hp": state["hp"], "max_hp": hull.hp, "crew": state["crew"], "mood": _mood(state["crew"]),
        "mate": state["mate"], "about": state["about"], "hands": hull.crew, "wages": hull.crew * WAGE, "tons": hull.tons / 2, "load": _load(state) / 2,
        "worth": worth(state), "gold": _purse(hero), "here": here, "port": state["port"], "place": port_name(state, state["port"]), "miles": hull.miles,
        "say": "" if here or voyage else f"I go to {harbour_of(state, state['port'])[0].lower() + harbour_of(state, state['port'])[1:]}.",
        "cargo": [{"good": one["good"], "name": GOOD[one["good"]].name, "tons": one["count"] / 2, "paid": one["paid"]} for one in state["cargo"]],
        "ports": [
            {"key": key, "name": _up(port_name(state, key)), "x": spot(key)[0], "y": spot(key)[1], "been": key in state.get("been", []) or key == HOME,
             "miles": distance(state["port"], key) if key != state["port"] else 0, "days": max(1, round(distance(state["port"], key) / hull.miles)) if key != state["port"] else 0,
             "cheap": [GOOD[one].name for one in PORT[key].cheap] if key in PORT else [], "dear": [GOOD[one].name for one in PORT[key].dear] if key in PORT else [],
             "talk": PORT[key].talk if key in PORT else "Home, where things cost what they cost.", "look": PORT[key].look if key in PORT else ""}
            for key in (HOME, *PORT)
        ],
        "repair": {"points": hull.hp - state["hp"], "gold": (hull.hp - state["hp"]) * REPAIR, "days": max(1, round((hull.hp - state["hp"]) / YARD))}
        if state["hp"] < hull.hp else None,
        "leave": hull.crew * WAGE * 3 if state["crew"] < CREW_MOST else 0,
        "goods": [], "voyage": None,
    }  # fmt: skip
    if here:
        seen["goods"] = [
            {
                "key": one.key, "name": one.name, "each": price(campaign_id, state["port"], week, one.key), "book": one.price,
                "stock": max(0, one.most * _tier(hero) - _dealt(state, week, "bought", one.key)), "wanted": 0 if _dealt(state, week, "bought", one.key) else max(0, one.most * _tier(hero) - _dealt(state, week, "sold", one.key)),
            }
            for one in GOODS
        ]  # fmt: skip
    if voyage:
        happening = EVENT.get(voyage["event"] or "")
        seen["voyage"] = {
            "from": voyage["from"], "to": voyage["to"], "to_name": port_name(state, voyage["to"]), "from_name": port_name(state, voyage["from"]),
            "miles": voyage["miles"], "left": voyage["left"], "days": voyage["days"], "log": voyage["log"], "fought": bool(voyage["fight"]),
            "event": {
                "title": happening.title, "told": happening.told,
                "choices": [
                    {"label": one.label, "how": (f"{one.skill} save, DC {one.dc}" if one.skill == "Wisdom" else f"{one.skill}, DC {one.dc}") if one.skill else ""}
                    for one in happening.choices
                ],
            } if happening else None,
        }  # fmt: skip
    return seen


def told_of(session: Session, campaign_id: int) -> str:
    """For the last page: where she's been."""
    state = read(session, campaign_id)
    rows = [
        json.loads(row) for row in session.exec(
            select(GameEvent.payload_json).where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == LOG).order_by(col(GameEvent.id))
        ).all()
    ]  # fmt: skip
    trips = sum(one["what"] == "landed" for one in rows)
    if state:
        return f"The hero's ship: {state['name']}, {_a(HULL[state['hull']].name)}, {trips} voyage{'s' if trips != 1 else ''}, with {state['mate']} as mate."
    lost = next((one["name"] for one in reversed(rows) if one["what"] == "lost her"), "")
    return f"The hero once had a ship, {lost}, and the sea has her." if lost else ""


def go(session: Session, campaign_id: int, do: str, *, what: str = "", count: int = 0, way: int = 0, dice: RandomSource | None = None) -> dict[str, Any]:  # fmt: skip
    if do == "buy":
        return {"note": buy(session, campaign_id, what)}
    if do == "sell":
        return {"note": sell_her(session, campaign_id)}
    if do == "rename":
        return {"note": rename(session, campaign_id, what)}
    if do == "repair":
        return {"note": repair(session, campaign_id, count)}
    if do == "leave":
        return {"note": shore_leave(session, campaign_id)}
    if do == "load":
        return {"note": load(session, campaign_id, what, count)}
    if do == "unload":
        return unload(session, campaign_id, dice)
    if do == "sail":
        return {"note": set_sail(session, campaign_id, what, dice)}
    if do == "on":
        return {"note": sail_on(session, campaign_id, dice)}
    if do == "choose":
        return {"note": choose(session, campaign_id, way, dice)}
    raise NotFoundError("Nobody aboard knows how to do that.")
