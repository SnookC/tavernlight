"""Exploring an old place: where the party is in it, what it has opened, found, fought and won.

Everything is written down as events, so that a move that is taken back takes the step back too. The
storyteller is told what is in the room and which ways lead on, and nothing else: a small model that has
to remember a floor plan by itself builds a new one with every answer."""

from __future__ import annotations

import json
import random
import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

from sqlmodel import Session, col, select

from dndllm26.game.one_look import remembered
from dndllm26.db.models import Campaign, Character, Encounter, GameEvent, Turn, WorldState
from dndllm26.game.delves.told import RoomTold
from dndllm26.game.delves.plan import BACK, SHUT, SIDES, Plan, Room, Way, draw, route
from dndllm26.game.delves.themes import THEMES

EVENT = "delve"
OFFERS, EVERY = 3, 14  # so many places are talked of at a time, and others after so many days
_LENGTH = {"small": "an evening", "middling": "an evening or two", "great": "several evenings"}
_NUMBERS = ("no", "one", "two", "three", "four", "five", "six")

_GOES = (
    r"go|goes|going|walk|head|move|sneak|creep|step|run|dash|continue|proceed|press|push|enter|take|follow|slip|"
    r"climb|crawl|squeeze|return|retreat|leave|exit|escape|sprint|hurry|advance|explore|wade|swim|open|descend|"
    r"set (?:off|out)|travel|journey|ride|visit|make for"
)
_GO = re.compile(rf"\b(?:{_GOES})\b", re.I)
_ONLY_LOOKS = re.compile(
    r"\b(?:peek|peer|a crack|listen|look (?:through|into|at|north|south|east|west))\b", re.I
)
_SIDE = re.compile(r"\b(north|east|south|west)(?:ern|ward|wards)?\b", re.I)
_OUT = re.compile(
    r"\b(?:leave|exit|escape|get out of|climb out of|flee)\b(?! (?:the |this )?(?:room|hall|chamber)\b)(?! (?:it|him|her|"
    r"them|that|everything|a|some|one)\b)|\b(?:go|head|walk|climb|run|get|step) (?:back )?(?:out|outside|home)\b|"
    r"\bback (?:out|outside|to (?:town|the (?:surface|village|city|inn|road)))\b|\b(?:to|into) the (?:surface|daylight|open air)\b|"
    r"\bout (?:into|in|to) the (?:open|air|fresh air|light|sun|night|rain|snow|street|world)\b|\bout of (?:here|there|this place)\b",
    re.I,
)
_BACK = re.compile(
    r"\b(?:back|return|retreat|retrace)\b|\bleave (?:the |this )?(?:room|hall|chamber)\b", re.I
)
_ON = re.compile(
    r"\b(?:on|onwards?|deeper|further|farther|ahead|forwards?|next (?:room|chamber|hall)|explore|in|inside)\b",
    re.I,
)
_SNEAKS = re.compile(
    r"\b(?:sneak\w*|creep\w*|quiet\w*|silent\w*|tiptoe\w*|stealth\w*|unseen|unnoticed)\b", re.I
)
_AT_A_DOOR = re.compile(
    r"\b(?:lock\w*|unlock\w*|pick\w*|force\w*|break\w*|bash\w*|kick\w*|pry|prise|shoulder|ram|smash\w*|unstick|jam\w*|lever\w*|"
    r"doors?|gates?|hatch|grille|slab|shutter|heave|push|pull)\b", re.I,
)  # fmt: skip
TRIES = re.compile(
    r"\b(?:pick\w*|unlock\w*|jimmy|forc(?:e|es|ing)|break\w*|bash\w*|kick\w*|pry|prise|shoulder\w*|ram(?:ming)?|smash\w*|"
    r"lever\w*|heave\w*|try|push\w*|pull\w*|unstick|unjam)\b",
    re.I,
)
_SEARCHES = re.compile(
    r"\b(?:search\w*|look (?:around|about|for|over|behind|under)|examine\w*|inspect\w*|investigat\w*|check\w*|feel for|"
    r"tap\w*|probe\w*|study|scour\w*|explore)\b", re.I,
)  # fmt: skip
_OPENS_IT = re.compile(
    r"\b(?:open|unlock|pry|prise|lift|search|empty|loot|look in(?:to|side)?|reach in(?:to)?|take|grab|scoop|dig)\w*\b",
    re.I,
)
_WINS_OVER = {
    "persuasion",
    "deception",
    "intimidation",
    "performance",
    "religion",
    "animal handling",
    "insight",
}


def _aside(action: str) -> str:
    return re.sub(r"[\"“][^\"”]*[\"”]", " ", action.replace("’", "'"))


def _pair(a: int, b: int) -> tuple[int, int]:
    return min(a, b), max(a, b)


