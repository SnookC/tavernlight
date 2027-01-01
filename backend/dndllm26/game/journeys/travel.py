"""A journey, a day at a time. In the morning somebody finds the way, by the pace and the country; the day has its
weather, and perhaps an event, or somebody who'd rather have met a smaller party. In the evening there's a fire, a meal
out of the packs, and a night's sleep if nothing comes. At the end of the road is one of the far places (wonders.py).

All of it is the 2024 rules' own: miles by pace, Survival against the land, a d20 for trouble, food foraged at a slow or
a normal pace, a Constitution save in cold and heat that kill."""

from __future__ import annotations

import json
import random
from typing import Any

from sqlmodel import Session, col, select

from dndllm26.game.one_look import remembered
from dndllm26.core.errors import ConflictError, NotFoundError, ValidationError
from dndllm26.db.models import Character, Encounter, GameEvent, Turn, WorldState
from dndllm26.game.dice import RandomSource, roll_formula
from dndllm26.game.evening.common import coins, hero_of, into_the_pack, keep, latest
from dndllm26.game.journeys.lands import LAND, PACE, PACES, allowed
from dndllm26.game.journeys.trail import EVENT, Choice, Effect, Event, fitting
from dndllm26.game.journeys.wonders import GREAT, WONDER, WONDERS, Rite, Wonder

STATE, LOG = "journey", "journey_log"
TROUBLE = 18  # on a d20, once a day, by the book
EVENTFUL = 9  # and on this or less, something to tell of
TIERS = ((17, 60), (11, 18), (5, 5), (1, 1))
MONEY = 20  # gp: what a hero of the first levels calls money
AGAIN = 30  # days before a far place will try the same hero again
LADDERS_OF = {
    "grassland": ("raiders", "goblins"), "forest": ("wolves", "goblins", "fey"), "hills": ("wolves", "giants", "goblins"),
    "mountains": ("giants", "wyrms"), "swamp": ("swamp",), "coast": ("raiders", "deep"), "desert": ("desert", "raiders"), "arctic": ("wolves", "giants"),
}  # fmt: skip
TALKERS = {"raiders", "goblins", "giants"}


# --- What is written down ------------------------------------------------------------------------------


def read(session: Session, campaign_id: int) -> dict[str, Any]:
    state = latest(session, campaign_id, STATE)
    return {"trip": None, "at": "", "home": "", "tried": {}, "been": [], "seen": [], **state}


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


def _up(text: str) -> str:
    return text[:1].upper() + text[1:]


def _where(session: Session, campaign_id: int) -> str:
    state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first()
    return state.current_location if state else ""


def _moves_to(session: Session, campaign_id: int, place: str) -> None:
    from dndllm26.game.campaigns import get_or_create_world_state

    state = get_or_create_world_state(session, campaign_id)
    state.current_location = place
    session.add(state)
    session.flush()


@remembered
def afoot(session: Session, campaign_id: int) -> bool:
    """Out there: on the road, at one of the far places, or on the trail of something."""
    from dndllm26.game.hunts.run import out
    from dndllm26.game.worlds.visit import out as elsewhere

    state = latest(session, campaign_id, STATE)
    if state.get("trip") or state.get("at"):
        return True
    return out(session, campaign_id) or elsewhere(session, campaign_id)


def place_out_there(session: Session, campaign_id: int) -> str:
    """Where the story is, while the game walks the party."""
    state = read(session, campaign_id)
    if state["trip"]:
        return _road(WONDER[state["trip"]["to"]], state["trip"]["back"])
    if state["at"]:
        return _spot(WONDER[state["at"]])
    from dndllm26.game.hunts import run as hunts
    from dndllm26.game.worlds import visit as worlds

    return hunts.place_out_there(session, campaign_id) or worlds.place_out_there(
        session, campaign_id
    )


def _road(wonder: Wonder, back: bool) -> str:
    return f"The road {'back from' if back else 'to'} {wonder.place or wonder.name}, {LAND[wonder.land].said}"


def _spot(wonder: Wonder) -> str:
    return f"{_up(wonder.place or wonder.name)}, {LAND[wonder.land].said}"


def _tier(hero: Character) -> int:
    return next(times for least, times in TIERS if hero.level >= least)


def _money(hero: Character, times: int) -> int:
    return MONEY * _tier(hero) * abs(times)


def _purse(hero: Character) -> int:
    from dndllm26.game.market import purse_copper

    return purse_copper(hero) // 100


