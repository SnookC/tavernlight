"""Letters to the people that the hero has met, and what they write back."""

from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace

from fastapi.testclient import TestClient
import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError, ModelResponseError, NotFoundError
from dndllm26.db.models import Character, NpcMemory, Turn, WorldState
from dndllm26.game import jobs, post
from dndllm26.game.campaigns import add_event, build_campaign_context, campaign_detail
from dndllm26.game.market import purse_copper
from dndllm26.game.prompts import build_dm_prompt
from dndllm26.main import create_app
from tests.api.test_successor_routes import _campaign
from tests.game.test_jobs import _town

REPLY = "Dear Cora,\nThe strongbox is back in its wall, and I sleep again. The cat has had kittens in the good scales, so business is slow. You asked about Lorcan: I haven't seen him since the fair.\nYours, Edric"


def _knows(session: Session, cid: int, *names: str, attitude: str = "neutral") -> None:
    for name in names:
        session.add(NpcMemory(campaign_id=cid, name=name, attitude=attitude, notes_json='["was helped"]'))  # fmt: skip
    hero = _hero(session, cid)
    hero.inventory_json = json.dumps(["10 gp"])
    session.add(hero)
    session.commit()


def _hero(session: Session, cid: int) -> Character:
    return session.exec(select(Character).where(Character.campaign_id == cid, Character.role == "protagonist")).one()  # fmt: skip


def _day(session: Session, cid: int, day: int) -> None:
    add_event(session, cid, "clock", {"day": day, "time": "morning"})
    session.commit()


def _models(letter: str = REPLY, feels: str = "warmer"):
    asked = []

    async def structured(_system, prompt, schema, **_more):
        asked.append(prompt)
        if not letter:
            raise ModelResponseError("no")
        return schema(letter=letter, feels=feels)

    return SimpleNamespace(chat_structured=structured, utility_model="u", asked=asked)


def _notes(session: Session, cid: int) -> list[str]:
    return list(session.exec(select(Turn.content).where(Turn.campaign_id == cid, Turn.speaker == "System")).all())  # fmt: skip


def test_a_letter_goes_and_an_answer_comes(engine) -> None:
    with Session(engine) as session:
        cid = _town(session)
        _knows(session, cid, "Edric Voss")
        number = post.send(session, cid, "edric voss", 'How are you?\n\nHave you seen "Lorcan"?')
        session.commit()
        assert purse_copper(_hero(session, cid)) == 980
        assert "Your letter to Edric Voss goes off with the coach, for 2 sp." in _notes(session, cid)[-1]  # fmt: skip
        with pytest.raises(ConflictError, match="still on its way"):
            post.send(session, cid, "Edric Voss", "And another thing.")
    models = _models()
    asyncio.run(post.answer(engine, models, cid, number))
    asyncio.run(post.answer(engine, models, cid, number))
    assert len(models.asked) == 1 and "Have you seen 'Lorcan'?" in models.asked[0]
    with Session(engine) as session:
        post.arrive(session, cid)
        seen = post.view(session, cid)
        assert seen["letters"] == [] and seen["on_the_way"][0]["to"] == "Edric Voss"
        assert seen["people"] == []
        _day(session, cid, 5)
        post.arrive(session, cid)
        post.arrive(session, cid)
        session.commit()
        [letter] = campaign_detail(session, cid, turn_limit=6)["post"]["letters"]
        assert letter["title"] == "A letter from Edric Voss" and letter["signed"] == "Edric"
        assert letter["text"].startswith("The strongbox is back") and letter["text"].endswith("since the fair.")  # fmt: skip
        assert letter["new"] and letter["day"] == 5 and letter["mine"].startswith("How are you?")
        assert _notes(session, cid).count("A letter has come for you, from Edric Voss.") == 1
        assert session.exec(select(NpcMemory)).one().attitude == "friendly"
        post.mark_read(session, cid, letter["id"])
        post.mark_read(session, cid, letter["id"])
        assert not post.view(session, cid)["letters"][0]["new"]
        with pytest.raises(NotFoundError):
            post.mark_read(session, cid, 99999)
        session.commit()
        context = build_campaign_context(session, cid, turn_limit=6)
        _system, prompt = build_dm_prompt(context, "I ask Edric Voss about Lorcan.", [], "focused")
        assert "Edric Voss has written to the hero" in prompt and "the good scales" in prompt
        _system, prompt = build_dm_prompt(context, "I buy a pie.", [], "focused")
        assert "the good scales" not in prompt


