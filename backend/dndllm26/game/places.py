"""Where the hero has been and the roads between, read from the story's location reports."""

from __future__ import annotations

import json
import re

from sqlmodel import Session, col, select

from dndllm26.db.models import GameEvent

MAP_LIMIT = 40
GM_PLACES = 12


def place_key(name: str) -> str:
    words = name.casefold().split()
    if words and words[0] == "the":
        words = words[1:]
    return " ".join(words)


_SMALL_WORD = r"(?:of|by|under|in|on|at|over|behind|below|with|above|beside|near|turned|that|which|two|outside|between|gone|nobody|into|an hour|full|across|from|off|through|during|before|after|without|built|divided|deep|where|as|among|beyond|out|snowed|north|the|and(?= (?:its|the|an?) ))"


_ANY_PLACE = frozenset(
    "room house road hall floor tavern inn corner place farm farms field yard cellar village water way shop cave".split()
)


def head_of(spot: str) -> str:
    """What a place is, in a word: "boathouse", "tower" for the broken tower on the cliffs, and "Sallow Fen"."""
    plain = re.sub(r"^(?:the|an?|old) ", "", spot.strip(), flags=re.I)
    first = re.split(rf",|\s{_SMALL_WORD}\s", plain)[0].strip()
    if not first or first[:1].isupper() or first.split()[-1] in _ANY_PLACE:
        return first
    return first.split()[-1]


def already_here(action: str, place: str) -> str:
    """ "I go to the boathouse", said in the boathouse: and for the sixth time somebody asked what brings them back."""
    if not place:
        return ""
    for where in re.findall(r"\b(?:to|into|for|toward) ([^.,;!?\"“”]{3,60})", action):
        if at_the_spot(re.split(r" (?:and|to|with|where) ", where)[0], place):
            return (
                f"The hero is at {place} already, so the move means further in, or a closer look. Show a part of it that no scene has shown yet, with something in it that "
                "the hero can deal with. Nobody greets them again or asks once more what brings them here."
            )
    return ""


def same_place(first: str, second: str) -> bool:
    """ "Cistern under market" is the cistern under the market."""
    if place_key(first) == place_key(second):
        return True
    small = {
        "the",
        "under",
        "near",
        "by",
        "at",
        "in",
        "on",
        "of",
        "behind",
        "below",
        "a",
        "an",
        "to",
        "old",
    }
    a, b = (
        {
            word.rstrip("s")
            for word in re.findall(r"[a-z]{2,}", one.casefold().replace("'s", ""))
            if word not in small
        }
        for one in (first, second)
    )
    few, many = sorted((a, b), key=len)
    return bool(few) and (few == many or (len(few) > 1 and few <= many))


# There's a cellar under every second house; there's only one sty as clean as a parlor.
_COMMON = _ANY_PLACE | frozenset(
    "cellar tower mill bridge well gate door wall stairs street square market church chapel temple camp clearing pond barn kitchen attic hut table stones ruins mine tunnel wood woods forest hill hills pass bank quay dock "
    "harbor river stream lake path lane crossroads library study hold deck corridor passage chamber crypt tomb graveyard churchyard garden gardens orchard stable stables workshop".split()
)


def at_the_spot(spot: str, place: str) -> bool:
    """Whether the hero is where a job is, when the story has its own name for it: “Osric Tannen's clean sty”."""
    if not place:
        return False
    if same_place(spot, place):
        return True
    head = head_of(spot).split()[-1].casefold().rstrip("s") if head_of(spot) else ""
    return (
        bool(head) and head not in {one.rstrip("s") for one in _COMMON}
        and head in {one.rstrip("s") for one in re.findall(r"[a-z]{3,}", place.casefold().replace("'s", "").replace("’s", ""))}
    )  # fmt: skip


def travel_map(session: Session, campaign_id: int, *, limit: int = MAP_LIMIT) -> dict[str, object]:
    names: dict[str, str] = {}
    first: dict[str, int] = {}
    last: dict[str, int] = {}
    visits: dict[str, int] = {}
    roads: set[tuple[str, str]] = set()
    here = ""
    step = 0
    payloads = session.exec(
        select(GameEvent.payload_json)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == "choices_updated")
        .order_by(GameEvent.created_at, GameEvent.id)
    ).all()
    for payload in payloads:
        place = " ".join(str(json.loads(payload or "{}").get("location") or "").split())[:120]
        key = place_key(place)
        if not key or key == "unknown" or key == here:
            continue
        step += 1
        names.setdefault(key, place)
        first.setdefault(key, step)
        last[key] = step
        visits[key] = visits.get(key, 0) + 1
        if here:
            a, b = sorted((here, key))
            roads.add((a, b))
        here = key
    kept = sorted(sorted(last, key=last.__getitem__)[-limit:], key=first.__getitem__)
    index = {key: number for number, key in enumerate(kept)}
    return {
        "places": [
            {"name": names[key], "visits": visits[key], "current": key == here} for key in kept
        ],
        "routes": sorted(
            sorted((index[a], index[b])) for a, b in roads if a in index and b in index
        ),
    }