def _party(session: Session, campaign_id: int) -> list[Character]:
    rows = session.exec(
        select(Character).where(Character.campaign_id == campaign_id).order_by(col(Character.id))
    ).all()
    return [one for one in rows if one.current_hp > 0]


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


# --- Setting out ----------------------------------------------------------------------------------------


def _kept_here(session: Session, campaign_id: int) -> str:
    """Why the party can't just walk out of town, or ""."""
    from dndllm26.game.crime.trade import busy
    from dndllm26.game.delves.run import inside
    from dndllm26.game.progression import settled
    from dndllm26.game.ships.sea import HOME
    from dndllm26.game.ships.voyage import read as ship

    hers = ship(session, campaign_id)
    if hers and (hers.get("voyage") or hers["port"] != HOME):
        return "That's on the other side of the sea."
    if busy(session, campaign_id):
        return "Not with the watch about."
    if inside(session, campaign_id) or not settled(session, campaign_id):
        return "Set out from a town, where there's bread to be had."
    return ""


def set_out(session: Session, campaign_id: int, to: str) -> str:
    hero = _ready(session, campaign_id)
    state = read(session, campaign_id)
    if to not in WONDER:
        raise ValidationError("That isn't on anybody's map.")
    if state["trip"] or state["at"]:
        raise ConflictError("One road at a time.")
    if why := _kept_here(session, campaign_id):
        raise ConflictError(why)
    wonder = WONDER[to]
    state["home"] = _where(session, campaign_id)
    state["trip"] = _trip(to, wonder.miles, back=False)
    _put(session, campaign_id, state)
    _logged(session, campaign_id, "set out", to=to)
    _moves_to(session, campaign_id, place_out_there(session, campaign_id))
    line = f"{hero.name} sets out for {wonder.name}, {LAND[wonder.land].said}: {wonder.miles} miles, {_about(wonder.miles, wonder.land)}."
    _tell(session, campaign_id, line)
    session.commit()
    return line


def _trip(to: str, miles: int, *, back: bool, walked: int = 0) -> dict[str, Any]:
    return {
        "to": to, "back": back, "miles": miles, "left": miles, "days": walked, "event": None, "met": None, "fight": 0,
        "log": [], "guide": False, "camp": False,
    }  # fmt: skip


def _about(miles: int, land: str) -> str:
    pace = PACE["normal" if "normal" in allowed(land) else "slow"]
    return f"about {_days(max(1, -(-miles // pace.miles)))}"


def _days(count: int) -> str:
    return "a day" if count == 1 else f"{count} days"


def turn_back(session: Session, campaign_id: int) -> str:
    """Enough of this, or time to go home."""
    hero = _ready(session, campaign_id)
    state = read(session, campaign_id)
    trip = state["trip"]
    if state["at"]:
        wonder = WONDER[state["at"]]
        state["trip"], state["at"] = _trip(wonder.key, wonder.miles, back=True), ""
        line = f"{hero.name} turns for home."
    elif not trip:
        raise ConflictError("The hero is at home already.")
    elif trip["event"] or trip["met"]:
        raise ConflictError("First things first.")
    elif trip["back"]:
        raise ConflictError("That's the way home already.")
    else:
        _settle_fight(session, campaign_id, state)
        done = trip["miles"] - trip["left"]
        trip.update({"back": True, "left": done, "miles": max(1, done), "guide": False})
        line = f"{hero.name} turns back, with {done} miles to go."
        if done <= 0:
            return _home(session, campaign_id, state, hero)
    _put(session, campaign_id, state)
    _moves_to(session, campaign_id, place_out_there(session, campaign_id))
    _tell(session, campaign_id, line)
    session.commit()
    return line


# --- A day ----------------------------------------------------------------------------------------------


