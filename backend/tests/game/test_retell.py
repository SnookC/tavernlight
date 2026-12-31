"""Retell and take back: everything but the dice can be undone."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError
from dndllm26.db.models import ActionRequest, Character, NpcMemory, Quest, Turn, WorldState
from dndllm26.game.factions import faction_lines
from dndllm26.game.retell import retell_last, why_it_stands
from tests.game.test_gm_quests import _ready, _turn


def _state(session: Session, cid: int) -> tuple[str, list[str]]:
    state = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).one()
    session.refresh(state)
    return state.current_location, json.loads(state.facts_json)


def test_a_purely_narrative_scene_can_be_told_again(engine) -> None:
    with Session(engine) as session:
        cid = _ready(session)
        _turn(session, cid, "t-0001", facts=("The gate is old",))
        before = _state(session, cid)
        turns_before = len(session.exec(select(Turn).where(Turn.campaign_id == cid)).all())
        _turn(
            session,
            cid,
            "t-0002",
            facts=("The gate is old", "A ghost haunts the mill"),
            npc_attitudes=("Holt: hostile - you insulted him",),
            faction_standing=("City Watch: wary - you were rude",),
        )
        result = retell_last(session, cid)
        assert result == {"action": "Act."}
        assert _state(session, cid) == before
        assert len(session.exec(select(Turn).where(Turn.campaign_id == cid)).all()) == turns_before
        assert session.exec(select(NpcMemory).where(NpcMemory.campaign_id == cid)).first() is None
        assert faction_lines(session, cid) == ()
        assert (
            session.exec(
                select(ActionRequest).where(ActionRequest.idempotency_key == "t-0002")
            ).first()
            is None
        )
        _turn(session, cid, "t-0003", facts=("The gate is old", "The mill is quiet"))
        assert _state(session, cid)[1][-1] == "The mill is quiet"


def test_what_changed_hands_goes_back_too(engine) -> None:
    with Session(engine) as session:
        cid = _ready(session)
        hero = session.exec(select(Character).where(Character.campaign_id == cid)).first()
        assert hero
        hero.inventory_json = json.dumps(["rope", "30000 gp"])
        session.add(hero)
        quest = Quest(campaign_id=cid, title="The Mill", objective="Look into it.", status="active")
        session.add(quest)
        session.commit()
        _turn(session, cid, "i-0001", items_gained=("silver key",), items_lost=("30000 gp",),
              quest_started="The Flying Barrel", quest_objective="Fly.")  # fmt: skip
        quest.status = "complete"
        session.add(quest)
        session.commit()
        assert why_it_stands(session, cid) == ""
        assert retell_last(session, cid) == {"action": "Act."}
        session.refresh(hero)
        assert json.loads(hero.inventory_json) == ["rope", "30000 gp"]
        quests = session.exec(select(Quest).where(Quest.campaign_id == cid)).all()
        assert "The Flying Barrel" not in {one.title for one in quests}
        assert next(one for one in quests if one.title == "The Mill").status == "active"


def test_a_stake_in_a_venture_can_be_taken_back(engine) -> None:
    from dndllm26.game.play import persist_narrative, prepare_action
    from dndllm26.game.types import WorldUpdate
    from dndllm26.game.ventures import _offers, at_work
    from tests.game.test_fortunes import _rich

    with Session(engine) as session:
        cid, hero = _rich(session, "500 gp")
        one = _offers(session, cid)[0]
        move = f"I put 100 gold into {one.title}, {one.who}'s plan."
        ready = prepare_action(session, campaign_id=cid, idempotency_key=move, action=move)
        update = WorldUpdate(
            location="Phandalin market square",
            objective="",
            summary="",
            choices=("Go.",),
            said=move,
        )
        persist_narrative(
            session, request_id=ready.request_id, world_update=update, dm_text=f"{one.who} nods."
        )
        session.commit()
        assert len(at_work(session, cid)) == 1
        retell_last(session, cid)
        session.refresh(hero)
        assert at_work(session, cid) == [] and json.loads(hero.inventory_json) == ["500 gp"]


@pytest.mark.parametrize(
    ("line", "why"),
    [
        ("A letter from Tam Weir (d20: 20). Salt on Your Barges: 2,720 gp.", "dice have had"),
        ("The week's takings from your 19 businesses: 11,038 gp.", "dice have had"),
        ("Encounter check: 16 on a d20. The road is quiet.", "trouble on the road"),
    ],
)
def test_what_the_dice_said_stands(engine, line: str, why: str) -> None:
    with Session(engine) as session:
        cid = _ready(session)
        _turn(session, cid, "d-0001")
        session.add(Turn(campaign_id=cid, speaker="System", content=line))
        session.commit()
        assert why in why_it_stands(session, cid)
        with pytest.raises(ConflictError, match=why):
            retell_last(session, cid)


def test_a_wound_stands(engine) -> None:
    with Session(engine) as session:
        cid = _ready(session)
        _turn(session, cid, "w-0001")
        hero = session.exec(select(Character).where(Character.campaign_id == cid)).first()
        assert hero
        hero.current_hp -= 1
        session.add(hero)
        session.commit()
        with pytest.raises(ConflictError, match="hurt"):
            retell_last(session, cid)


def test_somebody_who_left_comes_back_as_they_were(engine) -> None:
    with Session(engine) as session:
        cid = _ready(session)
        friend = Character(
            campaign_id=cid, name="Dorn", level=14, max_hp=90, current_hp=80, strength=20
        )
        session.add(friend)
        session.commit()
        was = friend.id
        _turn(session, cid, "c-0001")
        session.delete(session.get(Character, was))
        session.commit()
        retell_last(session, cid)
        back = session.get(Character, was)
        assert back is not None and (back.name, back.level, back.strength, back.current_hp) == (
            "Dorn",
            14,
            20,
            80,
        )


def test_a_scene_with_a_dice_roll_cannot_be_retold(engine) -> None:
    from dndllm26.game.play import create_pending_roll, prepare_action
    from dndllm26.game.schemas import RollDecisionOutput

    with Session(engine) as session:
        cid = _ready(session)
        prep = prepare_action(session, campaign_id=cid, idempotency_key="r-0001",
                              action="I climb.", prompt_history_limit=10, stale_seconds=900)  # fmt: skip
        create_pending_roll(
            session,
            request_id=prep.request_id,
            decision=RollDecisionOutput(
                requires_roll=True, ability="Strength", skill="Athletics", dc=10, reason="Climb"
            ),
        )
        session.commit()
        with pytest.raises(ConflictError, match="dice"):
            retell_last(session, cid)


def test_nothing_to_retell_at_the_start(engine) -> None:
    with Session(engine) as session:
        cid = _ready(session)
        with pytest.raises(ConflictError):
            retell_last(session, cid)


def test_only_the_latest_snapshot_is_kept(engine) -> None:
    from dndllm26.db.models import GameEvent

    with Session(engine) as session:
        cid = _ready(session)
        _turn(session, cid, "k-0001")
        _turn(session, cid, "k-0002")
        snapshots = session.exec(
            select(GameEvent).where(GameEvent.event_type == "turn_snapshot")
        ).all()
    assert len(snapshots) == 1


def test_retell_route(settings) -> None:
    from fastapi.testclient import TestClient

    from dndllm26.main import create_app

    with TestClient(create_app(settings)) as client:
        resources = client.app.state.resources
        with Session(resources.engine) as session:
            cid = _ready(session)
        assert client.post(f"/api/campaigns/{cid}/retell").status_code == 409
        with Session(resources.engine) as session:
            _turn(session, cid, "route-0001")
        response = client.post(f"/api/campaigns/{cid}/retell")
    assert response.status_code == 200 and response.json() == {"action": "Act."}


def test_a_note_for_the_retelling_reaches_the_gm_once(engine) -> None:
    from dndllm26.game.campaigns import add_event, build_campaign_context
    from dndllm26.game.prompts import build_dm_prompt
    from dndllm26.game.retell import add_retell_note
    from tests.game.party import make_party

    with Session(engine) as session:
        cid = make_party(session)
        add_retell_note(session, cid, "  Make Mara friendlier, and less gore.  ")
        context = build_campaign_context(session, cid, turn_limit=4)
        _system, user = build_dm_prompt(context, "I knock.", [])
        assert "Make Mara friendlier, and less gore." in user
        add_event(session, cid, "dm_response", {"text": "Mara smiles."})  # the retold scene
        session.commit()
        later = build_campaign_context(session, cid, turn_limit=4)
    assert later.world.retell_note == ""
