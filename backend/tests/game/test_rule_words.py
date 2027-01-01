"""The rules in plain words: the player looks one up, and the GM has the right one before it when asked."""

from __future__ import annotations

import asyncio
import re

import pytest
from sqlmodel import Session

from dndllm26.game.ask_gm import ask_gm, ask_prompt, table_talk
from dndllm26.game.campaigns import build_campaign_context
from dndllm26.game.rule_words import WORDS, about, all_of_them, for_the_gm
from tests.game.party import make_party, protagonist
from tests.game.test_ask_gm import Gm


@pytest.mark.parametrize(
    ("question", "title"),
    [
        ("What can I do as a druid? Can I turn into a bird?", "Wild Shape"),
        ("how does sneak attack work", "Sneak Attack"),
        ("What's a bonus action?", "Bonus action"),
        ("What happens when I die?", "Death saves"),
        ("what does vex do", "Vex"),
        ("How do I heal?", "Long rest"),
        ("Do I get advantage if I hide?", "Advantage and disadvantage"),
        ("How much damage do I take if I fall?", "Falling"),
    ],
)
def test_a_question_finds_its_rule(question: str, title: str) -> None:
    assert title in [word.title for word in about(question)]


def test_bonus_action_is_not_also_about_actions() -> None:
    assert [word.title for word in about("what is a bonus action?")] == ["Bonus action"]


def test_a_question_about_the_story_finds_none() -> None:
    assert about("Who was the man in the grey hat?") == []
    assert for_the_gm("Who was the man in the grey hat?") == ""


def test_every_entry_is_short_and_has_its_own_name() -> None:
    titles = [word.title for word in WORDS]
    assert len(titles) == len(set(titles)) and len(titles) > 100
    for word in WORDS:
        assert 20 < len(word.text) < 480, word.title
        assert not re.search(r"  |\s$", word.text), word.title
    assert {"title", "group", "text"} == set(all_of_them()[0])


def _as_druid(session: Session, cid: int, level: int) -> None:
    hero = protagonist(session, cid)
    hero.character_class = "Druid"
    hero.level = level
    session.add(hero)
    session.commit()


def test_the_gm_is_told_what_the_hero_can_do_now_and_what_comes(engine) -> None:
    with Session(engine) as session:
        cid = make_party(session)
        _as_druid(session, cid, 1)
        context = build_campaign_context(session, cid, turn_limit=4)
        prompt = ask_prompt(context, "Can I turn into a bird?")
        assert "at level 2" in prompt.casefold() and "from level 2 and not before" in prompt
        now, later = prompt.split("Can't do yet")
        assert "Wild Shape" not in now.split("Can do now")[1]
        assert "Wild Shape" in later
        _as_druid(session, cid, 2)
        context = build_campaign_context(session, cid, turn_limit=4)
        prompt = ask_prompt(context, "Can I turn into a bird?")
        assert "Wild Shape" in prompt.split("Can't do yet")[0].split("Can do now")[1]


def test_the_rule_itself_is_kept_with_the_answer(engine) -> None:
    with Session(engine) as session:
        cid = make_party(session)
        asyncio.run(ask_gm(session, Gm(), cid, "How does concentration work?"))
        asyncio.run(ask_gm(session, Gm(), cid, "Who was the man in the grey hat?"))
        first, second = table_talk(session, cid)
    assert [rule["title"] for rule in first["rules"]] == ["Concentration"]
    assert second["rules"] == []


def test_the_words_can_be_read_in_the_app(settings) -> None:
    from fastapi.testclient import TestClient

    from dndllm26.main import create_app

    with TestClient(create_app(settings)) as client:
        words = client.get("/api/rules").json()
    assert len(words) == len(WORDS) and words[0]["title"] == "Ability check"