def go_on(session: Session, campaign_id: int, pace: str = "normal", dice: RandomSource | None = None) -> str:  # fmt: skip
    """One day of it."""
    hero = _ready(session, campaign_id)
    state = read(session, campaign_id)
    trip = state["trip"]
    if not trip:
        raise ConflictError("The hero isn't on the road.")
    _settle_fight(session, campaign_id, state)
    if trip["event"] or trip["met"]:
        raise ConflictError("First things first.")
    wonder = WONDER[trip["to"]]
    land = LAND[wonder.land]
    if pace not in PACE:
        raise ValidationError("There's slow, normal and fast.")
    if pace not in allowed(land.key):
        raise ConflictError(f"Nobody goes any faster than {allowed(land.key)[-1]} {land.said}.")
    if trip["camp"]:
        trip["camp"] = False
        if _night(session, campaign_id, state, dice):
            _put(session, campaign_id, state)
            session.commit()
            return state["trip"]["log"][-1]
        hero = _still_standing(session, campaign_id)
    trip["days"] += 1
    miles, how = _miles_today(session, campaign_id, state, pace, dice)
    miles = min(miles, trip["left"])
    trip["left"] -= miles
    trip["camp"] = True
    line = f"Day {trip['days']}: {how} {_up(str(miles))} miles, and {trip['left']} to go."
    if food := _forage(session, campaign_id, land.food, pace, dice):
        line += f" {food}"
    _put(session, campaign_id, state)
    from dndllm26.game.open_air import out_in_it

    if worn := out_in_it(session, campaign_id):  # it has its own line in the story
        line += " The weather asks its price." if "exhaustion" in worn else ""
    from dndllm26.game.clock import advance_clock

    advance_clock(session, campaign_id, "evening")
    if trip["left"] <= 0:
        _note(state, line)
        _tell(session, campaign_id, line)
        done = _home(session, campaign_id, state, hero) if trip["back"] else _arrives(session, campaign_id, state)  # fmt: skip
        return f"{line} {done}"
    _something(session, campaign_id, state, wonder, pace, dice)
    _note(state, line)
    _tell(session, campaign_id, line)
    if happening := _happening(state, wonder):
        _tell(session, campaign_id, happening.told)
    _put(session, campaign_id, state)
    session.commit()
    return line


def _still_standing(session: Session, campaign_id: int) -> Character:
    hero = hero_of(session, campaign_id)
    if hero is None or hero.current_hp <= 0:
        raise ConflictError("The hero needs to be on their feet for this.")
    return hero


def _note(state: dict[str, Any], line: str) -> None:
    state["trip"]["log"] = [*state["trip"]["log"], line][-12:]


def _miles_today(session: Session, campaign_id: int, state: dict[str, Any], pace: str, dice: RandomSource | None) -> tuple[int, str]:  # fmt: skip
    """How far, and how it was: by the pace, the sky, and whoever finds the way."""
    from dndllm26.game.open_air import about_us, sky_now
    from dndllm26.game.plain_checks import check_bonus, skill_check

    trip, miles = state["trip"], PACE[pace].miles
    sky, look = about_us(session, campaign_id), sky_now(session, campaign_id)
    if sky & {"storm", "sand"} or {"rain", "cold"} <= sky:
        miles //= 2
    elif sky & {"rain", "fog"}:
        miles = miles * 3 // 4
    how = f"{_up(look)}."
    if trip["back"] or trip["guide"]:
        return miles, f"{how} {'The way is known.' if trip['back'] else 'The guide knows the way.'}"
    land = LAND[WONDER[trip["to"]].land]
    scout = max(_party(session, campaign_id), key=lambda one: check_bonus(one, "Survival"))
    total, _natural, shown = skill_check(scout, "Survival", dice, edge=pace == "slow", worse=pace == "fast")  # fmt: skip
    if total >= land.way:
        return miles, f"{how} {scout.name} keeps the way ({shown} against {land.way})."
    lost = min(miles, 3 * roll_formula("1d6", random_source=dice).total)
    return miles - lost, f"{how} {scout.name} loses the way ({shown} against {land.way}), and it takes {lost} miles to find it again."  # fmt: skip


def _forage(session: Session, campaign_id: int, dc: int, pace: str, dice: RandomSource | None) -> str:  # fmt: skip
    """By the book, food can be gathered along the way at a normal or a slow pace. The best of them looks for it when
    the packs are getting light."""
    from dndllm26.game.plain_checks import check_bonus, skill_check
    from dndllm26.game.progression import party_rations
    from dndllm26.game.scores import modifier

    party = _party(session, campaign_id)
    if pace == "fast" or party_rations(session, campaign_id) >= 3 * len(party):
        return ""
    best = max(party, key=lambda one: check_bonus(one, "Survival"))
    total, _natural, shown = skill_check(best, "Survival", dice, edge=pace == "slow")
    if total < dc:
        return f"{best.name} looks for something to eat, and finds nothing ({shown} against {dc})."
    found = max(1, roll_formula("1d6", random_source=dice).total + modifier(best, "wisdom"))
    _food(best, found)
    session.add(best)
    return f"{best.name} finds food for {_days(found)} ({shown} against {dc})."


def _food(who: Character, count: int) -> None:
    from dndllm26.game.inventory import apply_inventory_changes

    pack = json.loads(who.inventory_json or "[]")
    who.inventory_json = json.dumps(apply_inventory_changes(pack, [f"{count} rations"], []))


