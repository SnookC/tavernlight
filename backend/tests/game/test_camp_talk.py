"""After a long rest, the next scene opens with a short campfire moment from a companion."""

from __future__ import annotations

from sqlmodel import Session, select

from dndllm26.db.models import CampaignOpening, Character, Turn
from dndllm26.game.campaigns import build_campaign_context
from dndllm26.game.camp import camp_companion
from dndllm26.game.prompts import build_dm_prompt
from tests.game.party import make_party


def _ready(session: Session, companions: int) -> int:
    campaign_id = make_party(session, companions=companions)
    opening = session.exec(
        select(CampaignOpening).where(CampaignOpening.campaign_id == campaign_id)
    ).one()
    opening.status = "complete"
    session.add(opening)
    session.commit()
    return campaign_id


def _rest(session: Session, cid: int) -> None:
    names = [c.name for c in session.exec(select(Character).where(Character.campaign_id == cid))]
    session.add(
        Turn(
            campaign_id=cid,
            speaker="System",
            content=" ".join(f"{name} completes a long rest." for name in names),
        )
    )
    session.commit()


def _story(session: Session, cid: int) -> str:
    _, story = build_dm_prompt(build_campaign_context(session, cid, turn_limit=10), "Go on.", [])
    return story


def test_a_companion_talks_by_the_fire_after_a_long_rest(engine) -> None:
    with Session(engine) as session:
        cid = _ready(session, companions=2)
        assert camp_companion(session, cid) == ""
        _rest(session, cid)
        first = camp_companion(session, cid)
        assert first in {"Ally0", "Ally1"}
        assert f"campfire moment: {first}" in _story(session, cid)
        session.add(Turn(campaign_id=cid, speaker="DM", content="Morning comes."))
        session.commit()
        assert camp_companion(session, cid) == ""
        _rest(session, cid)
        assert camp_companion(session, cid) not in {"", first}  # companions take turns


def test_no_campfire_talk_for_a_lone_hero_or_a_fallen_companion(engine) -> None:
    with Session(engine) as session:
        alone = _ready(session, companions=0)
        _rest(session, alone)
        assert camp_companion(session, alone) == ""
        assert "campfire" not in _story(session, alone)
        cid = _ready(session, companions=1)
        ally = session.exec(
            select(Character).where(Character.campaign_id == cid, Character.role != "protagonist")
        ).one()
        ally.current_hp = 0
        session.add(ally)
        _rest(session, cid)
        assert camp_companion(session, cid) == ""


def test_companions_chat_on_the_road_but_not_when_trouble_is_coming(engine) -> None:
    with Session(engine) as session:
        cid = _ready(session, companions=1)
        context = build_campaign_context(session, cid, turn_limit=10)
        _, story = build_dm_prompt(context, "We set off along the north road.", [])
        assert "On the road, a companion (Ally0)" in story
        _, story = build_dm_prompt(context, "I search the room.", [])
        assert "On the road" not in story
        alone = _ready(session, companions=0)
        _, story = build_dm_prompt(
            build_campaign_context(session, alone, turn_limit=10), "We set off north.", []
        )
        assert "On the road" not in story
