"""NPCs remember how they feel about the hero, and the GM plays them that way."""

from __future__ import annotations

from sqlmodel import Session, select

from dndllm26.db.models import CampaignOpening, Character, NpcMemory
from dndllm26.game.campaigns import build_campaign_context
from dndllm26.game.npc_memory import parse_attitude
from dndllm26.game.play import persist_narrative, prepare_action
from dndllm26.game.prompts import build_dm_prompt, build_world_update_messages
from dndllm26.game.types import WorldUpdate
from tests.game.party import make_party


def _ready(session: Session) -> int:
    campaign_id = make_party(session, companions=0)
    opening = session.exec(
        select(CampaignOpening).where(CampaignOpening.campaign_id == campaign_id)
    ).one()
    opening.status = "complete"
    session.add(opening)
    session.commit()
    return campaign_id


def _turn(session: Session, campaign_id: int, key: str, *attitudes: str) -> None:
    action = prepare_action(
        session,
        campaign_id=campaign_id,
        idempotency_key=key,
        action="Act.",
        prompt_history_limit=10,
        stale_seconds=900,
    )
    update = WorldUpdate(
        location="Gate",
        objective="Get in",
        summary="Things happen.",
        choices=("Go on.",),
        npc_attitudes=attitudes,
    )
    persist_narrative(session, request_id=action.request_id, dm_text="Story.", world_update=update)
    session.commit()


def _memory(session: Session, campaign_id: int) -> list[tuple[str, str]]:
    return [
        (row.name, row.attitude)
        for row in session.exec(
            select(NpcMemory).where(NpcMemory.campaign_id == campaign_id).order_by(NpcMemory.id)
        ).all()
    ]


def test_parse_reads_name_feeling_and_reason() -> None:
    assert parse_attitude("Mara: friendly - you returned her lantern cloth") == (
        "Mara",
        "friendly",
        "you returned her lantern cloth",
    )
    assert parse_attitude("Captain Holt: suspicious because you lied about your name") == (
        "Captain Holt",
        "wary",
        "you lied about your name",
    )
    assert parse_attitude("Grista: grateful") == ("Grista", "friendly", "")


def test_parse_skips_a_negated_feeling() -> None:
    assert parse_attitude("Mara: no longer hostile, now wary - you paid the fine") == (
        "Mara",
        "wary",
        "you paid the fine",
    )
    assert parse_attitude("Holt: not friendly at all") is None


def test_parse_ignores_lines_without_a_feeling_or_name() -> None:
    assert parse_attitude("A quiet moment passes.") is None
    assert parse_attitude("Mara: tired and old") is None
    assert parse_attitude(": friendly - nobody") is None


def test_the_story_records_and_updates_feelings(engine) -> None:
    with Session(engine) as session:
        campaign_id = _ready(session)
        _turn(session, campaign_id, "n-0001", "Mara: friendly - you returned her cloth")
        _turn(session, campaign_id, "n-0002", "Holt: hostile - you punched him")
        _turn(session, campaign_id, "n-0003", "mara: wary - you were seen with Holt's enemies")
        assert _memory(session, campaign_id) == [("Mara", "wary"), ("Holt", "hostile")]
        mara = session.exec(select(NpcMemory).where(NpcMemory.name == "Mara")).one()
        assert "you returned her cloth" in mara.notes_json
        assert "you were seen with Holt's enemies" in mara.notes_json


def test_the_heroes_themselves_are_never_npcs(engine) -> None:
    with Session(engine) as session:
        campaign_id = _ready(session)
        hero = session.exec(select(Character).where(Character.campaign_id == campaign_id)).first()
        assert hero is not None
        _turn(session, campaign_id, "n-0001", f"{hero.name}: friendly - likes themself")
        assert _memory(session, campaign_id) == []


def test_only_the_last_three_reasons_are_kept(engine) -> None:
    with Session(engine) as session:
        campaign_id = _ready(session)
        for number in range(5):
            _turn(session, campaign_id, f"n-000{number}", f"Mara: friendly - kindness {number}")
        mara = session.exec(select(NpcMemory).where(NpcMemory.name == "Mara")).one()
        assert "kindness 1" not in mara.notes_json
        assert "kindness 4" in mara.notes_json and "kindness 2" in mara.notes_json


def test_the_gm_sees_how_npcs_feel_and_is_asked_to_track_it(engine) -> None:
    with Session(engine) as session:
        campaign_id = _ready(session)
        _turn(session, campaign_id, "n-0001", "Holt: hostile - you punched him")
        context = build_campaign_context(session, campaign_id, turn_limit=10)
        assert context.world.npc_feelings == ("Holt: hostile (you punched him)",)
        system, story = build_dm_prompt(context, "I wave at Holt.", [])
        assert "How NPCs feel about the hero: Holt: hostile (you punched him)" in story
        assert "consistent with how they feel" in system
        _system, helper = build_world_update_messages("Story.", context.world)
        assert "npc_attitudes" in helper and "Holt: hostile (you punched him)" in helper


def test_the_journal_lists_the_people_you_have_met(engine) -> None:
    from dndllm26.game.campaigns import campaign_detail

    with Session(engine) as session:
        campaign_id = _ready(session)
        _turn(session, campaign_id, "n-0001", "Mara: loyal - you saved her son")
        detail = campaign_detail(session, campaign_id, turn_limit=20)
        assert detail["npcs"] == [
            {"name": "Mara", "attitude": "loyal", "note": "you saved her son"}
        ]
