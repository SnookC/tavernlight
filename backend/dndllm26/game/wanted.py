"""“I want the box.” A hero found the goldsmith's strongbox under a loose board, opened it, pocketed what was inside, and then
looked for the strongbox for twenty moves more: nobody had written down that it was found. What a job is about is a thing
that lies somewhere, goes into the pack, and is handed over."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
import json
import re
from typing import Any

from sqlmodel import Session, col, select

from dndllm26.db.models import Character, Turn, WorldState
from dndllm26.game.job_list import BY_KEY


@dataclass(frozen=True, slots=True)
class Wanted:
    title: str  # of the job
    who: str
    role: str
    spot: str
    thing: str  # "goldsmith's strongbox"
    noun: str  # "strongbox|box"
    held: bool  # in the pack


def _noun(thing: str) -> str:
    last = thing.split(" of ")[-1] if " of " in thing else thing
    word = re.escape(last.split()[-1])
    return {
        "trunk": "trunk|box",
        "strongbox": "strongbox|box",
        "chest": "chest|sea chest",
        "parrot": "parrot|bird",
    }.get(word, word)


def wanted(session: Session, campaign_id: int) -> list[Wanted]:
    """The things that jobs in hand are about, and whether the hero has them."""
    from dndllm26.game.jobs import open_jobs

    found = []
    for job in open_jobs(session, campaign_id):
        known = BY_KEY.get(str(job.get("key")))
        thing = known.wants if known else ""
        if not thing:
            continue
        packs = session.exec(
            select(Character.inventory_json).where(Character.campaign_id == campaign_id)
        ).all()
        held = any(
            re.sub(r"\s*\(\d+\)$", "", str(item)).casefold() == thing.casefold()
            for pack in packs
            for item in json.loads(pack or "[]")
        )
        found.append(
            Wanted(job["title"], job["who"], job["role"], job["spot"], thing, _noun(thing), held)
        )
    return found


def wanted_line(job: dict[str, Any], things: Sequence[Wanted]) -> str:
    """For the GM, after what it knows of the job."""
    one = next((one for one in things if one.title == job["title"]), None)
    if one is None:
        return ""
    if one.held:
        return f" The hero has the {one.thing} already, in the pack. It's found: nobody looks for it any more, and {one.who} takes it and pays."
    return (
        f" The {one.thing} is really there, hidden or in somebody's hands. A search there that succeeds finds it, and so does whoever gets it out of the one who keeps it: "
        f"then say plainly that it's the {one.thing}. What is in it belongs to {one.who}."
        if re.search("box|chest", one.noun)
        else f" The {one.thing} is really there. A search there that succeeds finds it, or whoever deals with what guards it: then say plainly that it's the {one.thing}."
    )


_SPOKEN = re.compile(r"[\"“][^\"“”]*[\"”]")
_ISNT = re.compile(
    r"\b(?:no (?:sign|trace)|nothing|not here|isn['’]t|aren['’]t|wasn['’]t|empty|gone|missing|must (?:be|have)|could (?:be|have)|might (?:be|have)|may (?:be|have)|"
    r"rumou?r\w*|said to|know of|speak of|spoke of|in search of|looking for|search(?:ing)? for|where the|whereabouts|a clue|map (?:of|to)|drawing of|like a|as if|out of reach)\b",
    re.I,
)
_THERE = (
    r"(?:finds?|found|spots?|spotted|discovers?|discovered|uncovers?|notices?|sees?|reveal(?:s|ing|ed)?|make out|catch(?:es)? sight|there (?:is|are|it is|sits|stands|lies)|"
    r"hidden|wedged|half-buried|tucked|lies|sits|stands|rests|perche[sd]|gleams|waits|your (?:hands?|grip|arms|fingers))"
)
_IN_HAND = r"(?:you (?:\w+ly )?(?:take|lift|pick|pull|tuck|grab|gather|cut|pluck|haul|carry|hoist|pocket|slip|hold|seize|coax|catch)|(?:is|are|now) (?:yours|in your)|(?:into|in) your (?:pack|arms|hands?|bag|satchel|possession))"
_TAKES = r"(?:take|grab|pick up|lift|carry|haul|cut|gather|pluck|pocket|steal|seize|collect|retrieve|catch|coax|bring|hoist|snatch|put|stow|secure|claim|recover)"


def _sentences(text: str) -> list[str]:
    return re.split(r"(?<=[.!?…])\s+", text.replace("\n", " "))


def _shown(one: Wanted, told: str) -> bool:
    return any(
        re.search(rf"\b{_THERE}\b[^.!?]*\b(?:{one.noun})\b|\b(?:{one.noun})\b[^.!?]*\b{_THERE}\b", line, re.I)
        and not _ISNT.search(line)
        for line in _sentences(_SPOKEN.sub(" ", told))
    )  # fmt: skip


def _taken(one: Wanted, action: str, told: str) -> bool:
    said = _SPOKEN.sub(" ", action.replace("’", "'"))
    asks = re.search(rf"\b{_TAKES}\b[^.!?]{{0,40}}\b(?:{one.noun})\b", said, re.I)
    in_hand = any(
        re.search(rf"\b{_IN_HAND}\b[^.!?]*\b(?:{one.noun})\b|\b(?:{one.noun})\b[^.!?]*\b{_IN_HAND}\b", line, re.I)
        and not _ISNT.search(line)
        for line in _sentences(_SPOKEN.sub(" ", told))
    )  # fmt: skip
    return in_hand or bool(asks) and _shown(one, told)


def turns_up(
    session: Session, campaign_id: int, action: str, place: str, told: str, gained: Sequence[str],
    *, won: bool, failed: bool,
) -> list[str]:  # fmt: skip
    """After a scene at the place of a job: what the job is about was found, or taken. Returns what the scene still
    gives besides. No commit."""
    from dndllm26.game.combat import active_encounter
    from dndllm26.game.finds import lay_open, open_find
    from dndllm26.game.jobs import _carry
    from dndllm26.game.places import at_the_spot, head_of

    kept = list(gained)
    missing = [one for one in wanted(session, campaign_id) if not one.held]
    if failed or not missing or active_encounter(session, campaign_id):
        return kept
    state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first()
    places = [place, state.current_location if state else ""]
    for one in missing:
        # The story's own word for where it is may be "the forest road", with the boathouse in every sentence.
        named = re.search(rf"\b{re.escape(head_of(one.spot))}\b", _SPOKEN.sub(" ", told), re.I)
        if not named and not any(at_the_spot(one.spot, where) for where in places if where):
            continue
        given = [item for item in kept if re.search(rf"\b(?:{one.noun})\b", item, re.I)]
        if given and not (won or _taken(one, action, told) or _asks_for(one, action)):
            # “Two bandits are guarding an ornate strongbox”, and the books had it in the hero's pack.
            kept, given = [item for item in kept if item not in given], []
        lying = open_find(session, campaign_id)
        seen = one.thing in lying
        if given or _taken(one, action, told) or (seen and _asks_for(one, action)):
            kept = [item for item in kept if item not in given]
            _carry(session, campaign_id, [one.thing], [])
            _say(session, campaign_id, f"In your pack: the {one.thing}. {one.who} is waiting for it.")  # fmt: skip
        elif not seen and (
            (won and _shown(one, told)) or _stands_there(session, campaign_id, one, told)
        ):
            lay_open(session, campaign_id, [*lying, one.thing])
            _say(session, campaign_id, f"Here for the taking: the {one.thing}, which {one.who} wants back. Say that you take it, or use the card.")  # fmt: skip
    return kept


IN_SIGHT = 3  # scenes


def _stands_there(session: Session, campaign_id: int, one: Wanted, told: str) -> bool:
    """The sea-green trunk stood in the corner of the attic from the second scene on. It was leaned over, unlocked and looked into for
    eighteen moves, and nobody had ever said that it was found."""
    words = [
        word
        for word in re.findall(r"[a-z]{3,}", one.thing.casefold())
        if word not in {"the", "and"}
    ]

    def is_there(scene: str) -> bool:
        return any(
            all(re.search(rf"\b{word}\b", line, re.I) for word in words) and not _ISNT.search(line)
            for line in _sentences(_SPOKEN.sub(" ", scene))
        )

    if len(words) < 2 or not is_there(told):
        return False
    lately = session.exec(
        select(Turn.content).where(Turn.campaign_id == campaign_id, Turn.speaker == "DM")
        .order_by(col(Turn.id).desc()).limit(8)
    ).all()  # fmt: skip
    return sum(is_there(scene) for scene in lately if scene != told) >= IN_SIGHT - 1


def _asks_for(one: Wanted, action: str) -> bool:
    return bool(re.search(rf"\b{_TAKES}\b[^.!?]{{0,40}}\b(?:{one.noun})\b", action, re.I))


def _say(session: Session, campaign_id: int, line: str) -> None:
    session.add(Turn(campaign_id=campaign_id, speaker="System", content=line))
    session.flush()


_BRINGS = re.compile(
    r"\b(?:give|hand|deliver|hold|offer|put|place|present|bring|set|return|show|have|here(?:'s| is)|got|found|done|finished|pay|reward|talk|tell|see|go(?: back)?)\w*\b",
    re.I,
)


def brought_back(session: Session, campaign_id: int, action: str, told: str) -> str:
    """The title of the job whose thing is in the hero's pack while they stand before the one who wants it."""
    from dndllm26.game.coins import gave_in_words
    from dndllm26.game.jobs import _here

    for one in wanted(session, campaign_id):
        if not one.held or not _here(one.who, told, action) or not _BRINGS.search(action):
            continue
        named = re.search(rf"\b(?:{one.noun})\b", f"{action} {told}", re.I)
        refused = named and not gave_in_words(f"I give them the {one.thing}.", told, [one.thing])
        if named and not refused:
            return one.title
    return ""


