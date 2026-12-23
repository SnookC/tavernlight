"""Listen for rumours: three leads the hero could chase, heard where they stand."""

from __future__ import annotations

import asyncio

import pytest
from sqlmodel import Session

from dndllm26.core.errors import ConflictError
from dndllm26.game.campaigns import build_campaign_context
from dndllm26.game.rumours import current_rumours, hear_rumours, rumour_prompt
from dndllm26.game.table_rules import set_avoided_topics
from tests.game.party import make_party


class Teller:
    chat_model = "gm"

    def __init__(self, text: str) -> None:
        self.text = text
        self.prompts: list[str] = []

    async def chat_text(self, _system, user, **_kwargs) -> str:
        self.prompts.append(user)
        return self.text


LEADS = """1. A miller in Hollowford pays silver for anyone who'll clear the rats from his cellar.
- Smugglers have been seen using the old lighthouse after dark.
* The temple's bell went silent three nights ago and the priests won't say why.
A fourth rumour that should be dropped."""


def test_three_leads_are_kept_cleaned_and_remembered(engine) -> None:
    with Session(engine) as session:
        cid = make_party(session)
        teller = Teller(LEADS)
        leads = asyncio.run(hear_rumours(session, teller, cid))
        assert leads == [
            "A miller in Hollowford pays silver for anyone who'll clear the rats from his cellar.",
            "Smugglers have been seen using the old lighthouse after dark.",
            "The temple's bell went silent three nights ago and the priests won't say why.",
        ]
        assert current_rumours(session, cid) == leads
        context = build_campaign_context(session, cid, turn_limit=6)
    assert "Smugglers" in " ".join(context.world.rumours)


def test_leads_touching_avoided_topics_are_left_out(engine) -> None:
    with Session(engine) as session:
        cid = make_party(session)
        set_avoided_topics(session, cid, "spiders, rats")
        teller = Teller(LEADS)
        leads = asyncio.run(hear_rumours(session, teller, cid))
        assert all("rats" not in lead for lead in leads) and len(leads) == 3
        assert "spiders, rats" in teller.prompts[0]


def test_the_prompt_knows_where_the_hero_is_and_what_they_want(engine) -> None:
    from dndllm26.game.table_rules import set_hero_goal

    with Session(engine) as session:
        cid = make_party(session)
        set_hero_goal(session, cid, "Find my missing brother")
        prompt = rumour_prompt(build_campaign_context(session, cid, turn_limit=6))
    assert "Find my missing brother" in prompt and "three" in prompt


def test_no_rumours_mid_fight(engine) -> None:
    from dndllm26.game.combat import start_encounter

    with Session(engine) as session:
        cid = make_party(session)
        start_encounter(session, cid, ["bandit"])
        with pytest.raises(ConflictError):
            asyncio.run(hear_rumours(session, Teller(LEADS), cid))


def test_rumours_route_and_detail(settings) -> None:
    from fastapi.testclient import TestClient

    from dndllm26.main import create_app

    with TestClient(create_app(settings)) as client:
        client.app.state.resources.models = Teller(LEADS)  # no real model server needed
        with Session(client.app.state.resources.engine) as session:
            cid = make_party(session)
        heard = client.post(f"/api/campaigns/{cid}/rumours")
        detail = client.get(f"/api/campaigns/{cid}").json()
    assert heard.status_code == 200, heard.text
    assert detail["rumours"] == heard.json()["rumours"]
