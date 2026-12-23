"""The GM prompt stays compact: local models read every token."""

from __future__ import annotations

from sqlmodel import Session

from dndllm26.game.campaigns import build_campaign_context
from dndllm26.game.prompts import build_dm_prompt
from tests.game.party import make_party


def test_ability_scores_are_written_short(engine) -> None:
    with Session(engine) as session:
        cid = make_party(session)
        _system, user = build_dm_prompt(
            build_campaign_context(session, cid, turn_limit=4), "I wait.", []
        )
    assert "'strength':" not in user
    assert "STR " in user and "DEX " in user and "CHA " in user


def test_the_referee_gets_foe_names_without_the_monster_notes(engine) -> None:
    from dndllm26.game.prompts import build_roll_decision_messages

    with Session(engine) as session:
        cid = make_party(session)
        _system, user = build_roll_decision_messages(
            build_campaign_context(session, cid, turn_limit=4), "I wait."
        )
    assert "werewolf (werewolves and other lycanthropes)" in user
    assert "only silver or magic bites deep" not in user and "opens with a fireball" not in user