def what_to_do(session: Session, campaign_id: int) -> tuple[str, ...]:
    """For the suggestions: "Take the goldsmith's strongbox back to Edric Voss." """
    return tuple(
        f"Bring {one.who} the {one.thing}." for one in wanted(session, campaign_id) if one.held
    )


_PAYS = re.compile(
    r"^.*?: (?P<who>[A-Z][^,:]*), (?P<role>[^,]+(?:,(?! pays)[^,]+)*), pays the hero |"
    r"^.*? is done\. (?P<who2>[A-Z][^,:]*), (?P<role2>[^,]+), doesn['’]t know"
)


def client_line(action: str, jobs: Sequence[str], scene: str) -> str:
    """“Talk the job over with Edric Voss”, in a boathouse full of bandits: and a bandit answered."""
    from dndllm26.game.jobs import _here, names_in

    said = _SPOKEN.sub(" ", action)
    for line in jobs:
        found = _PAYS.match(line)
        if not found:
            continue
        who, role = found["who"] or found["who2"], found["role"] or found["role2"]
        names = "|".join(re.escape(one) for one in names_in(who))
        goes = re.search(
            rf"\b(?:to|with|find|see|visit|meet|tell|ask|bring|give|hand|show|thank|greet|call on)\s+(?:the |old |my )?(?:{names})\b(?!['’]s)", said, re.I
        )  # fmt: skip
        if goes and not _here(who, scene):
            return (
                f"{who}, {role}, isn't where the last scene was, so the hero has gone to them: this scene opens in town with {who}, face to face with the "
                "hero, and they speak first. Whoever was in the last scene stays behind, says nothing, and has held nobody back."
            )
    return ""
