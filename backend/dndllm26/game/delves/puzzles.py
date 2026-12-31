"""Devices that keep a chest shut in an old place: a stone face with a riddle, levers, dials, scales, statues
and a floor of signs. The player solves them; the hero's dice only buy a hint, or break the thing open.

A device is drawn from a seed, like the place it stands in, and what has become of it is worked out from the
moves that were made. Too many wrong ones set off its trap, and then it's another device of the same kind."""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Any

from dndllm26.game.delves.riddles import RIDDLES, right, said

KINDS = ("riddle", "levers", "dials", "scales", "statues", "floor")
LEVERS, PULLS = 6, 8
SIGNS = ("sun", "moon", "star", "wave", "flame")
TURNS = 7
SIDES = ("north", "east", "south", "west")
STATUES = ("the King", "the Queen", "the Knight", "the Fool")
# What is carved over the floor, and the sign that it means.
MEANS = {
    "sun": "what wakes the cock", "wave": "what drowns the sailor and carries him home", "crown": "what makes a head heavy",
    "eye": "what you have in common with a needle", "tree": "what drinks through its feet", "key": "what is small, and master of the house",
    "moon": "what the wolf talks to", "sword": "what settles an argument badly", "bird": "what lives rent-free under your roof",
    "fish": "what never shuts its eyes", "flame": "what eats everything, and dies of a drink", "star": "what the lost look up to",
    "skull": "what is behind every smile", "hand": "what is shaken when a deal is done", "heart": "what is stolen and stays where it was",
    "bell": "what has a tongue and no taste",
}  # fmt: skip
WIDE, DEEP = 4, 5
TRIES = 3  # for all but the levers and the dials


@dataclass(frozen=True)
class Device:
    kind: str
    title: str
    look: str  # for the storyteller, and at the top of the card
    ask: str  # what is to be done
    facts: dict[str, Any]  # how it's solved: never shown
    shown: dict[str, Any]


@dataclass
class State:
    """What the moves so far have made of it."""

    now: Any = None
    said: str = ""
    left: int = 0  # wrong moves until it goes off
    solved: bool = False
    sprung: bool = False
    past: list[dict[str, Any]] = field(default_factory=list)


LOOKS = {
    "riddle": ("The Stone Face", "a face as tall as a door, cut into the wall. Its eyes open when somebody comes near"),
    "levers": ("The Six Levers", "a row of six bronze levers, all of them worn by hands that got it wrong"),
    "dials": ("The Four Dials", "four stone dials in a row, each with five signs on it, and a slot of dust beneath"),
    "scales": ("The Scales", "a pair of scales as tall as a man, with a sealed bowl on one side, and a heap of numbered stones"),
    "statues": ("The Four Statues", "four statues on turning plinths, and some lines of verse at their feet"),
    "floor": ("The Floor of Signs", "a floor of twenty tiles, each with a sign on it, and words carved over the way in"),
}  # fmt: skip


def make(seed: str, kind: str, attempt: int = 0) -> Device:
    dice = random.Random(f"{seed}:{kind}:{attempt}")
    title, look = LOOKS[kind]
    ask, facts, shown = {
        "riddle": _riddle, "levers": _levers, "dials": _dials, "scales": _scales, "statues": _statues, "floor": _floor,
    }[kind](dice, seed, attempt)  # fmt: skip
    return Device(kind, title, look, ask, facts, shown)


def _riddle(dice: random.Random, seed: str, attempt: int) -> tuple[str, dict, dict]:
    order = list(range(len(RIDDLES)))
    random.Random(f"{seed}:riddles").shuffle(order)  # never the same one twice in one place
    number = order[attempt % len(order)]
    return "Answer it, in your own words.", {"riddle": number}, {"text": RIDDLES[number].asks}


def _toggle(up: list[bool], lever: int) -> list[bool]:
    return [one != (abs(place - lever) <= 1) for place, one in enumerate(up)]


def _levers(dice: random.Random, _seed: str, _attempt: int) -> tuple[str, dict, dict]:
    pulls = dice.sample(range(LEVERS), 3)
    start = [True] * LEVERS
    for lever in pulls:
        start = _toggle(start, lever)
    return (
        "Get all six up. Each lever moves its neighbours too.",
        {"pulls": sorted(pulls)}, {"start": start},
    )  # fmt: skip