@dataclass
class Run:
    """One visit, folded out of its events."""

    began: int  # the event it began with
    plan: Plan
    near: str
    at: int = 0
    last: int = 0
    came: int = 0  # the event of the last step
    seen: set[int] = field(default_factory=lambda: {0})
    opened: set[tuple[int, int]] = field(default_factory=set)
    found: set[tuple[int, int]] = field(default_factory=set)
    cleared: dict[int, str] = field(default_factory=dict)  # room: "fight" or "peace"
    spotted: set[int] = field(default_factory=set)
    sprung: set[int] = field(default_factory=set)
    moods: dict[int, str] = field(default_factory=dict)
    tries: dict[str, int] = field(default_factory=dict)
    searched: set[int] = field(default_factory=set)
    devices: dict[int, list[dict[str, Any]]] = field(
        default_factory=dict
    )  # what was done with them
    unsealed: set[int] = field(default_factory=set)
    notes: list[tuple[int, str]] = field(default_factory=list)
    won: bool = False
    over: bool = False

    @property
    def room(self) -> Room:
        return self.plan.rooms[self.at]

    def mood(self, room: Room | None = None) -> str:
        room = room or self.room
        return self.moods.get(room.id, room.mood)

    def dwells(self, room: Room | None = None) -> bool:
        """Somebody lives here and hasn't been dealt with yet."""
        room = room or self.room
        return room.holds in {"foes", "heart"} and room.id not in self.cleared

    def known(self, way: Way, of: Room | None = None) -> bool:
        return way.kind != "secret" or _pair((of or self.room).id, way.to) in self.found

    def shut(self, way: Way, of: Room | None = None) -> bool:
        return way.kind in SHUT and _pair((of or self.room).id, way.to) not in self.opened

    def barred(self) -> set[tuple[int, int]]:
        return {
            _pair(room.id, way.to) for room in self.plan.rooms for way in room.ways
            if not self.known(way, room) or self.shut(way, room)
        }  # fmt: skip


# --- What is written down ----------------------------------------------------------------------------


def _rows(session: Session, campaign_id: int) -> list[tuple[int, dict[str, Any]]]:
    return [
        (int(row.id or 0), json.loads(row.payload_json))
        for row in session.exec(
            select(GameEvent)
            .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == EVENT)
            .order_by(col(GameEvent.id))
        ).all()
    ]


def _write(session: Session, campaign_id: int, what: str, **facts: Any) -> None:
    from dndllm26.game.campaigns import add_event

    add_event(session, campaign_id, EVENT, {"what": what, **facts})
    session.flush()


def _tell(session: Session, campaign_id: int, line: str) -> None:
    session.add(Turn(campaign_id=campaign_id, speaker="System", content=line))


def _fold(session: Session, rows: list[tuple[int, dict[str, Any]]]) -> Run | None:
    begun = next(
        (at for at in range(len(rows) - 1, -1, -1) if rows[at][1]["what"] == "begun"), None
    )
    if begun is None:
        return None
    id_, facts = rows[begun]
    if facts.get("theme") not in THEMES:
        return None
    run = Run(
        id_,
        draw(facts["seed"], facts["theme"], facts["title"], facts["size"]),
        facts.get("near", ""),
        came=id_,
    )
    for id_, one in rows[begun + 1 :]:
        what, room = one["what"], int(one.get("room", run.at))
        if what == "at":
            run.last, run.at, run.came = run.at, room, id_
            run.seen.add(room)
        elif what == "opened":
            run.opened.add(_pair(*one["way"]))
        elif what == "found":
            run.found.add(_pair(*one["way"]))
        elif what == "cleared":
            run.cleared[room] = one.get("how", "peace")
        elif what == "spotted":
            run.spotted.add(room)
        elif what == "sprung":
            run.sprung.add(room)
        elif what == "searched":
            run.searched.add(room)
        elif what == "mood":
            run.moods[room] = one["mood"]
        elif what == "device":
            run.devices.setdefault(room, []).append(one)
        elif what == "unsealed":
            run.unsealed.add(room)
        elif what == "try":
            run.tries[one["at"]] = run.tries.get(one["at"], 0) + 1
        elif what == "note":
            run.notes.append((id_, one["text"]))
        elif what == "fight":
            fight = session.get(Encounter, one["encounter"])
            status = fight.status if fight is not None else "active"
            if status == "victory" and one.get("dwellers"):
                run.cleared[room] = "fight"
            elif status == "fled":
                run.at, run.last = run.last, run.at
            elif status == "defeat":
                run.over = True
        elif what == "won":
            run.won = True
        elif what == "left":
            run.over = True
    return run


def current(session: Session, campaign_id: int) -> Run | None:
    """The place that the party is exploring right now, if any."""
    run = _fold(session, _rows(session, campaign_id))
    return None if run is None or run.over else run


@remembered
def inside(session: Session, campaign_id: int) -> bool:
    return current(session, campaign_id) is not None


def place_name(session: Session, campaign_id: int) -> str:
    """What the world calls the spot: the whole place, not the room."""
    run = current(session, campaign_id)
    return run.plan.title if run else ""


def room_name(session: Session, campaign_id: int) -> str:
    """The room itself, for whatever is kept room by room, such as an opened chest."""
    run = current(session, campaign_id)
    return f"{run.room.name}, {run.plan.title}" if run else ""


# --- Old places that people talk of ------------------------------------------------------------------


def offers(session: Session, campaign_id: int) -> list[dict[str, str]]:
    """The old places that people speak of at the moment. Others come up after a fortnight."""
    from dndllm26.game.clock import current_time

    rows = _rows(session, campaign_id)
    before = {one["title"] for _id, one in rows if one["what"] == "begun"}
    finished, last = set(), ""
    for _id, one in rows:
        last = one["title"] if one["what"] == "begun" else last
        if one["what"] == "won":
            finished.add(last)
    day = current_time(session, campaign_id)[0]
    dice = random.Random(f"{campaign_id}:{day // EVERY}:delves")
    every = [(key, title) for key, theme in THEMES.items() for title in theme.titles]
    dice.shuffle(every)
    chosen: list[dict[str, str]] = []
    # A place that was left unfinished is still there.
    for key, title in sorted(every, key=lambda one: one[1] not in before - finished):
        if title in finished or any(one["theme"] == key for one in chosen):
            continue
        size = random.Random(f"{campaign_id}:{title}").choice(
            ("small", "middling", "middling", "great")
        )
        chosen.append({
            "theme": key, "title": title, "size": size, "length": _LENGTH[size], "rumour": THEMES[key].rumour,
            "begun": "yes" if title in before else "", "say": f"I travel to {title} and go in.",
        })  # fmt: skip
        if len(chosen) == OFFERS:
            break
    return chosen


