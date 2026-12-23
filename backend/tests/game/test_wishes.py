"""Session zero, kept up to date: what the player wants more of, and their hero's own goal."""

from __future__ import annotations

from sqlmodel import Session

from dndllm26.game.campaigns import build_campaign_context, campaign_detail
from dndllm26.game.prompts import build_dm_prompt
from dndllm26.game.table_rules import hero_goal, set_hero_goal, set_wanted_more, wanted_more
from tests.game.test_gm_quests import _ready


def test_the_gm_hears_the_players_wishes_and_the_heros_goal(engine) -> None:
    with Session(engine) as session:
        cid = _ready(session)
        assert (
            set_wanted_more(session, cid, "  puzzles,  haunted places ")
            == "puzzles, haunted places"
        )
        assert (
            set_hero_goal(session, cid, "Find my missing brother Tam.")
            == "Find my missing brother Tam."
        )
        assert wanted_more(session, cid) == "puzzles, haunted places"
        assert hero_goal(session, cid) == "Find my missing brother Tam."
        context = build_campaign_context(session, cid, turn_limit=10)
        _, story = build_dm_prompt(context, "Look.", [])
        detail = campaign_detail(session, cid, turn_limit=10)
    assert "The player would like more of: puzzles, haunted places" in story
    assert "personal goal: Find my missing brother Tam." in story
    assert detail["wanted_more"] == "puzzles, haunted places"
    assert detail["hero_goal"] == "Find my missing brother Tam."


def test_nothing_said_means_nothing_added(engine) -> None:
    with Session(engine) as session:
        cid = _ready(session)
        context = build_campaign_context(session, cid, turn_limit=10)
        _, story = build_dm_prompt(context, "Look.", [])
    assert "would like more of" not in story and "personal goal" not in story
