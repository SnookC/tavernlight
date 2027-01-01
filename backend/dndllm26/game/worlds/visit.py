"""Through a door, and back.

A door to one of the other worlds stands open somewhere in town for ten days at a time. Behind it are five meetings, one
after another, and something like a thread leads home. Whatever goes wrong there costs a strand of it, and when the third is
gone you're out, with nothing. What goes right earns a mark, and at the heart of each world somebody takes marks for what
nobody at home could sell.

And each world has its law, which holds for everything that's done there (planes.py): in one there's no luck, in another
nobody stays dead, in a third everything can be signed for."""

from __future__ import annotations

from dataclasses import replace
import random
from typing import Any

from sqlmodel import Session

from dndllm26.core.errors import ConflictError, NotFoundError, ValidationError
from dndllm26.db.models import Character, Encounter
from dndllm26.game.dice import RandomSource, roll_formula
from dndllm26.game.evening.common import coins, hero_of, into_the_pack, keep, latest
from dndllm26.game.journeys.travel import (
    _day,
    _days,
    _kept_here,
    _moves_to,
    _party,
    _purse,
    _ready,
    _tell,
    _up,
    _where,
)
from dndllm26.game.worlds.planes import WORLD, WORLDS, End, Gift, Scene, World

STATE, LOG = "worlds", "worlds_log"
OPEN = 10  # days that a door stands where it is
STRANDS, MEETINGS = 3, 5
KEYS = ("amulet of the planes", "cubic gate", "well of many worlds")  # whoever carries one picks
DICE = ((17, 5), (11, 3), (5, 2), (1, 1))  # d10s of hurt for each point of it
BOOK_PRICE = {"rare": 4_000, "very rare": 40_000, "legendary": 200_000}
# What a door in the Bright Wood has to say about the time, on a d20 (the book's table, without its century).
HOURS = ((5, 0), (12, 1), (16, 3), (19, 10), (20, 40))
BILL = (
    ("a tenth of what you carry", "gold"),
    ("the taste of strawberries", ""),
    ("a good night's sleep", "tired"),
    ("your reflection, on Thursdays", ""),
    ("a tenth of what you carry", "gold"),
)


# --- What is written down -------------------------------------------------------------------------------


def read(session: Session, campaign_id: int) -> dict[str, Any]:
    state = {"visit": None, "been": {}, "shut": "", **latest(session, campaign_id, STATE)}
    if state["visit"] and state["visit"]["fight"]:
        _count_the_fight(session, state["visit"])
    return state


def _put(session: Session, campaign_id: int, state: dict[str, Any]) -> None:
    keep(session, campaign_id, STATE, state, alone=True)


def _logged(session: Session, campaign_id: int, what: str, **facts: Any) -> None:
    from dndllm26.game.campaigns import add_event

    add_event(session, campaign_id, LOG, {"what": what, "day": _day(session, campaign_id), **facts})
    session.flush()


def _count_the_fight(session: Session, visit: dict[str, Any]) -> None:
    """Won, it's worth a mark. Lost, it's a strand. The next step writes it down."""
    fight = session.get(Encounter, visit["fight"]["id"])
    if fight is not None and fight.status == "active":
        return
    marks, visit["fight"] = visit["fight"]["marks"], None
    if fight is not None and fight.status == "victory":
        visit["marks"] += max(1, marks)
        said = "That's settled. They rather respect it."
    else:
        visit["strands"] -= 1
        said = "You come round somewhere else. A strand of the thread is gone."
    visit["log"] = [*visit["log"], said][-8:]
    _next(visit)


def out(session: Session, campaign_id: int) -> bool:
    return bool(latest(session, campaign_id, STATE).get("visit"))


def place_out_there(session: Session, campaign_id: int) -> str:
    visit = latest(session, campaign_id, STATE).get("visit")
    return f"{_up(WORLD[visit['world']].name)}, behind a door" if visit else ""


# --- The door --------------------------------------------------------------------------------------------