def _night(session: Session, campaign_id: int, state: dict[str, Any], dice: RandomSource | None) -> bool:  # fmt: skip
    """The fire, the packs, and sleep. True when something comes instead of the morning."""
    from dndllm26.game.progression import rest_party

    trip = state["trip"]
    broken = trip.pop("broken", False)
    told = rest_party(session, campaign_id, "long", 0, dice=dice, in_a_move=True, broken=broken)
    session.flush()
    if not told or not told[0].startswith("Rest check"):
        return False
    wonder = WONDER[state["trip"]["to"]]
    state["trip"]["met"] = _who_comes(session, campaign_id, wonder.land, "night", dice)
    trip["camp"] = trip["broken"] = True  # there's still a night to be had, afterwards
    _note(state, "The night is broken: something comes to the fire.")
    _tell(session, campaign_id, _met(state["trip"]["met"], wonder).told)
    return True


def _something(session: Session, campaign_id: int, state: dict[str, Any], wonder: Wonder, pace: str, dice: RandomSource | None) -> None:  # fmt: skip
    roll = roll_formula("1d20", random_source=dice).total
    if roll >= TROUBLE:
        state["trip"]["met"] = _who_comes(session, campaign_id, wonder.land, pace, dice)
        return
    if roll > EVENTFUL:
        return
    hero = hero_of(session, campaign_id)
    level = hero.level if hero else 1
    fresh = [one.key for one in fitting(wonder.land) if one.key not in state["seen"] and one.level <= level]  # fmt: skip
    if not fresh:
        state["seen"] = []
        return
    state["trip"]["event"] = fresh[(dice or random).randint(1, len(fresh)) - 1]


# --- Somebody else on the road --------------------------------------------------------------------------


def _who_comes(session: Session, campaign_id: int, land: str, pace: str, dice: RandomSource | None) -> dict[str, Any]:  # fmt: skip
    from dndllm26.game.plain_checks import check_bonus, skill_check
    from dndllm26.game.stories.shape import Foe, muster

    party = _party(session, campaign_id)
    ladders = LADDERS_OF[land]
    ladder = ladders[(dice or random).randint(1, len(ladders)) - 1]
    key, count = muster(Foe(ladder, ""), sum(one.level for one in party), len(party))
    eyes = max(party, key=lambda one: check_bonus(one, "Perception"))
    total, _natural, _shown = skill_check(eyes, "Perception", dice, edge=pace == "slow", worse=pace in {"fast", "night"})  # fmt: skip
    return {"ladder": ladder, "key": key, "count": count, "pace": pace, "first": total >= 13, "eyes": eyes.name}  # fmt: skip


def _named(met: dict[str, Any]) -> str:
    from dndllm26.game.catalog import ENEMIES
    from dndllm26.game.fate import PLURAL

    one = str(ENEMIES.get(met["key"], {}).get("name", met["key"].replace("_", " "))).lower()
    if met["count"] == 1:
        return f"{'an' if one[0] in 'aeiou' else 'a'} {one}"
    words = {2: "two", 3: "three", 4: "four"}
    return f"{words.get(met['count'], met['count'])} {PLURAL.get(met['key'], one + 's')}"


def _met(met: dict[str, Any], wonder: Wonder) -> Event:
    """Trouble, with a way round it for those who saw it first."""
    who, many = _named(met), met["count"] > 1
    fight = Choice("Fight", Effect("There's no talking your way out of everything.", fight=met["ladder"]))  # fmt: skip
    away = Effect(f"You lie in the wet for an hour while {'they go' if many else 'it goes'} by, near enough to smell.", miles=-2)  # fmt: skip
    seen = Effect("Somebody's stomach rumbles.", fight=met["ladder"])
    hide = Choice("Let them go by" if many else "Let it go by", away, "Stealth", 11 if met["first"] else 15, seen)  # fmt: skip
    if met["ladder"] in TALKERS:
        third = Choice("Talk", Effect("It costs you something. It costs less than the other way.", gold=-2), "Persuasion", 14,
                       Effect("They listen. They even laugh, in the right place.", fight=met["ladder"]))  # fmt: skip
    else:
        third = Choice("Throw them the food, and go" if many else "Throw it the food, and go", Effect("It's the bacon that does it.", food=-3), "Animal Handling", 13,
                       Effect("It wasn't the bacon.", fight=met["ladder"], food=-3))  # fmt: skip
    there = "there are" if many else "there's"
    if met["pace"] == "night":
        told = f"In the small hours the fire's low, and {there} {who} at the edge of the light."
    elif met["first"]:
        told = f"{met['eyes']} puts up a hand. Ahead, where the way bends, {there} {who}. {'They haven' if many else 'It hasn'}'t seen you."
    else:
        told = f"You come round a bend, and {there} {who}, as surprised as you are."
    return Event("met", "Company" if met["ladder"] in TALKERS else "Not Alone", wonder.land, told, (fight, hide, third))  # fmt: skip