def _begin(session: Session, campaign_id: int, offer: dict[str, str]) -> None:
    state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first()
    near = state.current_location if state else ""
    seed = f"{campaign_id}:{offer['title']}"
    kept = _kept(session, campaign_id, offer["title"])
    _write(
        session, campaign_id, "begun", seed=seed, theme=offer["theme"], title=offer["title"], size=offer["size"],
        near=near,
    )  # fmt: skip
    for facts in kept:  # what was opened, found and won the last time stays so
        _write(session, campaign_id, **facts)
    if state is not None:
        state.current_location = offer["title"]
        state.active_objective = f"Reach the heart of {offer['title']}"
        session.add(state)
    session.flush()
    _bring_a_light(session, campaign_id)


def _bring_a_light(session: Session, campaign_id: int) -> None:
    """Better said at the door than found out in the first fight."""
    from dndllm26.game.combat import _dark_and_unlit
    from dndllm26.game.darkness import sees_in_dark

    party = _party(session, campaign_id)
    blind = [one.name for one in party if not sees_in_dark(one.ancestry)]
    if blind and _dark_and_unlit(session, campaign_id, party):
        who = blind[0] if len(blind) == 1 else f"{', '.join(blind[:-1])} and {blind[-1]}"
        _tell(
            session, campaign_id,
            f"It's pitch dark in there, and nobody carries a light: {who} will fight blind. Any market sells torches, for "
            "a copper piece each.",
        )  # fmt: skip


def _kept(session: Session, campaign_id: int, title: str) -> list[dict[str, Any]]:
    """What the hero did on an earlier visit, as events to write down again."""
    rows = _rows(session, campaign_id)
    starts = [at for at, (_id, one) in enumerate(rows) if one["what"] == "begun"]
    for number, at in reversed(list(enumerate(starts))):
        if rows[at][1]["title"] != title:
            continue
        end = starts[number + 1] if number + 1 < len(starts) else len(rows)
        run = _fold(session, rows[at:end])
        if run is None:
            return []
        return [
            *({"what": "opened", "way": list(one)} for one in sorted(run.opened)),
            *({"what": "found", "way": list(one)} for one in sorted(run.found)),
            *(
                {"what": "cleared", "room": one, "how": how}
                for one, how in sorted(run.cleared.items())
            ),
            *({"what": "spotted", "room": one} for one in sorted(run.spotted)),
            *({"what": "sprung", "room": one} for one in sorted(run.sprung)),
            *({"what": "searched", "room": one} for one in sorted(run.searched)),
            *({"what": "unsealed", "room": one} for one in sorted(run.unsealed)),
            *(facts for done in run.devices.values() for facts in done),
        ]
    return []


def _bound_for(session: Session, campaign_id: int, action: str) -> dict[str, str] | None:
    """The old place that these words set out for."""
    said = _aside(action).casefold()
    if not _GO.search(said) or said.rstrip().endswith("?"):
        return None
    return next(
        (
            one
            for one in offers(session, campaign_id)
            if one["title"].casefold().removeprefix("the ") in said
        ),
        None,
    )


def enter_in_words(session: Session, campaign_id: int, action: str) -> bool:
    """ "I travel to the Vesper Catacombs and go in": the visit begins. No commit."""
    if offer := _bound_for(session, campaign_id, action):
        _begin(session, campaign_id, offer)
    return offer is not None


def held_up(session: Session, campaign_id: int, action: str) -> None:
    """Something was met on the way there. The road behind the hero needn't be travelled twice. No commit."""
    if offer := _bound_for(session, campaign_id, action):
        _write(session, campaign_id, "sought", title=offer["title"])


def nearly_there(session: Session, campaign_id: int, action: str) -> bool:
    """The hero has set out for this very place already, and was held up on the way."""
    rows = _rows(session, campaign_id)
    if not rows or rows[-1][1]["what"] != "sought":
        return False
    offer = _bound_for(session, campaign_id, action)
    return offer is not None and offer["title"] == rows[-1][1]["title"]


# --- Moving about ------------------------------------------------------------------------------------


def opens_it(action: str, chest: str) -> bool:
    """ "I open the brass case", and it's the brass case that stands here."""
    from dndllm26.game.finds import opens

    said = _aside(action).casefold()
    if said.rstrip().endswith("?"):
        return False
    return bool(_OPENS_IT.search(said) and _words(chest) & _words(said)) or opens(action)


def _words(text: str) -> set[str]:
    return {
        word
        for word in re.findall(r"[a-z]{4,}", text.casefold())
        if word not in {"with", "that", "into"}
    }