def _has_a_key(session: Session, campaign_id: int) -> bool:
    from dndllm26.game.treasury import carried

    return any(
        name in KEYS for one in _party(session, campaign_id) for name, _count in carried(one)
    )


def open_doors(session: Session, campaign_id: int, state: dict[str, Any]) -> list[World]:
    """One at a time, and another one every ten days; all that there are for whoever carries the right thing."""
    hero = hero_of(session, campaign_id)
    level, day = hero.level if hero else 1, _day(session, campaign_id)
    within = [one for one in WORLDS if one.level <= level]
    if not within:
        return []
    if _has_a_key(session, campaign_id):
        return within
    turn = day // OPEN
    # Every one of them comes round before any comes twice.
    order = list(within)
    random.Random(f"doors:{campaign_id}:{turn // len(within)}:{len(within)}").shuffle(order)
    one = order[turn % len(within)]
    return [] if state["shut"] == f"{one.key}:{turn}" else [one]


def enter(session: Session, campaign_id: int, key: str, dice: RandomSource | None = None) -> str:
    hero = _ready(session, campaign_id)
    state = read(session, campaign_id)
    if state["visit"]:
        raise ConflictError("You're through a door already.")
    if why := _kept_here(session, campaign_id):
        raise ConflictError(why)
    world = WORLD.get(key)
    if world is None or world not in open_doors(session, campaign_id, state):
        raise ValidationError("There's only a wall there.")
    times = state["been"].get(key, {}).get("times", 0)
    order = [one.key for one in world.scenes]
    random.Random(f"worlds:{campaign_id}:{key}:{times}:{_day(session, campaign_id)}").shuffle(order)
    state["visit"] = {
        "world": key, "home": _where(session, campaign_id), "order": order[:MEETINGS], "at": 0, "strands": STRANDS, "marks": 0, "heavy": False,
        "heat": 0, "signed": 0, "days": 0, "fight": None, "stage": "scene", "log": [], "shelf": [],
    }  # fmt: skip
    line = f"{hero.name} goes through. {world.look}"
    _note(state["visit"], line)
    _put(session, campaign_id, state)
    _moves_to(session, campaign_id, place_out_there(session, campaign_id))
    _tell(session, campaign_id, f"{line} {world.law_said}")
    _logged(session, campaign_id, "went", world=key)
    session.commit()
    return line


def _note(visit: dict[str, Any], line: str) -> None:
    visit["log"] = [*visit["log"], line][-8:]


def _there(state: dict[str, Any], *stages: str) -> tuple[dict[str, Any], World]:
    visit = state["visit"]
    if not visit:
        raise ConflictError("You're at home.")
    if visit["fight"] or visit["stage"] not in stages:
        raise ConflictError("Not now.")
    return visit, WORLD[visit["world"]]


def _scene(visit: dict[str, Any]) -> Scene:
    world = WORLD[visit["world"]]
    return next(one for one in world.scenes if one.key == visit["order"][visit["at"]])


def _next(visit: dict[str, Any]) -> None:
    visit["at"] += 1
    if visit["strands"] > 0 and visit["at"] >= len(visit["order"]):
        visit["stage"] = "heart"
    elif visit["strands"] <= 0:
        visit["stage"] = "lost"


# --- The laws -------------------------------------------------------------------------------------------


_THOUGHT = ("intelligence", "wisdom", "charisma")


def _bonus(one: Character, skill: str, world: World) -> int:
    from dndllm26.game.exhaustion import exhaustion_penalty
    from dndllm26.game.skills import skill_bonus

    if world.law != "thought":
        bonus = skill_bonus(one, skill)
    else:
        bonus = max(skill_bonus(one, skill, ability) for ability in _THOUGHT)
    return bonus - exhaustion_penalty(one)


def _best(session: Session, campaign_id: int, skill: str, world: World) -> Character:
    return max(_party(session, campaign_id), key=lambda one: _bonus(one, skill, world))


