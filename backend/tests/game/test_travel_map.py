"""The places the hero has been and the roads between them, built from the story."""

from __future__ import annotations

from sqlmodel import Session, select

from dndllm26.db.models import CampaignOpening
from dndllm26.game.campaigns import add_event, build_campaign_context, campaign_detail
from dndllm26.game.places import travel_map
from dndllm26.game.prompts import build_dm_prompt
from tests.game.party import make_party


def _visit(session: Session, campaign_id: int, *places: str) -> None:
    for place in places:
        add_event(session, campaign_id, "choices_updated", {"location": place, "summary": ""})
    session.commit()


def _campaign(session: Session) -> int:
    campaign_id = make_party(session, companions=0)
    opening = session.exec(
        select(CampaignOpening).where(CampaignOpening.campaign_id == campaign_id)
    ).one()
    opening.status = "complete"
    session.add(opening)
    session.commit()
    return campaign_id


def test_places_and_roads_follow_the_journey(engine) -> None:
    with Session(engine) as session:
        campaign_id = _campaign(session)
        _visit(session, campaign_id, "Lantern Gate", "Lantern Gate", "Market", "The Lantern Gate")
        _visit(session, campaign_id, "Old Mill", "Market")
        result = travel_map(session, campaign_id)
        assert [place["name"] for place in result["places"]] == [
            "Lantern Gate",
            "Market",
            "Old Mill",
        ]
        assert [place["visits"] for place in result["places"]] == [2, 2, 1]
        assert [place["current"] for place in result["places"]] == [False, True, False]
        assert result["routes"] == [[0, 1], [0, 2], [1, 2]]


def test_unknown_and_empty_locations_are_left_off(engine) -> None:
    with Session(engine) as session:
        campaign_id = _campaign(session)
        _visit(session, campaign_id, "Unknown", "", "Road", "unknown", "Road")
        result = travel_map(session, campaign_id)
        assert [place["name"] for place in result["places"]] == ["Road"]
        assert result["routes"] == []


def test_a_long_journey_keeps_the_most_recent_places(engine) -> None:
    with Session(engine) as session:
        campaign_id = _campaign(session)
        _visit(session, campaign_id, *[f"Camp {n}" for n in range(50)])
        result = travel_map(session, campaign_id, limit=40)
        names = [place["name"] for place in result["places"]]
        assert len(names) == 40 and names[0] == "Camp 10" and names[-1] == "Camp 49"
        assert all(0 <= a < 40 and 0 <= b < 40 for a, b in result["routes"])


def test_the_gm_knows_the_roads_and_the_journal_gets_the_map(engine) -> None:
    with Session(engine) as session:
        campaign_id = _campaign(session)
        _visit(session, campaign_id, "Lantern Gate", "Market", "Old Mill")
        context = build_campaign_context(session, campaign_id, turn_limit=10)
        _system, story = build_dm_prompt(context, "I head back.", [])
        assert "Places the hero has been: Lantern Gate; Market; Old Mill" in story
        assert "Lantern Gate to Market" in story and "Market to Old Mill" in story
        detail = campaign_detail(session, campaign_id, turn_limit=10)
        assert [place["name"] for place in detail["map"]["places"]] == [
            "Lantern Gate",
            "Market",
            "Old Mill",
        ]
