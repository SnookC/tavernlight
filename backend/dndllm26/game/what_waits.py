"""“Let's clear the nest,” said the rat catcher, and for eighteen moves nobody saw a rat. Whatever a job was dangerous for is there, and
comes: at once for somebody who goes at it, and after a while for somebody who only looks around. And when it's beaten, the cellar is a cellar."""

from __future__ import annotations

from collections.abc import Sequence
import json
import re

from sqlmodel import Session, col, select

from dndllm26.db.models import Combatant, Encounter, GameEvent, WorldState
from dndllm26.game.job_list import BY_KEY

PATIENCE = 5  # moves at the place before they come by themselves
_TALKED_ROUND = re.compile(
    r"\((?:Persuasion|Deception|Intimidation|Animal Handling|Stealth|Performance)\)[^\n]*: success",
    re.I,
)
_GOES_AT_IT = re.compile(
    r"\b(?:clear(?:ing)?(?: out)? (?:the|this|that|their|a|out)|attack\w*|fight\w*|kill\w*|slay\w*|exterminat\w*|driv(?:e|ing) (?:the|them|it|him|her|off|out)|smok(?:e|ing) (?:the|them|it|out)|"
    r"hunt(?:ing)? (?:the|them|it|down)|flush\w* out|root\w* out|wip(?:e|ing) out|get(?:ting)? rid of|deal(?:ing)? with (?:the|them|it)|destroy\w*|finish(?:ing)? (?:the|them|it) off|face (?:the|them|it)|"
    r"confront\w*|lure\w*|burn(?:ing)? (?:the|them|it) out)\b",
    re.I,
)
_LETS_BE = re.compile(
    r"\b(?:don['’]t|do not|never|without|instead of|rather than|avoid\w*|leave|sneak\w*|talk\w*|peace\w*|calm\w*|sooth\w*|feed\w*|befriend\w*|go (?:back|home|to))\b",
    re.I,
)


def _taken_at(session: Session, campaign_id: int, title: str) -> GameEvent | None:
    from dndllm26.game.jobs import TAKEN

    rows = session.exec(
        select(GameEvent)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == TAKEN)
        .order_by(col(GameEvent.id).desc())
    ).all()
    return next((one for one in rows if json.loads(one.payload_json).get("title") == title), None)


def _fights_since(session: Session, campaign_id: int, event: GameEvent) -> list[Encounter]:
    return list(
        session.exec(
            select(Encounter).where(
                Encounter.campaign_id == campaign_id, Encounter.created_at >= event.created_at
            )
        ).all()
    )


def _moves_there(session: Session, campaign_id: int, event: GameEvent, spot: str) -> int:
    from dndllm26.game.places import at_the_spot

    scenes = session.exec(
        select(GameEvent.payload_json).where(
            GameEvent.campaign_id == campaign_id, GameEvent.event_type == "choices_updated", col(GameEvent.id) > (event.id or 0)
        )
    ).all()  # fmt: skip
    return sum(
        at_the_spot(spot, str(json.loads(one or "{}").get("location") or "-")) for one in scenes
    )


def _was_won_over(session: Session, campaign_id: int, event: GameEvent) -> bool:
    from dndllm26.db.models import Turn

    rolls = session.exec(
        select(Turn.content).where(
            Turn.campaign_id == campaign_id, Turn.speaker == "Roll", col(Turn.created_at) >= event.created_at
        )
    ).all()  # fmt: skip
    return any(_TALKED_ROUND.search(one) for one in rolls)


def foes_here(session: Session, campaign_id: int) -> tuple[str, int]:
    """What waits at the place where the hero is, and how many moves they've been there; ('', 0) when it's been met already."""
    from dndllm26.game.jobs import open_jobs
    from dndllm26.game.places import at_the_spot

    jobs = [one for one in open_jobs(session, campaign_id) if one.get("foes")]
    if not jobs:
        return "", 0
    state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first()
    here = state.current_location if state else ""
    for job in jobs:
        if not here or not at_the_spot(str(job["spot"]), here):
            continue
        event = _taken_at(session, campaign_id, job["title"])
        if event is None or _fights_since(session, campaign_id, event):
            continue
        moves = _moves_there(session, campaign_id, event, str(job["spot"]))
        if _was_won_over(session, campaign_id, event):
            moves = 0  # somebody has talked to them, or slipped past: then they wait
        return str(job["foes"]), moves
    return "", 0


