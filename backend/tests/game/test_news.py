"""The town's own sheet, for two coppers."""

from __future__ import annotations

import re

from fastapi.testclient import TestClient
import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError
from dndllm26.db.models import Character, Combatant, Encounter, WorldState
from dndllm26.game import jobs, news, news_text
from dndllm26.game.campaigns import add_event, build_campaign_context, campaign_detail
from dndllm26.game.market import purse_copper
from dndllm26.game.prompts import build_dm_prompt
from dndllm26.main import create_app
from tests.api.test_successor_routes import _campaign
from tests.game.test_jobs import _in, _town


def _day(session: Session, cid: int, day: int) -> None:
    add_event(session, cid, "clock", {"day": day, "time": "morning"})
    session.commit()


def _did(session: Session, cid: int, title: str) -> None:
    add_event(session, cid, "quest_completed", {"title": title})
    session.flush()


def _hero(session: Session, cid: int) -> Character:
    return session.exec(select(Character).where(Character.campaign_id == cid, Character.role == "protagonist")).one()  # fmt: skip


def test_what_the_hero_did_is_in_it(engine) -> None:
    with Session(engine) as session:
        cid = _town(session)
        offer = jobs.jobs_view(session, cid)["offers"][0]
        jobs.take_job(session, cid, offer["key"])
        add_event(session, cid, jobs.PAID, {"title": offer["title"], "pay": 5})
        _did(session, cid, offer["title"])
        session.commit()
        before = purse_copper(_hero(session, cid))
        there = news.view(session, cid)
        assert there and there["sale"]["title"].startswith("The Eldoria ") and there["sheet"] is None  # fmt: skip
        sheet = news.buy(session, cid)
        session.commit()
        assert purse_copper(_hero(session, cid)) == before - 2
        told = " ".join(f"{one['headline']} {one['text']}" for one in sheet["stories"])
        assert offer["who"] in told and offer["title"] in told and "stranger" in told
        assert "{" not in told and len(sheet["stories"]) == 5 and len(sheet["wanted"]) == 3
        assert campaign_detail(session, cid, turn_limit=6)["news"] == {"sale": None, "sheet": sheet}
        with pytest.raises(ConflictError, match="nothing new"):
            news.buy(session, cid)
        # Three days later there's another, and that story is old.
        _day(session, cid, 4)
        _did(session, cid, "The Widow's Ring")
        session.commit()
        later = news.buy(session, cid)
        told = str(later["stories"])
        assert offer["title"] not in told and "WIDOW'S RING" in told
        assert _hero(session, cid).name in told, "by now they have a name here"
        assert later["title"] == sheet["title"] and later["number"] == sheet["number"] + 1


def test_a_fight_is_news(engine) -> None:
    with Session(engine) as session:
        cid = _town(session)
        fight = Encounter(campaign_id=cid, status="victory")
        session.add(fight)
        session.flush()
        for name in ("Wolf 1", "Wolf 2", "Edda Rusk"):
            session.add(Combatant(encounter_id=fight.id, name=name, side="enemy", current_hp=0, max_hp=9, armor_class=12))  # fmt: skip
        session.commit()
        assert "wolves and Edda Rusk" in str(news.buy(session, cid)["stories"])


def test_nobody_sells_it_in_the_wild(engine) -> None:
    with Session(engine) as session:
        cid = _town(session)
        sheet = news.buy(session, cid)
        session.commit()
        _in(session, cid, "deep in the forest")
        _day(session, cid, 8)
        assert news.view(session, cid) == {"sale": None, "sheet": sheet}
        with pytest.raises(ConflictError):
            news.buy(session, cid)


def test_whoever_asks_for_news_hears_it(engine) -> None:
    with Session(engine) as session:
        cid = _town(session)
        _did(session, cid, "The Widow's Ring")
        session.commit()
        context = build_campaign_context(session, cid, turn_limit=6)
        _system, asked = build_dm_prompt(context, "I ask the barber: any news?", [], "focused")
        assert "the town's own sheet" in asked and "WIDOW'S RING" in asked
        _system, other = build_dm_prompt(context, "I buy a pie.", [], "focused")
        assert "the town's own sheet" not in other


def test_the_small_print() -> None:
    for pair in (*news_text.GENERAL, *news_text.ADVICE):
        assert pair[0] == pair[0].upper() and pair[1][-1] in ".!?"
    assert len(set(news_text.NOTICES)) == len(news_text.NOTICES) >= 50
    for group in ("JOB_DONE", "STORY_DONE", "FOUGHT", "NEW_MONEY", "BURGLARY", "SEEN_AGAIN"):
        for pair in getattr(news_text, group):
            filled = news._filled(pair, who="Edric Voss", hero="a stranger", title="The Ring", foes="a wolf")  # fmt: skip
            said = " ".join(filled.values())
            assert "{" not in said and not re.search(r"  |“”|\. \.", said)


def test_by_the_button(settings) -> None:
    with TestClient(create_app(settings)) as client:
        cid = _campaign(client)
        with Session(client.app.state.resources.engine) as session:
            _in(session, cid, "Town of Eldoria")
            hero = _hero(session, cid)
            hero.inventory_json = '["1 cp"]'
            session.add(hero)
            session.commit()
        assert "credit" in client.post(f"/api/campaigns/{cid}/news").text
        with Session(client.app.state.resources.engine) as session:
            hero = _hero(session, cid)
            hero.inventory_json = '["1 gp"]'
            session.add(hero)
            session.commit()
            assert session.exec(select(WorldState)).first() is not None
        reply = client.post(f"/api/campaigns/{cid}/news")
        assert reply.status_code == 200 and reply.json()["title"].startswith("The Eldoria ")
        assert client.get(f"/api/campaigns/{cid}").json()["news"]["sheet"] == reply.json()
