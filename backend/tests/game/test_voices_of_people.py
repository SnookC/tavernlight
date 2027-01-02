"""Everybody in our adventures has a line of their own, and says it once."""

from __future__ import annotations

import re

import pytest
from sqlmodel import Session

from dndllm26.db.models import Turn
from dndllm26.game.adventure_store import adventure_snapshot, begin_story
from dndllm26.game.campaigns import build_campaign_context
from dndllm26.game.prompts import build_dm_prompt
from dndllm26.game.stories import BY_NUMBER
from dndllm26.game.stories.first_scenes import FIRST
from dndllm26.game.stories.voices import SAYS, _start, plain, says
from dndllm26.game.story_people import people_lines
from tests.game.test_jobs import _town


@pytest.mark.parametrize("number", sorted(BY_NUMBER))
def test_everybody_talks_in_their_own_way(number) -> None:
    story = BY_NUMBER[number]
    people = {line.partition(" - ")[0] for part in story.parts for line in part.people}
    lines = SAYS[number]
    for name in lines:
        assert any(name.casefold() in who.casefold() for who in people), f"who is {name}?"
    silent = [who for who in people if not says(number, who) and " and " not in who]
    assert len(silent) <= 5, silent
    written = plain(" ".join([FIRST[number].text, *(part.read for part in story.parts)]))
    for name, line in lines.items():
        assert 1 <= len(line.split()) <= 34 and line[-1] in ".!?", line
        assert not re.search(r"\b(?:sir|madam|my lord|m'lady|young (?:man|lady)|lad|lass)\b", line, re.I), line  # fmt: skip
        assert _start(line) not in written, f"{name} says that already"
    assert len(set(lines.values())) == len(lines)


def test_a_line_is_shown_until_it_is_said(engine) -> None:
    part = BY_NUMBER[24].parts[0]
    tallow = next(one for one in people_lines(24, part) if one.startswith("Edmund Tallow"))
    assert "talks like this: “Seven. There were seven at noon as well." in tallow
    with Session(engine) as session:
        cid = _town(session, level=1)
        begin_story(session, cid, BY_NUMBER[24], met=True)
        session.flush()
        context = build_campaign_context(session, cid, turn_limit=6)
        _system, prompt = build_dm_prompt(context, "I ask him how many there are.", [], "balanced")
        assert (
            "Seven. There were seven at noon" in prompt
            and "Nobody talks like anybody else here" in prompt
        )
        said = (
            "He looks out. “Seven. There were seven at noon as well,” he says. “Only further off.”"
        )
        session.add(Turn(campaign_id=cid, speaker="DM", content=said))
        session.flush()
        lines = adventure_snapshot(session, cid).npcs
        assert not any("seven at noon" in one for one in lines)
        assert any("They only want to come in and sit down" in one for one in lines), "Peg hasn't"
