"""Treasure maps: a drawn piece of country with a few landmarks, a few clues, and one square that fits them
all. The player works out where, the hero travels there and digs: three holes a day.

A map is an item in the pack. What it shows is drawn from its name, so there's nothing else to keep but the
holes that have been dug."""

from __future__ import annotations

import json
import random
import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from sqlmodel import Session, col, select

from dndllm26.core.errors import ConflictError, NotFoundError, ValidationError
from dndllm26.db.models import Character, GameEvent, Turn, WorldState

HOLE, FOUND = "chart_hole", "chart_found"
PREFIX = "treasure map of "
WIDE = 9
HOLES_A_DAY = 3
CLOSE = 3
IN_A_CHEST = 0.12
LEFT_AT_THE_TABLE = 0.25
CELLS = tuple((x, y) for y in range(WIDE) for x in range(WIDE))
MARKS = {
    "oak": "the split oak", "well": "the dry well", "rock": "the Sleeping Rock", "mill": "the ruined mill", "pond": "the black pond",
    "hill": "the bald hill", "stones": "the standing stones", "cross": "the wayside cross", "cabin": "the burned cabin",
    "bridge": "the stone bridge", "grave": "the lone grave", "tower": "the fallen tower",
}  # fmt: skip
PLACES = (
    "Widow's Heath", "Gull Marsh", "the Broken Downs", "Candle Fen", "Sorrel Moor", "the Salt Flats of Orr", "Hangman's Common",
    "Nine Stones Hill", "the Weeping Meadows", "Badger's Rest", "Old Harrow Field", "the Drowned Acres", "Kestrel Ridge",
    "Miller's Folly", "the Hollow Pastures", "Saint Orla's Mead", "Wolfsong Vale", "the Tinker's Mile", "Blackthorn Rise",
    "the King's Neglect", "Foxglove Bottom", "the Quiet Barrens", "Thimble Island", "Cartwright's End", "the Long Acre", "Mossgate",
)  # fmt: skip
_ON_THE_WAY = re.compile(
    r"\b(?:road|way|path|track|trail|lane|journey|ferry) (?:to|towards?|for)\b"
)
_SIDES = {"north": (0, -1), "east": (1, 0), "south": (0, 1), "west": (-1, 0)}
Cell = tuple[int, int]


@dataclass(frozen=True)
class Clue:
    kind: str  # "side", "due", "walk" or "near"
    mark: str
    side: str = ""
    steps: int = 0
    than: str = ""

    @property
    def text(self) -> str:
        mark = MARKS[self.mark]
        if self.kind == "side":
            return f"It lies further {self.side} than {mark}."
        if self.kind == "due":
            return (
                f"Stand at {mark} and look due {self.side}: it's somewhere straight ahead of you."
            )
        if self.kind == "walk":
            return f"From {mark} it's {self.steps} squares, going only north, south, east and west."
        return f"It's nearer to {mark} than to {MARKS[self.than]}."

    def fits(self, cell: Cell, marks: dict[str, Cell]) -> bool:
        x, y = cell[0] - marks[self.mark][0], cell[1] - marks[self.mark][1]
        if self.kind in {"side", "due"}:
            dx, dy = _SIDES[self.side]
            ahead = x * dx + y * dy > 0
            return ahead and (self.kind == "side" or (x == 0 if dx == 0 else y == 0))
        if self.kind == "walk":
            return abs(x) + abs(y) == self.steps
        there = marks[self.than]
        return x * x + y * y < (cell[0] - there[0]) ** 2 + (cell[1] - there[1]) ** 2


@dataclass(frozen=True)
class Chart:
    marks: dict[str, Cell]
    clues: tuple[Clue, ...]
    spot: Cell


def draw(seed: str) -> Chart:
    dice = random.Random(f"chart:{seed}")
    while True:
        cells = dice.sample(CELLS, dice.choice((7, 8)))
        spot, *places = cells
        marks = dict(zip(dice.sample(list(MARKS), len(places)), places, strict=True))
        clues = _clues(spot, marks, dice)
        if 3 <= len(clues) <= 6:
            return Chart(marks, tuple(clues), spot)


def _clues(spot: Cell, marks: dict[str, Cell], dice: random.Random) -> list[Clue]:
    """True things about the spot, no more of them than it takes to leave one square."""
    true: list[Clue] = []
    for one in marks:
        true += [Clue("side", one, side=side) for side in _SIDES]
        away = abs(spot[0] - marks[one][0]) + abs(spot[1] - marks[one][1])
        if away >= CLOSE:  # "one square from the well" would be no riddle at all
            true += [Clue("due", one, side=side) for side in _SIDES]
            true.append(Clue("walk", one, steps=away))
        true += [Clue("near", one, than=other) for other in marks if other != one]
    true = [one for one in true if one.fits(spot, marks)]
    dice.shuffle(true)
    left = [cell for cell in CELLS if cell not in marks.values()]
    chosen: list[Clue] = []
    most = {"due": 1, "walk": 1, "side": 3, "near": 3}
    for clue in true:
        if sum(one.kind == clue.kind for one in chosen) >= most[clue.kind]:
            continue
        after = [cell for cell in left if clue.fits(cell, marks)]
        if len(after) < len(left):
            chosen.append(clue)
            left = after
        if len(left) == 1:
            break
    if len(left) != 1:
        return []
    ground = [cell for cell in CELLS if cell not in marks.values()]
    for clue in list(
        chosen
    ):  # an idle clue would be a kindness, and it would be a lie to call it a clue
        rest = [one for one in chosen if one is not clue]
        if sum(all(one.fits(cell, marks) for one in rest) for cell in ground) == 1:
            chosen = rest
    return chosen