def _tries(session: Session, campaign_id: int, visit: dict[str, Any], world: World, skill: str, dc: int, dice: RandomSource | None) -> tuple[int, str]:  # fmt: skip
    """By how much it's made or missed, by the law of the place, and how to say so."""
    from dndllm26.game.plain_checks import skill_check

    who = _best(session, campaign_id, skill, world)
    bonus = _bonus(who, skill, world)
    if world.law == "tens":
        return 10 + bonus - dc, f"{who.name}: {skill} 10 {_signed(bonus)} = {10 + bonus} against {dc}"  # fmt: skip
    if world.law == "thought":
        roll = roll_formula("1d20", random_source=dice).total
        return roll + bonus - dc, f"{who.name}: {skill}, by thinking, {roll} {_signed(bonus)} = {roll + bonus} against {dc}"  # fmt: skip
    total, _natural, shown = skill_check(who, skill, dice, worse=world.law == "weight" and visit["heavy"])  # fmt: skip
    if world.law == "whim":
        dc = roll_formula("3d6", random_source=dice).total + 4
    return total - dc, f"{who.name}: {shown} against {dc}"


def _signed(bonus: int) -> str:
    return f"{'+' if bonus >= 0 else '−'} {abs(bonus)}"


def _afterwards(session: Session, campaign_id: int, visit: dict[str, Any], world: World, dice: RandomSource | None) -> str:  # fmt: skip
    """What the place does to people by itself."""
    from dndllm26.game.saves import story_save

    party = _party(session, campaign_id)
    hero = hero_of(session, campaign_id)
    if world.law == "weight" and hero is not None:
        total, why = story_save(hero, party, "wisdom", "despair", dice)
        visit["heavy"] = total < 12
        return f" Wisdom save {total}{why} against 12: " + ("it gets into you. The next thing will be harder." if visit["heavy"] else "you shake it off.")  # fmt: skip
    if world.law == "heat":
        from dndllm26.game.exhaustion import add_exhaustion
        from dndllm26.game.open_air import _bears_it

        dc, told = 8 + visit["heat"], []
        visit["heat"] += 1
        for one in party:
            if _bears_it(one, "fire"):
                continue
            total, _why = story_save(one, party, "constitution", "extreme heat", dice)
            if total < dc:
                name, level = one.name, add_exhaustion(session, one, cause="the heat")
                told.append(f"{name} {total} (exhaustion level {level})")
        return f" The heat, DC {dc}: {'; '.join(told)}." if told else ""
    return ""


# --- A meeting ------------------------------------------------------------------------------------------


def choose(session: Session, campaign_id: int, way: int, *, sign: bool = False, dice: RandomSource | None = None) -> str:  # fmt: skip
    _ready(session, campaign_id)
    state = read(session, campaign_id)
    visit, world = _there(state, "scene")
    scene = _scene(visit)
    if not 0 <= way < len(scene.ways):
        raise ValidationError("That isn't one of the ways.")
    if sign and world.law != "clauses":
        raise ValidationError("Nobody's got a pen.")
    chosen, end, shown, again = scene.ways[way], scene.ways[way].good, "", False
    if chosen.skill and sign:
        visit["signed"] += 1
        shown = f" (signed for: clause {visit['signed']})"
    elif chosen.skill:
        over, how = _tries(session, campaign_id, visit, world, chosen.skill, chosen.dc, dice)
        shown = f" ({how})"
        if over < 0:
            end = chosen.bad or chosen.good
            again = world.law == "again"
        if world.law == "whim" and over >= 10:
            end = replace(end, marks=end.marks + 1)
            shown += ", and then some"
        elif world.law == "whim" and over <= -10:
            end = replace(end, hurt=end.hurt + 2)
            shown += ", by a long way"
    line = f"{scene.title}. {chosen.label}{shown}. {end.said}"
    if end.fight:
        _tell(session, campaign_id, line)
        _note(visit, line)
        _to_blows(session, campaign_id, state, end)
        session.commit()
        return line
    line += _comes_of_it(session, campaign_id, visit, end, dice)
    if again:
        visit["days"] += 1
        line += " You wake at dawn, without a scratch. It's all still to do."
        _sleep(session, campaign_id, 1)
    else:
        line += _afterwards(session, campaign_id, visit, world, dice)
        _next(visit)
    _note(visit, line)
    _tell(session, campaign_id, line)
    _put(session, campaign_id, state)
    if visit["stage"] == "lost":
        line += " " + _home(session, campaign_id, state, world, lost=True, dice=dice)
    session.commit()
    return line


