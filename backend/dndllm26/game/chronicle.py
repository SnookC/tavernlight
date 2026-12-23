"""The chronicle: turns the GM can no longer see are summarised into short 'story so far' entries.

Entries are written in the background only while the table is quiet, so they never slow a turn,
and kept as game events. The GM sees the latest ones every turn; the Journal shows them all.
"""

from __future__ import annotations

import asyncio
import json
import logging
from datetime import datetime, timedelta, timezone
from typing import TYPE_CHECKING

from sqlalchemy.engine import Engine
from sqlmodel import Session, select

from dndllm26.core.errors import AppError
from dndllm26.db.models import Campaign, GameEvent, Turn, now_utc
from dndllm26.game.campaigns import add_event

if TYPE_CHECKING:
    from dndllm26.llm.client import ModelService

logger = logging.getLogger(__name__)

GM_WINDOW = 14  # turns the GM still sees directly
CHUNK_MIN = 16
CHUNK_MAX = 40
GM_ENTRIES = 8
QUIET = timedelta(seconds=60)
CHRONICLE_SYSTEM = (
    "You keep the chronicle of a tabletop campaign for its game master. Output only the entry."
)


def _covered_upto(session: Session, campaign_id: int) -> int:
    payloads = session.exec(
        select(GameEvent.payload_json).where(
            GameEvent.campaign_id == campaign_id, GameEvent.event_type == "chronicle_entry"
        )
    ).all()
    return max((int(json.loads(p).get("upto_turn_id", 0)) for p in payloads), default=0)


def pending_chunk(session: Session, campaign_id: int) -> list[Turn] | None:
    """The oldest unchronicled turns that have fallen out of the GM's view, if enough have."""
    turns = list(
        session.exec(
            select(Turn).where(Turn.campaign_id == campaign_id).order_by(Turn.id)  # type: ignore[arg-type]
        ).all()
    )
    if len(turns) <= GM_WINDOW:
        return None
    covered = _covered_upto(session, campaign_id)
    eligible = [turn for turn in turns[:-GM_WINDOW] if (turn.id or 0) > covered]
    return eligible[:CHUNK_MAX] if len(eligible) >= CHUNK_MIN else None


def _prompt(turns: list[Turn], earlier: list[str]) -> str:
    story = "\n".join(f"{turn.speaker}: {' '.join(turn.content.split())[:500]}" for turn in turns)
    before = "\n".join(f"- {entry}" for entry in earlier[-2:]) or "- (this is the first entry)"
    return f"""Earlier chronicle entries:
{before}

Events to add:
{story}

Write the next chronicle entry: 2 to 4 sentences, past tense, naming people and places. Keep what
matters later: where the party went, who they met and how it left things, what they gained or lost,
promises, debts, enemies and open mysteries. No dice, numbers or game mechanics."""


def chronicle_entries(session: Session, campaign_id: int) -> list[str]:
    entries: list[str] = []
    for payload in session.exec(
        select(GameEvent.payload_json)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == "chronicle_entry")
        .order_by(GameEvent.id)  # type: ignore[arg-type]
    ).all():
        text = str(json.loads(payload).get("text", ""))
        if text and (not entries or entries[-1].casefold() != text.casefold()):
            entries.append(text)  # a model that repeats itself shouldn't fill the story twice
    return entries


async def write_chronicle(session: Session, models: ModelService, campaign_id: int) -> bool:
    """Write one entry if one is due. True when an entry was written."""
    chunk = pending_chunk(session, campaign_id)
    if chunk is None:
        return False
    try:
        text = await models.chat_text(
            CHRONICLE_SYSTEM,
            _prompt(chunk, chronicle_entries(session, campaign_id)),
            temperature=0.3,
            num_predict=320,
        )
    except AppError as error:
        logger.info("Chronicle entry skipped for now: %s", error)
        return False
    text = " ".join(text.split())[:900]
    if not text:
        return False
    add_event(
        session,
        campaign_id,
        "chronicle_entry",
        {"text": text, "from_turn_id": chunk[0].id, "upto_turn_id": chunk[-1].id},
    )
    session.commit()
    return True


def _aware(moment: datetime) -> datetime:
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


class ChronicleWorker:
    """Writes due chronicle entries for campaigns nobody is playing right now."""

    def __init__(self, engine: Engine, models: ModelService, *, poll_seconds: float = 30.0) -> None:
        self._engine = engine
        self._models = models
        self._poll_seconds = poll_seconds
        self._task: asyncio.Task[None] | None = None

    async def start(self) -> None:
        if self._task is None:
            self._task = asyncio.create_task(self._run(), name="tavernlight-chronicle")

    async def stop(self) -> None:
        if self._task is None:
            return
        self._task.cancel()
        try:
            await self._task
        except asyncio.CancelledError:
            pass
        finally:
            self._task = None

    async def _run(self) -> None:
        while True:
            try:
                worked = await self.run_once()
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("Chronicle step failed")
                worked = False
            await asyncio.sleep(1 if worked else self._poll_seconds)

    async def run_once(self) -> bool:
        with Session(self._engine) as session:
            latest = session.exec(
                select(Turn.created_at).order_by(Turn.id.desc())  # type: ignore[union-attr]
            ).first()
            if latest is not None and now_utc() - _aware(latest) < QUIET:
                return False  # someone is playing: never compete with the GM
            for campaign_id in session.exec(select(Campaign.id)).all():
                last = session.exec(
                    select(Turn.created_at)
                    .where(Turn.campaign_id == campaign_id)
                    .order_by(Turn.id.desc())  # type: ignore[union-attr]
                ).first()
                if last is None or now_utc() - _aware(last) < QUIET:
                    continue
                if await write_chronicle(session, self._models, campaign_id or 0):
                    return True
        return False