# --- Maps in the pack --------------------------------------------------------------------------------


def seed_of(campaign_id: int, item: str) -> str:
    return f"{campaign_id}:{item.casefold()}"


def _place(item: str) -> str:
    named = item.partition(PREFIX)[2]
    return next((one for one in PLACES if one.casefold() == named.casefold()), named)


def _events(session: Session, campaign_id: int, kind: str) -> list[dict[str, Any]]:
    return [
        json.loads(payload)
        for payload in session.exec(
            select(GameEvent.payload_json)
            .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == kind)
            .order_by(col(GameEvent.id))
        ).all()
    ]


def _carried(session: Session, campaign_id: int) -> list[tuple[Character, str]]:
    return [
        (one, str(item))
        for one in session.exec(
            select(Character).where(Character.campaign_id == campaign_id).order_by(Character.id)
        ).all()
        for item in json.loads(one.inventory_json or "[]")
        if str(item).casefold().startswith(PREFIX)
    ]


def used(session: Session, campaign_id: int) -> set[str]:
    """Places that a map in the pack shows, and those that were dug up already."""
    known = [item for _who, item in _carried(session, campaign_id)]
    known += [str(one["map"]) for one in _events(session, campaign_id, FOUND)]
    return {_place(one.casefold()) for one in known}


def some_map(dice: random.Random, gone: set[str]) -> str:
    fresh = [one for one in PLACES if one not in gone] or list(PLACES)
    return PREFIX + dice.choice(fresh)


def new_map(session: Session, campaign_id: int, dice: random.Random) -> str:
    return some_map(dice, used(session, campaign_id))


_NO_NAME = re.compile(
    r"^(?:(?:an?|the|old|ancient|faded|torn|crumpled|worn|weathered|mysterious|strange|hand-drawn) )*treasure map(?: \((?P<count>\d+)\))?$",
    re.I,
)


def named_at_last(session: Session, campaign_id: int) -> str:
    """The story hands out a "treasure map" now and then, of nowhere in particular. Unfolded, it's a real
    one. Returns the line that says so, or "". No commit."""
    found: list[str] = []
    for who in session.exec(
        select(Character).where(Character.campaign_id == campaign_id).order_by(Character.id)
    ).all():
        pack = [str(item) for item in json.loads(who.inventory_json or "[]")]
        if not any(_NO_NAME.match(item) for item in pack):
            continue
        after: list[str] = []
        for item in pack:
            if not (plain := _NO_NAME.match(item)):
                after.append(item)
                continue
            for _one in range(min(int(plain["count"] or 1), 3)):
                gone = used(session, campaign_id) | {_place(one) for one in found}
                dice = random.Random(f"{campaign_id}:{who.id}:{len(gone)}:unfolded")
                found.append(some_map(dice, gone))
                after.append(found[-1])
        who.inventory_json = json.dumps(after, ensure_ascii=False)
        session.add(who)
    if not found:
        return ""
    places = " and ".join(_place(one) for one in found)
    line = f"Unfolded, {'the old treasure map shows' if len(found) == 1 else 'the old treasure maps show'} {places}."
    session.add(Turn(campaign_id=campaign_id, speaker="System",
                     content=f"{line} You'll find {'it' if len(found) == 1 else 'them'} in the Journal, under Places."))  # fmt: skip
    return line


def view(session: Session, campaign_id: int) -> list[dict[str, Any]]:
    """Every map in the pack, with the holes dug so far. Where the chest is, it doesn't say."""
    from dndllm26.game.clock import current_time

    day = current_time(session, campaign_id)[0]
    shown = []
    for _who, item in _carried(session, campaign_id):
        chart, place = draw(seed_of(campaign_id, item)), _place(item)
        holes = [
            one for one in _events(session, campaign_id, HOLE) if one["map"] == item.casefold()
        ]
        shown.append({
            "item": item, "place": place, "here": _there(session, campaign_id, place), "say": f"I travel to {place}.",
            "marks": [{"kind": one, "name": MARKS[one], "x": x, "y": y} for one, (x, y) in chart.marks.items()],
            "clues": [clue.text for clue in chart.clues], "dug": [one["cell"] for one in holes],
            "left": max(0, HOLES_A_DAY - sum(one["day"] == day for one in holes)), "size": WIDE,
        })  # fmt: skip
    return shown


