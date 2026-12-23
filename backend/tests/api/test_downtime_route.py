"""The downtime route spends days in town and reports what came of them."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_downtime_route_and_the_safe_place_flag(settings) -> None:
    from dndllm26.main import create_app

    with TestClient(create_app(settings)) as client:
        hero = client.post(
            "/api/heroes", json={"name": "Vex", "ancestry": "Human", "character_class": "Fighter"}
        ).json()
        camp = client.post(
            "/api/campaigns",
            json={"title": "T", "setting": "A road", "tone": "grim", "protagonist_id": hero["id"],
                  "companion_ids": [], "lore_document_ids": []},
        ).json()  # fmt: skip
        detail = client.get(f"/api/campaigns/{camp['id']}").json()
        assert "safe_place" in detail
        bad = client.post(f"/api/campaigns/{camp['id']}/downtime", json={"activity": "nap"})
        assert bad.status_code == 422
