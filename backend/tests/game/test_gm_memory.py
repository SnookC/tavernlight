"""What the GM remembers: the player can strike a wrong fact or remind the GM of one."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ValidationError
from dndllm26.db.models import WorldState
from dndllm26.game.gm_memory import edit_facts
from tests.game.test_gm_quests import _ready


def _facts(session: Session, cid: int) -> list[str]:
    state = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).one()
    session.refresh(state)
    return json.loads(state.facts_json)


def _seed(session: Session, cid: int, facts: list[str]) -> None:
    state = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).one()
    state.facts_json = json.dumps(facts)
    session.add(state)
    session.commit()


def test_strike_a_wrong_fact_and_add_a_reminder(engine) -> None:
    with Session(engine) as session:
        cid = _ready(session)
        _seed(session, cid, ["Mara is the gate keeper", "Mira owes the guild 50 gp"])
        assert edit_facts(session, cid, remove="mira owes the guild 50 gp") == [
            "Mara is the gate keeper"
        ]
        assert edit_facts(session, cid, add="  The iron door needs a brass key  ") == [
            "Mara is the gate keeper",
            "The iron door needs a brass key",
        ]
        assert _facts(session, cid)[-1] == "The iron door needs a brass key"


def test_reminders_stay_within_twenty_and_duplicates_move_to_the_end(engine) -> None:
    with Session(engine) as session:
        cid = _ready(session)
        _seed(session, cid, [f"Fact {n}" for n in range(20)])
        facts = edit_facts(session, cid, add="Fact 3")
        assert len(facts) == 20 and facts[-1] == "Fact 3"
        facts = edit_facts(session, cid, add="Something new")
        assert len(facts) == 20 and facts[0] == "Fact 1" and facts[-1] == "Something new"


def test_nothing_to_do_is_refused(engine) -> None:
    with Session(engine) as session:
        cid = _ready(session)
        with pytest.raises(ValidationError):
            edit_facts(session, cid, add="   ")


def test_facts_route(settings) -> None:
    from fastapi.testclient import TestClient

    from dndllm26.main import create_app

    with TestClient(create_app(settings)) as client:
        resources = client.app.state.resources
        with Session(resources.engine) as session:
            cid = _ready(session)
        response = client.patch(f"/api/campaigns/{cid}/facts", json={"add": "The gate is cursed"})
        assert response.status_code == 200
        assert response.json()["facts"][-1] == "The gate is cursed"
        assert client.patch(f"/api/campaigns/{cid}/facts", json={}).status_code in {400, 422}


def test_forget_someone_the_gm_got_wrong(engine) -> None:
    from dndllm26.db.models import NpcMemory
    from dndllm26.game.gm_memory import forget_person
    from dndllm26.game.npc_memory import npc_journal, record_attitudes

    with Session(engine) as session:
        cid = _ready(session)
        record_attitudes(session, cid, ("Holt: hostile - you punched him", "Mara: friendly"))
        state = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).one()
        state.npcs_json = json.dumps(["Holt (a dockhand)", "Mara (lantern keeper)"])
        session.add(state)
        session.commit()
        forget_person(session, cid, "holt")
        assert [entry["name"] for entry in npc_journal(session, cid)] == ["Mara"]
        session.refresh(state)
        assert json.loads(state.npcs_json) == ["Mara (lantern keeper)"]
        assert session.exec(select(NpcMemory).where(NpcMemory.name == "Holt")).first() is None
        with pytest.raises(ValidationError):
            forget_person(session, cid, " ")


def test_pinned_facts_never_roll_off(engine) -> None:
    from dndllm26.game.gm_memory import keep_pinned, pinned_facts

    with Session(engine) as session:
        cid = _ready(session)
        _seed(session, cid, ["The king is my father", "Fact b"])
        edit_facts(session, cid, pin="the king is my father")
        assert pinned_facts(session, cid) == ["The king is my father"]
        newer = [f"New fact {n}" for n in range(20)]
        kept = keep_pinned(session, cid, newer)
        assert kept[0] == "The king is my father" and len(kept) == 20
        assert kept[-1] == "New fact 19"
        edit_facts(session, cid, remove="The king is my father")
        assert pinned_facts(session, cid) == []


def test_at_most_five_pins(engine) -> None:
    with Session(engine) as session:
        cid = _ready(session)
        _seed(session, cid, [f"Fact {n}" for n in range(7)])
        for n in range(5):
            edit_facts(session, cid, pin=f"Fact {n}")
        with pytest.raises(ValidationError):
            edit_facts(session, cid, pin="Fact 6")
        edit_facts(session, cid, unpin="Fact 0")
        edit_facts(session, cid, pin="Fact 6")


def test_a_narrated_turn_keeps_pinned_facts(engine) -> None:
    from tests.game.test_gm_quests import _turn

    with Session(engine) as session:
        cid = _ready(session)
        _seed(session, cid, ["The king is my father"])
        edit_facts(session, cid, pin="The king is my father")
        _turn(session, cid, "pin-0001", facts=("Something else",))
        assert _facts(session, cid) == ["The king is my father", "Something else"]


def test_near_repeats_of_a_fact_keep_only_the_newest() -> None:
    from dndllm26.game.gm_memory import collapse_similar

    facts = [
        "Guard's patrol is erratic.",
        "Vault near city archives.",
        "Guard's patrol remains erratic.",
        "Merchant hints at guarded vault.",
        "Guard's patrol is vigilant.",
        "Guard's patrol remains vigilant.",
        "The gatehouse door has been sealed since dusk.",
    ]
    assert collapse_similar(facts) == [
        "Vault near city archives.",
        "Guard's patrol remains erratic.",
        "Merchant hints at guarded vault.",
        "Guard's patrol remains vigilant.",
        "The gatehouse door has been sealed since dusk.",
    ]


def test_older_saves_get_the_tidy_memory_straight_away(engine) -> None:
    import json as _json

    from dndllm26.game.campaigns import build_campaign_context, get_or_create_world_state
    from tests.game.party import make_party

    with Session(engine) as session:
        cid = make_party(session)
        state = get_or_create_world_state(session, cid)
        state.facts_json = _json.dumps(["The patrol is erratic.", "The patrol remains erratic."])
        session.add(state)
        session.commit()
        facts = build_campaign_context(session, cid, turn_limit=2).world.facts
    assert facts == ("The patrol remains erratic.",)