_PASSAGES = (
    ("stair", r"stairs?|staircase|stairway|(?:the|these|those|up|down|stone|of) (?:\w+ )?steps|^steps|upstairs|downstairs"), ("ladder", r"ladder|rungs"),
    ("door", r"doors?|doorway"), ("arch", r"arch(?:way)?"), ("gate", r"gates?|gateway|grille|portcullis"),
    ("passage", r"passage(?:way)?|corridor|hall(?:way)?|gallery"), ("tunnel", r"tunnel|burrow|crawl ?way"),
    ("hatch", r"hatch|trap ?door"), ("hole", r"hole|opening|gap|crack"), ("bridge", r"bridge|plank"),
    ("curtain", r"curtain|drape"), ("rope", r"rope|chain"), ("shaft", r"shaft|chute|well"), ("path", r"path|track|trail"),
)  # fmt: skip


_ANY_PASSAGE = "|".join(names for _kind, names in _PASSAGES)
_BESIDE = re.compile(
    rf"\b(?:from|at|near|beside|against|behind|before|in front of) (?:the|this|that|an?) (?:\w+ ){{0,2}}?(?:{_ANY_PASSAGE})\b"
)
_ALONG_IT = re.compile(
    rf"\b(?:through|up|down|into|along|over|across|take|follow|climb)\b[^.!?]*\b(?:{_ANY_PASSAGE})\b"
)


def _by_its_kind(here: Sequence[Way], said: str) -> Way | None:
    """ "I go up the stairs", where one of the ways is a stair that goes round the inside of the wall, and no
    other is."""
    said = _BESIDE.sub(" ", said)  # two steps back from the arch aren't a step through it
    for _kind, names in _PASSAGES:
        if not re.search(rf"\b(?:{names})\b", said):
            continue
        such = [way for way in here if re.search(rf"\b(?:{names})\b", way.look.casefold())]
        if len(such) == 1:
            return such[0]
    return None


def _way_meant(run: Run, said: str) -> Way | None:
    """The way that the words point at: by its side, or by what it looks like."""
    here = [way for way in run.room.ways if run.known(way)]
    if side := _SIDE.search(said):
        return next((way for way in here if way.side == side[1].casefold()), None)
    if way := _by_its_kind(here, said):
        return way
    told = _words(_BESIDE.sub(" ", said))
    alike = [way for way in here if len(_words(way.look) & told) >= min(2, len(_words(way.look)))]
    return alike[0] if len(alike) == 1 else None


def _goal(run: Run, said: str) -> int | None:
    """The room that the words head for, or None."""
    for room in sorted(run.plan.rooms, key=lambda one: -len(one.name)):
        if (
            room.id in run.seen
            and room.id != run.at
            and room.name.casefold().removeprefix("the ") in said
        ):
            return room.id
    if way := _way_meant(run, said):
        return way.to
    if _SIDE.search(said):
        return None
    if _BACK.search(said):
        return run.last if run.last != run.at else None
    fresh = [
        way
        for way in run.room.ways
        if run.known(way) and not run.shut(way) and way.to not in run.seen
    ]
    if _ON.search(said):
        return fresh[0].to if fresh else None
    # "I go through the door", where the map has an arch, and there's only the one way on.
    if len(fresh) == 1 and _ALONG_IT.search(_BESIDE.sub(" ", said)):
        return fresh[0].to
    return None


def _party(session: Session, campaign_id: int) -> list[Character]:
    return list(
        session.exec(
            select(Character).where(Character.campaign_id == campaign_id, Character.current_hp > 0)
        ).all()
    )


def _note(session: Session, campaign_id: int, text: str) -> None:
    """Something the storyteller has to know while this move is told."""
    _write(session, campaign_id, "note", text=text)


def walk(session: Session, campaign_id: int, action: str) -> str:
    """A move inside: a step, a shut door, or the way out. Returns "left", "moved", "shut" or "". No commit."""
    run = current(session, campaign_id)
    if run is None:
        return ""
    said = _aside(action).casefold()
    if not _GO.search(said) or said.rstrip().endswith("?"):
        return ""
    if _ONLY_LOOKS.search(said) and not re.search(
        r"\b(?:go|walk|head|move|step|sneak|creep|enter)\b", said
    ):
        return ""
    barred = run.barred()
    named = any(
        room.name.casefold().removeprefix("the ") in said
        for room in run.plan.rooms
        if room.id in run.seen - {0}
    )
    if _OUT.search(said) and not named:
        if run.at and not route(run.plan, run.at, 0, run.seen, barred):
            _note(session, campaign_id, "There's no way out from here but those in this room.")
            return "shut"
        _leave(session, campaign_id, run)
        return "left"
    if (way := _way_meant(run, said)) and run.shut(way):
        if TRIES.search(said):
            return "tries"
        _note(session, campaign_id, _shut_line(way))
        return "shut"
    goal = _goal(run, said)
    if goal is None:
        if side := _SIDE.search(said):
            _note(
                session,
                campaign_id,
                f"There's no way {side[1].casefold()} from here that the hero knows of.",
            )
        return ""
    for step in route(run.plan, run.at, goal, run.seen, barred):
        fresh = step not in run.seen
        _write(session, campaign_id, "at", room=step)
        run = current(session, campaign_id) or run
        if fresh:
            _trap(session, campaign_id, run)
        if fresh or (run.dwells() and run.mood() in {"attack", "busy"}):
            return "moved"
    return "moved"


def _shut_line(way: Way) -> str:
    if way.kind == "locked":
        return (
            f"The way {way.side}, {way.look}, is locked. Nobody gets through until the lock is picked (Dexterity, "
            "Sleight of Hand, DC 15), it's broken down (Strength, Athletics, DC 15), or magic opens it."
        )
    return (
        f"The way {way.side}, {way.look}, is stuck fast. Nobody gets through until it's forced (Strength, Athletics, "
        "DC 15) or magic opens it."
    )