def _sleep(session: Session, campaign_id: int, nights: int) -> None:
    from dndllm26.game.clock import sleep_until_morning
    from dndllm26.game.progression import rest_party

    rest_party(session, campaign_id, "long", 0, downtime=True, in_a_move=True, nights=nights)
    for _night in range(nights - 1):
        sleep_until_morning(session, campaign_id)
    session.flush()


def _comes_of_it(session: Session, campaign_id: int, visit: dict[str, Any], end: End, dice: RandomSource | None) -> str:  # fmt: skip
    told = []
    hero = hero_of(session, campaign_id)
    if end.marks:
        visit["marks"] += end.marks
        told.append("a mark" if end.marks == 1 else f"{end.marks} marks")
    if end.strand:
        visit["strands"] += end.strand
        told.append("a strand of the thread is gone")
    if end.hurt and hero is not None:
        many = end.hurt * next(count for least, count in DICE if hero.level >= least)
        hurt = min(roll_formula(f"{many}d10", random_source=dice).total, max(0, hero.current_hp - 1))  # fmt: skip
        hero.current_hp -= hurt
        session.add(hero)
        told.append(f"{hero.name} takes {hurt} damage")
    if end.gold and hero is not None:
        gold = round(_purse(hero) * abs(end.gold) / 100)
        if gold:
            coins(hero, gold if end.gold > 0 else -gold)
            session.add(hero)
            told.append(f"{gold:,} gp {'the richer' if end.gold > 0 else 'the poorer'}")
    if end.gift and hero is not None:
        into_the_pack(hero, end.gift)
        session.add(hero)
        told.append(f"in your pack: {end.gift}")
    return f" ({_up(', '.join(told))}.)" if told else ""


def _to_blows(session: Session, campaign_id: int, state: dict[str, Any], end: End) -> None:
    from dndllm26.game.combat import start_encounter
    from dndllm26.game.stories.shape import Foe, muster

    party = _party(session, campaign_id)
    key, count = muster(Foe(end.fight, ""), sum(one.level for one in party), len(party))
    opening: list[str] = []
    fight = start_encounter(session, campaign_id, [key] * count, [], opening, picked=True)
    state["visit"]["fight"] = {"id": fight.id, "marks": end.marks}
    _put(session, campaign_id, state)
    if opening:
        _tell(session, campaign_id, " ".join(opening))


# --- The heart of it, and home ----------------------------------------------------------------------------


def _gift_for(session: Session, campaign_id: int, world: World, gift: Gift) -> str:
    """Something that suits them and that they haven't got. The same for as long as the door's open."""
    from dndllm26.game.hoard import pick_treasure
    from dndllm26.game.treasury import GIFTS, carried

    party = _party(session, campaign_id)
    seed = random.Random(
        f"{campaign_id}:{world.key}:{gift.kind}:{_day(session, campaign_id) // OPEN}"
    )
    if gift.kind == "magic":
        return pick_treasure(party, seed)
    hero = hero_of(session, campaign_id)
    have = {name for name, _count in carried(hero)} if hero else set()
    fits = [one.name for one in GIFTS if one.name.startswith(gift.kind) and one.name not in have]
    return seed.choice(fits) if fits else pick_treasure(party, seed)


def _shelf(session: Session, campaign_id: int) -> list[dict[str, Any]]:
    """Five things on a cloth, at the book's own prices."""
    from dndllm26.game.hoard import treasure_pool

    party, found = _party(session, campaign_id), []
    dice = random.Random(f"shelf:{campaign_id}:{_day(session, campaign_id) // OPEN}")
    for rarity in ("rare", "very rare", "very rare", "legendary", "legendary"):
        pool = [one for one in treasure_pool(rarity, party) if one not in {it["item"] for it in found}]  # fmt: skip
        if pool:
            found.append({"item": dice.choice(pool), "price": BOOK_PRICE[rarity]})
    return found


