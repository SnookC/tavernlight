"""“I step toward the crack”: 14 against 15, and a skeleton grazed her arm in the story. Nobody had rolled for that, and nobody could hit back."""

from __future__ import annotations

from fastapi.testclient import TestClient
import pytest
from sqlmodel import Session

from dndllm26.db.models import PendingRoll
from dndllm26.main import create_app
from tests.api.test_encounter_routes import _events
from tests.api.test_successor_routes import _campaign

GRAZED = (
    "The skeleton swings its rusted blade with unexpected swiftness, right across the square. You dodge to the side, but the blade grazes your arm, leaving a shallow cut. "
    "Blood seeps through the leather."
)
QUIET = "The stone is cold, and older than the square. You find nothing but moss in the crack, and a little water."


@pytest.mark.parametrize(("told", "fights"), [(GRAZED, True), (QUIET, False)])
def test_a_failed_check_can_end_in_a_fight(settings, told, fights) -> None:
    async def tell(_system: str, _prompt: str, **_more):
        yield told

    with TestClient(create_app(settings)) as client:
        campaign_id = _campaign(client)
        client.app.state.resources.models.stream_dm = tell
        with Session(client.app.state.resources.engine) as session:
            roll = PendingRoll(campaign_id=campaign_id, action_text="I step toward the crack in the stone.", ability="Dexterity", skill="Acrobatics", dc=40, reason="The stones are loose.")  # fmt: skip
            session.add(roll)
            session.commit()
            number = roll.id
        base = f"/api/campaigns/{campaign_id}"
        done = client.post(f"{base}/rolls/{number}/resolve/stream", headers={"Idempotency-Key": "graze-route-0001"})  # fmt: skip
        names = [name for name, _ in _events(done.text)]
        assert ("encounter_started" in names) == fights, done.text[-1500:]
        last = next(one for one in reversed(client.get(base).json()["turns"]) if one["speaker"] == "DM")  # fmt: skip
        assert ("grazes" in last["content"]) is False
        assert bool(client.get(base).json().get("encounter")) == fights