def _leave(session: Session, campaign_id: int, run: Run) -> None:
    _write(session, campaign_id, "left", title=run.plan.title)
    state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first()
    if state is not None and run.near:
        state.current_location = run.near
        session.add(state)


def left_just_now(session: Session, campaign_id: int) -> str:
    """For the storyteller, in the scene in which the party comes out."""
    rows = _rows(session, campaign_id)
    if (
        not rows
        or rows[-1][1]["what"] != "left"
        or not _since_told(session, campaign_id, rows[-1][0])
    ):
        return ""
    title = rows[-1][1]["title"]
    return (
        f"The party goes back the way it came, out of {title}, and returns to where it set out from. Tell the way out in "
        "a sentence or two, and arrive there."
    )


def _since_told(session: Session, campaign_id: int, event_id: int) -> bool:
    """Has this happened since the storyteller last spoke?"""
    told = session.exec(
        select(GameEvent.id)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == "dm_response")
        .order_by(col(GameEvent.id).desc())
    ).first()
    return event_id > (told or 0)


def _trap(session: Session, campaign_id: int, run: Run) -> None:
    """The first step into a room with a trap in it: sharp eyes see it, others don't."""
    from dndllm26.game.harm import hurt
    from dndllm26.game.traps import TRAPS

    room = run.room
    if not room.trap or room.id in run.spotted | run.sprung:
        return
    trap = next(one for one in TRAPS if one.name == room.trap)
    party = _party(session, campaign_id)
    hero = next((one for one in party if one.role == "protagonist"), None)
    if hero is None:
        return
    eyes = max(_passive(one) for one in party)
    if eyes >= trap.find:
        _write(session, campaign_id, "spotted", room=room.id)
        _tell(
            session,
            campaign_id,
            f"You see it in time: {_a(trap.name)}, just inside (passive Perception {eyes} against {trap.find}).",
        )
        _note(
            session,
            campaign_id,
            f"Just inside is {_a(trap.name)}. The hero sees it in time and nobody sets it off: show how it would have worked.",
        )
        return
    _write(session, campaign_id, "sprung", room=room.id)
    line = hurt(session, campaign_id, hero, party, trap)
    _note(
        session,
        campaign_id,
        f"On coming in, the hero sets off {_a(trap.name)}. This has happened, tell it first: {line}",
    )


def _a(thing: str) -> str:
    if thing.endswith("s"):
        return f"a trap with {thing}"
    return f"{'an' if thing[0] in 'aeiou' else 'a'} {thing}"


def _passive(character: Character) -> int:
    from dndllm26.game.scores import score
    from dndllm26.game.skills import expertise_skills, passive_perception

    return passive_perception(
        character.character_class, character.level, score(character, "wisdom"),
        json.loads(character.skills_json or "[]"), tuple(expertise_skills(character)),
    )  # fmt: skip


# --- What a check changes ----------------------------------------------------------------------------


def after_check(session: Session, campaign_id: int, action: str, skill: str, *, won: bool) -> None:
    """The dice have spoken about something tried in here. No commit."""
    run = current(session, campaign_id)
    if run is None:
        return
    said, skill = _aside(action).casefold(), (skill or "").casefold()
    shut = [way for way in run.room.ways if run.known(way) and run.shut(way)]
    meant = _way_meant(run, said)
    way = meant if meant in shut else shut[0] if len(shut) == 1 else None
    if (
        not won
        and skill in {"acrobatics", "athletics"}
        and _CROSSES.search(said)
        and _fell_in(session, campaign_id, run)
    ):
        return
    if (
        way
        and skill in {"athletics", "sleight of hand", "thieves' tools", ""}
        and _AT_A_DOOR.search(said)
    ):
        _at_the_door(session, campaign_id, run, way, won)
    elif skill == "stealth" and run.dwells():
        _write(session, campaign_id, "mood", room=run.at, mood="unaware" if won else "attack")
    elif skill in {"investigation", "perception", "survival"} and _SEARCHES.search(said):
        if won:
            _search(session, campaign_id, run)
        else:
            _note(
                session,
                campaign_id,
                "The search turns up nothing. Don't hint that there was anything to find.",
            )
    elif skill in _WINS_OVER and run.dwells() and run.mood() != "attack":
        _talk(session, campaign_id, run, won)


_CROSSES = re.compile(
    r"\b(?:jump\w*|leap\w*|hop\w*|vault\w*|cross\w*|across|over|around|past|edge|climb\w*|swing\w*|balanc\w*)\b",
    re.I,
)


def _fell_in(session: Session, campaign_id: int, run: Run) -> bool:
    """A pit that was seen in time is still a pit, for whoever jumps it and doesn't make it."""
    from dndllm26.game.harm import hurt
    from dndllm26.game.traps import TRAPS

    room = run.room
    if "pit" not in room.trap or room.id in run.sprung:
        return False
    trap = next(one for one in TRAPS if one.name == room.trap)
    party = _party(session, campaign_id)
    hero = next((one for one in party if one.role == "protagonist"), None)
    if hero is None:
        return False
    _write(session, campaign_id, "sprung", room=room.id)
    line = hurt(session, campaign_id, hero, party, trap)
    _note(
        session,
        campaign_id,
        f"The hero doesn't make it and goes into the pit. This has happened, tell it first: {line}",
    )
    return True


