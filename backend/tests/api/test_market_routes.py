"""The market routes: look, buy, sell."""

from __future__ import annotations

import json

from fastapi.testclient import TestClient
from sqlmodel import Session, select

from dndllm26.db.models import Character, WorldState
from dndllm26.main import create_app
from tests.api.test_successor_routes import _campaign


def test_shop_through_the_api(settings) -> None:
    with TestClient(create_app(settings)) as client:
        _shop(client)


def _shop(client: TestClient) -> None:
    campaign_id = _campaign(client)
    engine = client.app.state.resources.engine
    with Session(engine) as session:
        state = session.exec(
            select(WorldState).where(WorldState.campaign_id == campaign_id)
        ).first()
        state = state or WorldState(campaign_id=campaign_id)
        state.current_location = "Barthen's Provisions"
        session.add(state)
        hero = session.exec(select(Character).where(Character.campaign_id == campaign_id)).first()
        hero.inventory_json = json.dumps(["20 gp"])
        session.add(hero)
        session.commit()
        hero_id = hero.id
    shown = client.get(f"/api/campaigns/{campaign_id}").json()["shop"]
    assert shown == {"name": "Barthen's Provisions", "label": "Market"}
    view = client.get(f"/api/campaigns/{campaign_id}/market").json()
    assert view["open"] is True
    bought = client.post(f"/api/campaigns/{campaign_id}/characters/{hero_id}/buy",
                         json={"item": "healer's kit", "quantity": 2})  # fmt: skip
    assert bought.status_code == 200, bought.text
    assert "buys healer's kit (2) for 10 gp" in bought.json()["note"]
    sold = client.post(f"/api/campaigns/{campaign_id}/characters/{hero_id}/sell",
                       json={"item": "healer's kit"})  # fmt: skip
    assert sold.status_code == 200 and "2 gp 5 sp" in sold.json()["note"]
    broke = client.post(f"/api/campaigns/{campaign_id}/characters/{hero_id}/buy",
                        json={"item": "plate armor"})  # fmt: skip
    assert broke.status_code == 409