def line_for(session: Session, campaign_id: int) -> str:
    """For the storyteller, while the party stands on ground that a map of theirs shows."""
    for seen in view(session, campaign_id):
        if seen["here"]:
            marks = ", ".join(one["name"] for one in seen["marks"])
            return (
                f"The party is in {seen['place']} with an old treasure map of it. In sight or not far: {marks}. The player digs on "
                "the map itself, with rules of its own: show the country, let nobody find the chest, and don't say where it is."
            )
    return ""


def _there(session: Session, campaign_id: int, place: str) -> bool:
    state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first()
    here = (state.current_location if state else "").casefold().replace("’", "'")
    if _ON_THE_WAY.search(here):
        return False
    return place.casefold().removeprefix("the ") in here


# --- Digging -----------------------------------------------------------------------------------------


def dig(session: Session, campaign_id: int, item: str, x: int, y: int) -> str:
    """A hole in one square of the map."""
    from dndllm26.game.campaigns import add_event
    from dndllm26.game.clock import advance_clock, current_time
    from dndllm26.game.combat import active_encounter
    from dndllm26.game.progression import _require_idle, playable_campaign

    playable_campaign(session, campaign_id)
    _require_idle(session, campaign_id)
    if active_encounter(session, campaign_id):
        raise ConflictError("Not in the middle of a fight.")
    owner = next(
        (one for one in _carried(session, campaign_id) if one[1].casefold() == item.casefold()),
        None,
    )
    if owner is None:
        raise NotFoundError("There's no such map in the pack.")
    if (x, y) not in CELLS:
        raise ValidationError("That's off the map.")
    seen = next(one for one in view(session, campaign_id) if one["item"] == owner[1])
    place, chart = seen["place"], draw(seed_of(campaign_id, owner[1]))
    if not seen["here"]:
        raise ConflictError(f"The map is of {place}. Go there first.")
    if (x, y) in chart.marks.values():
        mark = next(name for name, cell in chart.marks.items() if cell == (x, y))
        raise ConflictError(f"{_up(MARKS[mark])} stands there.")
    if [x, y] in seen["dug"]:
        raise ConflictError("There's a hole there already.")
    if not seen["left"]:
        raise ConflictError("Three holes are a day's work. Go on tomorrow.")
    day = current_time(session, campaign_id)[0]
    if (x, y) == chart.spot:
        note = _strikes(session, campaign_id, owner, place)
        session.commit()
        return note
    add_event(session, campaign_id, HOLE, {"map": owner[1].casefold(), "cell": [x, y], "day": day})
    left = seen["left"] - 1
    note = "Nothing but clay and roots. " + (
        f"There's daylight for {'one more hole' if left == 1 else 'two more holes'}." if left
        else "That was the third hole, and the light is going. More tomorrow."
    )  # fmt: skip
    if not left:
        session.add(Turn(campaign_id=campaign_id, speaker="System",
                         content=f"A day of digging in {place}, and nothing to show for it but three holes."))  # fmt: skip
        if current_time(session, campaign_id)[1] in {"dawn", "morning", "afternoon"}:
            advance_clock(session, campaign_id, "evening")
    session.commit()
    return note


def _strikes(session: Session, campaign_id: int, owner: tuple[Character, str], place: str) -> str:
    from dndllm26.game.campaigns import add_event
    from dndllm26.game.deeds import award_deeds
    from dndllm26.game.finds import contents, lay_open, named
    from dndllm26.game.gm_memory import rule_fact
    from dndllm26.game.hoard import pick_treasure
    from dndllm26.game.spirits import one_for

    who, item = owner
    pack = list(json.loads(who.inventory_json or "[]"))
    pack.remove(item)
    who.inventory_json = json.dumps(pack, ensure_ascii=False)
    session.add(who)
    party = [
        one for one in session.exec(
            select(Character).where(Character.campaign_id == campaign_id)
        ).all() if one.current_hp > 0
    ]  # fmt: skip
    dice = random.Random(f"{seed_of(campaign_id, item)}:chest")
    level = max((one.level for one in party), default=1)
    items = list(
        dict.fromkeys([*contents(level, party, dice, small=False), pick_treasure(party, dice)])
    )
    if level >= 3 and (talks := one_for(session, campaign_id, item.casefold(), 0.25)):
        items.append(talks)
    add_event(session, campaign_id, FOUND, {"map": item.casefold(), "items": items})
    line = f"The spade strikes wood. Under {place} lies a chest, just where the map said."
    session.add(Turn(
        campaign_id=campaign_id, speaker="System",
        content=f"{line} Here for the taking: {named(items, level)}. Say what you take, or use the card.",
    ))  # fmt: skip
    lay_open(session, campaign_id, items)
    rule_fact(session, campaign_id, f"The hero followed an old map to {place} and dug up a buried chest there.")  # fmt: skip
    award_deeds(session, campaign_id)
    return line


def _up(text: str) -> str:
    return text[:1].upper() + text[1:]


__all__: Sequence[str] = ("dig", "draw", "new_map", "some_map", "used", "view")
