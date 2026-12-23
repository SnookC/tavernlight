"""Older events the GM can no longer see are summarised into a chronicle the GM always sees."""

from __future__ import annotations

import asyncio
from datetime import timedelta

from sqlmodel import Session, select

from dndllm26.core.errors import ModelUnavailableError
from dndllm26.db.models import GameEvent, Turn, now_utc
from dndllm26.game.campaigns import build_campaign_context, campaign_detail
from dndllm26.game.chronicle import ChronicleWorker, pending_chunk, write_chronicle
from dndllm26.game.prompts import build_dm_prompt
from tests.game.party import make_party


class Writer:
    utility_model = "helper"

    def __init__(self, fail: bool = False) -> None:
        self.calls: list[str] = []
        self.fail = fail

    async def chat_text(self, _system, user, **_kwargs) -> str:
        self.calls.append(user)
        if self.fail:
            raise ModelUnavailableError("offline")
        return f"Chapter {len(self.calls)}: Ash crossed the marsh and swore to find the bell."


def _play(session: Session, campaign_id: int, count: int, minutes_ago: float = 10) -> None:
    moment = now_utc() - timedelta(minutes=minutes_ago)
    existing = len(session.exec(select(Turn).where(Turn.campaign_id == campaign_id)).all())
    for number in range(existing, existing + count):
        session.add(
            Turn(
                campaign_id=campaign_id,
                speaker="Player" if number % 2 else "DM",
                content=f"Event {number}.",
                created_at=moment,
            )
        )
    session.commit()


def _entries(session: Session, campaign_id: int) -> list[str]:
    import json

    return [
        json.loads(event.payload_json)["text"]
        for event in session.exec(
            select(GameEvent)
            .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == "chronicle_entry")
            .order_by(GameEvent.id)
        ).all()
    ]


def test_nothing_to_chronicle_while_the_gm_still_sees_everything(engine) -> None:
    with Session(engine) as session:
        campaign_id = make_party(session)
        _play(session, campaign_id, 20)
        assert pending_chunk(session, campaign_id) is None


def test_turns_that_fell_out_of_view_are_chronicled_oldest_first(engine) -> None:
    with Session(engine) as session:
        campaign_id = make_party(session)
        _play(session, campaign_id, 40)
        chunk = pending_chunk(session, campaign_id)
        assert chunk is not None
        contents = [turn.content for turn in chunk]
        first = session.exec(
            select(Turn).where(Turn.campaign_id == campaign_id).order_by(Turn.id)
        ).first()
        assert first is not None and contents[0] == first.content
        assert "Event 39." not in contents  # still in the GM's window
        writer = Writer()
        assert asyncio.run(write_chronicle(session, writer, campaign_id)) is True
        assert _entries(session, campaign_id) == [
            "Chapter 1: Ash crossed the marsh and swore to find the bell."
        ]
        assert pending_chunk(session, campaign_id) is None


def test_a_long_backlog_is_written_in_chunks(engine) -> None:
    with Session(engine) as session:
        campaign_id = make_party(session)
        _play(session, campaign_id, 130)
        writer = Writer()
        while asyncio.run(write_chronicle(session, writer, campaign_id)):
            pass
        assert len(_entries(session, campaign_id)) == 3
        assert all("Event 129." not in call for call in writer.calls)


def test_when_the_model_is_down_nothing_is_stored(engine) -> None:
    with Session(engine) as session:
        campaign_id = make_party(session)
        _play(session, campaign_id, 40)
        assert asyncio.run(write_chronicle(session, Writer(fail=True), campaign_id)) is False
        assert _entries(session, campaign_id) == []


def test_the_gm_and_the_journal_see_the_story_so_far(engine) -> None:
    with Session(engine) as session:
        campaign_id = make_party(session)
        _play(session, campaign_id, 40)
        asyncio.run(write_chronicle(session, Writer(), campaign_id))
        context = build_campaign_context(session, campaign_id, turn_limit=14)
        _system, story = build_dm_prompt(context, "Onward.", [])
        assert "Story so far (older events, oldest first):" in story
        assert "Ash crossed the marsh and swore to find the bell." in story
        detail = campaign_detail(session, campaign_id, turn_limit=20)
        assert detail["chronicle"] == [
            "Chapter 1: Ash crossed the marsh and swore to find the bell."
        ]


def test_the_worker_waits_until_the_table_is_quiet(engine, settings) -> None:
    with Session(engine) as session:
        campaign_id = make_party(session)
        _play(session, campaign_id, 40, minutes_ago=0)
    writer = Writer()
    worker = ChronicleWorker(engine, writer)  # type: ignore[arg-type]
    assert asyncio.run(worker.run_once()) is False
    with Session(engine) as session:
        for turn in session.exec(select(Turn).where(Turn.campaign_id == campaign_id)).all():
            turn.created_at = now_utc() - timedelta(minutes=5)
            session.add(turn)
        session.commit()
    assert asyncio.run(worker.run_once()) is True


def test_the_worker_never_competes_with_a_game_being_played(engine) -> None:
    with Session(engine) as session:
        old = make_party(session)
        _play(session, old, 40, minutes_ago=30)
        busy = make_party(session)
        _play(session, busy, 2, minutes_ago=0)
    worker = ChronicleWorker(engine, Writer())  # type: ignore[arg-type]
    assert asyncio.run(worker.run_once()) is False


def test_an_entry_that_only_repeats_the_one_before_is_not_shown_twice(engine) -> None:
    from dndllm26.game.campaigns import add_event
    from dndllm26.game.chronicle import chronicle_entries
    from tests.game.party import make_party

    with Session(engine) as session:
        cid = make_party(session)
        for text in ("You reach the gate.", "You reach the gate.", "Mara lets you in."):
            add_event(session, cid, "chronicle_entry", {"text": text})
        session.commit()
        assert chronicle_entries(session, cid) == ["You reach the gate.", "Mara lets you in."]
