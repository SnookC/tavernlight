"""Bones, the dice game that's played from here to the coast, for real money.

Three dice each, then one more at a time, and whoever comes nearest to 21 without going over takes the
stakes. They finish their hand first, under a cup, with one die left showing; a tie is theirs, and an
exact 21 pays half as much again. Played soundly that comes out a little in the table's favour. What tips
it is what happens above the dice: a face can be read (Insight), a raise can drive somebody out
(Deception), and a die can be helped along (Sleight of Hand), for those who don't mind being caught.

Everybody brings a purse. Whoever loses all of it goes home and doesn't come back for a while.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Any

from sqlmodel import Session

from dndllm26.core.errors import ConflictError, NotFoundError, ValidationError
from dndllm26.db.models import Character
from dndllm26.game import charts
from dndllm26.game.dice import RandomSource
from dndllm26.game.evening.common import (
    LATE,
    among_people,
    check,
    coins,
    d,
    every,
    hero_of,
    into_the_pack,
    keep,
    latest,
    tell,
)

SITTING, AWAY, BARRED = "bones", "bones_away", "bones_barred"
GOAL = 21
SEATS = 3
SUMS = (1, 2, 5, 10, 25, 50, 100, 250, 500, 1_000, 2_000)
STAYS_AWAY = 14  # days, once the purse is empty
BARRED_FOR = 7
WARIER = 2  # they grow wary: each bluff or trick of an evening is harder than the one before
NEVER_LETS_GO = 20
SHOWN = 8  # lines of the game's own log


@dataclass(frozen=True)
class Gambler:
    key: str
    name: str
    role: str
    says: str
    stands: int  # rolls until they have this much
    purse: int  # how many of the highest stakes they bring
    face: int  # DC to read them
    eye: int  # DC to fool them, by a raise or a trick
    tell: str  # what gives them away
    loaded: bool = False  # their dice never go over


GAMBLERS = (
    Gambler("orla", "Orla Fenn", "a ferrywoman", "Fast water, slow dice. Sit.", 18, 4, 12, 13,
            "Orla looks at the river when she's happy with her hand, wherever the river is"),
    Gambler("brask", "Brask", "a half-orc cooper", "I play until somebody cries. Sometimes it's me.", 19, 5, 10, 12,
            "Brask hums, and the tune stops when it goes badly"),
    Gambler("mother_pell", "Mother Pell", "a midwife, off duty", "I've seen every face there is, dear. At its first try.",
            17, 3, 17, 18, "Mother Pell pats the cup, once, the way she'd pat a good baby"),
    Gambler("ivo", "Ivo Sand", "a caravan guard", "My pay's burning a hole. Help me put it out.", 19, 5, 11, 11,
            "Ivo's knee goes up and down under the table"),
    Gambler("dame_ysolt", "Dame Ysolt", "a widow with rings", "My husband hated this game. He's dead.", 18, 6, 15, 15,
            "Dame Ysolt turns the ring on her smallest finger"),
    Gambler("wick", "Wick", "a lamplighter", "One game. Then the lamps. Then one more game.", 18, 3, 12, 12,
            "Wick counts on his fingers, under the table, where everybody can see it"),
    Gambler("sergeant_hale", "Sergeant Hale", "a watchman out of uniform", "If anybody asks, it's soup in that cup.", 18, 4,
            14, 16, "the sergeant stands a little to attention when he's sure of himself"),
    Gambler("pia", "Pia Longpocket", "a halfling cook", "Loser washes up. I'm joking. I'm not joking.", 19, 4, 13, 14,
            "Pia stops chewing"),
    Gambler("the_abbot", "Brother Clement", "a monk between vows", "It isn't gambling if I tithe the winnings.", 17, 4, 14,
            13, "Brother Clement's lips move, and it's a short prayer or a long one"),
    Gambler("sable", "Sable", "somebody who gives no other name", "Your money or your company. I'll take either.", 18, 6,
            18, 17, "Sable doesn't do anything at all, and does it a moment too long"),
    Gambler("finch", "Lucky Finch", "a very cheerful man", "Never seen dice this kind! Go on, blow on mine.", 19, 6, 13, 15,
            "Finch changes the dice in his cup each time he scratches his ear", loaded=True),
    Gambler("the_twins_aunt", "Aunt Corrie", "a lacemaker", "Just a few coppers, love, for the company.", 18, 5, 16, 16,
            "Aunt Corrie's lace bag rattles, and lace doesn't", loaded=True),
)  # fmt: skip
BY_KEY = {one.key: one for one in GAMBLERS}
LEAVE_BE = "The dice come out in the evening."


# --- Who is there, and with how much ------------------------------------------------------------------


def _day(session: Session, campaign_id: int) -> int:
    from dndllm26.game.clock import current_time

    return current_time(session, campaign_id)[0]


def cleaned_out(session: Session, campaign_id: int) -> set[str]:
    """Whoever has gone home with an empty purse, or with a broken nose, and isn't back yet."""
    today = _day(session, campaign_id)
    return {
        str(one["key"]) for one in every(session, campaign_id, AWAY) if int(one["until"]) > today
    }