def goes_at_them(action: str, foes: str) -> bool:
    return bool(foes) and bool(_GOES_AT_IT.search(action)) and not _LETS_BE.search(action)


def foes_line(action: str, waiting: tuple[str, int]) -> str:
    """For the storyteller, when it's time."""
    foes, moves = waiting
    if not foes or not (
        goes_at_them(action, foes) or moves >= PATIENCE and not _LETS_BE.search(action)
    ):
        return ""
    return (
        f"What makes this place dangerous comes now: {foes}. They're here, in plain sight, all of them, and they attack the hero. Say so in plain words, and stop before the "
        "first blow lands. Nothing has been cleared or settled before that, and nobody calls them off."
    )


_MUSTER = re.compile(r"(?:^|fights as )(?P<count>\d+|one|an?) (?P<kind>[a-z' -]+)$", re.I)


def mustered(foes: str) -> tuple[str, int]:
    """“four giant rats”: what they are in the game, and how many. ('', 0) when nobody waits."""
    from dndllm26.game.catalog import ENEMIES
    from dndllm26.game.fate import PLURAL

    found = _MUSTER.search(foes)
    if not found:
        return "", 0
    kind = found["kind"].strip().casefold()
    key = next((one for one in ENEMIES if kind in {one.replace("_", " "), PLURAL.get(one, one).casefold()}), "")  # fmt: skip
    return (key, int(found["count"]) if found["count"].isdigit() else 1) if key else ("", 0)


def whole_muster(
    session: Session, campaign_id: int, keys: Sequence[str], names: Sequence[str]
) -> tuple[Sequence[str], Sequence[str]]:
    """“Three rats come out”, says the story, and the job knew of four: then there are four."""
    key, count = mustered(foes_here(session, campaign_id)[0])
    if not key or not keys or any(one != key for one in keys) or len(keys) == count:
        return keys, names
    return [key] * count, (names if count == 1 else ())


def beaten(session: Session, campaign_id: int) -> str:
    """The title of a job that was only ever about what was there, when that has just been beaten."""
    from dndllm26.game.jobs import been_there, open_jobs

    been = None
    for job in open_jobs(session, campaign_id):
        known = BY_KEY.get(str(job.get("key")))
        if known is None or not known.by_force or not job.get("foes"):
            continue
        event = _taken_at(session, campaign_id, job["title"])
        won = [one for one in _fights_since(session, campaign_id, event) if one.status == "victory"] if event else []  # fmt: skip
        if not won:
            continue
        been = been if been is not None else been_there(session, campaign_id)
        if job["title"] not in been:
            continue
        enemies = session.exec(
            select(Combatant.name).where(
                col(Combatant.encounter_id).in_([one.id for one in won]), Combatant.side == "enemy"
            )
        ).all()
        said = str(job["foes"]).casefold()
        kinds = {re.sub(r"\s*\d+$", "", one).casefold() for one in enemies}
        if any(kind and _kind_in(kind, said) for kind in kinds):
            return str(job["title"])
    return ""


def _kind_in(kind: str, said: str) -> bool:
    from dndllm26.game.fate import PLURAL

    return kind in said or PLURAL.get(kind.replace(" ", "_"), f"{kind}s").casefold() in said


DRAGS = 8  # moves at the place of a job, and it still isn't done


def drags(session: Session, campaign_id: int) -> tuple[str, int]:
    """What has to come about for the job at this place, and how many moves the hero has been at it."""
    from dndllm26.game.jobs import open_jobs
    from dndllm26.game.places import at_the_spot
    from dndllm26.game.wanted import wanted

    state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first()
    here = state.current_location if state else ""
    held = {one.title for one in wanted(session, campaign_id) if one.held}
    for job in open_jobs(session, campaign_id) if here else []:
        if job["title"] in held or not at_the_spot(str(job["spot"]), here):
            continue
        event = _taken_at(session, campaign_id, job["title"])
        if event is not None:
            return str(job["done"]), _moves_there(session, campaign_id, event, str(job["spot"]))
    return "", 0


def opening_line(at_it: tuple[str, int]) -> str:
    """For the storyteller: every fourth move from the eighth on, the way lies open."""
    done, moves = at_it
    if not done or moves < DRAGS or (moves - DRAGS) % 4:
        return ""
    return (
        f"The hero has been at this place for {moves} moves, and the job is done when {done}. In this scene the way to that lies open. Show one definite thing that would bring it about, "
        "right here, and whom or what it takes, so plainly that the hero only has to do it. No new riddle, no new name, and nobody sends them somewhere else."
    )
