from __future__ import annotations

from fastapi.testclient import TestClient
from sqlmodel import Session

from dndllm26.main import create_app
from dndllm26.game.history import record_fallen
from tests.game.party import protagonist


def _hero(client: TestClient, name: str) -> int:
    response = client.post(
        "/api/heroes", json={"name": name, "ancestry": "Human", "character_class": "Fighter"}
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def _campaign(client: TestClient) -> int:
    heroes = [{"id": _hero(client, "Ash")}, {"id": _hero(client, "Corin")}]
    response = client.post(
        "/api/campaigns",
        json={
            "title": "Grim",
            "setting": "A ruined road.",
            "tone": "grim",
            "protagonist_id": heroes[0]["id"],
            "companion_ids": [heroes[1]["id"]],
            "lore_document_ids": [],
        },
    )
    assert response.status_code == 201
    return response.json()["id"]


def test_turn_without_hero_is_rejected_and_successor_restores_play(settings) -> None:
    with TestClient(create_app(settings)) as client:
        campaign_id = _campaign(client)
        engine = client.app.state.resources.engine
        with Session(engine) as session:
            record_fallen(session, protagonist(session, campaign_id), "Fell to goblin arrows.")
            session.commit()

        detail = client.get(f"/api/campaigns/{campaign_id}").json()
        assert detail["needs_successor"] is True
        assert detail["fallen"][0]["cause"] == "Fell to goblin arrows."

        turn = client.post(
            f"/api/campaigns/{campaign_id}/actions/stream",
            json={"content": "I look around."},
            headers={"Idempotency-Key": "turn-key-0001"},
        )
        assert turn.status_code == 409
        assert "Choose a new hero" in turn.json()["message"]

        chosen = _hero(client, "Brin")
        response = client.post(f"/api/campaigns/{campaign_id}/successor", json={"hero_id": chosen})
        assert response.status_code == 201
        detail = response.json()
        assert detail["needs_successor"] is False
        assert any(c["role"] == "protagonist" for c in detail["characters"])
