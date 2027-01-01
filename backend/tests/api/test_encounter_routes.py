from __future__ import annotations

import json

from fastapi.testclient import TestClient
from sqlmodel import Session, select

from dndllm26.db.models import Combatant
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


def _fight(client: TestClient, enemy: str = "commoner") -> tuple[int, int, int]:
    campaign_id = _campaign(client)
    with Session(client.app.state.resources.engine) as session:
        encounter = start_encounter(session, campaign_id, [enemy])
        for fighter in session.exec(select(Combatant)).all():
            fighter.max_hp = fighter.current_hp = 500  # nobody falls in one round
            session.add(fighter)
        session.commit()
        detail = encounter_detail(session, campaign_id)
        assert detail is not None
        target = next(item for item in detail["combatants"] if item["side"] == "enemy")
        return campaign_id, int(encounter.id or 0), int(target["id"])


def test_a_round_of_a_fight_asks_the_storyteller_once_and_briefly(settings) -> None:
    """The game keeps a fight's books itself: no record keeping, and one short beat to tell."""
    asked: list[tuple[str, str]] = []

    async def told(_system: str, prompt: str, *, narration_style: str = "balanced", **_more):
        asked.append((narration_style, prompt))
        yield "Steel rings on the cellar wall as the brute's club whistles over your head."

    async def structured(*_args, **_kwargs):
        raise AssertionError("no records are kept in the middle of a fight")

    with TestClient(create_app(settings)) as client:
        campaign_id, encounter_id, target = _fight(client)
        models = client.app.state.resources.models
        models.stream_dm, models.chat_structured = told, structured
        base = f"/api/campaigns/{campaign_id}"
        move = client.post(
            f"{base}/encounters/{encounter_id}/actions/stream",
            json={"action_id": "dodge", "target_id": target},
            headers={"Idempotency-Key": "beat-route-0001"},
        )
        assert move.status_code == 200
        roll = client.get(base).json()["pending_roll"]
        done = client.post(
            f"{base}/rolls/{roll['id']}/resolve/stream",
            headers={"Idempotency-Key": "beat-route-0002"},
        )
        assert '"status":"complete"' in done.text
        assert [style for style, _prompt in asked] == ["beat"]
        assert "exactly this and all of it" in asked[0][1]
        turns = client.get(base).json()["turns"]
        assert turns[-1]["speaker"] == "DM" and "Steel rings" in turns[-1]["content"]


def test_setting_up_a_blow_is_told_by_the_game_alone() -> None:
    from dndllm26.game.prompts import turn_goes_on

    assert turn_goes_on(["You take careful aim.", "You still have an action this turn."])
    assert not turn_goes_on(["You miss the ogre.", "The ogre misses you."])