def _at_the_door(session: Session, campaign_id: int, run: Run, way: Way, won: bool) -> None:
    if won:
        _write(session, campaign_id, "opened", way=[run.at, way.to])
        _note(
            session,
            campaign_id,
            f"The way {way.side}, {way.look}, is open now. Nobody has gone through yet.",
        )
        return
    beyond = run.plan.rooms[way.to]
    heard = run.dwells(beyond) and run.mood(beyond) in {"asleep", "busy"}
    if heard:
        _write(session, campaign_id, "mood", room=beyond.id, mood="attack")
    _note(session, campaign_id, f"The way {way.side}, {way.look}, holds. The noise carries" + (
        ", and behind it something has woken up." if heard else " a long way down here."
    ))  # fmt: skip


def open_by_magic(session: Session, campaign_id: int, action: str) -> bool:
    """Knock: a loud way through any lock. No commit."""
    run = current(session, campaign_id)
    if run is None:
        return False
    shut = [way for way in run.room.ways if run.known(way) and run.shut(way)]
    said = _aside(action).casefold()
    meant = _way_meant(run, said)
    way = meant if meant in shut else shut[0] if shut else None
    at_the_chest = bool(re.search(r"\b(?:chest|coffer|device|grille|strongbox)\b", said))
    if way is None or (at_the_chest and meant is None):
        from dndllm26.game.delves.sealed import by_magic

        if by_magic(session, campaign_id, run):
            return True
    if way is None:
        return False
    _at_the_door(session, campaign_id, run, way, True)
    return True


def _search(session: Session, campaign_id: int, run: Run) -> None:
    room, found = run.room, []
    _write(session, campaign_id, "searched", room=room.id)
    for way in room.ways:
        if not run.known(way):
            _write(session, campaign_id, "found", way=[room.id, way.to])
            found.append(f"a hidden way {way.side}: {way.look}")
        beyond = run.plan.rooms[way.to]
        if beyond.trap and run.known(way) and beyond.id not in run.spotted | run.sprung | run.seen:
            _write(session, campaign_id, "spotted", room=beyond.id)
            found.append(
                f"signs of {_a(beyond.trap)} beyond the way {way.side}, which can now be stepped around"
            )
    for one in found:
        _tell(session, campaign_id, f"You find {one}.")
    told = (
        f"The search finds {'; and '.join(found)}. "
        if found
        else "There's no hidden way in this room. "
    )
    if room.secret:
        told += f"It also brings to light what only you knew: {room.secret}"
    _note(session, campaign_id, told.strip())


def _talk(session: Session, campaign_id: int, run: Run, won: bool) -> None:
    """Words instead of blows: once is enough for those who only live here, twice for the master of the place."""
    room = run.room
    key = f"{'word' if won else 'slight'}:{room.id}"
    _write(session, campaign_id, "try", at=key)
    times = run.tries.get(key, 0) + 1
    if times < (2 if room.holds == "heart" else 1):
        name = run.plan.theme.master[0]
        _note(
            session,
            campaign_id,
            f"{name} is listening, and not yet won over."
            if won
            else f"{name}'s patience has a crack in it.",
        )
        return
    if not won:
        _write(session, campaign_id, "mood", room=room.id, mood="attack")
        return
    _write(session, campaign_id, "cleared", room=room.id, how="peace")
    _note(
        session,
        campaign_id,
        "They have been won over: they let the party be, and mean it. Nobody here fights any more.",
    )
    crown(session, campaign_id)


def crown(session: Session, campaign_id: int) -> None:
    """The heart of the place has been reached and dealt with: that is worth a milestone, once. No commit."""
    from dndllm26.game.progression import award_milestone

    run = current(session, campaign_id)
    campaign = session.get(Campaign, campaign_id)
    if run is None or campaign is None or run.won or run.plan.heart not in run.cleared:
        return
    _write(session, campaign_id, "won")
    award_milestone(
        session, campaign, f"You have reached the heart of {run.plan.title}, and it's yours."
    )


# --- Who lives there ---------------------------------------------------------------------------------


