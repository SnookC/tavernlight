"""Groups remember the hero too: the City Watch, a thieves' guild, a village."""

from __future__ import annotations

from sqlmodel import Session

from dndllm26.game.factions import faction_journal, faction_lines, record_factions
from dndllm26.game.schemas import WorldUpdateOutput
from tests.game.test_gm_quests import _ready


def test_the_newest_word_on_a_group_wins_and_the_reasons_build_up(engine) -> None:
    with Session(engine) as session:
        cid = _ready(session)
        record_factions(session, cid, ("City Watch: wary - you drew steel on a guard",))
        record_factions(session, cid, ("Thieves' Guild: friendly - you kept quiet about them",))
        record_factions(
            session,
            cid,
            ("the city watch: hostile - you fled from a guard", "Nonsense line", "Elves: great"),
        )
        assert faction_lines(session, cid) == (
            "City Watch: hostile (you fled from a guard)",
            "Thieves' Guild: friendly (you kept quiet about them)",
        )
        journal = faction_journal(session, cid)
    assert journal[0] == {
        "name": "City Watch",
        "attitude": "hostile",
        "notes": ["you drew steel on a guard", "you fled from a guard"],
    }
    assert [entry["name"] for entry in journal] == ["City Watch", "Thieves' Guild"]


def test_the_party_is_not_a_faction(engine) -> None:
    from dndllm26.db.models import Character
    from sqlmodel import select

    with Session(engine) as session:
        cid = _ready(session)
        hero = session.exec(select(Character).where(Character.campaign_id == cid)).first()
        record_factions(session, cid, (f"{hero.name}: friendly - likes herself",))
        assert faction_lines(session, cid) == ()


def test_the_gm_hears_how_groups_regard_the_hero(engine) -> None:
    from dndllm26.game.campaigns import build_campaign_context
    from dndllm26.game.prompts import build_dm_prompt, build_world_update_messages

    with Session(engine) as session:
        cid = _ready(session)
        record_factions(session, cid, ("City Watch: hostile - you attacked a guard",))
        session.commit()
        context = build_campaign_context(session, cid, turn_limit=10)
        _, story = build_dm_prompt(context, "Look.", [])
        _, helper = build_world_update_messages("A guard spots you.", context.world)
    assert "How groups regard the hero: City Watch: hostile (you attacked a guard)" in story
    assert "faction_standing" in helper


def test_the_world_update_carries_group_standing() -> None:
    update = WorldUpdateOutput(
        location="Gate",
        objective="Go",
        summary="A guard spots you.",
        choices=["Run", "Talk", "Hide"],
        faction_standing=["City Watch: hostile - you attacked a guard"],
    )
    assert update.faction_standing == ["City Watch: hostile - you attacked a guard"]
