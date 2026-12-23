"""Call it a night: a tally of tonight's session, a backup, and a recap ready for next time."""

from __future__ import annotations

import asyncio

from sqlmodel import Session, select

from dndllm26.db.models import Encounter, GameEvent, Turn, now_utc
from dndllm26.game.campaigns import add_event
from dndllm26.game.recap import recap_for
from dndllm26.game.sessions import end_session, night_tally
from tests.game.party import make_party
from tests.game.test_recap import Writer


def _play(session: Session, cid: int) -> None:
    earlier = now_utc()
    for speaker, text in [
        ("Player", "Sneak into the mill."),
        ("DM", "Dust and moonlight."),
        ("Player", "Fight the bandits."),
        ("System", "Mira reaches level 2 (Rogue)."),
        ("Player", "Loot them."),
        ("DM", "Coins and a map."),
    ]:
        session.add(Turn(campaign_id=cid, speaker=speaker, content=text, created_at=earlier))
    session.add(Encounter(campaign_id=cid, name="Bandits", status="victory", created_at=earlier))
    session.add(Encounter(campaign_id=cid, name="Wolves", status="fled", created_at=earlier))
    add_event(session, cid, "loot_found", {"items": ["14 sp", "old map"], "claimed": True})
    add_event(session, cid, "quest_completed", {"title": "Clear the mill"})
    add_event(session, cid, "quest_started", {"title": "Follow the map"})
    add_event(session, cid, "deed_earned", {"deed": "first_blood"})
    session.commit()


def test_tonight_is_tallied(engine) -> None:
    with Session(engine) as session:
        cid = make_party(session)
        _play(session, cid)
        tally = night_tally(session, cid)
    assert tally["moves"] == 3
    assert tally["fights_won"] == 1 and tally["fights_other"] == 1
    assert tally["loot"] == ["14 sp", "old map"]
    assert tally["quests_done"] == ["Clear the mill"]
    assert tally["quests_new"] == ["Follow the map"]
    assert tally["deeds"] == ["First Blood"]
    assert tally["levels"] == ["Mira reaches level 2 (Rogue)."]


def test_ending_starts_a_fresh_tally_and_unlocks_the_recap(engine) -> None:
    with Session(engine) as session:
        cid = make_party(session)
        _play(session, cid)
        ended = end_session(session, cid)
        after = night_tally(session, cid)
        writer = Writer()
        recap = asyncio.run(recap_for(session, writer, cid))  # no two-hour wait needed
        marks = session.exec(select(GameEvent).where(GameEvent.event_type == "session_end")).all()
    assert ended["moves"] == 3 and len(marks) == 1
    assert after["moves"] == 0 and after["loot"] == []
    assert recap and "hidden vault" in recap


def test_call_it_a_night_route(settings) -> None:
    from fastapi.testclient import TestClient

    from dndllm26.main import create_app

    with TestClient(create_app(settings)) as client:
        with Session(client.app.state.resources.engine) as session:
            cid = make_party(session)
            _play(session, cid)
        response = client.post(f"/api/campaigns/{cid}/session/end")
        missing = client.post("/api/campaigns/9999/session/end")
    assert response.status_code == 200, response.text
    assert response.json()["moves"] == 3 and "backup" in response.json()
    assert missing.status_code == 404


def test_coins_found_are_added_up(engine) -> None:
    with Session(engine) as session:
        cid = make_party(session)
        add_event(session, cid, "loot_found", {"items": ["13 sp", "rope"], "claimed": True})
        add_event(session, cid, "loot_found", {"items": ["12 sp", "2 gp"], "claimed": True})
        session.commit()
        assert night_tally(session, cid)["loot"] == ["2 gp", "25 sp", "rope"]