def _happening(state: dict[str, Any], wonder: Wonder) -> Event | None:
    trip = state["trip"]
    if not trip:
        return None
    if trip["met"]:
        return _met(trip["met"], wonder)
    return EVENT.get(trip["event"] or "")


def _unseen(party: list[Character], pace: str, dc: int, dice: RandomSource | None) -> tuple[bool, str]:  # fmt: skip
    """A group check: half of them have to manage it. Only a slow party goes quietly."""
    from dndllm26.game.plain_checks import skill_check

    totals = [skill_check(one, "Stealth", dice, worse=pace in {"normal", "fast"})[0] for one in party]  # fmt: skip
    well = sum(total >= dc for total in totals)
    return well * 2 >= len(party), f"Stealth {', '.join(str(one) for one in totals)} against {dc}"


def choose(session: Session, campaign_id: int, way: int, dice: RandomSource | None = None) -> str:
    from dndllm26.game.plain_checks import skill_check

    hero = _ready(session, campaign_id)
    state = read(session, campaign_id)
    trip = state["trip"]
    happening = _happening(state, WONDER[trip["to"]]) if trip else None
    if happening is None:
        raise ConflictError("There's nothing to decide just now.")
    if not 0 <= way < len(happening.choices):
        raise ValidationError("That isn't one of the ways to go about it.")
    chosen = happening.choices[way]
    if chosen.good.gold < 0 and _purse(hero) < _money(hero, chosen.good.gold):
        raise ConflictError(f"That's {_money(hero, chosen.good.gold):,} gp, and the purse hasn't got it.")  # fmt: skip
    effect, shown = chosen.good, ""
    if chosen.skill == "Stealth":
        pace = trip["met"]["pace"] if trip["met"] else "slow"
        fine, shown = _unseen(_party(session, campaign_id), pace, chosen.dc, dice)
        effect = effect if fine else chosen.bad or effect
        shown = f" ({shown})"
    elif chosen.skill:
        total, _natural, how = skill_check(hero, chosen.skill, dice)
        shown = f" ({how} against {chosen.dc})"
        effect = effect if total >= chosen.dc else chosen.bad or effect
    met = trip["met"]
    if trip["event"]:
        state["seen"] = [*state["seen"], trip["event"]]
    trip["event"] = trip["met"] = None
    line = f"{chosen.label}{shown}. {effect.said}{_happens(session, campaign_id, state, hero, effect, dice)}"  # fmt: skip
    _note(state, line)
    _tell(session, campaign_id, line)
    _put(session, campaign_id, state)
    if effect.fight:
        _attacked(session, campaign_id, state, effect.fight, met)
    session.commit()
    return line


def _happens(session: Session, campaign_id: int, state: dict[str, Any], hero: Character, effect: Effect, dice: RandomSource | None) -> str:  # fmt: skip
    trip, told = state["trip"], []
    if effect.miles:
        before = trip["left"]
        most = trip["miles"] + 24
        trip["left"] = max(1, min(most, before - effect.miles))
        if moved := before - trip["left"]:
            told.append(f"{abs(moved)} miles {'won' if moved > 0 else 'lost'}.")
    if effect.days:
        from dndllm26.game.clock import sleep_until_morning
        from dndllm26.game.progression import rest_party

        trip["days"] += effect.days
        rest_party(session, campaign_id, "long", 0, downtime=True, in_a_move=True, nights=effect.days)  # fmt: skip
        for _night in range(effect.days - 1):
            sleep_until_morning(session, campaign_id)
        told.append(f"{_up(_days(effect.days))} gone.")
    if effect.hurt:
        hurt = min(roll_formula(effect.hurt, random_source=dice).total, max(0, hero.current_hp - 1))
        hero.current_hp -= hurt
        told.append(f"{hero.name} takes {hurt} damage.")
    if effect.tired:
        from dndllm26.game.exhaustion import add_exhaustion

        level = add_exhaustion(session, hero, cause="the road")
        told.append(f"{hero.name} is worn out (exhaustion level {level}).")
    if effect.gold:
        gold = _money(hero, effect.gold)
        gold = min(gold, _purse(hero)) if effect.gold < 0 else gold
        coins(hero, gold if effect.gold > 0 else -gold)
        told.append(f"{gold:,} gp {'the richer' if effect.gold > 0 else 'the poorer'}.")
    if effect.food > 0:
        _food(hero, effect.food)
        told.append(f"Food for {_days(effect.food)}.")
    elif effect.food < 0 and (gone := _lose_food(session, campaign_id, -effect.food)):
        told.append(f"{_up(_days(gone))} of food gone.")
    if effect.guide:
        trip["guide"] = True
        told.append("You have a guide.")
    if effect.heart and _heartened(hero):
        told.append(f"{hero.name} has Heroic Inspiration.")
    if effect.find:
        told.append(_found(session, campaign_id, hero, effect.find))
    session.add(hero)
    return "".join(f" {one}" for one in told if one)


