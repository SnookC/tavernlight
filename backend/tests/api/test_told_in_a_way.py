"""What came out of the rehearsals, in the player's own game."""

from __future__ import annotations

import re

from fastapi.testclient import TestClient
from sqlmodel import Session

from dndllm26.db.models import Campaign, CampaignOpening, Character, WorldState
from dndllm26.main import create_app
from dndllm26.rehearsal.lessons import Lesson


def test_the_players_own_game_tells_that_way_too(settings) -> None:
    takes = [
        "The ferryman spits into the river. “I need a boat,” you say, and hold out a coin. He takes it.",
        " “Two coppers,” he says, “and you hold the rope.” A goat bleats at him from the bow.",
    ]
    asked = []

    async def told(_system, _prompt, *, warmth=1.0, so_far="", **_more):
        asked.append((warmth, so_far))
        for piece in re.findall(
            r"\s?\S+", takes[len(asked) - 1] if len(asked) <= 2 else "He waits for you."
        ):
            yield piece

    with TestClient(create_app(settings)) as client:
        resources = client.app.state.resources
        resources.models.stream_dm = told
        model = resources.models.chat_model
        resources.lessons.keep(
            Lesson("way", "It looks.", model, change={"watch": True}, proved=True)
        )
        resources.lessons.keep(
            Lesson("way", "It's calm.", model, change={"warmth": 0.8}, proved=True)
        )
        with Session(resources.engine) as session:
            tale = Campaign(title="Rain", setting="A harbor.", tone="wet")
            session.add(tale)
            session.commit()
            campaign = tale.id
            session.add(Character(campaign_id=campaign, name="Mira", role="protagonist", ancestry="Human", character_class="Rogue", max_hp=9, current_hp=9))  # fmt: skip
            session.add(WorldState(campaign_id=campaign, current_location="The pier"))
            session.add(CampaignOpening(campaign_id=campaign, status="complete"))
            session.commit()
        reply = client.post(f"/api/campaigns/{campaign}/actions/stream", json={"content": "I walk to the pier."}, headers={"Idempotency-Key": "walk-to-the-pier"})  # fmt: skip
        assert asked[:2] == [(0.8, ""), (0.8, "The ferryman spits into the river.")], reply.text[
            :1500
        ]
        assert "I need a boat" not in reply.text, "nobody has seen it"
        assert "Two coppers" in reply.text
