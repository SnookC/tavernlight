"""After downtime the world has moved on, and the GM is told to show it."""

from __future__ import annotations

from sqlmodel import Session

from dndllm26.game.campaigns import add_event, build_campaign_context
from dndllm26.game.prompts import build_dm_prompt
from tests.game.test_gm_quests import _ready, _turn


def test_the_gm_hears_about_days_spent_in_downtime(engine) -> None:
    with Session(engine) as session:
        cid = _ready(session)
        add_event(
            session, cid, "downtime", {"activity": "work", "days": 4, "topic": "", "success": True}
        )
        session.commit()
        context = build_campaign_context(session, cid, turn_limit=10)
        assert context.world.time_passed == "4 days of downtime (working)"
        _, story = build_dm_prompt(context, "I head out.", [])
        assert "4 days of downtime" in story and "did not stand still" in story
        _turn(session, cid, "after-1")  # once the GM has told a scene, it's old news
        assert build_campaign_context(session, cid, turn_limit=10).world.time_passed == ""
