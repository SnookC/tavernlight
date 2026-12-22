"""The player's own notes: saved per campaign, never shown to the GM."""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlmodel import Session

from dndllm26.game.campaigns import build_campaign_context, campaign_detail
from dndllm26.game.prompts import build_dm_prompt
from dndllm26.game.table_rules import player_notes, set_player_notes
from tests.game.party import make_party


def test_notes_are_kept_but_the_gm_never_sees_them(engine) -> None:
    with Session(engine) as session:
        campaign_id = make_party(session)
        set_player_notes(session, campaign_id, "The barkeep lied about the cellar key.")
        assert player_notes(session, campaign_id) == "The barkeep lied about the cellar key."
        assert campaign_detail(session, campaign_id, turn_limit=10)["notes"] == (
            "The barkeep lied about the cellar key."
        )
        context = build_campaign_context(session, campaign_id, turn_limit=10)
        system, story = build_dm_prompt(context, "I go to the cellar.", [])
        assert "barkeep lied" not in system + story


def test_the_api_saves_notes_and_limits_their_size(settings) -> None:
    from dndllm26.main import create_app

    with TestClient(create_app(settings)) as client:
        hero = client.get("/api/heroes").json()[0]
        campaign = client.post(
            "/api/campaigns",
            json={
                "title": "Notes",
                "setting": "A town.",
                "tone": "classic",
                "protagonist_id": hero["id"],
                "companion_ids": [],
                "lore_document_ids": [],
            },
        ).json()
        ok = client.patch(
            f"/api/campaigns/{campaign['id']}/notes", json={"text": "Line one\nLine two"}
        )
        assert ok.status_code == 200 and ok.json() == {"notes": "Line one\nLine two"}
        assert (
            client.patch(
                f"/api/campaigns/{campaign['id']}/notes", json={"text": "x" * 10_001}
            ).status_code
            == 422
        )
