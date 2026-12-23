"""Quests can fail in the story, and the player can give one up."""

from __future__ import annotations

import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError
from dndllm26.db.models import Campaign, Quest, Turn
from dndllm26.game.progression import abandon_quest
from tests.game.test_gm_quests import _quests, _ready, _turn


def test_the_story_can_fail_a_quest(engine) -> None:
    from dndllm26.game.campaigns import build_campaign_context
    from dndllm26.game.prompts import build_world_update_messages

    with Session(engine) as session:
        campaign_id = _ready(session)
        _, helper = build_world_update_messages(
            "Too late.", build_campaign_context(session, campaign_id, turn_limit=10).world
        )
        assert "quest_failed" in helper
        _turn(session, campaign_id, "f-0001", quest_failed="answer the opening call")
        assert _quests(session, campaign_id) == [("Answer the opening call", "failed")]
        assert session.get(Campaign, campaign_id).milestone_points == 0
        notes = session.exec(select(Turn.content).where(Turn.speaker == "System")).all()
    assert any("Quest failed: Answer the opening call" in note for note in notes)


def test_the_player_can_give_up_a_quest(engine) -> None:
    with Session(engine) as session:
        campaign_id = _ready(session)
        quest = session.exec(select(Quest).where(Quest.campaign_id == campaign_id)).one()
        result = abandon_quest(session, campaign_id, quest.id)
        assert result["status"] == "failed"
        assert _quests(session, campaign_id) == [("Answer the opening call", "failed")]
        notes = session.exec(select(Turn.content).where(Turn.speaker == "System")).all()
        assert any("gives up on" in note for note in notes)
        with pytest.raises(ConflictError):
            abandon_quest(session, campaign_id, quest.id)