def _lose_food(session: Session, campaign_id: int, count: int) -> int:
    from dndllm26.game.inventory import apply_inventory_changes
    from dndllm26.game.progression import _rations_in

    gone = 0
    for one in _party(session, campaign_id):
        for name, held in _rations_in(one):
            take = min(held, count - gone)
            if take > 0:
                pack = json.loads(one.inventory_json or "[]")
                one.inventory_json = json.dumps(apply_inventory_changes(pack, [], [f"{take} {name}"]))  # fmt: skip
                session.add(one)
                gone += take
    return gone


def _heartened(hero: Character) -> bool:
    sheet = json.loads(hero.resources_json or "{}")
    if sheet.get("inspiration"):
        return False
    sheet["inspiration"] = True
    hero.resources_json = json.dumps(sheet)
    return True


def _found(session: Session, campaign_id: int, hero: Character, kind: str) -> str:
    from dndllm26.game.charts import new_map
    from dndllm26.game.hoard import pick_treasure

    if kind == "map":
        item = new_map(session, campaign_id, random.Random())
        into_the_pack(hero, item)
        return f"{hero.name} has a {item} now."
    item = pick_treasure(_party(session, campaign_id))
    into_the_pack(hero, item)
    return f"{hero.name} finds {_a(item)}."


def _a(item: str) -> str:
    if item.startswith("+") or item.endswith("s"):
        return item
    return f"{'an' if item[0] in 'aeiou' else 'a'} {item}"


def _attacked(session: Session, campaign_id: int, state: dict[str, Any], ladder: str, met: dict[str, Any] | None) -> None:  # fmt: skip
    from dndllm26.game.combat import start_encounter
    from dndllm26.game.stories.shape import Foe, muster

    party = _party(session, campaign_id)
    if met:
        key, count = met["key"], met["count"]
    else:
        key, count = muster(Foe(ladder, ""), sum(one.level for one in party), len(party))
    opening: list[str] = []
    fight = start_encounter(session, campaign_id, [key] * count, [], opening, picked=True)
    state["trip"]["fight"] = fight.id
    _put(session, campaign_id, state)
    if opening:
        _tell(session, campaign_id, " ".join(opening))


def _settle_fight(session: Session, campaign_id: int, state: dict[str, Any]) -> None:
    """What a fight on the road leaves: a lost one costs miles, and the packs are lighter."""
    trip = state["trip"]
    if not trip or not trip["fight"]:
        return
    fight, trip["fight"] = session.get(Encounter, trip["fight"]), 0
    if fight is not None and fight.status not in {"victory", "active"}:
        trip["left"] = min(trip["miles"] + 24, trip["left"] + 6)
        gone = _lose_food(session, campaign_id, 4)
        _note(state, "They chase you six miles the wrong way" + (", and eat your bread." if gone else "."))  # fmt: skip
    _put(session, campaign_id, state)


# --- At the far end -------------------------------------------------------------------------------------


def _arrives(session: Session, campaign_id: int, state: dict[str, Any]) -> str:
    from dndllm26.game.progression import rest_party

    wonder = WONDER[state["trip"]["to"]]
    days = state["trip"]["days"]
    state["trip"], state["at"] = None, wonder.key
    if wonder.key not in state["been"]:
        state["been"] = [*state["been"], wonder.key]
    _put(session, campaign_id, state)
    _logged(session, campaign_id, "arrived", to=wonder.key, days=days)
    _moves_to(session, campaign_id, _spot(wonder))
    # Whatever walks out there keeps away from these places at night.
    rest_party(session, campaign_id, "long", 0, downtime=True, in_a_move=True)
    line = f"After {_days(days)} on the road: {wonder.name}. {wonder.look}"
    _tell(session, campaign_id, line)
    from dndllm26.game.deeds import award_deeds

    award_deeds(session, campaign_id)
    session.commit()
    return line


