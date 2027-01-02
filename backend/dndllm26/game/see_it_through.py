"""The baron had hired somebody to sit beside him at dinner, and for eighteen moves there was no dinner. A reminder to the storyteller changed nothing.
So the player gets a button that ends it, and when it's pressed it's over, in one scene."""

from __future__ import annotations

from collections.abc import Sequence
import json
import re

from sqlmodel import Session, select

from dndllm26.db.models import WorldState

_TO_THE_END = re.compile(r"^\W*(?:i )?see [“\"'](?P<title>[^”\"]+)[”\"'] through to (?:its|the) end\b", re.I)  # fmt: skip
TIME_FOR_IT = "time for the end"  # in what the storyteller knows of the job (jobs.py)


def _idea(title: str) -> str:
    return f"See “{title}” through to its end."


def _due(session: Session, campaign_id: int) -> dict[str, object] | None:
    """The job that the hero has been at for long enough."""
    from dndllm26.game.combat import active_encounter
    from dndllm26.game.jobs import open_jobs, time_to_end

    if active_encounter(session, campaign_id):
        return None
    return next(
        (one for one in open_jobs(session, campaign_id) if time_to_end(session, campaign_id, one)),
        None,
    )


def offer(session: Session, campaign_id: int) -> None:
    """After a scene: one of the ideas is to bring it to an end. No commit."""
    from dndllm26.game.what_waits import foes_here

    job = _due(session, campaign_id)
    state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first()
    if job is None or state is None:
        return
    foes = foes_here(session, campaign_id)[0]
    # Whatever has to be fought is fought: that isn't skipped with a button.
    idea = f"Attack the {re.sub(r'^(?:[0-9]+|an?|one|the) ', '', foes)}!" if foes else _idea(str(job["title"]))  # fmt: skip
    ideas = [one for one in json.loads(state.choices_json or "[]") if one != idea]
    state.choices_json = json.dumps([idea, *ideas][:3], ensure_ascii=False)
    session.add(state)


def _meant(action: str) -> str:
    found = _TO_THE_END.match(action.strip())
    return found["title"].casefold() if found else ""


def ends_it(action: str, jobs: Sequence[str]) -> str:
    """For the storyteller, when the player has pressed it: '' when it isn't time yet."""
    title = _meant(action)
    job = next((one for one in jobs if title and one.casefold().startswith(f"{title}:")), "")
    if not job or TIME_FOR_IT not in job:
        return ""
    done = re.search(r"pays the hero [\d,]+ gp when (?P<done>.+?)\. Where:", job)
    return (
        f"The player wants this finished, and in this very scene it comes to its end: {done['done'] if done else 'the job is done'}. What was being waited for happens now, from the first sentence on: the "
        "meal is served, the hour strikes, the thing is found, the door opens. Tell it in order, with the one moment in which it could have gone wrong and how the hero's own trade carried it, and let the "
        "last sentence show that it's done. Don't put it off, don't send the hero anywhere else, and bring in nobody and nothing new."
    )


def ended(session: Session, campaign_id: int, action: str) -> str:
    """The title of the job that this move has brought to its end."""
    title = _meant(action)
    job = _due(session, campaign_id) if title else None
    return str(job["title"]) if job and str(job["title"]).casefold() == title else ""
