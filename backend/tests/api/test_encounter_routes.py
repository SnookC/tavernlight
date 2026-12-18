from __future__ import annotations

import json

from fastapi.testclient import TestClient
from sqlmodel import Session

from dndllm26.game.combat import encounter_detail, start_encounter
from dndllm26.main import create_app
from tests.api.test_successor_routes import _campaign


def _events(body: str) -> list[tuple[str, dict]]:
    events = []
    for block in body.strip().split("\n\n"):
        name = next(line[7:] for line in block.splitlines() if line.startswith("event: "))
        data = next(line[6:] for line in block.splitlines() if line.startswith("data: "))
        events.append((name, json.loads(data)))
    return events


def test_combat_move_streams_a_dice_request(settings) -> None:
    with TestClient(create_app(settings)) as client:
        campaign_id = _campaign(client)
        engine = client.app.state.resources.engine
        with Session(engine) as session:
            encounter = start_encounter(session, campaign_id, ["bandit"])
            session.commit()
            detail = encounter_detail(session, campaign_id)
        assert detail is not None
        target = next(item for item in detail["combatants"] if item["side"] == "enemy")

        response = client.post(
            f"/api/campaigns/{campaign_id}/encounters/{encounter.id}/actions/stream",
            json={"action_id": "weapon_attack", "target_id": int(target["id"])},
            headers={"Idempotency-Key": "combat-route-0001"},
        )

        assert response.status_code == 200
        events = _events(response.text)
        names = [name for name, _ in events]
        assert names[-2:] == ["roll_required", "done"]
        roll = dict(events)["roll_required"]
        assert roll["campaign_id"] == campaign_id
