"""How people's feelings weigh on the dice, by the 2024 rules: somebody friendly gives Advantage on
checks to sway them, somebody hostile Disadvantage. Feelings are earned: a good turn done for
somebody warms them a step, once a day."""

from __future__ import annotations

import json
import re

from sqlmodel import Session, col, select

from dndllm26.db.models import GameEvent, NpcMemory, Turn, now_utc
from dndllm26.game.places import is_a_place
from dndllm26.game.npc_memory import ATTITUDES, MAX_NOTES, _remembered

GOODWILL = "goodwill"
SWAYING = {"deception", "intimidation", "performance", "persuasion", "animal handling"}
_DEED = re.compile(
    r"\b(?:i|we)\s+(?:\w+ly\s+|also\s+|then\s+|will\s+|go(?:\s+and)?\s+)?(?:help|mend|fix|repair|carry|clean|"
    r"chop|heal|bandage|tend|nurse|rescue|save|protect|defend|shield|feed|cook|comfort|free|untie|"
    r"give|return|bring back|pay back|share|offer (?:him|her|them) (?:my|some))\b"
    r"|\b(?:help(?:ing)?|fixing|mending|repairing) (?:him|her|them|the|his|their)\b",
    re.I,
)
_NOT_KIND = re.compile(
    r"\b(?:steal|stole|threat\w*|attack\w*|kill\w*|rob\w*|punch\w*|stab\w*|poison\w*|fake|trick\w*|"
    r"pretend\w*|lie to|blackmail\w*|myself|me escape)\b", re.I,
)  # fmt: skip


def _named(name: str, text: str) -> bool:
    """Their name, or a part of it nobody would mistake: "Harrow" for Old Man Harrow."""
    parts = [name, *(part for part in name.split() if len(part) > 3 and part[0].isupper())]
    plain = {"old", "young", "lady", "lord", "captain", "sister", "brother", "father", "mother"}
    own = {one.casefold() for one in name.split()} | plain | _BEFORE_A_NAME

    def theirs(found: re.Match[str]) -> bool:
        """ "Pell Harrow" is somebody else than Old Man Harrow."""
        word = found.group(0)
        if word.islower() and word in _WORDS_TOO and " " in name:
            return False  # "that stone lid" isn't Garrick Stone
        first = re.search(r"([A-Z][\w'’-]*) $", text[: found.start()])
        return first is None or first[1].casefold() in own

    return any(
        theirs(found)
        for part in parts
        if part.casefold() not in plain
        for found in re.finditer(rf"\b{re.escape(part)}\b", text, re.I)
    )


# Surnames that are also things: only with a capital letter are they people.
_WORDS_TOO = frozenset(
    "stone grey gray slate moss dove crane finch bright brand keel coil rook hale dell voss frost winter snow "
    "wood woods hill hills river rivers field fields brook marsh reed thorn thorne rose lily ivy hazel ash "
    "oak birch elm fox wolf hawk raven swan drake bell cook baker smith miller fisher hunter mason carter "
    "cooper potter tanner weaver shepherd farmer debtor guard stout pickle spoon comb crumb penny silver "
    "gold iron steel flint amber pearl ruby storm rain wind sky star moon day dawn hope faith grace joy may "
    "june august king knight page price small little long short strong young old white black brown green".split()
)
_BEFORE_A_NAME = frozenset(
    "the a an this that his her my your our their both each as when then and but now so if while yet after before with for to from at by mister mr mrs miss ms "
    "master mistress dame sir uncle aunt granny tell ask thank meet find see hey hello dear poor good "
    "professor doctor constable sergeant reeve elder please yes no well oh only even perhaps today".split()
)


_A_CROWD = re.compile(
    r"\b(?:people|crowd|customers?|everyone|everybody|passers-?by|audience|townsfolk|onlookers|strangers?|"
    r"anyone|shoppers|guests)\b", re.I,
)  # fmt: skip


_SOMEBODY = re.compile(
    r"\b(?:ghost|spirit|guards?|soldiers?|innkeeper|barkeep|merchant|priest|priestess|captain|sailor|child|boy|"
    r"girl|old (?:man|woman)|stranger|beggar|thief|bandits?|goblins?|orcs?|ogre|troll|dragon|wolf|dog|horse|"
    r"witch|wizard|king|queen|lord|lady|smith|farmer|clerk|servant|prisoner|knight|monk|bard)\b", re.I,
)  # fmt: skip


_SPOKEN_TO = re.compile(
    r"\b(?:tell|ask|beg|warn|greet|thank|convince|persuade|threaten|flatter|(?:say|talk|speak|lie|call(?: out)?|"
    r"shout|whisper|sing) to) (?P<whom>(?:the |an? |old |young |my |his |her |their )?[\w'’-]+(?: (?!that\b|to\b|about\b|"
    r"if\b|why\b|who\b|what\b|how\b|where\b|when\b|for\b|i\b|i'm\b|he\b|she\b|it\b|and\b|we\b|there\b)[A-Z][\w'’-]+){0,2})", re.I,
)  # fmt: skip


_SOMEBODY_NEW = re.compile(
    r"\b(?:[Ff]ind|[Ll]ook for|[Ss]eek out|[Ss]ee|[Mm]eet|[Aa]pproach|[Vv]isit|to|with) [A-Z][\w'’-]+ [A-Z][\w'’-]+"
)


