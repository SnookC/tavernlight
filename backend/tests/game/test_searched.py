"""The little key under the garden stone, found three times in one evening."""

from sqlmodel import Session

from dndllm26.db.models import Turn
from dndllm26.game.campaigns import build_campaign_context
from dndllm26.game.prompts import build_dm_prompt
from dndllm26.game.searched import found_there_line, gone_through
from tests.game.test_jobs import _town

KEY = "The garden is full of small stones. One of them gives way, and you find a small key hidden beneath it. “Mind the goose,” calls Kit."


def _say(session: Session, cid: int, *lines: tuple[str, str]) -> None:
    for who, what in lines:
        session.add(Turn(campaign_id=cid, speaker=who, content=what))
        session.flush()


def test_what_was_found_was_found(engine) -> None:
    with Session(engine) as session:
        cid = _town(session)
        _say(
            session, cid, ("Player", "Search the garden"), ("Roll", "Intelligence (Investigation): 15 vs DC 15: success"), ("DM", KEY),
            ("Player", "I ask Kit about the goose."), ("DM", "“She only hisses at liars,” you find out."),
            ("Player", "Search the attic"), ("DM", "Dust, and more dust."),
        )  # fmt: skip
        session.commit()
        before = gone_through(session, cid)
        assert [move for move, _told in before] == ["Search the garden"]
        again = found_there_line("I search the garden again.", before)
        assert "a small key hidden beneath it" in again and "Mind the goose" not in again
        assert found_there_line("I search the kitchen.", before) == ""
        assert found_there_line("I walk through the garden.", before) == ""
        assert found_there_line("I look around the garden.", before) == ""
        sought = (("I look for Maren Holt at the mill.", "You find her by the wheel."),)
        assert found_there_line("I look for Maren Holt in the yard.", sought) == ""
        context = build_campaign_context(session, cid, turn_limit=6)
        _system, prompt = build_dm_prompt(context, "Examine the garden stones.", [], "focused")
        assert "nobody finds it again" in prompt