def ask(session: Session, campaign_id: int, way: int, dice: RandomSource | None = None) -> str:
    """What to have for the marks. One thing, and then home; or a look at the cloth, and then home."""
    hero = _ready(session, campaign_id)
    state = read(session, campaign_id)
    visit, world = _there(state, "heart")
    if not 0 <= way < len(world.gifts):
        raise ValidationError("They don't do that here.")
    gift = world.gifts[way]
    if visit["marks"] < gift.marks:
        raise ConflictError(f"That's {gift.marks} marks, and you have {visit['marks']}.")
    if gift.kind == "shop":
        visit["stage"], visit["shelf"] = "shop", _shelf(session, campaign_id)
        line = f"{gift.label}{'' if gift.label[-1:] in '?!.…' else '.'} {gift.said}"
        _tell(session, campaign_id, line)
        _note(visit, line)
        _put(session, campaign_id, state)
        session.commit()
        return line
    thing = _gift_for(session, campaign_id, world, gift)
    asked = gift.label if gift.label[-1:] in "?!.…" else f"{gift.label}."
    line = f"“{asked}” {gift.said} {_given(session, campaign_id, hero, thing)}"
    _tell(session, campaign_id, line)
    _logged(session, campaign_id, "given", world=world.key, kind=gift.kind)
    line += " " + _home(session, campaign_id, state, world, won=gift.kind, dice=dice)
    session.commit()
    return line


def _given(session: Session, campaign_id: int, hero: Character, thing: str) -> str:
    from dndllm26.game.armor import sync_armor_class
    from dndllm26.game.treasury import describe

    into_the_pack(hero, thing)
    session.add(hero)
    session.flush()
    sync_armor_class(session, campaign_id, commit=False)
    note = describe(thing).partition(": ")[2] or describe(thing)
    return f"{hero.name} has the {thing} now: {note}"


def buy(session: Session, campaign_id: int, way: int) -> str:
    hero = _ready(session, campaign_id)
    state = read(session, campaign_id)
    visit, _world = _there(state, "shop")
    if not 0 <= way < len(visit["shelf"]):
        raise ValidationError("That isn't on the cloth.")
    thing = visit["shelf"][way]
    if thing.get("sold"):
        raise ConflictError("There was only the one.")
    if _purse(hero) < thing["price"]:
        raise ConflictError(f"That's {thing['price']:,} gp.")
    coins(hero, -thing["price"])
    thing["sold"] = True
    line = f"{thing['price']:,} gp, and she nods. {_given(session, campaign_id, hero, thing['item'])}"  # fmt: skip
    _tell(session, campaign_id, line)
    _note(visit, line)
    _logged(session, campaign_id, "bought", item=thing["item"], gold=thing["price"])
    _put(session, campaign_id, state)
    session.commit()
    return line


def leave(session: Session, campaign_id: int, dice: RandomSource | None = None) -> str:
    """Along the thread, and out, with empty hands or from the old woman's cloth."""
    _ready(session, campaign_id)
    state = read(session, campaign_id)
    visit, world = _there(state, "scene", "heart", "shop", "lost")
    line = _home(
        session, campaign_id, state, world, lost=visit["stage"] == "lost", won="shop" if visit["stage"] == "shop" else "", dice=dice,
    )  # fmt: skip
    session.commit()
    return line


