"""The one who'd like to have the land comes for it. There's a letter, four weeks to get ready, and a day on which it's
decided: five moments, the hero in one place at a time, and the line going this way and that.

The rules have nothing on armies. Every roll here is a check like any other, every fight a fight, and how the rest of the
field goes by itself comes from how many there are, how they've been drilled, and whether they'd rather be somewhere else.

Everything's kept in the land's own state, under "war"."""

from __future__ import annotations

import math
import random
from collections.abc import Sequence
from typing import Any

from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError, ValidationError
from dndllm26.db.models import Character
from dndllm26.game.dice import RandomSource
from dndllm26.game.realm.field import FOES, MEASURE, MEASURES, MOMENT, MOMENTS, Foe, Move, Turn
from dndllm26.game.realm.lands import LAND

WEEKS = 4  # to get ready in
ROUNDS = 5
ROUT = 7  # so far along that there's nobody left to push
WON = 3
THEIRS = 0.125  # how many of a hundred the other side brings; the hero begins with seven
PUSH = 1.3  # how much being more, and better, moves the line by itself
QUIET = 8  # weeks in a new chair before anybody writes
AT_LAST = 20  # and by then somebody has
CHANCE = 0.13  # a week
PEACE = {"won": 50, "duel": 50, "drawn": 20, "lost": 30, "paid": 40, "talked": 30}  # weeks
THEIR_VILLAGES = {
    "nettlemarch": (("Next Hill", "a hill, with a view of yours", 90, 50), ("Hedge End", "the other side of the hedge", 92, 12), ("Stirrup", "horses, all of them painted", 8, 14)),
    "harrow": (("Cold Ash", "a bell, and nobody to ring it", 92, 36), ("Novices' Green", "eleven novices and a football", 10, 54), ("Lower Vespers", "early to bed", 10, 10)),
    "roe": (("Patience", "benches", 92, 8), ("Long Wait", "an inn with one very old guest", 8, 56), ("Osbert's Rest", "a hill that's the shape of a chair", 94, 58)),
}  # fmt: skip


def foe_of(state: dict[str, Any]) -> Foe:
    return FOES[state["land"]]


def on(state: dict[str, Any]) -> dict[str, Any] | None:
    return state.get("war") or None


def villages(state: dict[str, Any]) -> list[dict[str, Any]]:
    """Those that came with the land, and those that have come over since."""
    return [
        {"name": one.name, "what": one.what, "x": one.x, "y": one.y} for one in LAND[state["land"]].villages
    ] + [
        {"name": name, "what": what, "x": x, "y": y}
        for name, what, x, y in THEIR_VILLAGES[state["land"]][: int(state.get("taken", 0))]
    ]  # fmt: skip


def _clamp(value: float, low: float = 0, high: float = 10) -> float:
    return max(low, min(high, value))