def _muster(session: Session, campaign_id: int, run: Run, room: Room) -> tuple[str, int]:
    from dndllm26.game.stories.shape import Foe, muster

    party = _party(session, campaign_id)
    levels, heads = sum(one.level for one in party) or 1, max(1, len(party))
    if room.holds == "heart":
        return muster(Foe(run.plan.theme.ladder, "", boss=True), levels, heads)
    share = (2, 3, 4)[room.id % 3]  # a dungeon is a day's work: none of its rooms takes all of it
    return muster(Foe(run.plan.theme.ladder, ""), max(1, levels * share // 4), heads)


def dwellers(session: Session, campaign_id: int) -> tuple[list[str], list[str]] | None:
    """Who fights when it comes to blows in this room: exactly those who live there."""
    run = current(session, campaign_id)
    if run is None or not run.dwells():
        return None
    key, count = _muster(session, campaign_id, run, run.room)
    name = run.plan.theme.master[0] if run.room.holds == "heart" else ""
    return [key] * count, [name] * count


def fight_begins(session: Session, campaign_id: int, encounter_id: int, *, theirs: bool) -> None:
    run = current(session, campaign_id)
    if run is not None:
        _write(session, campaign_id, "fight", room=run.at, encounter=encounter_id, dwellers=theirs)


def they_attack(session: Session, campaign_id: int) -> bool:
    """The scene is told, and those who live here don't wait to be spoken to."""
    run = current(session, campaign_id)
    return run is not None and run.dwells() and run.mood() == "attack"


# --- What the storyteller is told --------------------------------------------------------------------

_MOODS = {
    "asleep": "asleep, or as good as: they don't notice anybody who is quiet",
    "unaware": "and they haven't noticed the party",
    "busy": "busy with something of their own. They look up, and wait to see what the hero does",
    "attack": "and they've heard the party coming: they attack. Stop as they come at the hero, before the first blow",
}


def _foes_line(session: Session, campaign_id: int, run: Run) -> str:
    from dndllm26.game.combat import ENEMIES
    from dndllm26.game.fate import PLURAL

    room, theme = run.room, run.plan.theme
    if room.holds == "someone":
        name, how, truth = theme.someone
        return f"Here: {name}, who {how}. No enemy. Only you know: {truth}"
    if room.holds not in {"foes", "heart"}:
        return "Nobody lives in this room."
    key, count = _muster(session, campaign_id, run, room)
    if room.holds == "heart":
        name, who, wants = theme.master
        if how := run.cleared.get(room.id):
            return f"{name} has been {'beaten' if how == 'fight' else 'won over, and is no enemy any more'}."
        if run.mood() == "attack":
            return (
                f"Here: {name}, {who}, out of patience. {name} attacks. Stop before the first blow."
            )
        return (
            f"Here: {name}, {who}. Wants: {wants}. {name} speaks first and is willing to listen; it comes to a fight only "
            "if the hero starts one, steals, or insults."
        )
    who = (
        f"{_NUMBERS[count] if count < len(_NUMBERS) else count} {PLURAL.get(key, key.replace('_', ' ') + 's')}"
        if count > 1 else f"one {str(ENEMIES[key]['name']).lower()}"
    )  # fmt: skip
    if how := run.cleared.get(room.id):
        return f"The {who.partition(' ')[2]} of this room {'have been beaten' if how == 'fight' else 'let the party be'}."
    return f"Here: {who}, {_MOODS[run.mood()]}."


def _ways_line(run: Run) -> str:
    said = []
    for way in run.room.ways:
        if not run.known(way):
            continue
        beyond = run.plan.rooms[way.to]
        more = f" (back to {beyond.name})" if beyond.id in run.seen else ""
        shut = f", {'locked' if way.kind == 'locked' else 'stuck fast'}" if run.shut(way) else ""
        said.append(f"{way.side}, {way.look}{shut}{more}")
    if run.at == 0:
        said.append("and out into the open again")
    return "; ".join(said)


def chest_open(session: Session, campaign_id: int, run: Run) -> bool:
    from dndllm26.game.finds import FOUND
    from dndllm26.game.places import place_key

    here = place_key(f"{run.room.name}, {run.plan.title}")
    return any(
        json.loads(row).get("place") == here
        for row in session.exec(
            select(GameEvent.payload_json).where(
                GameEvent.campaign_id == campaign_id, GameEvent.event_type == FOUND
            )
        ).all()
    )


# Those who live in these have lamps, moths or a river of fire. In the others it's as dark as underground.
_LIT = frozenset({"tower", "warren", "hollow", "forge", "playhouse", "icebound"})
_LOOKS_LIKE = {
    "crypt": "crypt", "mine": "mine", "temple": "sea cavern", "tower": "tower hall", "warren": "tunnel", "hollow": "burrow",
    "forge": "lava", "ice": "ice", "prison": "dungeon", "wyrm": "cave",
    "playhouse": "library", "hive": "cave", "observatory": "tower hall", "icebound": "ice",
}  # fmt: skip


def dark_in_there(session: Session, campaign_id: int) -> bool | None:
    """Whether it takes a light to see in this place; None for anywhere else."""
    run = current(session, campaign_id)
    return None if run is None else run.plan.theme.key not in _LIT


def treasure(session: Session, campaign_id: int, action: str) -> list[str]:
    """What the chest in this room holds, when the move goes for it; [] when it doesn't, or when
    whoever lives here has something to say about it first. No commit."""
    from dndllm26.game.finds import opens
    from dndllm26.game.traps import looks_for_one

    run = current(session, campaign_id)
    if run is None or not run.room.chest or chest_open(session, campaign_id, run):
        return []
    said, room = _aside(action).casefold(), run.room
    meant = _OPENS_IT.search(said) and _words(room.chest) & _words(said)
    if not (meant or opens(action) or looks_for_one(action)) or said.rstrip().endswith("?"):
        return []
    if run.dwells() and run.mood() not in {"asleep", "unaware"}:
        _write(session, campaign_id, "mood", room=room.id, mood="attack")
        return []
    if room.puzzle and room.id not in run.unsealed:
        _note(session, campaign_id, f"{room.chest[:1].upper() + room.chest[1:]} doesn't open: the device holds it.")  # fmt: skip
        return []
    return chest_holds(session, campaign_id, run)


MINDED = 0.25  # how often the last chest of an old place holds a weapon with a mind of its own


def chest_holds(session: Session, campaign_id: int, run: Run) -> list[str]:
    """What lies in the chest of this room, the same whenever it's opened."""
    from dndllm26.game.charts import used
    from dndllm26.game.finds import contents, with_a_map
    from dndllm26.game.hoard import pick_treasure

    party = _party(session, campaign_id)
    level = max((one.level for one in party), default=1)
    dice = random.Random(f"{campaign_id}:{run.plan.title}:{run.room.id}:chest")
    found = contents(level, party, dice, small=False)
    if run.room.holds == "heart":
        from dndllm26.game.spirits import one_for

        found += [pick_treasure(party, dice)]
        if level >= 3:
            found += [one_for(session, campaign_id, run.plan.title, MINDED)]
    found = [one for one in found if one]
    return with_a_map(list(dict.fromkeys(found)), dice, used(session, campaign_id))


def lines(session: Session, campaign_id: int) -> str:
    """Everything the storyteller may know of the room, and the rule that there's nothing else."""
    run = current(session, campaign_id)
    if run is None:
        return left_just_now(session, campaign_id)
    room = run.room
    fresh = _since_told(session, campaign_id, run.came)
    told = [
        f"EXPLORING {run.plan.title}. The game keeps its plan. Only what is named here exists: no other room, way, foe or "
        "treasure, and nobody goes anywhere but by these ways.",
        f"The party {'has just come into' if fresh else 'is in'} {room.name}: {room.look}.",
        f"Ways on: {_ways_line(run)}.",
        _foes_line(session, campaign_id, run),
    ]
    if room.chest:
        told.append(
            f"Here too: {room.chest}, {'open, and emptied by the hero' if chest_open(session, campaign_id, run) else 'shut'}."
        )
    else:
        told.append("There's no treasure in this room.")
    if room.puzzle:
        from dndllm26.game.delves.sealed import line_for

        told.append(line_for(session, campaign_id, run))
    if room.secret and not any("only you knew" in text for _id, text in run.notes):
        told.append(f"Only you know, until the hero finds it out: {room.secret}")
    told += [text for id_, text in run.notes if _since_told(session, campaign_id, id_)]
    if fresh:
        told.append(
            "Tell of the room in your own words, with whoever is in it, and name every way on with its side."
        )
    return " ".join(told)


def room_told(session: Session, campaign_id: int) -> RoomTold | None:
    """The room as it is, for putting the scene right afterwards."""
    run = current(session, campaign_id)
    if run is None:
        return None
    room, ways = run.room, [way for way in run.room.ways if run.known(way)]
    return RoomTold(
        room.name, room.look, tuple(way.side for way in ways), _since_told(session, campaign_id, run.came),
        ahead=tuple(
            (way.side, way.look, way.kind if run.shut(way) else "")
            for way in ways if run.plan.rooms[way.to].id not in run.seen
        ),
        chest=room.chest if room.chest and not chest_open(session, campaign_id, run) else "",
        alone=not run.dwells(),
    )  # fmt: skip


def for_the_referee(session: Session, campaign_id: int) -> dict[str, Any]:
    """What checks.py needs to know: the ways that are shut, and whether this room has been searched."""
    run = current(session, campaign_id)
    if run is None:
        return {}
    shut = tuple(
        (way.side, way.look, way.kind) for way in run.room.ways if run.known(way) and run.shut(way)
    )
    return {"delve_shut": shut, "delve_searched": run.at in run.searched}


# --- What the player sees ----------------------------------------------------------------------------


def view(session: Session, campaign_id: int) -> dict[str, Any]:
    """The map as far as it has been walked, the ways on, and the old places that people speak of."""
    run = current(session, campaign_id)
    if run is None:
        return {"places": offers(session, campaign_id), "map": None}
    glimpsed: set[int] = set()
    ways, exits = [], []
    for room in run.plan.rooms:
        if room.id not in run.seen:
            continue
        for way in room.ways:
            if not run.known(way, room):
                continue
            glimpsed.add(way.to)
            if room.id < way.to or way.to not in run.seen:
                ways.append(
                    {"a": room.id, "b": way.to, "shut": run.shut(way, room), "kind": way.kind}
                )
    for way in run.room.ways:
        if run.known(way):
            beyond = run.plan.rooms[way.to]
            known = beyond.id in run.seen
            shut = way.kind if run.shut(way) else ""
            exits.append({
                "side": way.side, "look": way.look, "to": beyond.name if known else "", "shut": shut,
                "say": f"I go {'back ' if known else ''}{way.side}, through {way.look}." if not shut
                else f"I try to open the way {way.side}, {way.look}.",
            })  # fmt: skip
    rooms = [
        {
            "id": room.id, "x": room.x, "y": room.y, "name": room.name if room.id in run.seen else "",
            "seen": room.id in run.seen, "here": room.id == run.at, "heart": room.id == run.plan.heart and room.id in run.seen,
            "dangerous": room.id in run.seen and run.dwells(room), "way_in": room.id == 0,
        }
        for room in run.plan.rooms if room.id in run.seen | glimpsed
    ]  # fmt: skip
    from dndllm26.game.delves.sealed import card

    device = card(session, campaign_id, run)
    chest = "" if device or chest_open(session, campaign_id, run) else run.room.chest
    return {
        "places": [],
        "map": {
            "title": run.plan.title, "scene": _LOOKS_LIKE[run.plan.theme.key], "rooms": rooms, "ways": ways, "exits": exits, "room": run.room.name,
            "chest": chest, "puzzle": device, "won": run.won, "out": bool(run.at == 0 or route(run.plan, run.at, 0, run.seen, run.barred())),
        },
    }  # fmt: skip


__all__: Sequence[str] = (
    "BACK", "SIDES", "after_check", "crown", "current", "dark_in_there", "dwellers", "enter_in_words", "fight_begins", "held_up", "inside", "lines",
    "for_the_referee", "nearly_there", "offers", "open_by_magic", "place_name", "room_name", "they_attack", "view", "walk",
)  # fmt: skip