def _dials(dice: random.Random, _seed: str, _attempt: int) -> tuple[str, dict, dict]:
    code = [dice.choice(SIGNS) for _ in range(4)]
    return (
        "Set the four signs and press. The dust in the slot falls into place: a white grain for each sign that's right and in its "
        "place, and a grey one for each that's right and somewhere else.",
        {"code": code}, {"signs": list(SIGNS), "dials": 4},
    )  # fmt: skip


def _scales(dice: random.Random, _seed: str, _attempt: int) -> tuple[str, dict, dict]:
    stones = sorted(dice.sample(range(3, 24), 7))
    chosen = dice.sample(stones, dice.choice((3, 4)))
    return (
        f"The sealed bowl is marked {sum(chosen)}. Balance it with the stones, to the grain.",
        {"answer": sorted(chosen), "goal": sum(chosen)}, {"stones": stones, "goal": sum(chosen)},
    )  # fmt: skip


def _statues(dice: random.Random, _seed: str, _attempt: int) -> tuple[str, dict, dict]:
    order = dice.sample(STATUES, len(STATUES))
    faces = {order[0]: dice.randrange(4)}
    lines = [f"{_up(order[0])} looks {SIDES[faces[order[0]]]}."]
    ways = {0: "looks where {of} looks", 2: "has turned a back on whatever {of} looks at",
            1: "looks to the right hand of {of}", 3: "looks to the left hand of {of}"}  # fmt: skip
    turns = dice.sample((0, 1, 2, 3), 3)  # another word for each of them
    for place, one in enumerate(order[1:]):
        of = dice.choice(order[: place + 1])
        faces[one] = (faces[of] + turns[place]) % 4
        lines.append(f"{_up(one)} {ways[turns[place]].format(of=of)}.")
    dice.shuffle(lines)
    return (
        "Turn each of them the way the verse says, and step back.",
        {"faces": [SIDES[faces[one]] for one in STATUES]},
        {"statues": [_up(one) for one in STATUES], "verse": lines, "sides": list(SIDES)},
    )  # fmt: skip


def _floor(dice: random.Random, _seed: str, _attempt: int) -> tuple[str, dict, dict]:
    path = dice.sample(list(MEANS), DEEP)
    rows = []
    for sign in path:
        others = [one for one in MEANS if one != sign and one not in path]
        row = [sign, *dice.sample(others, WIDE - 1)]
        dice.shuffle(row)
        rows.append(row)
    return (
        "Cross it, one tile in each row, in the order of the words over the way in.",
        {"path": path}, {"rows": rows, "words": [MEANS[sign] for sign in path]},
    )  # fmt: skip


def _up(text: str) -> str:
    return text[:1].upper() + text[1:]


# --- Playing it --------------------------------------------------------------------------------------


def fits(device: Device, move: Any) -> bool:
    """Whether this is a move at all for such a device."""
    if device.kind == "riddle":
        return isinstance(move, str) and bool(said(move)) and len(move) <= 120
    if device.kind == "levers":
        return isinstance(move, int) and 0 <= move < LEVERS
    if device.kind == "floor":
        return isinstance(move, int) and 0 <= move < WIDE
    if not isinstance(move, list):
        return False
    if device.kind == "dials":
        return len(move) == 4 and all(one in SIGNS for one in move)
    if device.kind == "scales":
        return bool(move) and len(set(move)) == len(move) and all(one in device.shown["stones"] for one in move)  # fmt: skip
    return len(move) == len(STATUES) and all(one in SIDES for one in move)


def after(device: Device, moves: list[Any]) -> State:
    """What it looks like when these moves have been made."""
    return {
        "riddle": _after_riddle, "levers": _after_levers, "dials": _after_dials, "scales": _after_scales,
        "statues": _after_statues, "floor": _after_floor,
    }[device.kind](device, moves)  # fmt: skip


def _count(state: State, most: int, wrong: int) -> State:
    state.left = max(0, most - wrong)
    state.sprung = not state.solved and state.left == 0
    return state


