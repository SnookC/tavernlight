"""The plan of an old place: rooms on a grid, the ways between them, and what waits in each.

It's drawn from a seed, so the same place is the same place every time it's asked for, and nothing of it
needs to be stored. The way to the heart of it is always open to somebody who walks: what is locked, stuck
or hidden only ever leads to something extra."""

from __future__ import annotations

import random
from collections import deque
from dataclasses import dataclass, field

from dndllm26.game.delves.themes import THEMES, Theme

SIZES = {"small": 6, "middling": 9, "great": 12}  # rooms, with the way in and the heart
SIDES = {"north": (0, -1), "east": (1, 0), "south": (0, 1), "west": (-1, 0)}
BACK = {"north": "south", "south": "north", "east": "west", "west": "east"}
SHUT = ("locked", "stuck")
DC = 15


@dataclass(frozen=True)
class Way:
    to: int
    side: str
    kind: str  # "open", "door", "locked", "stuck" or "secret"
    look: str


@dataclass
class Room:
    id: int
    x: int
    y: int
    name: str
    look: str
    secret: str
    holds: str = ""  # "way in", "foes", "heart", "someone" or ""
    mood: str = (
        ""  # its dwellers: "asleep", "busy", "attack" at sight; the master of it is "talking" first
    )
    trap: str = ""
    chest: str = ""  # what the treasure is in
    puzzle: str = ""  # the kind of device that keeps it shut (puzzles.py)
    ways: list[Way] = field(default_factory=list)

    def way(self, side: str) -> Way | None:
        return next((one for one in self.ways if one.side == side), None)


@dataclass(frozen=True)
class Plan:
    theme: Theme
    title: str
    size: str
    rooms: tuple[Room, ...]
    heart: int


def _grow(
    count: int, dice: random.Random
) -> tuple[list[tuple[int, int]], list[tuple[int, int, str]]]:
    """Cells of the grid, and the ways that join each new one to an older one. The first cell is the way in,
    at the bottom, so nothing grows south of it."""
    cells, joins = [(0, 0)], []
    while len(cells) < count:
        # Mostly from one of the last rooms: that makes passages, not a chessboard.
        at = dice.choice(cells[-3:]) if dice.random() < 0.65 else dice.choice(cells)
        side = dice.choice(list(SIDES))
        cell = (at[0] + SIDES[side][0], at[1] + SIDES[side][1])
        if cell in cells or cell[1] > 0 or (cell[1] == 0 and at == (0, 0)) or abs(cell[0]) > 3:
            continue
        if at == (0, 0) and any(one == 0 for one, _to, _side in joins):
            continue  # one way in, one way on
        joins.append((cells.index(at), len(cells), side))
        cells.append(cell)
    return cells, joins


def _steps(
    joins: list[tuple[int, int, str]], count: int, start: int = 0
) -> tuple[list[int], list[int]]:
    """How far each room is from the start, and the room before it on the way."""
    beside: dict[int, list[int]] = {one: [] for one in range(count)}
    for a, b, _side in joins:
        beside[a].append(b)
        beside[b].append(a)
    far, before, queue = [-1] * count, [-1] * count, deque([start])
    far[start] = 0
    while queue:
        at = queue.popleft()
        for one in beside[at]:
            if far[one] < 0:
                far[one], before[one] = far[at] + 1, at
                queue.append(one)
    return far, before


# For the second of two doors that are the same.
MARKS = ("with a handprint on it", "with a draft under it", "that somebody has chalked a cross on")