def _talking_to(session: Session, campaign_id: int, action: str) -> NpcMemory | None:
    """Whoever the hero is dealing with: named in the move, or else in the last scene. A crowd is
    nobody in particular."""
    known = _remembered(session, campaign_id)
    told = re.sub(r"[\"“][^\"”]*[\"”]", " ", action)
    if told != action and told.strip():
        # "I go to Vex Thorn: Runa pays me 750": Runa is only talked about.
        if at := [one for one in known if _named(one.name, told)]:
            known = at
        elif (new := _SOMEBODY_NEW.search(told)) and not is_a_place(new[0]):
            return None
    if spoken_to := _SPOKEN_TO.search(action):
        them = spoken_to["whom"]
        if one := next((one for one in known if _named(one.name, them)), None):
            return one
        if not re.fullmatch(r"(?:him|her|them|it|everyone|you)", them.strip(), re.I):
            return None  # "I tell the ghost that Lucan sent me": Lucan isn't the one to convince
        if _SOMEBODY_NEW.search(re.sub(r"[\"“][^\"”]*[\"”]", " ", action)) and not any(
            _named(one.name, action) for one in known
        ):
            return None  # "I find Marta Quill and tell her": not Kael, who just sold the rapier
        scene = _last_scene(session, campaign_id)
        return next((one for one in known if _named(one.name, scene)), None)
    if not any(_named(one.name, action) for one in known):
        if _A_CROWD.search(action):
            return None
        # "I call out to the ghost": that isn't the manager who stood there a moment ago.
        others = {found.casefold() for found in _SOMEBODY.findall(action)}
        known = [
            one for one in known
            if not others or any(other in f"{one.name} {one.notes_json}".casefold() for other in others)
        ]  # fmt: skip
    if named := [one for one in known if _named(one.name, action)]:
        # "Piet hired me, Harrow": the one who is here counts, not everyone who is mentioned.
        here = [one for one in named if _named(one.name, _last_scene(session, campaign_id))]
        return (here or named)[0]
    scene = _last_scene(session, campaign_id)
    # "The man owes you nothing, Nessa": it's Nessa then, of whom nothing is known yet.
    if not any(_named(one.name, action) for one in known) and any(
        re.search(rf"\b{name}\b", scene) for name in _NAMES.findall(action)
    ):
        return None
    return next((one for one in known if _named(one.name, scene)), None)


_NAMES = re.compile(r"(?<![.!?] )(?<!^)(?<![\"“])\b[A-Z][a-z]{2,}\b")


def _last_scene(session: Session, campaign_id: int) -> str:
    return (
        session.exec(
            select(Turn.content)
            .where(Turn.campaign_id == campaign_id, Turn.speaker == "DM")
            .order_by(col(Turn.id).desc())
        ).first()
        or ""
    )


def edge_from_feelings(
    session: Session, campaign_id: int, skill: str | None, action: str
) -> tuple[str, str]:
    """(what helps, what hinders) on a check to sway somebody, by how they feel about the hero."""
    if (skill or "").casefold() not in SWAYING:
        return "", ""
    person = _talking_to(session, campaign_id, action)
    if person is None:
        return "", ""
    if person.attitude in {"friendly", "loyal"}:
        return f"{person.name} is {person.attitude}", ""
    if person.attitude == "hostile":
        return "", f"{person.name} is hostile"
    return "", ""


def warm(session: Session, campaign_id: int, person: NpcMemory, why: str) -> str:
    """One step kinder, once a day. Returns the line for the story, or ''. No commit."""
    from dndllm26.game.campaigns import add_event
    from dndllm26.game.clock import current_time

    step = ATTITUDES.index(person.attitude)
    if step >= ATTITUDES.index("friendly"):
        return ""
    day = current_time(session, campaign_id)[0]
    done = session.exec(
        select(GameEvent.payload_json).where(
            GameEvent.campaign_id == campaign_id, GameEvent.event_type == GOODWILL
        )
    ).all()
    if {"name": person.name, "day": day} in [json.loads(one) for one in done]:
        return ""
    person.attitude = ATTITUDES[step + 1]
    person.notes_json = json.dumps([*json.loads(person.notes_json), why][-MAX_NOTES:])
    person.updated_at = now_utc()
    session.add(person)
    add_event(session, campaign_id, GOODWILL, {"name": person.name, "day": day})
    helps = ": Advantage on checks to sway them" if person.attitude == "friendly" else ""
    line = f"{person.name} thinks better of you ({person.attitude}{helps})."
    session.add(Turn(campaign_id=campaign_id, speaker="System", content=line))
    return line


def good_turn(session: Session, campaign_id: int, action: str, told: str, failed: bool) -> str:
    """After a scene: did the hero do somebody a good turn? No commit."""
    if failed or not _DEED.search(action) or _NOT_KIND.search(action):
        return ""
    known = _remembered(session, campaign_id)
    person = next(
        (one for one in known if _named(one.name, action) and _named(one.name, told)), None
    )
    person = person or next((one for one in known if _named(one.name, told)), None)
    return warm(session, campaign_id, person, "you did them a good turn") if person else ""


def grateful(session: Session, campaign_id: int, name: str, why: str) -> None:
    """Somebody the hero has done a job for is a friend from then on. No commit."""
    person = next(
        (
            one
            for one in session.exec(
                select(NpcMemory).where(NpcMemory.campaign_id == campaign_id)
            ).all()
            if one.name.casefold() == name.casefold()
        ),
        None,
    ) or NpcMemory(campaign_id=campaign_id, name=name[:60])
    if person.attitude not in {"friendly", "loyal"}:
        person.attitude = "friendly"
    person.notes_json = json.dumps([*json.loads(person.notes_json or "[]"), why][-MAX_NOTES:])
    person.updated_at = now_utc()
    session.add(person)