def gm_travel(session: Session, campaign_id: int) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """The most recent places and the roads between them, for the GM's sense of geography."""
    result = travel_map(session, campaign_id, limit=GM_PLACES)
    places = [str(place["name"]) for place in result["places"]]  # type: ignore[index]
    roads = tuple(f"{places[a]} to {places[b]}" for a, b in result["routes"])  # type: ignore[misc]
    return tuple(places), roads


def not_a_person(session: Session, campaign_id: int, place: str) -> str:
    """A place by its name. "Runa Skarsgate" is whom the hero went to see: then it's where she was
    last met, or else her place."""
    from dndllm26.db.models import NpcMemory, Turn
    from dndllm26.game.jobs import TAKEN, _events

    known = {
        *session.exec(select(NpcMemory.name).where(NpcMemory.campaign_id == campaign_id)).all(),
        *(str(one["who"]) for one in _events(session, campaign_id, TAKEN)),
    }
    who = next((one for one in known if one.casefold() == place.strip().casefold()), None)
    if who is None and _acts(session, campaign_id, place.strip()):
        who = place.strip()  # new in this very scene
    if who is None:
        return place
    scenes = session.exec(
        select(Turn.created_at)
        .where(
            Turn.campaign_id == campaign_id, Turn.speaker == "DM", col(Turn.content).contains(who)
        )
        .order_by(col(Turn.id).desc())
        .limit(10)
    ).all()
    for when in scenes:
        told = session.exec(
            select(GameEvent.payload_json)
            .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == "choices_updated",
                   col(GameEvent.created_at) >= when)
            .order_by(col(GameEvent.id))
        ).first()  # fmt: skip
        where = str(json.loads(told or "{}").get("location") or "")
        if where and where.casefold() not in {one.casefold() for one in known}:
            return where
    return f"{who}'s place"


def _acts(session: Session, campaign_id: int, name: str) -> bool:
    """ "Zephyr Stonecut eyes you", in the last scene: no place does that."""
    from dndllm26.db.models import Turn

    if not re.fullmatch(r"[A-Z][\w'’-]+ [A-Z][\w'’-]+", name) or is_a_place(name):
        return False
    told = session.exec(
        select(Turn.content)
        .where(Turn.campaign_id == campaign_id, Turn.speaker == "DM")
        .order_by(col(Turn.id).desc())
    ).first()
    acts = r"(?:\w+ly )?(?:eyes|nods|says|smiles|looks|greets|asks|grins|leans|raises|shakes|replies|frowns|laughs|bows|waves|gestures|studies|examines|listens|sighs)"
    face = r"['’]s (?:eyes?|face|expression|voice|brow|gaze|lips|smile|hands?)"
    return bool(re.search(rf"\b{re.escape(name)}(?: {acts}\b|{face}\b)", told or ""))


def lately(session: Session, campaign_id: int, scenes: int = 3) -> list[str]:
    """Where the last few scenes were, the latest first, each place once."""
    rows = session.exec(
        select(GameEvent.payload_json)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == "choices_updated")
        .order_by(col(GameEvent.id).desc())
        .limit(scenes)
    ).all()
    places = (str(json.loads(row or "{}").get("location") or "").strip() for row in rows)
    return [one for one in dict.fromkeys(places) if one]


_TRADES = re.compile(
    r"\b(?:bazaar|market\w*|fair|bridge|gate|guild|mill|tower|stalls?|school)\b", re.I
)


def is_a_place(name: str) -> bool:
    """ "Grand Bazaar" and "The Second-Best Inn" are written like people, and aren't."""
    from dndllm26.game.progression import IN_TOWN, SAFE_PLACES, WILD_PLACES

    words = set(re.findall(r"[a-z]+", name.casefold()))
    return bool(
        words & {*SAFE_PLACES, *WILD_PLACES} or IN_TOWN.search(name) or _TRADES.search(name)
    )


# "Vex Thorn's", "Old Harrow's study": where somebody lives or works, and nothing said of where that is.
_SOMEBODYS = re.compile(
    r"(?:[A-Z][\w-]+ ?){1,3}['’]s?(?: (?:place|study|rooms?|residence|parlou?r|kitchen|tower|workroom|"
    r"laboratory|garden|attic|door|quarters|chambers?))?"
)


def at_somebodys(session: Session, campaign_id: int, place: str) -> str:
    """The hero is at somebody's, straight from another place: that one, or ""."""
    if not _SOMEBODYS.fullmatch(place.strip()):
        return ""
    return next((one for one in lately(session, campaign_id, 12) if not same_place(one, place)), "")
