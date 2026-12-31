"""The other trade: houses that are visited at night, purses that are lighter than they were, and what the law makes
of it.

Whoever is never seen gets rich quietly. Whoever is seen has the watch behind them: a chase, a fight or a court. The town
keeps count, and for a good while it looks harder at strangers. After three good nights there's a chalk mark on the door:
the Quiet Table has noticed, and it pays better than an honest fence."""

from __future__ import annotations

import json
import random
from typing import Any

from sqlmodel import Session, col, select

from dndllm26.core.errors import ConflictError, ValidationError
from dndllm26.db.models import Character, Encounter, GameEvent, Turn, WorldState
from dndllm26.game.crime.houses import HOUSE, HOUSES, OBSTACLE, TRINKETS, ZONES, House
from dndllm26.game.dice import RandomSource, roll_formula
from dndllm26.game.evening.common import among_people, coins, hero_of, keep, latest

STATE = "crime"
LOG = "crime_log"  # what was got away with, for the deeds and the last page
SEEN = 3  # this much noise, and they've seen the hero
MOST_HEAT = 10
MARKS = 3  # houses to choose from in a week
FENCE, TABLE = 0.5, 0.65  # what's paid for a thing that can't be shown to anybody
INVITED = 3  # good nights before the chalk mark
POCKET_DC = 13
TALK_DC, LOCK_DC, CASE_DC = 15, 16, 12
TIERS = ((17, 60), (11, 18), (5, 5), (1, 1))  # a richer hero knows richer streets
WORTH = 90  # gp for the whole of an ordinary house at the first levels
DUES = 40
LATE = ("evening", "night")


# --- What is written down ------------------------------------------------------------------------------


def read(session: Session, campaign_id: int) -> dict[str, Any]:
    state = latest(session, campaign_id, STATE)
    return {"heat": {}, "job": None, "hot": [], "good": 0, "table": False, "cased": {}, "done": {}, "pocket": 0, "week": 0, **state}  # fmt: skip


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


def _late(session: Session, campaign_id: int) -> bool:
    from dndllm26.game.clock import current_time

    return current_time(session, campaign_id)[1] in LATE


def town(session: Session, campaign_id: int) -> str:
    """The town that the hero is in, by whatever name it goes for shops."""
    from dndllm26.game.trade_goods import town_of

    state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first()
    return town_of(session, campaign_id, state.current_location if state else "")


def _tier(level: int) -> int:
    return next(times for least, times in TIERS if level >= least)