def _home(session: Session, campaign_id: int, state: dict[str, Any], hero: Character) -> str:
    state["trip"], state["at"] = None, ""
    place, state["home"] = state["home"] or "Home", ""
    _put(session, campaign_id, state)
    _moves_to(session, campaign_id, place)
    line = f"{hero.name} comes home, dusty to the knees. {_up(place)} looks smaller than it did, and very good."  # fmt: skip
    _tell(session, campaign_id, line)
    session.commit()
    return line


def _may_try(session: Session, campaign_id: int, state: dict[str, Any], key: str) -> bool:
    if key in state["tried"] and state["tried"][key].get("won"):
        return False
    last = state["tried"].get(key)
    return last is None or _day(session, campaign_id) - last["day"] >= AGAIN


def ask(session: Session, campaign_id: int, way: int, dice: RandomSource | None = None) -> str:
    """What the place asks of whoever comes, and what it gives."""
    from dndllm26.game.plain_checks import skill_check

    hero = _ready(session, campaign_id)
    state = read(session, campaign_id)
    if not state["at"]:
        raise ConflictError("There's nobody here to ask.")
    wonder = WONDER[state["at"]]
    if not _may_try(session, campaign_id, state, wonder.key):
        raise ConflictError("It has given what it gives." if state["tried"][wonder.key].get("won") else "Not again so soon.")  # fmt: skip
    if not 0 <= way < len(wonder.rites):
        raise ValidationError("That isn't one of the ways to go about it.")
    rite: Rite = wonder.rites[way]
    won, shown = True, ""
    if rite.gold:
        gold = _money(hero, rite.gold)
        if _purse(hero) < gold:
            raise ConflictError(f"That's {gold:,} gp, and the purse hasn't got it.")
        coins(hero, -gold)
        shown = f" ({gold:,} gp)"
    elif rite.skill:
        total, _natural, how = skill_check(hero, rite.skill, dice)
        won, shown = total >= rite.dc, f" ({how} against {rite.dc})"
    line = f"{rite.label}{shown}. {rite.said if won else rite.bad}"
    if won:
        line += f" {_gives(session, campaign_id, hero, wonder)}"
    else:
        line += " There's nothing more to be had here for a month."
    state["tried"] = {**state["tried"], wonder.key: {"day": _day(session, campaign_id), "won": won}}
    _put(session, campaign_id, state)
    session.add(hero)
    _logged(session, campaign_id, "given" if won else "nothing", to=wonder.key)
    _tell(session, campaign_id, line)
    from dndllm26.game.deeds import award_deeds

    award_deeds(session, campaign_id)
    session.commit()
    return line


def _gives(session: Session, campaign_id: int, hero: Character, wonder: Wonder) -> str:
    from dndllm26.game.armor import sync_armor_class
    from dndllm26.game.treasury import describe

    kind = wonder.gift[1 if hero.level >= GREAT else 0]
    if kind == "blade":
        from dndllm26.game.spirits import one_for

        kind = one_for(session, campaign_id, wonder.name) or "magic"
        if kind != "magic":
            into_the_pack(hero, kind)
            return f"{hero.name} has {_a(kind)} now."
    if kind in {"map", "magic"}:
        return _found(session, campaign_id, hero, kind)
    if kind == "gold":
        gold = _money(hero, 25)
        coins(hero, gold)
        return f"{gold:,} gp."
    into_the_pack(hero, kind)
    session.add(hero)
    session.flush()
    sync_armor_class(session, campaign_id, commit=False)
    note = describe(kind).partition(": ")[2] or describe(kind)
    return f"{hero.name} carries the {kind} now: {note}"


# --- For the storyteller and the screen -----------------------------------------------------------------


def line_for(session: Session, campaign_id: int) -> str:
    state = read(session, campaign_id)
    trip = state["trip"]
    if trip:
        wonder = WONDER[trip["to"]]
        way = "on the way home from" if trip["back"] else "on the road to"
        return (
            f"The party is {way} {wonder.name}, day {trip['days']}, {LAND[wonder.land].said}, {trip['left']} miles to go. Only the game "
            "moves them: they don't arrive, get lost, turn back or meet anybody dangerous until the game says so. Tell of the country, the "
            "weather, the talk on the road and the fire at night."
        )
    if state["at"]:
        wonder = WONDER[state["at"]]
        tried = state["tried"].get(wonder.key)
        gift = " It has given the hero what it gives." if tried and tried.get("won") else " What it gives, only the game gives: hand out no gift, power or treasure."  # fmt: skip
        return (
            f"The party is at {wonder.name}, {LAND[wonder.land].said}, one of the far places of the world. {wonder.look}{gift} Nobody "
            "leaves until the game says so."
        )
    return ""


