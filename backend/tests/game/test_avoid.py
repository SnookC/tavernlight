"""Lines and veils: topics the player wants kept out of their game reach the GM every turn."""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlmodel import Session

from dndllm26.game.campaigns import build_campaign_context, campaign_detail
from dndllm26.game.prompts import build_dm_prompt
from dndllm26.game.table_rules import avoided_topics, set_avoided_topics
from tests.game.party import make_party


def test_avoided_topics_reach_the_gm_with_a_firm_rule(engine) -> None:
    with Session(engine) as session:
        campaign_id = make_party(session)
        set_avoided_topics(session, campaign_id, "  spiders,   harm to animals ")
        assert avoided_topics(session, campaign_id) == "spiders, harm to animals"
        context = build_campaign_context(session, campaign_id, turn_limit=10)
        _system, story = build_dm_prompt(context, "I enter the cave.", [])
        assert "Keep out of this game (the player's wish): spiders, harm to animals" in story
        assert "never include it, not even as a hint" in story
        assert (
            campaign_detail(session, campaign_id, turn_limit=10)["avoid"]
            == "spiders, harm to animals"
        )


def test_nothing_is_said_when_nothing_is_avoided(engine) -> None:
    with Session(engine) as session:
        context = build_campaign_context(session, make_party(session), turn_limit=10)
        _system, story = build_dm_prompt(context, "I enter the cave.", [])
        assert "Keep out of this game" not in story


def test_clearing_the_box_clears_the_rule(engine) -> None:
    with Session(engine) as session:
        campaign_id = make_party(session)
        set_avoided_topics(session, campaign_id, "spiders")
        set_avoided_topics(session, campaign_id, "")
        assert avoided_topics(session, campaign_id) == ""


def test_the_api_saves_it_and_limits_its_length(settings) -> None:
    from dndllm26.main import create_app

    with TestClient(create_app(settings)) as client:
        hero = client.get("/api/heroes").json()[0]
        campaign = client.post(
            "/api/campaigns",
            json={
                "title": "Cave",
                "setting": "A cave.",
                "tone": "grim",
                "protagonist_id": hero["id"],
                "companion_ids": [],
                "lore_document_ids": [],
            },
        ).json()
        ok = client.patch(f"/api/campaigns/{campaign['id']}/avoid", json={"text": "spiders"})
        assert ok.status_code == 200 and ok.json() == {"avoid": "spiders"}
        long = client.patch(f"/api/campaigns/{campaign['id']}/avoid", json={"text": "x" * 501})
        assert long.status_code == 422


def test_avoided_monsters_are_not_offered_to_the_referee(engine) -> None:
    from dndllm26.game.prompts import build_roll_decision_messages

    with Session(engine) as session:
        campaign_id = make_party(session)
        set_avoided_topics(session, campaign_id, "spiders, rats")
        context = build_campaign_context(session, campaign_id, turn_limit=10)
    _system, user = build_roll_decision_messages(context, "I attack.")
    assert "giant_spider" not in user and "giant_rat" not in user
    assert "goblin (goblins)" in user
