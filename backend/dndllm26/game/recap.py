"""'Previously on...' recaps: when the player comes back after a break, summarise the last session.

A session is the run of turns after the last break of two hours or more. The recap is written once
per session by the helper model and kept as a game event, so reopening the game does not rewrite it.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Sequence
from datetime import datetime, timedelta, timezone
from difflib import SequenceMatcher
from typing import TYPE_CHECKING

from sqlmodel import Session, select

from dndllm26.core.errors import AppError
from dndllm26.db.models import GameEvent, Turn, now_utc
from dndllm26.game.campaigns import add_event

if TYPE_CHECKING:
    from dndllm26.llm.client import ModelService

logger = logging.getLogger(__name__)

SESSION_GAP = timedelta(hours=2)
MIN_PLAYER_TURNS = 3
RECAP_SYSTEM = (
    "You write the short 'Previously on...' recap a game master reads at the start of a tabletop "
    "session. Output only the recap text."
)


def _aware(moment: datetime) -> datetime:
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


def last_session(turns: Sequence[Turn]) -> list[Turn]:
    """The turns after the most recent break of SESSION_GAP or more, oldest first."""
    ordered = sorted(turns, key=lambda turn: turn.id or 0)
    start = 0
    for index in range(len(ordered) - 1, 0, -1):
        if _aware(ordered[index].created_at) - _aware(ordered[index - 1].created_at) >= SESSION_GAP:
            start = index
            break
    return ordered[start:]


def _prompt(turns: Sequence[Turn]) -> str:
    lines: list[str] = []
    used = 0
    for turn in reversed(turns):
        line = f"{turn.speaker}: {' '.join(turn.content.split())[:600]}"
        if used + len(line) > 8000:
            break
        lines.append(line)
        used += len(line)
    story = "\n".join(reversed(lines))
    return f"""Last session:
{story}

Write a recap of 3 to 5 sentences in the second person ("you"), past tense, starting with
"Previously,". Cover what the hero did, who they met, and how things stand now, ending on the
unresolved situation. Do not mention dice, numbers, game mechanics or anything that did not happen."""


def _repeats_scene(text: str, block: Sequence[Turn]) -> bool:
    """True when the 'recap' is just the last scene again, which is already on screen."""
    scene = next((turn.content for turn in reversed(block) if turn.speaker == "DM"), "")
    simple = lambda value: " ".join(value.casefold().split()).strip(' ."')  # noqa: E731
    recap, last = simple(text), simple(scene)
    if not recap or not last:
        return False
    if recap in last:
        return True
    return SequenceMatcher(None, recap, last).ratio() > 0.8


async def recap_for(
    session: Session, models: ModelService, campaign_id: int, *, now: datetime | None = None
) -> str | None:
    """The recap for the last session, or None while still playing or when there is nothing to say."""
    turns = list(
        reversed(
            session.exec(
                select(Turn)
                .where(Turn.campaign_id == campaign_id)
                .order_by(Turn.id.desc())  # type: ignore[union-attr]
                .limit(400)
            ).all()
        )
    )
    if not turns:
        return None
    current = _aware(now or now_utc())
    ends = [
        _aware(event.created_at)
        for event in session.exec(
            select(GameEvent).where(
                GameEvent.campaign_id == campaign_id, GameEvent.event_type == "session_end"
            )
        ).all()
    ]
    called_it_a_night = bool(ends) and max(ends) >= _aware(turns[-1].created_at)
    if current - _aware(turns[-1].created_at) < SESSION_GAP and not called_it_a_night:
        return None
    block = last_session(turns)
    earlier_ends = [moment for moment in ends if moment < _aware(block[-1].created_at)]
    if earlier_ends:
        block = [turn for turn in block if _aware(turn.created_at) > max(earlier_ends)] or block
    if sum(turn.speaker == "Player" for turn in block) < MIN_PLAYER_TURNS:
        return None
    last_id = block[-1].id
    for event in session.exec(
        select(GameEvent)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == "session_recap")
        .order_by(GameEvent.id.desc())  # type: ignore[union-attr]
    ).all():
        payload = json.loads(event.payload_json or "{}")
        if payload.get("last_turn_id") == last_id:
            kept = str(payload.get("text") or "")
            return None if not kept or _repeats_scene(kept, block) else kept
    try:
        text = await models.chat_text(
            RECAP_SYSTEM, _prompt(block), temperature=0.3, num_predict=260
        )
    except AppError as exc:
        logger.warning("Session recap skipped: %s", exc)
        return None
    text = " ".join(text.split()).strip().strip('"').strip()
    if text and _repeats_scene(text, block):
        text = ""  # kept empty so the model isn't asked again on every open
    if not text:
        add_event(session, campaign_id, "session_recap", {"last_turn_id": last_id, "text": ""})
        session.commit()
        return None
    add_event(session, campaign_id, "session_recap", {"last_turn_id": last_id, "text": text[:1500]})
    session.commit()
    return text[:1500]
