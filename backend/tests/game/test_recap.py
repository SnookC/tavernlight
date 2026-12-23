"""Coming back after a break: a short 'Previously on...' recap of the last session."""

from __future__ import annotations

import asyncio
from datetime import timedelta

from fastapi.testclient import TestClient
from sqlmodel import Session, select

from dndllm26.core.errors import ModelUnavailableError
from dndllm26.db.models import GameEvent, Turn, now_utc
from dndllm26.game.recap import last_session, recap_for
from tests.game.party import make_party


def _turns(session: Session, campaign_id: int, lines: list[tuple[str, str, float]]) -> None:
    now = now_utc()
    for speaker, content, hours_ago in lines:
        session.add(
            Turn(
                campaign_id=campaign_id,
                speaker=speaker,
                content=content,
                created_at=now - timedelta(hours=hours_ago),
            )
        )
    session.commit()


OLD_SESSION = [
    ("Player", "Sneak into the old mill.", 30.0),
    ("DM", "Dust and moonlight.", 29.9),
]
LAST_SESSION = [
    ("Player", "Confront the merchant.", 5.0),
    ("DM", "She tells you of a guarded vault near the archives.", 4.9),
    ("Player", "Confront the guard about the vault.", 4.8),
    ("DM", "He warns you it needs stealth.", 4.7),
    ("Player", "Stealthily approach the vault.", 4.6),
    ("DM", "The guard spots you and sounds the alarm.", 4.5),
    ("Player", "Blend into the crowd.", 4.4),
    ("DM", "You slip into the crowd as torches converge.", 4.3),
]


class Writer:
    utility_model = "helper"

    def __init__(self, fail: bool = False) -> None:
        self.calls: list[str] = []
        self.fail = fail

    async def chat_text(self, _system, user, **_kwargs) -> str:
        self.calls.append(user)
        if self.fail:
            raise ModelUnavailableError("offline")
        return "Previously, you pressed a merchant about a hidden vault and fled the guards into the crowd."


def test_the_last_session_is_the_turns_after_the_last_long_break(engine) -> None:
    with Session(engine) as session:
        campaign_id = make_party(session)
        _turns(session, campaign_id, OLD_SESSION + LAST_SESSION)
        turns = session.exec(
            select(Turn).where(Turn.campaign_id == campaign_id).order_by(Turn.id)
        ).all()
    assert [turn.content for turn in last_session(turns)] == [
        content for _s, content, _h in LAST_SESSION
    ]


def test_a_recap_is_written_after_a_break_and_kept(engine) -> None:
    with Session(engine) as session:
        campaign_id = make_party(session)
        _turns(session, campaign_id, OLD_SESSION + LAST_SESSION)
        writer = Writer()
        first = asyncio.run(recap_for(session, writer, campaign_id))
        second = asyncio.run(recap_for(session, writer, campaign_id))
        stored = session.exec(
            select(GameEvent).where(GameEvent.event_type == "session_recap")
        ).all()
    assert first == second and "hidden vault" in first
    assert len(writer.calls) == 1 and len(stored) == 1
    assert (
        "Blend into the crowd" in writer.calls[0]
        and "Sneak into the old mill" not in writer.calls[0]
    )


def test_no_recap_while_still_playing_or_for_a_tiny_session(engine) -> None:
    with Session(engine) as session:
        recent = make_party(session)
        _turns(session, recent, [(s, c, h - 4.0) for s, c, h in LAST_SESSION])
        tiny = make_party(session)
        _turns(session, tiny, LAST_SESSION[:2])
        writer = Writer()
        assert asyncio.run(recap_for(session, writer, recent)) is None
        assert asyncio.run(recap_for(session, writer, tiny)) is None
        assert writer.calls == []


def test_model_trouble_means_no_recap_rather_than_an_error(engine) -> None:
    with Session(engine) as session:
        campaign_id = make_party(session)
        _turns(session, campaign_id, LAST_SESSION)
        assert asyncio.run(recap_for(session, Writer(fail=True), campaign_id)) is None


def test_recap_route(settings) -> None:
    with TestClient(create_app_for(settings)) as client:
        resources = client.app.state.resources
        with Session(resources.engine) as session:
            campaign_id = make_party(session)
            _turns(session, campaign_id, LAST_SESSION)

        async def write(_system, _user, **_kwargs):
            return "Previously, you fled into the crowd."

        resources.models.chat_text = write  # type: ignore[method-assign]
        response = client.post(f"/api/campaigns/{campaign_id}/recap")
    assert response.status_code == 200
    assert response.json() == {"recap": "Previously, you fled into the crowd."}


def create_app_for(settings):
    from dndllm26.main import create_app

    return create_app(settings)


class Parrot(Writer):
    async def chat_text(self, _system, user, **_kwargs) -> str:
        self.calls.append(user)
        return "You slip into the crowd as torches converge."


def test_a_recap_that_only_repeats_the_scene_on_screen_is_dropped(engine) -> None:
    with Session(engine) as session:
        campaign_id = make_party(session)
        _turns(session, campaign_id, OLD_SESSION + LAST_SESSION)
        parrot = Parrot()
        first = asyncio.run(recap_for(session, parrot, campaign_id))
        second = asyncio.run(recap_for(session, parrot, campaign_id))
    assert first is None and second is None
    assert len(parrot.calls) == 1  # not asked again on every open


def test_an_old_stored_parrot_recap_is_not_shown(engine) -> None:
    from dndllm26.game.campaigns import add_event

    with Session(engine) as session:
        campaign_id = make_party(session)
        _turns(session, campaign_id, OLD_SESSION + LAST_SESSION)
        last_id = session.exec(select(Turn.id).order_by(Turn.id.desc())).first()
        add_event(session, campaign_id, "session_recap",
                  {"last_turn_id": last_id, "text": "You slip into the crowd as torches converge."})  # fmt: skip
        session.commit()
        assert asyncio.run(recap_for(session, Writer(), campaign_id)) is None