def _home(session: Session, campaign_id: int, state: dict[str, Any], world: World, *, lost: bool = False, won: str = "", dice: RandomSource | None = None) -> str:  # fmt: skip
    from dndllm26.game.clock import advance_clock
    from dndllm26.game.deeds import award_deeds

    visit = state["visit"]
    home, day = visit["home"], _day(session, campaign_id)
    before = state["been"].get(world.key, {"times": 0, "won": []})
    state["been"] = {**state["been"], world.key: {
        "times": before["times"] + 1, "won": [*before["won"], *([won] if won else [])], "day": day, "lost": lost,
    }}  # fmt: skip
    # A door that's been used is a wall again, until it opens somewhere else.
    state["shut"] = f"{world.key}:{day // OPEN}"
    state["visit"] = None
    _put(session, campaign_id, state)
    _moves_to(session, campaign_id, home)
    line = world.lost if lost else world.home
    line += _at_the_door(session, campaign_id, visit, world, dice)
    _tell(session, campaign_id, line)
    advance_clock(session, campaign_id, "evening")
    _logged(session, campaign_id, "lost" if lost else "home", world=world.key, signed=visit["signed"])  # fmt: skip
    award_deeds(session, campaign_id)
    return line


def _at_the_door(session: Session, campaign_id: int, visit: dict[str, Any], world: World, dice: RandomSource | None) -> str:  # fmt: skip
    """What a world asks of people as they go."""
    from dndllm26.game.saves import story_save

    hero, party = hero_of(session, campaign_id), _party(session, campaign_id)
    if hero is None:
        return ""
    if world.law == "hours":
        roll = roll_formula("1d20", random_source=dice).total
        days = next(many for top, many in HOURS if roll <= top)
        said = f" And at home ({roll} on a d20) "
        said += "the same bell's still ringing." if not days else f"it's {_days(days)} later."
        if days:
            _sleep(session, campaign_id, days)
        total, why = story_save(hero, party, "wisdom", "forgetting", dice)
        if total < 10:
            said += f" You've forgotten all of it by supper (Wisdom save {total}{why} against 10). There's a leaf in your pocket, and you can't think why it makes you want to cry."
        return said
    if world.law == "clauses" and visit["signed"]:
        told = []
        for what, price in BILL[: visit["signed"]] + BILL[:1] * max(0, visit["signed"] - len(BILL)):
            if price == "gold" and (gold := _purse(hero) // 10):
                coins(hero, -gold)
                told.append(f"{what} ({gold:,} gp)")
            elif price == "tired":
                from dndllm26.game.exhaustion import add_exhaustion

                level = add_exhaustion(session, hero, cause="a clause")
                told.append(f"{what} (exhaustion level {level})")
            else:
                told.append(what)
        session.add(hero)
        return f" And here's the bill: {'; '.join(told)}."
    return ""


# --- For the storyteller and the screen ---------------------------------------------------------------------


def line_for(session: Session, campaign_id: int) -> str:
    state = read(session, campaign_id)
    visit = state["visit"]
    if not visit:
        return ""
    world = WORLD[visit["world"]]
    now = (
        f"Just now: {_scene(visit).title}. {_scene(visit).told}"
        if visit["stage"] == "scene"
        else world.heart
    )
    return (
        f"The party is in another world, {world.name}, behind a door in town. {world.look} The law there: {world.law_said} {now} Only the game says what "
        "comes of anything here, when they go on and when they go home: tell of the place and whoever is in it, and give no gifts, powers or treasure."
    )


def view(session: Session, campaign_id: int) -> dict[str, Any] | None:
    hero = hero_of(session, campaign_id)
    state = read(session, campaign_id)
    if hero is None:
        return None
    been = [
        {"key": one.key, "name": one.name, "sky": one.sky, "times": state["been"][one.key]["times"], "won": state["been"][one.key]["won"]}
        for one in WORLDS if one.key in state["been"]
    ]  # fmt: skip
    base: dict[str, Any] = {"visit": None, "doors": [], "been": been, "all": len(WORLDS), "why": ""}
    visit = state["visit"]
    if not visit:
        why = _kept_here(session, campaign_id)
        doors = [] if why else open_doors(session, campaign_id, state)
        if not doors and not been:
            return None
        left = OPEN - _day(session, campaign_id) % OPEN
        return base | {"why": why, "left": left, "doors": [
            {"key": one.key, "name": one.name, "door": one.door, "sky": one.sky, "law": one.law_said, "been": one.key in state["been"]} for one in doors
        ]}  # fmt: skip
    world = WORLD[visit["world"]]
    card: dict[str, Any] = {
        "key": world.key, "name": world.name, "sky": world.sky, "law": world.law_said, "stage": visit["stage"], "at": visit["at"], "of": len(visit["order"]),
        "strands": max(0, visit["strands"]), "marks": visit["marks"], "heavy": visit["heavy"], "signed": visit["signed"], "log": visit["log"][-4:],
        "fight": bool(visit["fight"]), "title": "", "told": "", "ways": [], "sign": world.law == "clauses",
    }  # fmt: skip
    if visit["stage"] == "scene":
        scene = _scene(visit)
        card |= {"title": scene.title, "told": scene.told, "ways": [
            {"label": one.label, "how": _how(session, campaign_id, world, one.skill, one.dc, bool(one.good.fight)), "can": True, "sign": world.law == "clauses" and bool(one.skill)}
            for one in scene.ways
        ]}  # fmt: skip
    elif visit["stage"] == "heart":
        card |= {"title": f"The heart of {world.name}", "told": world.heart, "ways": [
            {"label": one.label, "how": f"{one.marks} {'mark' if one.marks == 1 else 'marks'}: {KINDS[one.kind]}", "can": visit["marks"] >= one.marks, "sign": False}
            for one in world.gifts
        ]}  # fmt: skip
    elif visit["stage"] == "shop":
        purse = _purse(hero)
        card |= {"title": "What's on the cloth", "told": "Five things, and she fans herself, and looks at the sky.", "ways": [
            {"label": one["item"][:1].upper() + one["item"][1:], "how": "sold" if one.get("sold") else f"{one['price']:,} gp", "can": not one.get("sold") and purse >= one["price"], "sign": False}
            for one in visit["shelf"]
        ]}  # fmt: skip
    elif visit["stage"] == "lost":
        card |= {"title": "The thread has broken", "told": "There's nothing left to hold on to."}
    return base | {"visit": card}


KINDS = {
    "charm": "a charm", "magic": "a magic item that suits you", "blessing": "a blessing, for good", "shop": "a look at what's for sale",
}  # fmt: skip


def _how(session: Session, campaign_id: int, world: World, skill: str, dc: int, fight: bool) -> str:
    if not skill:
        return "comes to blows" if fight else "no roll"
    who = _best(session, campaign_id, skill, world)
    if world.law == "tens":
        total = 10 + _bonus(who, skill, world)
        return f"{skill}: {total} against {dc}. {'That will do' if total >= dc else 'That will not do'}"
    if world.law == "whim":
        return f"{skill}, {_signed(_bonus(who, skill, world))}, DC who knows"
    return f"{skill}, DC {dc}"


def told_of(session: Session, campaign_id: int) -> str:
    """For the last page."""
    been = [WORLD[key].name for key in read(session, campaign_id)["been"] if key in WORLD]
    if not been:
        return ""
    if len(been) == len(WORLDS):
        return "Through every one of the eight doors there are, and home again each time."
    return f"Through doors that weren't there, to {', '.join(been)}."


def been_through(session: Session, campaign_id: int) -> dict[str, int]:
    """For the deeds."""
    been = latest(session, campaign_id, STATE).get("been", {})
    return {
        "worlds": len(been), "blessed": sum("blessing" in one["won"] for one in been.values()),
        "shopped": int("shop" in been.get("brass", {}).get("won", [])),
    }  # fmt: skip


def go(session: Session, campaign_id: int, do: str, *, what: str = "", way: int = 0, sign: bool = False, dice: RandomSource | None = None) -> dict[str, Any]:  # fmt: skip
    if do == "enter":
        return {"note": enter(session, campaign_id, what, dice)}
    if do == "choose":
        return {"note": choose(session, campaign_id, way, sign=sign, dice=dice)}
    if do == "ask":
        return {"note": ask(session, campaign_id, way, dice)}
    if do == "buy":
        return {"note": buy(session, campaign_id, way)}
    if do == "leave":
        return {"note": leave(session, campaign_id, dice)}
    raise NotFoundError("There's only a wall there.")