def _after_riddle(device: Device, moves: list[str]) -> State:
    riddle, state = RIDDLES[device.facts["riddle"]], State()
    wrong = 0
    for move in moves:
        if right(riddle, move):
            state.solved, state.said = (
                True,
                f"“{_up(riddle.answers[0])}.” The stone face shuts its eyes, and looks content.",
            )
            break
        wrong += 1
        state.past.append({"tried": move.strip()[:60]})
        state.said = "The stone face frowns. That isn't it."
    return _count(state, TRIES, wrong)


def _after_levers(device: Device, moves: list[int]) -> State:
    up = list(device.shown["start"])
    for move in moves:
        up = _toggle(up, move)
    state = State(now=up, solved=all(up))
    if state.solved:
        state.said = "All six stand up, and something heavy lets go behind the wall."
    elif moves:
        state.said = f"{sum(up)} of {LEVERS} are up."
    return _count(state, PULLS, len(moves))


def _after_dials(device: Device, moves: list[list[str]]) -> State:
    code, state = device.facts["code"], State()
    for move in moves:
        exact = sum(a == b for a, b in zip(code, move, strict=True))
        alike = sum(min(code.count(one), move.count(one)) for one in SIGNS) - exact
        state.past.append({"tried": move, "white": exact, "grey": alike})
        state.now = move
        if exact == len(code):
            state.solved, state.said = True, "Four white grains. The dials sink into the wall."
            break
        state.said = f"{exact} white, {alike} grey."
    return _count(state, TURNS, len(moves))


def _after_scales(device: Device, moves: list[list[int]]) -> State:
    state, wrong = State(), 0
    for move in moves:
        weight, goal = sum(move), device.facts["goal"]
        if weight == goal:
            state.solved, state.said = (
                True,
                "The beam comes level, and stays there. The sealed bowl opens.",
            )
            break
        wrong += 1
        state.said = f"Too {'light' if weight < goal else 'heavy'}: that's {weight}."
        state.past.append({"tried": sorted(move), "said": "too light" if weight < goal else "too heavy"})  # fmt: skip
    return _count(state, TRIES, wrong)


def _after_statues(device: Device, moves: list[list[str]]) -> State:
    state, wrong = State(), 0
    for move in moves:
        state.now = move
        good = sum(a == b for a, b in zip(device.facts["faces"], move, strict=True))
        if good == len(STATUES):
            state.solved, state.said = (
                True,
                "The plinths lock, one after the other, and stone eyes shut.",
            )
            break
        wrong += 1
        state.said = f"Something grinds and gives up. {_up(('none', 'one', 'two', 'three')[good])} of them stood right."
        state.past.append({"tried": move, "good": good})
    return _count(state, TRIES, wrong)


def _after_floor(device: Device, moves: list[int]) -> State:
    rows, path, state = device.shown["rows"], device.facts["path"], State(now=0)
    wrong, burned = 0, []
    for move in moves:
        if state.now >= DEEP:
            break
        if rows[state.now][move] == path[state.now]:
            state.now += 1
            state.said = "The tile holds."
        else:
            wrong += 1
            burned.append([state.now, move])
            state.said = "The tile sinks with a click. You step back off it, very slowly."
    state.past = [{"sunk": burned}]
    if state.now >= DEEP:
        state.solved, state.said = True, "The last tile holds, and you're across."
    return _count(state, TRIES, wrong)


def hint(device: Device, moves: list[Any]) -> str:
    """One thing that's true and useful, for a hero who has looked at it long enough."""
    if device.kind == "riddle":
        return RIDDLES[device.facts["riddle"]].hint
    if device.kind == "levers":
        left = set(device.facts["pulls"])
        for move in moves:
            left ^= {move}
        return (
            f"Lever {min(left) + 1} is worn on both sides: that one has to be pulled."
            if left
            else "It's nearly there."
        )
    if device.kind == "dials":
        return f"The first dial turns more smoothly than the others when it points to the {device.facts['code'][0]}."
    if device.kind == "scales":
        answer = device.facts["answer"]
        return f"It takes {len(answer)} stones, and the {max(answer)} is one of them."
    if device.kind == "statues":
        place = next(at for at, line in enumerate(device.facts["faces"]))
        return f"The dust on the plinth says that {STATUES[place]} used to look {device.facts['faces'][place]}."
    at = after(device, moves).now
    return f"Dust lies thinner on one tile of the next row: the {device.facts['path'][min(at, DEEP - 1)]}."
