"""The evening's pastimes, as the app asks for them."""

from __future__ import annotations


from fastapi.testclient import TestClient
from sqlmodel import Session, select

from dndllm26.db.models import Turn
from dndllm26.game.evening import bones, feasts
from dndllm26.game.retell import snapshot_turn, why_it_stands
from dndllm26.main import create_app
from tests.game.test_bones import in_town


def _engine(client: TestClient):
    return client.app.state.resources.engine


def test_the_campaign_shows_what_there_is_to_do(settings):
    with TestClient(create_app(settings)) as client:
        with Session(_engine(client)) as session:
            campaign_id = in_town(session, time="morning")
        seen = client.get(f"/api/campaigns/{campaign_id}").json()["evening"]
        assert seen["here"] and not seen["late"]
        assert not seen["bones"]["open"] and not seen["pit"]["open"]
        assert seen["feast"]["next"]["days"] == feasts.FIRST - 1
        waited = client.post(f"/api/campaigns/{campaign_id}/evening/wait")
        assert waited.status_code == 200, waited.text
        seen = client.get(f"/api/campaigns/{campaign_id}").json()["evening"]
        assert seen["late"] and seen["bones"]["open"] and seen["pit"]["open"]


def test_a_game_of_bones_over_the_wire(settings, monkeypatch):
    monkeypatch.setattr(bones, "regulars", lambda *_: ["orla"])
    with TestClient(create_app(settings)) as client:
        with Session(_engine(client)) as session:
            campaign_id = in_town(session)
        url = f"/api/campaigns/{campaign_id}/bones"
        table = client.post(url, json={"do": "deal", "who": "orla", "stake": 1}).json()
        assert len(table["game"]["mine"]) == 3
        assert client.post(url, json={"do": "cheat"}).status_code == 422
        table = client.post(url, json={"do": "stand"}).json()
        assert table["game"]["result"]
        assert not client.post(url, json={"do": "leave"}).json()["open"]


def test_a_bout_and_a_contest_over_the_wire(settings):
    with TestClient(create_app(settings)) as client:
        with Session(_engine(client)) as session:
            campaign_id = in_town(session)
        said = client.post(f"/api/campaigns/{campaign_id}/pit", json={"bet": 5})
        assert said.status_code == 200 and said.json()["note"].startswith("The pit.")
        detail = client.get(f"/api/campaigns/{campaign_id}").json()
        assert detail["encounter"]["bout"]["bet"] == 5
        no_feast = client.post(
            f"/api/campaigns/{campaign_id}/feast", json={"contest": 0, "how": "steady"}
        )
        assert no_feast.status_code == 409


def test_talk_of_dice_points_to_the_table(settings):
    with TestClient(create_app(settings)) as client:
        with Session(_engine(client)) as session:
            campaign_id = in_town(session)

            def says(words: str) -> str:
                session.add(Turn(campaign_id=campaign_id, speaker="Player", content=words))
                session.commit()
                detail = client.get(f"/api/campaigns/{campaign_id}").json()
                return detail["evening"]["nudge"]

            assert says("I sit down with the sailors and play dice for a few coins.") == "bones"
            assert says("Is there a fighting pit in this town?") == "pit"
            assert says("I order the stew.") == ""


def test_the_next_move_ends_the_evening_at_the_table(settings, monkeypatch):
    from dndllm26.game.play import prepare_action

    monkeypatch.setattr(bones, "regulars", lambda *_: ["orla"])
    with TestClient(create_app(settings)) as client:
        with Session(_engine(client)) as session:
            campaign_id = in_town(session)
            bones.act(session, campaign_id, "deal", who="orla", stake=1)
            from dndllm26.db.models import CampaignOpening

            opening = session.exec(
                select(CampaignOpening).where(CampaignOpening.campaign_id == campaign_id)
            ).first()
            if opening:
                opening.status = "complete"
                session.add(opening)
                session.commit()
            prepare_action(
                session, campaign_id=campaign_id, idempotency_key="k" * 12, action="I go upstairs."
            )
            told = session.exec(
                select(Turn).where(Turn.campaign_id == campaign_id).order_by(Turn.id)
            ).all()
            assert "dice table" in told[-2].content and told[-1].speaker == "Player"


def test_a_move_stands_once_the_dice_have_been_out(settings, monkeypatch):
    monkeypatch.setattr(bones, "regulars", lambda *_: ["orla"])
    with TestClient(create_app(settings)) as client:
        with Session(_engine(client)) as session:
            campaign_id = in_town(session)
            from dndllm26.db.models import ActionRequest

            request = ActionRequest(
                campaign_id=campaign_id, idempotency_key="abc", operation="action",
                action_text="I sit down.", status="complete",
            )  # fmt: skip
            session.add(request)
            session.flush()
            snapshot_turn(session, campaign_id, request.id)
            session.commit()
            assert why_it_stands(session, campaign_id) == ""
            bones.act(session, campaign_id, "deal", who="orla", stake=1)
            assert "dice" in why_it_stands(session, campaign_id).lower()


def test_the_storyteller_leaves_the_dice_to_the_game(settings):
    from dndllm26.game.campaigns import build_campaign_context
    from dndllm26.game.evening.town import pastime_line

    with TestClient(create_app(settings)) as client:
        with Session(_engine(client)) as session:
            campaign_id = in_town(session)
            world = build_campaign_context(session, campaign_id, turn_limit=4).world
            told = pastime_line("I play dice with the sailors for money.", world.pastimes)
            assert "Bones" in told and "open now" in told and "who wins" in told
            assert "pit" in pastime_line("I ask the way to the fighting pit.", world.pastimes)
            assert pastime_line("I order the stew.", world.pastimes) == ""
            assert pastime_line("I play dice with the owls.", "") == ""


def test_nobody_rolls_for_a_game_that_has_its_own_dice(settings):
    import asyncio

    from dndllm26.game.campaigns import build_campaign_context
    from dndllm26.game.rules import decide_roll

    class NoModel:
        def __getattr__(self, name: str):
            raise AssertionError("the referee wasn't needed")

    with TestClient(create_app(settings)) as client:
        with Session(_engine(client)) as session:
            campaign_id = in_town(session)
            context = build_campaign_context(session, campaign_id, turn_limit=4)
            decided = asyncio.run(
                decide_roll(NoModel(), context, "I sit down and gamble with the sailors.")
            )
            assert not decided.requires_roll and not decided.encounter_enemies


def test_a_device_over_the_wire(settings):
    from tests.game.test_puzzles import solution
    from tests.game.test_sealed import stand_before

    with TestClient(create_app(settings)) as client:
        with Session(_engine(client)) as session:
            campaign_id, device = stand_before(session, "scales")
        shown = client.get(f"/api/campaigns/{campaign_id}").json()["delve"]["map"]["puzzle"]
        assert shown["shown"]["goal"] == device.facts["goal"]
        url = f"/api/campaigns/{campaign_id}/device"
        assert client.post(url, json={"do": "move", "move": [999]}).status_code == 422
        said = client.post(url, json={"do": "move", "move": solution(device)[0]})
        assert said.status_code == 200 and "opens" in said.json()["note"]
        detail = client.get(f"/api/campaigns/{campaign_id}").json()
        assert detail["delve"]["map"]["puzzle"] is None and detail["find"]["items"]