def heat(state: dict[str, Any], place: str, day: int) -> int:
    """How hard this town is looking, less one for every week that has gone by."""
    one = state["heat"].get(place)
    return max(0, int(one["heat"]) - (day - int(one["day"])) // 7) if one else 0


def _hotter(state: dict[str, Any], place: str, day: int, by: int) -> int:
    now = max(0, min(MOST_HEAT, heat(state, place, day) + by))
    state["heat"][place] = {"heat": now, "day": day}
    return now


def _word(amount: int) -> str:
    return next(
        said for least, said in ((8, "there's a drawing of you on every corner"), (6, "the watch knows your face"), (4, "the watch is asking questions"),
                                 (2, "people are locking their doors"), (0, "nobody has noticed anything"))
        if amount >= least
    )  # fmt: skip


# --- Which houses, and what's in the way ----------------------------------------------------------------


def _marks(campaign_id: int, place: str, week: int, state: dict[str, Any]) -> list[House]:
    dice = random.Random(f"marks:{campaign_id}:{place}:{week}")
    gone = set(state["done"].get(place, []))
    left = [one for one in HOUSES if one.key not in gone] or list(HOUSES)
    return dice.sample(left, min(len(left), MARKS + (1 if state["table"] else 0)))


def _way_in(campaign_id: int, place: str, house: str, week: int) -> list[str]:
    dice = random.Random(f"way:{campaign_id}:{place}:{house}:{week}")
    return [dice.choice(them).key for _zone, them in ZONES]


def _dc(state: dict[str, Any], house: House, place: str, day: int, dc: int, key: str) -> int:
    known = key in (state["cased"].get(f"{place}|{house.key}") or [])
    return dc + house.hard + heat(state, place, day) // 3 - (2 if known else 0)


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


def _in_town(session: Session, campaign_id: int) -> str:
    if not among_people(session, campaign_id):
        raise ConflictError("There's nobody to steal from out here.")
    return town(session, campaign_id)


def _free(state: dict[str, Any]) -> None:
    if state["job"]:
        raise ConflictError("One thing at a time.")


# --- By day ---------------------------------------------------------------------------------------------


def case(session: Session, campaign_id: int, house: str, dice: RandomSource | None = None) -> str:
    """Walk past it, twice, and count the windows. Once a day for each."""
    from dndllm26.game.plain_checks import skill_check
    from dndllm26.game.skills import skill_bonus

    hero, place = _ready(session, campaign_id), _in_town(session, campaign_id)
    state, day = read(session, campaign_id), _day(session, campaign_id)
    _free(state)
    mark = next(
        (one for one in _marks(campaign_id, place, day // 7, state) if one.key == house), None
    )
    if mark is None:
        raise ValidationError("That house isn't worth a visit this week.")
    key = f"{place}|{house}"
    if state["cased"].get(f"{key}|day") == day:
        raise ConflictError(
            "Walk past it a third time today, and somebody will ask if you're lost."
        )
    known = list(state["cased"].get(key) or [])
    unknown = [one for one in _way_in(campaign_id, place, house, day // 7) if one not in known]
    if not unknown:
        raise ConflictError("You know it better than the people who live there.")
    skill = max(("Investigation", "Perception", "Insight"), key=lambda one: skill_bonus(hero, one))
    total, _natural, shown = skill_check(hero, skill, dice)
    many = 0 if total < CASE_DC else 1 if total < CASE_DC + 5 else 2 if total < CASE_DC + 10 else 3
    learned = unknown[:many]
    state["cased"][key], state["cased"][f"{key}|day"] = [*known, *learned], day
    _put(session, campaign_id, state)
    session.commit()
    if not learned:
        return f"{shown} against {CASE_DC}. You learn that they've a cat."
    return f"{shown} against {CASE_DC}. You learn of {' and '.join(OBSTACLE[one].name for one in learned)}."


def work_the_crowd(session: Session, campaign_id: int, dice: RandomSource | None = None) -> str:
    """Somebody else's purse: once a day, and not a word to anybody."""
    from dndllm26.game.plain_checks import skill_check

    hero, place = _ready(session, campaign_id), _in_town(session, campaign_id)
    state, day = read(session, campaign_id), _day(session, campaign_id)
    _free(state)
    if state["pocket"] == day:
        raise ConflictError("Once a day. After that people start to count their buttons.")
    state["pocket"] = day
    dc = POCKET_DC + heat(state, place, day) // 3
    total, _natural, shown = skill_check(hero, "Sleight of Hand", dice)
    if total >= dc:
        gold = roll_formula("2d6", random_source=dice).total * max(1, _tier(hero.level) // 2) * (2 if total >= dc + 8 else 1)  # fmt: skip
        coins(hero, gold)
        session.add(hero)
        _put(session, campaign_id, state)
        _logged(session, campaign_id, "purse", gold=gold)
        note = f"{shown} against {dc}. {gold:,} gp, and he's still telling you about his cousin."
        session.commit()
        return note
    if total >= dc - 4:
        _put(session, campaign_id, state)
        session.commit()
        return f"{shown} against {dc}. You come away with a handkerchief, and it's been used."
    _hotter(state, place, day, 1)
    state["job"] = {"house": "", "place": place, "stage": "seen", "alarm": SEEN, "loot": [], "gold": 0, "log": [f"{shown} against {dc}. There's a hand round your wrist. “THIEF!”"]}  # fmt: skip
    _put(session, campaign_id, state)
    _tell(session, campaign_id, f"{hero.name}'s hand is in somebody else's pocket, and somebody else's hand is round {hero.name}'s wrist.")  # fmt: skip
    session.commit()
    return state["job"]["log"][-1]


# --- By night -------------------------------------------------------------------------------------------


def go_in(session: Session, campaign_id: int, house: str) -> str:
    hero, place = _ready(session, campaign_id), _in_town(session, campaign_id)
    state, day = read(session, campaign_id), _day(session, campaign_id)
    _free(state)
    if not _late(session, campaign_id):
        raise ConflictError("Not by daylight. Wait until the evening.")
    mark = next(
        (one for one in _marks(campaign_id, place, day // 7, state) if one.key == house), None
    )
    if mark is None:
        raise ValidationError("That house isn't worth a visit this week.")
    state["job"] = {
        "house": house, "place": place, "stage": "in", "zone": 0, "alarm": 0, "way": _way_in(campaign_id, place, house, day // 7), "loot": [], "gold": 0, "log": [],
    }  # fmt: skip
    _put(session, campaign_id, state)
    line = f"{hero.name} stands in the shadow across from {mark.name}. {mark.look}"
    _tell(session, campaign_id, line)
    session.commit()
    return line


def _job(session: Session, campaign_id: int) -> tuple[dict[str, Any], dict[str, Any]]:
    state = read(session, campaign_id)
    if not state["job"]:
        raise ConflictError("There's no such business going on.")
    return state, state["job"]


def _value(house: House, hero: Character, state: dict[str, Any]) -> int:
    return round(WORTH * _tier(hero.level) * house.rich * (1.25 if state["table"] else 1))


def try_it(session: Session, campaign_id: int, way: int, dice: RandomSource | None = None) -> str:
    """One of the three ways past what's in the way."""
    from dndllm26.game.plain_checks import skill_check

    hero = _ready(session, campaign_id)
    state, job = _job(session, campaign_id)
    if job["stage"] != "in":
        raise ConflictError("It's too late for that.")
    house, day = HOUSE[job["house"]], _day(session, campaign_id)
    thing = OBSTACLE[job["way"][job["zone"]]]
    if not 0 <= way < len(thing.ways):
        raise ValidationError("That isn't one of the ways.")
    chosen = thing.ways[way]
    dc = _dc(state, house, job["place"], day, chosen.dc, thing.key)
    tools = chosen.skill == "Sleight of Hand" and _has_picks(hero)
    total, _natural, shown = skill_check(hero, chosen.skill, dice, edge=tools)
    if total >= dc:
        said = f"{chosen.label}. {shown} against {dc}. {chosen.good}"
    else:
        noise = 2 if total <= dc - 8 else 1
        job["alarm"] += noise
        said = f"{chosen.label}. {shown} against {dc}. {chosen.bad}"
    job["log"] = [*job["log"], said][-8:]
    if job["alarm"] >= SEEN:
        job["stage"] = "seen"
        _put(session, campaign_id, state)
        _tell(session, campaign_id, f"{house.name[0].upper() + house.name[1:]}: lamps, shouting, and boots in the street. They've seen {hero.name}.")  # fmt: skip
        session.commit()
        return said
    found = _finds(session, campaign_id, state, job, hero, house, dice, clean=total >= dc)
    if found:
        job["log"][-1] = said = f"{said} {found}"
    job["zone"] += 1
    if job["zone"] >= len(ZONES):
        _clean_away(session, campaign_id, state, job, hero, "out")
        session.commit()
        return said
    _put(session, campaign_id, state)
    session.commit()
    return said


def _has_picks(hero: Character) -> bool:
    """2024: whoever has the tool and the skill for it has advantage."""
    from dndllm26.game.treasury import carried

    trained = "Sleight of Hand" in json.loads(hero.skills_json or "[]")
    return trained and any("thieves" in name and "tool" in name for name, _count in carried(hero))


def _finds(session: Session, campaign_id: int, state: dict[str, Any], job: dict[str, Any], hero: Character, house: House, dice: RandomSource | None, *, clean: bool) -> str:  # fmt: skip
    """Something on the way, and the real thing behind the lock."""
    whole, zone = _value(house, hero, state), job["zone"]
    lot = random.Random(
        f"loot:{campaign_id}:{job['place']}:{house.key}:{zone}:{_day(session, campaign_id)}"
    )
    if zone == 2 and clean:
        name, worth = lot.choice(TRINKETS), max(10, round(whole * 0.15))
        job["loot"].append({"name": name, "worth": worth})
        return f"On the way past you pocket {name}."
    if zone == 3:
        if not clean:  # it's open, but there isn't the time to look at all of it
            worth = round(whole * 0.5)
            job["loot"].append({"name": house.prizes[-1], "worth": worth})
            return f"There's time for one thing: {house.prizes[-1]}."
        job["loot"].append({"name": house.prizes[0], "worth": round(whole * 0.7)})
        job["gold"] += round(whole * 0.15)
        second = lot.choice(house.prizes[1:])
        job["loot"].append({"name": second, "worth": round(whole * 0.3)})
        return f"There they are: {house.prizes[0]}, {second}, and {round(whole * 0.15):,} gp in a stocking."
    return ""


def leave(session: Session, campaign_id: int) -> str:
    """With whatever's in the sack: it's no disgrace."""
    hero = _ready(session, campaign_id)
    state, job = _job(session, campaign_id)
    if job["stage"] != "in":
        raise ConflictError("It's too late for that.")
    _clean_away(session, campaign_id, state, job, hero, "left")
    session.commit()
    return "Back the way that you came, and nobody the wiser."


def _clean_away(session: Session, campaign_id: int, state: dict[str, Any], job: dict[str, Any], hero: Character, how: str) -> None:  # fmt: skip
    from dndllm26.game.deeds import award_deeds
    from dndllm26.game.gm_memory import rule_fact

    house, place, day = HOUSE.get(job["house"]), job["place"], _day(session, campaign_id)
    state["job"] = None
    state["hot"] = [*state["hot"], *job["loot"]]
    coins(hero, job["gold"])
    session.add(hero)
    took = bool(job["loot"] or job["gold"])
    if house and took:
        now = _hotter(state, place, day, 1 if how in {"out", "left"} and not job["alarm"] else 2)
        state["good"] += 1
        state["done"].setdefault(place, []).append(house.key)
        worth = sum(one["worth"] for one in job["loot"]) + job["gold"]
        _logged(session, campaign_id, "job", house=house.key, worth=worth, clean=not job["alarm"])
        coin = [f"{job['gold']:,} gp"] if job["gold"] else []
        line = f"{hero.name} is out of {house.name} with {_list([one['name'] for one in job['loot']] + coin)}."
        if not job["alarm"]:
            line += " Nobody heard a thing."
        _tell(session, campaign_id, line)
        rule_fact(session, campaign_id, f"{house.name[0].upper() + house.name[1:]} was robbed in the night, day {day}. The owner is {house.owner}. In the town {_word(now)}.")  # fmt: skip
        _their_faces(session, campaign_id)
        if state["good"] >= INVITED and not state["table"] and not state.get("asked"):
            state["asked"] = True
            _tell(session, campaign_id, "In the morning there's a chalk mark on the door that wasn't there last night: a table with four legs, and one empty chair.")  # fmt: skip
    _put(session, campaign_id, state)
    award_deeds(session, campaign_id)


def _list(names: list[str]) -> str:
    return (
        names[0]
        if len(names) == 1
        else f"{', '.join(names[:-1])} and {names[-1]}"
        if names
        else "nothing"
    )


def _their_faces(session: Session, campaign_id: int) -> None:
    """What those who travel along make of it: the holy ones don't sleep well."""
    from dndllm26.game import bonds

    for one in bonds.friends(session, campaign_id):
        if one.character_class in {"Paladin", "Cleric"}:
            bonds.moved(session, campaign_id, one.id or 0, -1, f"{one.name} doesn't ask where it came from, and doesn't say good night.")  # fmt: skip


# --- Seen ------------------------------------------------------------------------------------------------


def seen(session: Session, campaign_id: int, do: str) -> str:
    """Boots in the street: run, fight, or hold out both hands."""
    hero = _ready(session, campaign_id)
    state, job = _job(session, campaign_id)
    if job["stage"] != "seen":
        raise ConflictError("Nobody has seen you.")
    day = _day(session, campaign_id)
    if do == "yield":
        _before_the_judge(session, campaign_id, state, job, hero)
        session.commit()
        return "The sergeant has a firm hand, and cold keys."
    from dndllm26.game.stories.shape import Foe, muster

    party = [one for one in session.exec(select(Character).where(Character.campaign_id == campaign_id)).all() if one.current_hp > 0]  # fmt: skip
    key, count = muster(Foe("watch", ""), sum(one.level for one in party), len(party))
    job["stage"] = "running" if do == "run" else "fighting"
    _hotter(state, job["place"], day, 1)
    if do == "run":
        from dndllm26.game import chase

        _put(session, campaign_id, state)
        chase.from_the_law(session, campaign_id, key, count)
        session.commit()
        return "Run!"
    from dndllm26.game.combat import start_encounter

    opening: list[str] = []
    fight = start_encounter(session, campaign_id, [key] * count, [], opening, picked=True)
    job["fight"] = fight.id
    _put(session, campaign_id, state)
    if opening:
        _tell(session, campaign_id, " ".join(opening))
    session.commit()
    return "There are more of them than you'd like, and they've got lanterns."


def after_the_chase(session: Session, campaign_id: int, how: str, fight: Encounter | None) -> None:
    """The hero has shaken them off, or not. No commit."""
    state = read(session, campaign_id)
    job = state["job"]
    hero = hero_of(session, campaign_id)
    if not job or job["stage"] != "running" or hero is None:
        return
    if how == "escaped":
        _clean_away(session, campaign_id, state, job, hero, "ran")
        return
    if how == "caught" and fight is not None:
        job["stage"], job["fight"] = "fighting", fight.id
        _put(session, campaign_id, state)


def after_the_fight(session: Session, encounter: Encounter) -> None:
    """Fighting the watch is worse than anything that was in the sack. No commit."""
    campaign_id = encounter.campaign_id
    state = read(session, campaign_id)
    job, hero = state["job"], hero_of(session, campaign_id)
    if not job or job["stage"] != "fighting" or job.get("fight") != encounter.id or hero is None:
        return
    if encounter.status in {"victory", "fled"} and hero.current_hp > 0:
        _hotter(state, job["place"], _day(session, campaign_id), 3)
        _clean_away(session, campaign_id, state, job, hero, "fought")
        return
    state["job"] = None  # whatever comes of a lost fight, the sack is gone
    _hotter(state, job["place"], _day(session, campaign_id), 1)
    _put(session, campaign_id, state)


# --- In court --------------------------------------------------------------------------------------------


def _before_the_judge(session: Session, campaign_id: int, state: dict[str, Any], job: dict[str, Any], hero: Character) -> None:  # fmt: skip
    worth = sum(one["worth"] for one in job["loot"]) + job["gold"]
    fine = max(25 * _tier(hero.level), worth * 2)
    days = min(60, 5 + 5 * heat(state, job["place"], _day(session, campaign_id)))
    job.update(stage="court", loot=[], gold=0, fine=fine, days=days, talked=False, tried=False)
    _put(session, campaign_id, state)
    _tell(session, campaign_id, f"The watch takes {hero.name}, and everything that was in the sack. In the morning there's a judge: {fine:,} gp, or {days} days.")  # fmt: skip


def court(session: Session, campaign_id: int, do: str, dice: RandomSource | None = None) -> str:
    """Pay it, serve it, talk it down, or be gone in the morning."""
    from dndllm26.game.deeds import award_deeds
    from dndllm26.game.market import purse_copper
    from dndllm26.game.plain_checks import skill_check

    hero = _ready(session, campaign_id)
    state, job = _job(session, campaign_id)
    if job["stage"] != "court":
        raise ConflictError("There's no judge here.")
    place, day = job["place"], _day(session, campaign_id)
    if do == "talk":
        if job["talked"]:
            raise ConflictError("The judge has heard it.")
        job["talked"] = True
        total, _natural, shown = skill_check(hero, "Persuasion", dice)
        if total >= TALK_DC:
            job["fine"], job["days"] = max(1, job["fine"] // 2), max(1, job["days"] // 2)
            note = f"{shown} against {TALK_DC}. The judge takes off her spectacles. Half of it."
        else:
            note = f"{shown} against {TALK_DC}. “I've had that one on Tuesday,” says the judge."
        _put(session, campaign_id, state)
        session.commit()
        return note
    if do == "pay":
        if purse_copper(hero) < job["fine"] * 100:
            raise ConflictError(f"That's {job['fine']:,} gp, and {hero.name} hasn't got it.")
        coins(hero, -job["fine"])
        session.add(hero)
        _free_again(session, campaign_id, state, place, day, 2)
        note = f"{hero.name} counts out {job['fine']:,} gp, coin by coin, and is shown the door."
    elif do == "serve":
        days = job["days"]
        _free_again(session, campaign_id, state, place, day, 4)
        note = f"{hero.name} serves {days} days, learns to whistle, and is given back a belt, a purse and a lot of advice."
        _tell(session, campaign_id, note)
        _pass(session, campaign_id, days)
        session.commit()
        return note
    elif do == "slip":
        if job["tried"]:
            raise ConflictError("There's somebody sitting in front of the door now.")
        job["tried"] = True
        total, _natural, shown = skill_check(hero, "Sleight of Hand", dice)
        if total < LOCK_DC:
            job["days"] = min(90, job["days"] * 2)
            job["fine"] *= 2
            _put(session, campaign_id, state)
            session.commit()
            return f"{shown} against {LOCK_DC}. “Going somewhere?” says the sergeant. Twice the fine, and twice the days."
        state["job"] = None
        _hotter(state, place, day, 3)
        _put(session, campaign_id, state)
        _logged(session, campaign_id, "slipped")
        note = f"{shown} against {LOCK_DC}. In the morning there's a bench, a blanket, and an open door. {hero.name} isn't there."
        award_deeds(session, campaign_id)
    else:
        raise ValidationError("The judge doesn't know what that means.")
    _tell(session, campaign_id, note)
    session.commit()
    return note


def _free_again(session: Session, campaign_id: int, state: dict[str, Any], place: str, day: int, cooler: int) -> None:  # fmt: skip
    """Paid is paid: the town looks away again, a little."""
    state["job"] = None
    _hotter(state, place, day, -cooler)
    _put(session, campaign_id, state)


def _pass(session: Session, campaign_id: int, days: int) -> None:
    from dndllm26.game.clock import sleep_until_morning
    from dndllm26.game.progression import rest_party

    rest_party(session, campaign_id, "long", 0, downtime=True, in_a_move=True, nights=max(1, days))
    for _night in range(days - 1):
        sleep_until_morning(session, campaign_id)


# --- Afterwards ------------------------------------------------------------------------------------------


def fence(session: Session, campaign_id: int) -> str:
    """Somebody who doesn't ask, and doesn't pay much for not asking."""
    hero = _ready(session, campaign_id)
    _in_town(session, campaign_id)
    state = read(session, campaign_id)
    _free(state)
    if not state["hot"]:
        raise ConflictError("There's nothing in the sack.")
    worth = sum(int(one["worth"]) for one in state["hot"])
    gold = round(worth * (TABLE if state["table"] else FENCE))
    names = [one["name"] for one in state["hot"]]
    state["hot"] = []
    _put(session, campaign_id, state)
    coins(hero, gold)
    session.add(hero)
    who = "The Quiet Table" if state["table"] else "A man with one glove"
    line = f"{who} takes {_list(names)} off {hero.name}'s hands, for {gold:,} gp."
    _logged(session, campaign_id, "fenced", gold=gold)
    _tell(session, campaign_id, line)
    session.commit()
    return line


def sit_down(session: Session, campaign_id: int) -> str:
    """Take the empty chair."""
    from dndllm26.game.deeds import award_deeds
    from dndllm26.game.gm_memory import rule_fact
    from dndllm26.game.market import purse_copper

    hero = _ready(session, campaign_id)
    _in_town(session, campaign_id)
    state = read(session, campaign_id)
    _free(state)
    if state["table"] or not state.get("asked"):
        raise ConflictError("Nobody has asked you to sit down.")
    dues = DUES * _tier(hero.level)
    if purse_copper(hero) < dues * 100:
        raise ConflictError(f"The Table wants {dues:,} gp first.")
    coins(hero, -dues)
    session.add(hero)
    state["table"] = True
    _put(session, campaign_id, state)
    _logged(session, campaign_id, "table")
    line = f"{hero.name} pays {dues:,} gp, and takes the empty chair at the Quiet Table. Nobody says a word. Somebody passes the bread."
    _tell(session, campaign_id, line)
    rule_fact(session, campaign_id, f"{hero.name} belongs to the Quiet Table, the thieves' guild, that marks doors with chalk and talks as little as it can.")  # fmt: skip
    award_deeds(session, campaign_id)
    session.commit()
    return line


# --- Told and shown --------------------------------------------------------------------------------------


def busy(session: Session, campaign_id: int) -> str:
    """Why the story has to wait, or ''."""
    job = read(session, campaign_id)["job"]
    if not job:
        return ""
    return {
        "in": "You're in somebody else's house. Go on, or slip out first.", "seen": "They've seen you. Run, fight, or give yourself up.",
        "court": "The judge is waiting for an answer.",
    }.get(job["stage"], "")  # fmt: skip


def line_for(session: Session, campaign_id: int) -> str:
    state = latest(session, campaign_id, STATE)
    if not state:
        return ""
    state, place, day = (
        read(session, campaign_id),
        town(session, campaign_id),
        _day(session, campaign_id),
    )
    said = []
    if (now := heat(state, place, day)) >= 2 and among_people(session, campaign_id):
        said.append(f"There have been burglaries in this town, and {_word(now)}. Let it be felt, now and then: a longer look, a second watchman. Nobody can prove anything.")  # fmt: skip
    if state["table"]:
        said.append("The hero belongs to the Quiet Table, the thieves' guild. Its people know the hero, and never say so aloud.")  # fmt: skip
    return " ".join(said)


def view(session: Session, campaign_id: int) -> dict[str, Any] | None:
    hero = hero_of(session, campaign_id)
    if hero is None:
        return None
    state = read(session, campaign_id)
    job = state["job"]
    if job and job["stage"] in {"running", "fighting"}:
        return None  # the chase or the fight has the stage
    if job:
        return {"job": _card(session, campaign_id, state, job, hero)}
    if not among_people(session, campaign_id):
        return None
    place, day = town(session, campaign_id), _day(session, campaign_id)
    now, late = heat(state, place, day), _late(session, campaign_id)
    worth = sum(int(one["worth"]) for one in state["hot"])
    return {
        "job": None, "heat": now, "word": _word(now), "late": late, "pocket": state["pocket"] != day, "table": state["table"], "asked": bool(state.get("asked")) and not state["table"],
        "dues": DUES * _tier(hero.level), "good": state["good"],
        "hot": [one["name"] for one in state["hot"]], "hot_worth": round(worth * (TABLE if state["table"] else FENCE)),
        "marks": [
            {
                "key": one.key, "name": one.name[0].upper() + one.name[1:], "owner": one.owner, "look": one.look, "worth": _value(one, hero, state),
                "known": [OBSTACLE[thing].name for thing in _way_in(campaign_id, place, one.key, day // 7) if thing in (state["cased"].get(f"{place}|{one.key}") or [])],
                "can_case": state["cased"].get(f"{place}|{one.key}|day") != day and len(state["cased"].get(f"{place}|{one.key}") or []) < len(ZONES),
            }
            for one in _marks(campaign_id, place, day // 7, state)
        ],
    }  # fmt: skip


def _card(session: Session, campaign_id: int, state: dict[str, Any], job: dict[str, Any], hero: Character) -> dict[str, Any]:  # fmt: skip
    from dndllm26.game.market import purse_copper

    house = HOUSE.get(job["house"])
    card: dict[str, Any] = {
        "stage": job["stage"], "house": house.name[0].upper() + house.name[1:] if house else "In the crowd", "alarm": min(SEEN, job["alarm"]), "most": SEEN, "log": job["log"][-4:],
        "sack": [one["name"] for one in job["loot"]] + ([f"{job['gold']:,} gp"] if job["gold"] else []), "zone": "", "step": 0, "steps": len(ZONES), "told": "", "ways": [],
    }  # fmt: skip
    if job["stage"] == "in" and house:
        thing, day = OBSTACLE[job["way"][job["zone"]]], _day(session, campaign_id)
        card.update(zone=ZONES[job["zone"]][0], step=job["zone"] + 1, told=thing.told)
        card["ways"] = [
            {"label": one.label, "how": f"{one.skill}, DC {_dc(state, house, job['place'], day, one.dc, thing.key)}"}
            for one in thing.ways
        ]  # fmt: skip
    if job["stage"] == "court":
        card.update(fine=job["fine"], days=job["days"], can_pay=purse_copper(hero) >= job["fine"] * 100, talked=job["talked"], tried=job["tried"])  # fmt: skip
    return card


def told_of(session: Session, campaign_id: int) -> str:
    """For the last page: what nobody could ever prove."""
    rows = [
        json.loads(row) for row in session.exec(
            select(GameEvent.payload_json).where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == LOG).order_by(col(GameEvent.id))
        ).all()
    ]  # fmt: skip
    jobs = sum(one["what"] == "job" for one in rows)
    if not jobs:
        return ""
    return f"What nobody could ever prove: {jobs} house{'s' if jobs != 1 else ''} robbed at night{', and a chair at the Quiet Table, the thieves guild' if any(one['what'] == 'table' for one in rows) else ''}."


def go(session: Session, campaign_id: int, do: str, *, what: str = "", way: int = 0, dice: RandomSource | None = None) -> dict[str, str]:  # fmt: skip
    if do == "case":
        return {"note": case(session, campaign_id, what, dice)}
    if do == "crowd":
        return {"note": work_the_crowd(session, campaign_id, dice)}
    if do == "in":
        return {"note": go_in(session, campaign_id, what)}
    if do == "try":
        return {"note": try_it(session, campaign_id, way, dice)}
    if do == "leave":
        return {"note": leave(session, campaign_id)}
    if do in {"run", "fight", "yield"}:
        return {"note": seen(session, campaign_id, do)}
    if do in {"pay", "serve", "talk", "slip"}:
        return {"note": court(session, campaign_id, do, dice)}
    if do == "fence":
        return {"note": fence(session, campaign_id)}
    if do == "table":
        return {"note": sit_down(session, campaign_id)}
    raise ValidationError("Nobody knows how to do that.")