def regulars(session: Session, campaign_id: int) -> list[str]:
    """The three who sit down tonight."""
    order = [one.key for one in GAMBLERS]
    random.Random(f"bones:{campaign_id}:{_day(session, campaign_id)}").shuffle(order)
    return order[:SEATS]


def highest_stake(level: int) -> int:
    from dndllm26.game.ventures import cap_for

    return max(one for one in SUMS if one <= max(5, cap_for(level) // 50))


def purse_of(session: Session, campaign_id: int, key: str) -> int:
    hero = hero_of(session, campaign_id)
    left = _sitting(session, campaign_id).get("left", {})
    full = BY_KEY[key].purse * highest_stake(hero.level if hero else 1)
    return int(left.get(key, full))


def _sitting(session: Session, campaign_id: int) -> dict[str, Any]:
    """Tonight's sitting. Yesterday's is over, however it ended."""
    state = latest(session, campaign_id, SITTING)
    if state.get("day") != _day(session, campaign_id):
        return {}
    return state


def _why_not(session: Session, campaign_id: int, state: dict[str, Any]) -> str:
    from dndllm26.game.clock import current_time

    day, time = current_time(session, campaign_id)
    if not among_people(session, campaign_id):
        return "Nobody plays out here. Try in town."
    barred = int(latest(session, campaign_id, BARRED).get("until", 0))
    if barred > day:
        return f"You were caught cheating. No table will have you before day {barred}."
    if state.get("done"):
        return "You've had your evening at the table. They'll be back tomorrow."
    return "" if time in LATE else LEAVE_BE


# --- What the player sees -----------------------------------------------------------------------------


def _can(state: dict[str, Any], gold: int) -> list[str]:
    game = state.get("game") or {}
    if not game or game.get("result"):
        return []
    can = ["roll", "stand"]
    if not game.get("read"):
        can.append("read")
    richer = int(state["left"][game["with"]]) >= 2 * int(game["stake"])
    if not game.get("raised") and richer and gold >= int(game["stake"]):
        can.append("raise")
    if not game.get("palmed"):
        can.append("palm")
    if game.get("found_out"):
        can.append("call")
    return can


def _shown(state: dict[str, Any], gold: int) -> dict[str, Any] | None:
    game = state.get("game")
    if not game:
        return None
    cup = list(game["cup"])
    known = bool(game.get("result")) or game.get("read") == "yes"
    return {
        "with": game["with"], "name": BY_KEY[game["with"]].name, "stake": game["stake"],
        "mine": game["mine"], "total": sum(game["mine"]),
        "theirs": {
            "count": len(cup), "showing": cup[0], "total": sum(cup) if known else None,
            "dice": cup if game.get("result") else None,
        },
        "can": _can(state, gold), "log": list(game["log"])[-SHOWN:], "result": game.get("result"),
    }  # fmt: skip


def table(session: Session, campaign_id: int) -> dict[str, Any]:
    """Everything the table shows, and nothing that's under a cup."""
    from dndllm26.game.market import purse_copper

    hero = hero_of(session, campaign_id)
    state = _sitting(session, campaign_id)
    why = _why_not(session, campaign_id, state) if hero else "There's nobody to play."
    gold = purse_copper(hero) // 100 if hero else 0
    away = cleaned_out(session, campaign_id)
    players = [
        {"key": one.key, "name": one.name, "role": one.role, "says": one.says,
         "purse": purse_of(session, campaign_id, one.key)}
        for one in (BY_KEY[key] for key in regulars(session, campaign_id))
        if one.key not in away
    ]  # fmt: skip
    if not why and not players and not state.get("game"):
        why = "You've cleaned them out. Give it a night, and there will be others."
    top = highest_stake(hero.level) if hero else 0
    return {
        "open": not why, "why": why, "players": [] if why else players,
        "stakes": [one for one in SUMS if one <= min(top, gold)][-4:], "gold": gold,
        "game": None if why else _shown(state, gold), "net": int(state.get("net", 0)),
        "games": int(state.get("games", 0)), "crown": _crown(session, campaign_id),
    }  # fmt: skip


# --- Playing ------------------------------------------------------------------------------------------


def _their_hand(who: Gambler, dice: RandomSource | None) -> list[int]:
    cup = [d(6, dice) for _ in range(3)]
    while sum(cup) < who.stands:
        roll = d(6, dice)
        if who.loaded and sum(cup) + roll > GOAL:
            roll = GOAL - sum(cup)
        cup.append(roll)
    return cup


def _edge(hero: Character, skill: str) -> bool:
    """2024: whoever is trained both with the tool (a gaming set, here) and in the skill has advantage."""
    import json

    from dndllm26.game.backgrounds import background_of, own_tool

    trained = skill in json.loads(hero.skills_json or "[]")
    plays = background_of(hero.resources_json) in {"soldier", "noble"}
    return trained and (plays or own_tool(hero.resources_json) == "gaming")


def _deal(
    session: Session, campaign_id: int, hero: Character, state: dict[str, Any], who: str, stake: int,
    dice: RandomSource | None,
) -> None:  # fmt: skip
    from dndllm26.game.market import purse_copper

    if (state.get("game") or {}).get("result") is None and state.get("game"):
        raise ConflictError("Finish the game you're in first.")
    seated = {one["key"] for one in table(session, campaign_id)["players"]}
    if who not in seated:
        raise NotFoundError("They aren't at the table tonight.")
    if stake not in SUMS or stake > highest_stake(hero.level):
        raise ValidationError(f"Nobody here plays for more than {highest_stake(hero.level):,} gp.")
    if stake * 100 > purse_copper(hero):
        raise ValidationError(f"{hero.name} doesn't have {stake:,} gp.")
    theirs = purse_of(session, campaign_id, who)
    log = []
    if theirs < stake:
        stake = theirs
        log.append(f"{BY_KEY[who].name} puts in all that's left: {stake:,} gp.")
    coins(hero, -stake)
    cup = _their_hand(BY_KEY[who], dice)
    mine = [d(6, dice) for _ in range(3)]
    log.append(
        f"{BY_KEY[who].name} rolls {len(cup)} dice under the cup and leaves the {cup[0]} showing. You have "
        f"{' + '.join(map(str, mine))} = {sum(mine)}."
    )
    state.setdefault("left", {})[who] = theirs
    state["net"] = int(state.get("net", 0)) - stake
    state["games"] = int(state.get("games", 0)) + 1
    state["game"] = {"with": who, "stake": stake, "mine": mine, "cup": cup, "log": log}


def _settle(session: Session, campaign_id: int, hero: Character, state: dict[str, Any], won: int, text: str) -> None:  # fmt: skip
    """The game is over. `won`: what the hero gains beyond the stake; 0 is a loss."""
    game = state["game"]
    stake, who = int(game["stake"]), str(game["with"])
    left = int(state["left"][who])
    if won:
        won = min(won, left)
        coins(hero, stake + won)
        state["net"] = int(state["net"]) + stake + won
        state["left"][who] = left - won
        text += f" You win {won:,} gp."
        if not state["left"][who]:
            text += f" {BY_KEY[who].name} turns out an empty purse, and goes home."
            if random.random() < charts.LEFT_AT_THE_TABLE:
                chart = charts.new_map(session, campaign_id, random.Random())
                into_the_pack(hero, chart)
                text += f" An old {chart} stays behind on the table, for the last of the debt."
            keep(session, campaign_id, AWAY, {
                "key": who, "until": int(state["day"]) + STAYS_AWAY, "why": "empty",
            })  # fmt: skip
    else:
        state["left"][who] = left + stake
        text += f" You lose {stake:,} gp."
    game["result"] = {"won": bool(won), "gold": won or -stake, "text": text}
    game["log"].append(text)


def _crown(session: Session, campaign_id: int) -> int:
    """What an exact 21 pays on top, in hundredths: half as much again, and double on some feasts."""
    from dndllm26.game.evening import feasts

    return 100 if feasts.gift(session, campaign_id) == "dice" else 50


def _show(session: Session, campaign_id: int, hero: Character, state: dict[str, Any]) -> None:
    game = state["game"]
    mine, theirs = sum(game["mine"]), sum(game["cup"])
    name = BY_KEY[game["with"]].name
    stake, crown = int(game["stake"]), _crown(session, campaign_id)
    if mine > GOAL:
        text = f"{mine}: you've gone over. {name} had {theirs}, and it doesn't matter."
        won = 0
    elif theirs > GOAL:
        text = f"You show {mine}. {name} turns the cup over: {theirs}, gone over."
        won = stake + stake * crown // 100 if mine == GOAL else stake
    elif mine > theirs:
        text = f"You show {mine}. {name} turns the cup over: {theirs}."
        won = stake + stake * crown // 100 if mine == GOAL else stake
    else:
        text = f"You show {mine}. {name} turns the cup over: {theirs}" + (
            ", and a tie is theirs." if mine == theirs else "."
        )
        won = 0
    _settle(session, campaign_id, hero, state, won, text)


def _read(hero: Character, game: dict[str, Any], dice: RandomSource | None) -> None:
    who = BY_KEY[game["with"]]
    total, shown = check(hero, "Insight", dice, edge=_edge(hero, "Insight"))
    if total < who.face:
        game["read"] = "no"
        game["log"].append(f"{shown}, against {who.face}. Nothing. It could be anything at all.")
        return
    game["read"] = "yes"
    theirs = sum(game["cup"])
    have = "gone over" if theirs > GOAL else f"sitting on {theirs}"
    game["log"].append(f"{shown}, against {who.face}. {_up(who.tell)}: they've {have}." if theirs > GOAL
                       else f"{shown}, against {who.face}. {_up(who.tell)}: they're {have}.")  # fmt: skip
    if who.loaded:
        game["found_out"] = True
        game["log"].append(f"And those dice are loaded. {who.name} hasn't noticed that you have.")


def _up(text: str) -> str:
    return text[:1].upper() + text[1:]


def _raise(
    session: Session, campaign_id: int, hero: Character, state: dict[str, Any],
    dice: RandomSource | None,
) -> None:  # fmt: skip
    game = state["game"]
    who = BY_KEY[game["with"]]
    wary = who.eye + WARIER * int(state.get("bluffs", 0))
    state["bluffs"] = int(state.get("bluffs", 0)) + 1
    game["raised"] = True
    total, shown = check(hero, "Deception", dice, edge=_edge(hero, "Deception"))
    theirs = sum(game["cup"])
    if total >= wary and (theirs < NEVER_LETS_GO or theirs > GOAL):
        _settle(
            session, campaign_id, hero, state, int(game["stake"]),
            f"You double it without a blink ({shown}, against {wary}). {who.name} looks at you, and lets it go.",
        )  # fmt: skip
        return
    coins(hero, -int(game["stake"]))
    state["net"] = int(state["net"]) - int(game["stake"])
    game["stake"] = 2 * int(game["stake"])
    game["log"].append(
        f"You double it ({shown}, against {wary}). {who.name} matches it: {game['stake']:,} gp each."
    )


def _palm(
    session: Session, campaign_id: int, hero: Character, state: dict[str, Any], face: int,
    dice: RandomSource | None,
) -> None:  # fmt: skip
    if not 1 <= face <= 6:
        raise ValidationError("A die has six sides.")
    game = state["game"]
    who = BY_KEY[game["with"]]
    wary = who.eye + WARIER * int(state.get("tricks", 0))
    state["tricks"] = int(state.get("tricks", 0)) + 1
    game["palmed"] = True
    total, shown = check(hero, "Sleight of Hand", dice, edge=_edge(hero, "Sleight of Hand"))
    if total >= wary:
        was = game["mine"][-1]
        game["mine"][-1] = face
        game["log"].append(
            f"{shown}, against {wary}. The {was} is a {face} now, and nobody saw it. You have {sum(game['mine'])}."
        )
        return
    from dndllm26.game.gm_memory import rule_fact

    until = int(state["day"]) + BARRED_FOR
    state["done"] = True
    _settle(session, campaign_id, hero, state, 0,
            f"{shown}, against {wary}. {who.name} has you by the wrist, with the die still in your palm.")  # fmt: skip
    keep(session, campaign_id, BARRED, {"until": until, "by": who.name}, alone=True)
    rule_fact(session, campaign_id, f"{hero.name} was caught cheating at dice by {who.name}, {who.role}. Word is going round.")  # fmt: skip
    tell(session, campaign_id,
         f"{hero.name} is caught cheating at dice by {who.name}, {who.role}, loses the stake, and is shown the door. "
         f"No table will have {hero.name} before day {until}.")  # fmt: skip


def _call(session: Session, campaign_id: int, hero: Character, state: dict[str, Any]) -> None:
    """Their dice are loaded, and the whole room hears it: the stake back, and three times it."""
    game = state["game"]
    who = BY_KEY[game["with"]]
    if not game.get("found_out"):
        raise ConflictError("That needs proof.")
    stake = int(game["stake"])
    fine = min(3 * stake, int(state["left"][who.key]))
    coins(hero, stake + fine)
    state["net"] = int(state["net"]) + stake + fine
    state["left"][who.key] = 0
    text = (
        f"You split {who.name}'s dice with the hilt of your knife, and lead runs out on the table. The room sees to it that "
        f"you get your stake back, and {fine:,} gp for your trouble."
    )
    game["result"] = {"won": True, "gold": fine, "text": text}
    game["log"].append(text)
    keep(session, campaign_id, AWAY,
         {"key": who.key, "until": int(state["day"]) + 2 * STAYS_AWAY, "why": "loaded dice"})  # fmt: skip
    tell(session, campaign_id, f"{hero.name} finds {who.name}, {who.role}, playing with loaded dice, and says so out loud.")  # fmt: skip


def get_up(session: Session, campaign_id: int, *, late: bool = True) -> str:
    """The evening at the table is over. Says so in the story, if there was one. No commit."""
    from dndllm26.game.clock import advance_clock, current_time

    state = _sitting(session, campaign_id)
    if not state or state.get("done") or not state.get("games"):
        return ""
    hero = hero_of(session, campaign_id)
    keep(session, campaign_id, SITTING, {**state, "done": True, "game": None}, alone=True)
    games, net = int(state["games"]), int(state["net"])
    name = hero.name if hero else "The hero"
    how = (
        f"{net:,} gp up"
        if net > 0
        else f"{-net:,} gp down"
        if net < 0
        else "with the money you came with"
    )
    how = how.replace("you came with", f"{name} came with")
    line = (
        f"{name} spends the evening at the dice table: {'one game' if games == 1 else f'{games} games'}, and gets up "
        f"{how}."
    )
    tell(session, campaign_id, line)
    if late and current_time(session, campaign_id)[1] == "evening":
        advance_clock(session, campaign_id, "night")
    return line


def act(
    session: Session, campaign_id: int, do: str, *, who: str = "", stake: int = 0, face: int = 0,
    dice: RandomSource | None = None,
) -> dict[str, Any]:  # fmt: skip
    """One thing done at the table. Returns the table as it stands afterwards."""
    from dndllm26.game.combat import active_encounter
    from dndllm26.game.market import purse_copper
    from dndllm26.game.progression import _require_idle, playable_campaign

    playable_campaign(session, campaign_id)
    _require_idle(session, campaign_id)
    if do == "leave":
        get_up(session, campaign_id)
        session.commit()
        return table(session, campaign_id)
    if active_encounter(session, campaign_id):
        raise ConflictError("Not in the middle of a fight.")
    hero = hero_of(session, campaign_id)
    state = _sitting(session, campaign_id)
    if hero is None or (why := _why_not(session, campaign_id, state)):
        raise ConflictError(why if hero else "There's nobody to play.")
    state.setdefault("day", _day(session, campaign_id))
    if do == "deal":
        _deal(session, campaign_id, hero, state, who, stake, dice)
    else:
        if do not in _can(state, purse_copper(hero) // 100):
            raise ConflictError("Not now.")
        game = state["game"]
        if do == "roll":
            game["mine"].append(d(6, dice))
            game["log"].append(f"You roll a {game['mine'][-1]}. That makes {sum(game['mine'])}.")
            if sum(game["mine"]) >= GOAL:
                _show(session, campaign_id, hero, state)
        elif do == "stand":
            _show(session, campaign_id, hero, state)
        elif do == "read":
            _read(hero, game, dice)
        elif do == "raise":
            _raise(session, campaign_id, hero, state, dice)
        elif do == "palm":
            _palm(session, campaign_id, hero, state, face, dice)
        elif do == "call":
            _call(session, campaign_id, hero, state)
    session.add(hero)
    keep(session, campaign_id, SITTING, state, alone=True)
    if ((state.get("game") or {}).get("result") or {}).get("won"):
        from dndllm26.game.deeds import award_deeds

        award_deeds(session, campaign_id)
    session.commit()
    return table(session, campaign_id)