_TENS = ("", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety")
_ONES = ("", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine")


def _about(count: int) -> str:
    """As people say it who've looked at a field: "sixty", "a hundred and fifty", "four hundred"."""
    if count < 95:
        return _TENS[max(2, round(count / 10))]
    near = round(count / 50) * 50
    if near >= 2000:
        return f"{_ONES[min(9, near // 1000)]} thousand"
    hundreds = {10: "a thousand"}.get(near // 100, "a hundred" if near // 100 == 1 else "")
    hundreds = hundreds or (
        f"{_ONES[near // 100]} hundred" if near < 1000 else f"{near // 100} hundred"
    )
    return f"{hundreds} and fifty" if near % 100 else hundreds


def _named(text: str, foe: Foe, war: dict[str, Any] | None = None) -> str:
    them = "him" if foe.they == "he" else "her"
    if war:
        text = text.replace("{ours}", _about(war["men"])).replace("{many}", _about(war["foes"]))
    return (
        text.replace("{Champion}", foe.champion[:1].upper() + foe.champion[1:])
        .replace("{champion}", foe.champion).replace("{arms}", foe.arms).replace("{them}", them)
        .replace("{they}", foe.they).replace("{They}", foe.they.capitalize())
    )  # fmt: skip


# --- How it starts ---------------------------------------------------------------------------------------


def begin(
    campaign_id: int, state: dict[str, Any], day: int, *, mine: bool = False
) -> dict[str, Any]:
    """A letter: theirs, or the hero's own."""
    foe, before = foe_of(state), int(state.get("wars", 0))
    dice = random.Random(f"war:{campaign_id}:{day}:{before}")
    why, letter = foe.letters[before % len(foe.letters)]
    if before >= len(foe.letters):
        letter = foe.again
    theirs = (
        max(LAND[state["land"]].folk, state["folk"] * 0.8)
        * THEIRS
        * (1 + 0.15 * before + 0.06 * state.get("rank", 0))
    )
    war = {
        "stage": "ready" if mine else "letter", "why": why, "letter": "" if mine else letter, "came": day, "day": (day // 7 + WEEKS) * 7, "mine": mine,
        "men": round(state["folk"] * 0.07), "foes": round(theirs * dice.uniform(0.92, 1.12)), "heart": _clamp(3 + state["love"] / 2, 1),
        "theirs": 6, "craft": 0, "done": [], "has": [], "wrote": False, "known": False, "line": 0, "round": 0, "moments": [], "log": [], "result": "",
    }  # fmt: skip
    state["war"] = war
    state["wars"] = before + 1
    return war


def may_come(campaign_id: int, state: dict[str, Any], day: int) -> bool:
    """Nobody writes in the first weeks, or while there's peace on paper, or when they've nothing left to lose."""
    if on(state) or int(state.get("taken", 0)) >= len(THEIR_VILLAGES[state["land"]]):
        return False
    quiet = max(int(state["since"]) + QUIET * 7, int(state.get("peace", 0)))
    if day < quiet:
        return False
    if day >= quiet + (AT_LAST - QUIET) * 7:
        return True
    return random.Random(f"war?:{campaign_id}:{day}").random() < CHANCE


def a_week(campaign_id: int, state: dict[str, Any], day: int) -> list[str]:
    """What a week's end does to a war, or to a peace. Returns the news."""
    war = on(state)
    if war is None:
        if not may_come(campaign_id, state, day):
            return []
        begin(campaign_id, state, day)
        return [
            f"A rider has come with a letter from {foe_of(state).name}. He won't get off his horse."
        ]
    foe = foe_of(state)
    if war["stage"] == "letter":
        war["stage"] = "ready"
        return [f"No answer is an answer, and {foe.short} has taken it for one. They're coming."]
    if war["stage"] == "ready" and day >= war["day"]:
        war["stage"] = "field"
        where = (
            "on their own hill, waiting for you"
            if war["mine"]
            else f"in front of {LAND[state['land']].seat}"
        )
        return [f"{foe.short[:1].upper()}{foe.short[1:]} is here, {where}, with everybody."]
    if war["stage"] == "field" and not war["round"] and day >= war["day"] + 7:
        state["love"], state["grain"] = _clamp(state["love"] - 0.5), _clamp(state["grain"] - 1)
        war["heart"] = _clamp(war["heart"] - 1, 1)
        return [
            f"{foe.short[:1].upper()}{foe.short[1:]} is still out there. They've begun on the sheep. People ask where you are."
        ]
    return []


# --- The letter --------------------------------------------------------------------------------------------


def _to_the_letter(state: dict[str, Any]) -> list[dict[str, Any]]:
    from dndllm26.game.realm.rule import a_week as taxes

    war, foe = state["war"], foe_of(state)
    sum_ = 10 * taxes(state)
    return [
        {"label": "“Let them come”", "how": f"{WEEKS} weeks to get ready", "can": True},
        {"label": "Write back, and be very polite about it", "how": "Persuasion, DC 16, once", "can": not war["wrote"]},
        {"label": "Send them money", "how": f"{sum_:,} gp. Love and order −1", "can": state["gold"] >= sum_},
        {"label": f"“You and me, then”: {foe.champion}, at noon", "how": "comes to blows", "can": True},
    ]  # fmt: skip


def reply(session: Session, campaign_id: int, state: dict[str, Any], hero: Character, way: int, dice: RandomSource | None) -> str:  # fmt: skip
    from dndllm26.game.plain_checks import skill_check
    from dndllm26.game.realm.rule import a_week as taxes

    war, foe = _at(state, "letter"), foe_of(state)
    ways = _to_the_letter(state)
    if not 0 <= way < len(ways):
        raise ValidationError("That isn't one of the ways.")
    if not ways[way]["can"]:
        raise ConflictError("The coffers haven't got it." if way == 2 else "You've written. They've read it out at supper.")  # fmt: skip
    if way == 0:
        war["stage"] = "ready"
        return f"You write it on the back of their own letter, and send it back. There are {WEEKS} weeks."
    if way == 1:
        war["wrote"] = True
        total, _natural, how = skill_check(hero, "Persuasion", dice)
        if total >= 16:
            return _ends(state, "talked", f"({how} against 16.) It's a very good letter. {foe.short[:1].upper()}{foe.short[1:]} reads it twice, and then has it framed, and then there doesn't seem to be a war any more.")  # fmt: skip
        war["stage"], war["theirs"] = "ready", war["theirs"] + 1
        return f"({how} against 16.) They read it out at supper. There's a good deal of laughing, and then somebody says: “Well, now we'll have to.”"
    if way == 2:
        state["gold"] -= 10 * taxes(state)
        state["love"], state["order"] = _clamp(state["love"] - 1), _clamp(state["order"] - 1)
        return _ends(state, "paid", "You send a cart. They count it twice, and send back the cart. Your own people watched it go by, both times.")  # fmt: skip
    _to_blows(session, campaign_id, state, "duel")
    return f"Noon, and a field that belongs to nobody. Everybody has come, from both sides, and somebody's selling buns. There's {foe.champion}."


def _at(state: dict[str, Any], stage: str) -> dict[str, Any]:
    war = on(state)
    if war is None or war["stage"] != stage or state.get("fight"):
        raise ConflictError("That isn't what's going on just now.")
    return war


# --- Four weeks ---------------------------------------------------------------------------------------------


def _best(hero: Character, skills: Sequence[str]) -> str:
    from dndllm26.game.plain_checks import check_bonus

    return max(skills, key=lambda skill: check_bonus(hero, skill))


def measures(state: dict[str, Any], hero: Character | None, day: int) -> list[dict[str, Any]]:
    from dndllm26.game.realm.rule import a_week as taxes

    war = state["war"]
    told = []
    for one in MEASURES:
        costs, times = round(one.costs * taxes(state)), war["done"].count(one.key)
        how = [f"{_best(hero, one.skills)}, DC {one.dc}"] if one.skills and hero else []
        if costs:
            how.append(f"{costs:,} gp")
        poor = state["gold"] < costs
        hungry = one.key in {"call", "feed"} and state["grain"] < 1
        told.append({
            "key": one.key, "name": one.name, "does": one.does, "how": ", ".join(how), "done": times >= one.often, "times": times,
            "can": times < one.often and not poor and not hungry and day < war["day"],
            "why": "The coffers haven't got it" if poor else "There isn't the grain for it" if hungry else "",
        })  # fmt: skip
    return told


def prepare(session: Session, campaign_id: int, state: dict[str, Any], hero: Character, key: str, dice: RandomSource | None) -> str:  # fmt: skip
    """One of the weeks. The week itself goes by afterwards."""
    from dndllm26.game.plain_checks import skill_check
    from dndllm26.game.realm.rule import _day
    from dndllm26.game.realm.rule import a_week as taxes

    war = _at(state, "ready")
    if key not in MEASURE:
        raise ValidationError("Nobody knows how to do that.")
    offered = next(
        one for one in measures(state, hero, _day(session, campaign_id)) if one["key"] == key
    )
    if offered["done"]:
        raise ConflictError("That's been done.")
    if not offered["can"]:
        raise ConflictError(f"{offered['why'] or 'There is no time left for that'}.")
    one = MEASURE[key]
    state["gold"] -= round(one.costs * taxes(state))
    war["done"].append(key)
    shown, won = "", True
    if one.skills:
        total, _natural, how = skill_check(hero, _best(hero, one.skills), dice)
        won, shown = total >= one.dc, f" ({how} against {one.dc})"
    if won:
        _takes_hold(state, war, key)
    elif key == "whisper":
        war["theirs"] = _clamp(war["theirs"] + 1)
    line = f"{one.name}{shown}. {one.good if won else one.bad}"
    war["log"].append(line)
    return line


def _takes_hold(state: dict[str, Any], war: dict[str, Any], key: str) -> None:
    names = {"scout": "scouted", "hire": "hired", "feed": "fed"}
    war["has"] = [*dict.fromkeys([*war["has"], names.get(key, key)])]
    if key == "call":
        war["men"] += round(state["folk"] * 0.025)
        state["love"], state["grain"] = _clamp(state["love"] - 1), _clamp(state["grain"] - 1)
    elif key == "drill":
        war["craft"] += 1
    elif key == "hire":
        war["men"] += max(40, round(war["foes"] * 0.3))
    elif key == "scout":
        war["known"] = True
        war["line"] += 1
    elif key == "friends":
        war["men"] += max(40, round(war["foes"] * 0.25))
    elif key == "ditch":
        war["line"] += 1
    elif key == "feed":
        war["heart"] = _clamp(war["heart"] + 2)
        state["grain"] = _clamp(state["grain"] - 1)
    elif key == "whisper":
        war["theirs"] = _clamp(war["theirs"] - 2)


# --- The day ------------------------------------------------------------------------------------------------


def take_the_field(campaign_id: int, state: dict[str, Any], season: str) -> str:
    """Everybody's here. Five moments are drawn, the first and the last of them from their own piles."""
    war = on(state)
    if war is None or war["stage"] not in {"ready", "field"} or war["round"] or state.get("fight"):
        raise ConflictError("That isn't what's going on just now.")
    land = LAND[state["land"]]
    dice = random.Random(f"field:{campaign_id}:{war['came']}:{war['day']}")
    fits = [
        one for one in MOMENTS
        if one.country in {"", land.country} and one.season in {"", season} and (not one.work or one.work in state["works"])
    ]  # fmt: skip
    now = [one.key for one in fits if one.when == "first"]
    last = [one.key for one in fits if one.when == "last"]
    between = [one for one in fits if not one.when]
    # What only happens here, or in this season, or because of what's been built goes first.
    own = [one.key for one in between if one.country or one.season or one.work]
    others = [one.key for one in between if one.key not in own]
    picked = dice.sample(own, min(len(own), 1 if dice.random() < 0.5 else 2))
    picked += dice.sample(others, ROUNDS - 2 - len(picked))
    dice.shuffle(picked)
    war["moments"] = [dice.choice(now), *picked, dice.choice(last)]
    war["stage"], war["round"] = "field", 1
    if "wall" in state["works"] and not war["mine"]:
        war["line"] += 1
    if war["mine"]:
        war["line"] -= 1  # they've got the hill
    return f"{war['men']:,} of yours, and {_their_number(war)} of theirs. {'It is their hill.' if war['mine'] else 'It is your barley.'}"


def _their_number(war: dict[str, Any]) -> str:
    return (
        f"{war['foes']:,}" if war["known"] else f"about {max(50, round(war['foes'] / 50) * 50):,}"
    )


def _casters(session: Session, campaign_id: int) -> bool:
    from dndllm26.game.spellcasting import known_spells

    party = session.exec(select(Character).where(Character.campaign_id == campaign_id)).all()
    return any(one.current_hp > 0 and known_spells(one) for one in party)


def _has(session: Session, campaign_id: int, war: dict[str, Any], what: str) -> bool:
    return not what or what in war["has"] or (what == "magic" and _casters(session, campaign_id))


_LACKS = {
    "drill": "They've never been drilled", "scouted": "You haven't been to look at them", "hired": "You haven't hired anybody",
    "friends": "You haven't any on the hill", "ditch": "There aren't any ditches", "fed": "There's no pie", "magic": "Nobody here can",
}  # fmt: skip


def act(session: Session, campaign_id: int, state: dict[str, Any], hero: Character, way: int, dice: RandomSource | None) -> str:  # fmt: skip
    """The hero's part in this moment."""
    from dndllm26.game.plain_checks import skill_check

    war = _at(state, "field")
    if not war["round"]:
        raise ConflictError("It hasn't begun yet.")
    moment = MOMENT[war["moments"][war["round"] - 1]]
    if not 0 <= way < len(moment.moves):
        raise ValidationError("That isn't one of the ways.")
    move = moment.moves[way]
    if not _has(session, campaign_id, war, move.needs):
        raise ConflictError(f"{_LACKS[move.needs]}.")
    foe = foe_of(state)
    if move.fight or move.duel:
        _to_blows(session, campaign_id, state, "duel" if move.duel else move.fight, way)
        return f"{_named(moment.title, foe, war)}. {_named(move.label, foe, war)}."
    shown, turn = "", move.good
    if move.skills:
        total, _natural, how = skill_check(hero, _best(hero, move.skills), dice)
        shown = f" ({how} against {move.dc})"
        if total < move.dc:
            turn = move.bad or move.good
    return f"{_named(moment.title, foe, war)}. {_named(move.label, foe, war)}{shown}. " + _goes(
        campaign_id, state, turn
    )


def _goes(campaign_id: int, state: dict[str, Any], turn: Turn) -> str:
    """The moment's over: what the hero did, and what everybody else did meanwhile."""
    war, foe = state["war"], foe_of(state)
    before = war["line"]
    war["men"] = max(10, round(war["men"] * (1 + turn.men / 100)))
    war["foes"] = max(10, round(war["foes"] * (1 + turn.foes / 100)))
    war["heart"], war["theirs"] = (
        _clamp(war["heart"] + turn.heart),
        _clamp(war["theirs"] + turn.theirs),
    )
    dice = random.Random(f"line:{campaign_id}:{war['came']}:{war['round']}")
    by_itself = round(_clamp(PUSH * math.log2(_weight(war)) + dice.uniform(-1.6, 1.0), -2, 2))
    war["line"] = round(_clamp(war["line"] + turn.line + by_itself, -ROUT, ROUT))
    war["men"] = max(
        10, round(war["men"] * (1 - dice.uniform(0.02, 0.05) - 0.01 * max(0, -by_itself)))
    )
    war["foes"] = max(
        10, round(war["foes"] * (1 - dice.uniform(0.02, 0.05) - 0.01 * max(0, by_itself)))
    )
    moved = war["line"] - before
    how = (
        "The line goes forward"
        if moved > 0
        else "The line comes back"
        if moved < 0
        else "The line stays where it is"
    )
    said = f"{_named(turn.said, foe, war)} {how}{' a long way' if abs(moved) > 2 else ''}."
    war["log"].append(said)
    war["round"] += 1
    if war["line"] >= ROUT or war["theirs"] <= 0:
        war["result"] = "won"
    elif war["line"] <= -ROUT or war["heart"] <= 0:
        war["result"] = "lost"
    elif war["round"] > ROUNDS:
        war["result"] = "won" if war["line"] >= WON else "lost" if war["line"] <= -WON else "drawn"
    if war["result"]:
        war["stage"] = "over"
    return said


def _weight(war: dict[str, Any]) -> float:
    """How much heavier one side is than the other: how many, how willing, how well they know their left."""
    ours = war["men"] * (0.5 + war["heart"] / 10) * (1 + 0.15 * war["craft"])
    return float(ours / (war["foes"] * (0.5 + war["theirs"] / 10)))


def _to_blows(
    session: Session, campaign_id: int, state: dict[str, Any], kind: str, way: int = 0
) -> None:
    """Swords: with some of them, or with the one who leads them."""
    from dndllm26.game.combat import start_encounter
    from dndllm26.game.realm.rule import _tell
    from dndllm26.game.stories.shape import Foe as Trouble
    from dndllm26.game.stories.shape import muster

    party = session.exec(select(Character).where(Character.campaign_id == campaign_id)).all()
    up = [one for one in party if one.current_hp > 0]
    duel = kind == "duel"
    key, count = muster(
        Trouble("soldiers" if duel else kind, "", boss=duel), sum(one.level for one in up), len(up)
    )
    opening: list[str] = []
    fight = start_encounter(
        session,
        campaign_id,
        [key] * count,
        [foe_of(state).champion] if duel else [],
        opening,
        picked=True,
    )
    state["fight"] = {"id": fight.id, "war": True, "duel": duel, "way": way}
    if opening:
        _tell(session, campaign_id, " ".join(opening))


def after_the_fight(campaign_id: int, state: dict[str, Any], *, won: bool) -> None:
    """Counted whenever somebody looks, until the next step writes it down: nothing here may depend on when."""
    war, blows = state["war"], state["fight"]
    state["fight"] = None
    if war["stage"] == "letter":  # the two of them, at noon, and that was all of it
        war["stage"], war["result"] = "over", "duel" if won else "lost"
        foe = foe_of(state)
        war["log"].append(
            f"{foe.champion[:1].upper()}{foe.champion[1:]} gets up, with some help, and shakes your hand. The buns are all gone."
            if won else "They carry you off. They're very nice about it. Somebody gives you a bun."
        )  # fmt: skip
        return
    move: Move = MOMENT[war["moments"][war["round"] - 1]].moves[blows["way"]]
    lost = Turn("They had to come and get you.", line=-2, heart=-2, men=-5)
    _goes(campaign_id, state, move.good if won else lost)


# --- And afterwards ------------------------------------------------------------------------------------------


def _ends(state: dict[str, Any], how: str, said: str) -> str:
    """Peace, for so many weeks, and what it has cost or brought."""
    war = state["war"]
    state["peace"] = war["came"] + PEACE[how] * 7
    state["won"] = [
        *state.get("won", []),
        {"foe": foe_of(state).short, "why": war["why"], "how": how},
    ][-12:]
    state["war"] = None
    return said


def home(campaign_id: int, state: dict[str, Any], hero: Character) -> str:
    """Everybody goes home, those who can. What it was worth goes into the land."""
    from dndllm26.game.realm.rule import WORK
    from dndllm26.game.realm.rule import a_week as taxes

    war, foe = _at(state, "over"), foe_of(state)
    result, told = war["result"], []
    fell = max(0, round(state["folk"] * 0.07) - war["men"]) if war["moments"] else 0

    def bring(**by: float) -> None:
        for meter, value in by.items():
            state[meter] = _clamp(state[meter] + value)
            told.append(f"{meter} {value:+g}".replace("-", "−"))

    if result in {"won", "duel"}:
        gold = (9 if result == "won" else 4) * taxes(state)
        state["gold"] += gold
        told.append(f"+{gold:,} gp")
        bring(love=2, order=1)
        said = f"{foe.pays}"
        if result == "won":
            taken, more = int(state.get("taken", 0)), THEIR_VILLAGES[state["land"]]
            if taken < len(more):
                state["taken"] = taken + 1
                state["folk"] = round(state["folk"] * 1.12)
                said += f" On the way back there's a village that says it has always been yours: {more[taken][0]}, {more[taken][1]}."
                told.append("a village, and everybody in it")
    elif result == "drawn":
        said = "At dusk both sides go home, and both of them sing. Nobody has won, which will have to be explained to the children."
        bring(order=-1)
    else:
        gold = round(state["gold"] / 2)
        state["gold"] -= gold
        said = f"{foe.short[:1].upper()}{foe.short[1:]} sits in your chair for an afternoon. It's uncomfortable. By evening there's a paper, and you sign it."
        if gold:
            told.append(f"−{gold:,} gp")
        bring(love=-1, order=-2)
        if state["works"]:
            gone = random.Random(f"burnt:{campaign_id}:{war['came']}").choice(state["works"])
            state["works"] = [key for key in state["works"] if key != gone]
            told.append(f"{WORK[gone].name.lower()} is gone")
    fell = min(fell, round(state["folk"] * 0.08))
    if fell:
        state["folk"] = max(60, state["folk"] - fell)
        told.append(f"{fell} who didn't come home" if fell > 1 else "one who didn't come home")
    return _ends(state, result, f"{said} ({', '.join(told)}.)")


# --- For the screen and the storyteller ----------------------------------------------------------------------


def view(session: Session, campaign_id: int, state: dict[str, Any], hero: Character | None, day: int) -> dict[str, Any] | None:  # fmt: skip
    war = on(state)
    if war is None:
        return None
    foe, stage = foe_of(state), war["stage"]
    told: dict[str, Any] = {
        "stage": stage, "foe": foe.name, "short": foe.short, "arms": foe.arms, "color": foe.color, "why": war["why"], "letter": war["letter"], "mine": war["mine"],
        "men": war["men"], "foes": _their_number(war), "heart": war["heart"], "theirs": war["theirs"] if war["known"] else None, "craft": war["craft"],
        "line": war["line"], "rout": ROUT, "won": WON, "round": min(war["round"], ROUNDS), "rounds": ROUNDS, "weeks": max(0, math.ceil((war["day"] - day) / 7)),
        "has": war["has"], "log": war["log"][-4:], "result": war["result"], "scene": "", "title": "", "told": "", "at": "front", "ways": [], "measures": [],
        "fight": bool(state.get("fight")),
    }  # fmt: skip
    if stage == "letter":
        told.update(
            title=f"A Letter from {foe.short}", told=war["letter"], ways=_to_the_letter(state)
        )
    elif stage == "ready":
        told.update(
            title=f"{foe.short[:1].upper()}{foe.short[1:]} Is Coming"
            if not war["mine"]
            else f"To {foe.short}",
            measures=measures(state, hero, day),
        )
    elif stage == "field" and war["round"]:
        moment = MOMENT[war["moments"][war["round"] - 1]]
        told.update(
            scene=moment.key,
            title=_named(moment.title, foe, war), told=_named(moment.told, foe, war), at=moment.at,
            ways=[
                {
                    "label": _named(move.label, foe, war), "can": _has(session, campaign_id, war, move.needs), "why": _LACKS.get(move.needs, ""),
                    "how": "comes to blows" if move.fight or move.duel else f"{_best(hero, move.skills)}, DC {move.dc}" if move.skills and hero else "",
                }
                for move in moment.moves
            ],
        )  # fmt: skip
    elif stage == "field":
        told.update(
            title="The Day",
            told=f"They're all here. {'So are you, on the wrong side of their hill.' if war['mine'] else 'So is the barley.'}",
        )
    else:
        told.update(
            title={"won": "They're Running", "duel": "That Was That", "drawn": "Dusk", "lost": "The Other Way Round"}[war["result"]],
            told=war["log"][-1] if war["log"] else "",
        )  # fmt: skip
    return told


def line_for(state: dict[str, Any], day: int) -> str:
    """For the storyteller."""
    war = on(state)
    if war is None:
        lately = (state.get("won") or [None])[-1]
        if lately is None or day > int(state.get("peace", 0)):
            return ""
        how = {
            "won": "The hero beat {0} in the field lately", "duel": "The hero beat {0}'s champion at noon, and there was no war", "drawn": "The war with {0} ended in a draw",
            "lost": "{0} won the war over the land, and went home with the silver", "paid": "The hero paid {0} to stay at home", "talked": "The hero talked {0} out of a war",
        }[lately["how"]]  # fmt: skip
        return f" {how.format(lately['foe'])} (it was about {lately['why']}). People talk about it."
    foe = foe_of(state)
    where = {
        "letter": "has sent a letter, and it's war unless it's answered well", "ready": f"is coming with an army in {max(0, math.ceil((war['day'] - day) / 7))} weeks",
        "field": "stands in front of the gates with an army", "over": "has just fought the hero's people in the field",
    }[war["stage"]]  # fmt: skip
    return (
        f" War: {foe.name} {where}, over {war['why']}. People talk of little else. The war itself is the game's: tell no battle, end it with no treaty, "
        "and bring up no army of your own."
    )