def _card(happening: Event | None, hero: Character) -> dict[str, Any] | None:
    if happening is None:
        return None

    def how(one: Choice) -> str:
        if one.skill:
            return f"{one.skill}, DC {one.dc}"
        return f"{_money(hero, one.good.gold):,} gp" if one.good.gold < 0 else ""

    return {
        "title": happening.title, "told": happening.told,
        "choices": [{"label": one.label, "how": how(one)} for one in happening.choices],
    }  # fmt: skip


def view(session: Session, campaign_id: int) -> dict[str, Any] | None:
    from dndllm26.game.progression import party_rations

    state = read(session, campaign_id)
    hero = hero_of(session, campaign_id)
    if hero is None:
        return None
    trip = state["trip"]
    base: dict[str, Any] = {
        "trip": None, "at": None, "places": [], "why": "", "rations": party_rations(session, campaign_id),
        "mouths": len(_party(session, campaign_id)), "gold": _purse(hero),
    }  # fmt: skip
    if trip:
        wonder = WONDER[trip["to"]]
        can = allowed(wonder.land)
        card = _card(_happening(state, wonder), hero)
        return base | {"trip": {
            "to": wonder.key, "name": wonder.name, "land": LAND[wonder.land].said, "back": trip["back"], "miles": trip["miles"],
            "left": trip["left"], "days": trip["days"], "guide": trip["guide"], "log": trip["log"][-6:], "event": card,
            "home": state["home"], "way": LAND[wonder.land].way,
            "paces": [{"key": one.key, "name": one.name, "miles": one.miles, "note": one.note, "can": one.key in can} for one in PACES],
        }}  # fmt: skip
    if state["at"]:
        wonder = WONDER[state["at"]]
        tried = state["tried"].get(wonder.key)
        return base | {"at": {
            "key": wonder.key, "name": wonder.name, "land": LAND[wonder.land].said, "look": wonder.look, "miles": wonder.miles,
            "open": _may_try(session, campaign_id, state, wonder.key), "won": bool(tried and tried.get("won")),
            "rites": [
                {"label": one.label, "how": f"{one.skill}, DC {one.dc}" if one.skill else f"{_money(hero, one.gold):,} gp", "can": not one.gold or _purse(hero) >= _money(hero, one.gold)}
                for one in wonder.rites
            ],
        }}  # fmt: skip
    why = _kept_here(session, campaign_id)
    if why:
        return None if not state["been"] else base | {"why": why}
    return base | {"places": [
        {
            "key": one.key, "name": one.name, "land": LAND[one.land].said, "miles": one.miles, "about": _about(one.miles, one.land),
            "talk": one.talk, "x": one.x, "y": one.y, "been": one.key in state["been"],
            "won": bool(state["tried"].get(one.key, {}).get("won")),
        }
        for one in WONDERS
    ]}  # fmt: skip


def told_of(session: Session, campaign_id: int) -> str:
    """For the last page."""
    been = [WONDER[one].name for one in read(session, campaign_id)["been"] if one in WONDER]
    if not been:
        return ""
    if len(been) == len(WONDERS):
        return "On foot: to every one of the twelve far places, and home from all of them."
    listed = been[0] if len(been) == 1 else f"{', '.join(been[:-1])} and {been[-1]}"
    return f"On foot: to {listed}."


def travelled(session: Session, campaign_id: int) -> dict[str, int]:
    """For the deeds."""
    rows = session.exec(
        select(GameEvent.payload_json).where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == LOG)
    ).all()  # fmt: skip
    seen = [json.loads(one) for one in rows]
    return {
        "places": len({one["to"] for one in seen if one["what"] == "arrived"}),
        "gifts": sum(one["what"] == "given" for one in seen),
    }


def go(session: Session, campaign_id: int, do: str, *, what: str = "", way: int = 0, dice: RandomSource | None = None) -> dict[str, Any]:  # fmt: skip
    if do == "set_out":
        return {"note": set_out(session, campaign_id, what)}
    if do == "on":
        return {"note": go_on(session, campaign_id, what or "normal", dice)}
    if do == "choose":
        return {"note": choose(session, campaign_id, way, dice)}
    if do == "ask":
        return {"note": ask(session, campaign_id, way, dice)}
    if do == "back":
        return {"note": turn_back(session, campaign_id)}
    raise NotFoundError("Nobody knows that road.")