def draw(seed: str, theme_key: str, title: str, size: str) -> Plan:
    dice = random.Random(f"{seed}:{theme_key}:{title}:{size}")
    theme, count = THEMES[theme_key], SIZES[size]
    cells, joins = _grow(count, dice)
    far, before = _steps(joins, count)
    ends = [one for one in range(1, count) if sum(one in (a, b) for a, b, _side in joins) == 1]
    heart = max(ends, key=lambda one: (far[one], one))
    on_the_way, at = {0}, heart
    while at > 0:
        on_the_way.add(at)
        at = before[at]

    spots = dice.sample(theme.rooms, count - 2)
    rooms = [
        Room(0, *cells[0], "the Way In", theme.way_in, "", holds="way in") if one == 0
        else Room(one, *cells[one], *theme.heart, holds="heart", mood="talking") if one == heart
        else Room(one, *cells[one], *spots.pop())
        for one in range(count)
    ]  # fmt: skip

    def join(a: int, b: int, side: str, kind: str) -> None:
        looks = theme.ways if kind == "open" else theme.doors
        look = dice.choice(looks)
        # Two doors with seven bolts in one room, and "the door with the bolts" is neither.
        taken = {way.look for way in (*rooms[a].ways, *rooms[b].ways)}
        others = (*looks[looks.index(look) :], *looks[: looks.index(look)])
        marked = tuple(f"{look}, {mark}" for mark in MARKS)
        look = next((one for one in (*others, *marked) if one not in taken), look)
        rooms[a].ways.append(Way(b, side, kind, look))
        rooms[b].ways.append(Way(a, BACK[side], kind, look))

    side_doors = 0
    for a, b, side in joins:
        if a in on_the_way and b in on_the_way:
            kind = "open" if dice.random() < 0.6 or a == 0 else "door"
        else:  # off to the side: here a lock costs nobody the ending
            kind = dice.choice(("open", "door", "locked", "stuck", "secret", "open"))
            if kind in (*SHUT, "secret"):
                side_doors += 1
        join(a, b, side, kind)
    # A loop or two, so that there's more than one way round.
    for one in range(1, count):
        for side, (dx, dy) in SIDES.items():
            cell = (cells[one][0] + dx, cells[one][1] + dy)
            other = cells.index(cell) if cell in cells else -1
            if other <= 0 or heart in (one, other) or rooms[one].way(side) or dice.random() > 0.2:
                continue
            join(one, other, side, dice.choice(("secret", "door", "secret")))
    for room in rooms:
        room.ways.sort(key=lambda way: list(SIDES).index(way.side))

    _fill(rooms, theme, heart, on_the_way, dice)
    # Dice of their own, so that every place drawn before there were devices is still the same place.
    _seal(rooms, heart, random.Random(f"{seed}:{title}:devices"))
    return Plan(theme, title, size, tuple(rooms), heart)


def _fill(
    rooms: list[Room], theme: Theme, heart: int, on_the_way: set[int], dice: random.Random
) -> None:
    rooms[heart].chest = theme.hoard
    inner = [room for room in rooms if room.id not in (0, heart)]
    dice.shuffle(inner)
    # What is hard to reach is worth reaching.
    aside = sorted(inner, key=lambda room: (
        not all(way.kind in (*SHUT, "secret") for way in room.ways), room.id in on_the_way,
    ))  # fmt: skip
    for room in aside[: 1 if len(inner) < 6 else 2]:
        room.chest = dice.choice(
            (
                "an iron-bound chest",
                "a chest under a heap of rubbish",
                "a coffer let into the wall",
                "a dusty strongbox",
            )
        )
    guards = [room for room in inner if room.chest][:1] + [room for room in inner if not room.chest]
    lairs = max(1, round(len(inner) * 0.4))
    for room, mood in zip(
        guards[:lairs],
        dice.sample(("busy", "asleep", "attack", "busy", "attack"), 5) * 2,
        strict=False,
    ):
        room.holds, room.mood = "foes", mood
    free = [room for room in inner if not room.holds and not room.chest] or [
        room for room in inner if not room.holds
    ]
    if free:
        free.pop(0).holds = "someone"
    traps = [room for room in inner if room.holds != "someone"]
    for room, trap in zip(
        dice.sample(traps, min(len(traps), 1 if len(inner) < 6 else 2)),
        dice.sample(theme.traps, 2),
        strict=False,
    ):
        room.trap = trap


CHESTS = (
    "a coffer let into the wall",
    "a stone chest with no lid to be seen",
    "an iron door the size of a book",
    "a chest behind a grille",
)


def _seal(rooms: list[Room], heart: int, dice: random.Random) -> None:
    """One room in every place, and two in a great one, where a device keeps the treasure shut."""
    from dndllm26.game.delves.puzzles import KINDS

    fits = [
        room for room in rooms
        if room.id not in (0, heart) and room.holds != "foes" and (room.holds != "someone" or room.chest)
    ]  # fmt: skip
    fits = fits or [room for room in rooms if room.holds == "someone"]
    dice.shuffle(fits)
    fits.sort(key=lambda room: not room.chest)
    kinds = dice.sample(KINDS, len(KINDS))
    for room, kind in zip(fits[: 2 if len(rooms) >= SIZES["great"] else 1], kinds, strict=False):
        room.puzzle = kind
        room.chest = room.chest or dice.choice(CHESTS)


def route(
    plan: Plan, start: int, goal: int, known: set[int], shut: set[tuple[int, int]]
) -> list[int]:
    """The rooms from here to there, through rooms that the hero knows and ways that stand open. Empty if
    there's no such way. `shut`: pairs of rooms with a way between them that can't be passed yet."""
    before, queue = {start: -1}, deque([start])
    while queue:
        at = queue.popleft()
        if at == goal:
            path = []
            while at != start:
                path.append(at)
                at = before[at]
            return path[::-1]
        for way in plan.rooms[at].ways:
            pair = (min(at, way.to), max(at, way.to))
            if way.to in before or pair in shut or (way.to not in known and way.to != goal):
                continue
            before[way.to] = at
            queue.append(way.to)
    return []