def test_somebody_answers_even_if_the_storyteller_cannot(engine) -> None:
    with Session(engine) as session:
        cid = _town(session)
        _knows(session, cid, "Edric Voss", attitude="hostile")
        number = post.send(session, cid, "Edric Voss", "I'm sorry about the window.")
        session.commit()
    asyncio.run(post.answer(engine, _models(""), cid, number))
    with Session(engine) as session:
        _day(session, cid, 9)
        post.arrive(session, cid)
        [letter] = post.view(session, cid)["letters"]
        assert letter["text"] == post._NO_TIME["hostile"]


def test_whom_one_can_write_to(engine) -> None:
    with Session(engine) as session:
        cid = _town(session)
        _knows(session, cid, "Edric Voss", "the innkeeper", "Marta Quill", "Old Woman")
        state = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).one()
        state.npcs_json = json.dumps(["Marta Quill, chandler"])
        session.add(state)
        session.commit()
        assert [one["name"] for one in post.view(session, cid)["people"]] == ["Edric Voss"]
        with pytest.raises(NotFoundError):
            post.send(session, cid, "Marta Quill", "Hello.")
        hero = _hero(session, cid)
        hero.inventory_json = "[]"
        session.add(hero)
        session.commit()
        with pytest.raises(ConflictError, match="The coach takes 2 sp"):
            post.send(session, cid, "Edric Voss", "Hello.")


def test_whoever_was_helped_may_write_first(engine) -> None:
    with Session(engine) as session:
        cid = _town(session)
        _knows(session, cid, "Edric Voss")
        job = {"title": "The Box That Walked", "who": "Edric Voss", "pay": 15, "pitch": "My strongbox is gone.", "done": "it's back"}  # fmt: skip
        add_event(session, cid, jobs.TAKEN, job)
        add_event(session, cid, jobs.PAID, {"title": job["title"], "pay": 15})
        session.commit()
    models = _models()
    assert asyncio.run(post.think_of_the_hero(engine, models, cid))
    assert "My strongbox is gone." in models.asked[0]
    assert not asyncio.run(post.think_of_the_hero(engine, models, cid)), "once is enough"
    with Session(engine) as session:
        _day(session, cid, 3)
        post.arrive(session, cid)
        [letter] = post.view(session, cid)["letters"]
        assert letter["mine"] == "" and "kittens" in letter["text"]


@pytest.mark.parametrize(
    ("raw", "clean"),
    [
        ("Dear Cora, the cat is well. Marta Quill", "The cat is well."),
        ("My dear friend,\nThe cat is well.\nWarmly,\nMarta", "The cat is well."),
        ("“The cat is well. And the do", "The cat is well."),
        ("The cat is well. — Marta", "The cat is well."),
    ],
)
def test_only_the_letter_itself(raw: str, clean: str) -> None:
    assert post._kept(raw, "Marta Quill", "Cora Vale") == clean


def test_by_the_button(settings) -> None:
    with TestClient(create_app(settings)) as client:
        cid = _campaign(client)
        resources = client.app.state.resources
        resources.models.chat_structured = _models().chat_structured
        with Session(resources.engine) as session:
            _knows(session, cid, "Edric Voss")
        there = client.get(f"/api/campaigns/{cid}").json()["post"]
        assert there["people"] == [{"name": "Edric Voss", "attitude": "neutral"}]
        sent = client.post(f"/api/campaigns/{cid}/post", json={"to": "Edric Voss", "text": "Hello!"})  # fmt: skip
        assert sent.status_code == 200, sent.text
        assert sent.json()["on_the_way"] == [{"to": "Edric Voss", "day": 1, "text": "Hello!"}]
        with Session(resources.engine) as session:
            assert len(post._rows(session, cid, post.WRITTEN)) == 1
        assert client.post(f"/api/campaigns/{cid}/post/12345/read").status_code == 404
