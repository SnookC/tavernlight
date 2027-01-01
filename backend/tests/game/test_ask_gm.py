"""Ask the GM: an out-of-character question answered at the table, outside the story."""

from __future__ import annotations

import asyncio

import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ModelUnavailableError, ValidationError
from dndllm26.db.models import GameEvent, Turn
from dndllm26.game.ask_gm import ask_gm, ask_prompt
from dndllm26.game.campaigns import build_campaign_context
from tests.game.party import make_party


class Gm:
    chat_model = "story"
    utility_model = "helper"

    def __init__(self, fail: bool = False) -> None:
        self.calls: list[tuple[str, str, dict]] = []
        self.fail = fail

    async def chat_text(self, system, user, **kwargs) -> str:
        self.calls.append((system, user, kwargs))
        if self.fail:
            raise ModelUnavailableError("offline")
        return "  Your hero would know the watch patrols at dusk.  "


def test_the_question_is_answered_with_the_story_model_and_leaves_no_trace(engine) -> None:
    with Session(engine) as session:
        cid = make_party(session)
        turns_before = len(session.exec(select(Turn).where(Turn.campaign_id == cid)).all())
        gm = Gm()
        answer = asyncio.run(ask_gm(session, gm, cid, "When does the watch patrol?"))
        assert answer == "Your hero would know the watch patrols at dusk."
        system, user, kwargs = gm.calls[0]
        assert kwargs["model"] == "story"
        assert "out of character" in system.casefold()
        assert "When does the watch patrol?" in user
        assert len(session.exec(select(Turn).where(Turn.campaign_id == cid)).all()) == turns_before
        assert session.exec(select(GameEvent).where(GameEvent.event_type == "table_talk")).first()


def test_the_prompt_carries_the_table_state_but_not_the_secrets(engine) -> None:
    with Session(engine) as session:
        cid = make_party(session)
        context = build_campaign_context(session, cid, turn_limit=10)
        prompt = ask_prompt(context, "What do I know?")
    assert "Party:" in prompt and "Where:" in prompt
    assert "Secrets" not in prompt


def test_empty_questions_and_model_trouble(engine) -> None:
    with Session(engine) as session:
        cid = make_party(session)
        with pytest.raises(ValidationError):
            asyncio.run(ask_gm(session, Gm(), cid, "   "))
        with pytest.raises(ModelUnavailableError):
            asyncio.run(ask_gm(session, Gm(fail=True), cid, "Hello?"))


def test_recent_table_talk_is_kept_for_the_journal(engine) -> None:
    from dndllm26.game.ask_gm import table_talk

    with Session(engine) as session:
        cid = make_party(session)
        for number in range(7):
            asyncio.run(ask_gm(session, Gm(), cid, f"Question {number}?"))
        talk = table_talk(session, cid)
    assert [entry["question"] for entry in talk] == [f"Question {n}?" for n in range(2, 7)]
    assert talk[-1]["answer"].startswith("Your hero")


def test_ask_route(settings) -> None:
    from fastapi.testclient import TestClient

    from dndllm26.main import create_app

    with TestClient(create_app(settings)) as client:
        resources = client.app.state.resources
        with Session(resources.engine) as session:
            cid = make_party(session)

        async def answer(_system, _user, **_kwargs):
            return "Dusk, mostly."

        resources.models.chat_text = answer  # type: ignore[method-assign]
        response = client.post(f"/api/campaigns/{cid}/ask", json={"question": "When?"})
        detail = client.get(f"/api/campaigns/{cid}").json()
    assert response.status_code == 200
    assert response.json() == {"answer": "Dusk, mostly."}
    assert detail["table_talk"] == [{"question": "When?", "answer": "Dusk, mostly.", "rules": []}]


def test_table_talk_can_be_cleared(engine) -> None:
    from dndllm26.game.ask_gm import clear_table_talk, table_talk

    with Session(engine) as session:
        cid = make_party(session)
        asyncio.run(ask_gm(session, Gm(), cid, "Question?"))
        clear_table_talk(session, cid)
        assert table_talk(session, cid) == []
        asyncio.run(ask_gm(session, Gm(), cid, "Another?"))
        assert [entry["question"] for entry in table_talk(session, cid)] == ["Another?"]
