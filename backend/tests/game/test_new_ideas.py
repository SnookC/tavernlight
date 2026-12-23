"""New ideas: when the suggested actions don't fit, the player can ask for a fresh set. The GM
proposes new ones from the latest scene; anything already suggested or done is skipped, and the
scene itself fills any gap. The story doesn't move."""

from __future__ import annotations

import asyncio
import json

import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError
from dndllm26.db.models import Turn, WorldState
from dndllm26.game.combat import start_encounter
from dndllm26.game.suggestions import new_suggestions
from tests.game.party import make_party

SCENE = (
    "The guards pass without noticing you. The passage ahead offers a moment's respite, a "
    "flickering light inviting you deeper into the stone labyrinth."
)


class Ideas:
    utility_model = "test"
    chat_model = "test"

    def __init__(self, choices: list[str] | None = None, fail: bool = False) -> None:
        self.choices = choices or []
        self.fail = fail
        self.prompt = ""

    async def chat_structured(self, _system, user, schema, **_kwargs):
        from dndllm26.core.errors import ModelResponseError

        self.prompt = user
        if self.fail:
            raise ModelResponseError("bad")
        return schema(choices=self.choices)


def _scene(session: Session) -> int:
    cid = make_party(session)
    session.add(Turn(campaign_id=cid, speaker="DM", content=SCENE))
    state = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).first()
    state.choices_json = json.dumps(
        ["Ask someone nearby what they know.", "Change your approach entirely."]
    )
    session.add(state)
    session.commit()
    return cid


def test_fresh_ideas_replace_the_ones_on_screen(engine) -> None:
    with Session(engine) as session:
        cid = _scene(session)
        model = Ideas(
            [
                "Follow the light deeper in.",
                "Mark the wall so you can find your way back.",
                "Ask someone nearby what they know.",
            ]
        )
        choices = asyncio.run(new_suggestions(session, model, cid))
        assert choices[:2] == [
            "Follow the light deeper in.",
            "Mark the wall so you can find your way back.",
        ]
        assert "Ask someone nearby what they know." not in choices
        assert SCENE[:40] in model.prompt
        state = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).one()
        assert json.loads(state.choices_json) == choices


def test_a_failed_model_still_gives_ideas_from_the_scene(engine) -> None:
    with Session(engine) as session:
        cid = _scene(session)
        choices = asyncio.run(new_suggestions(session, Ideas(fail=True), cid))
        assert len(choices) >= 2
        assert any("passage" in c or "light" in c for c in choices), choices


def test_not_in_the_middle_of_a_fight(engine) -> None:
    with Session(engine) as session:
        cid = _scene(session)
        start_encounter(session, cid, ["bandit"])
        with pytest.raises(ConflictError):
            asyncio.run(new_suggestions(session, Ideas(["x y z"]), cid))


def test_the_route_returns_and_shows_the_new_ideas(settings) -> None:
    from fastapi.testclient import TestClient

    from dndllm26.main import create_app

    with TestClient(create_app(settings)) as client:
        client.app.state.resources.models = Ideas(
            [
                "Follow the light deeper in.",
                "Mark the wall as you go.",
                "Listen at the dark doorway.",
            ]
        )
        with Session(client.app.state.resources.engine) as session:
            cid = _scene(session)
        reply = client.post(f"/api/campaigns/{cid}/suggestions")
        detail = client.get(f"/api/campaigns/{cid}").json()
    assert reply.status_code == 200, reply.text
    assert reply.json()["choices"][0] == "Follow the light deeper in."
    assert detail["choices"] == reply.json()["choices"]
