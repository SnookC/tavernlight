"""Foes who got away are remembered, so they can come back."""

from __future__ import annotations

import json

from sqlmodel import Session

from dndllm26.db.models import Campaign, Combatant, Encounter
from dndllm26.game.foes_at_large import foes_at_large


def _fight(session: Session, cid: int, name: str, status: str, foes: list[tuple[str, dict, bool]]):
    encounter = Encounter(campaign_id=cid, name=name, status=status)
    session.add(encounter)
    session.flush()
    for foe_name, resources, defeated in foes:
        session.add(
            Combatant(
                encounter_id=encounter.id, name=foe_name, side="enemy", initiative=1, max_hp=10,
                current_hp=0 if defeated else 10, armor_class=12, defeated=defeated,
                resources_json=json.dumps({"enemy_key": "bandit", **resources}),
            )
        )  # fmt: skip
    session.flush()


def test_foes_who_fled_or_were_left_standing_are_remembered(engine) -> None:
    with Session(engine) as session:
        campaign = Campaign(title="T", setting="S", tone="grim")
        session.add(campaign)
        session.flush()
        cid = campaign.id
        _fight(session, cid, "Conflict with Captain Rusk", "victory", [
            ("Captain Rusk", {"fled": True}, True),
            ("Bandit 1", {}, True),
            ("Bandit 2", {"surrendered": True}, True),
        ])  # fmt: skip
        _fight(
            session,
            cid,
            "Battle with Wolves",
            "fled",
            [("Wolf 1", {}, False), ("Wolf 2", {}, False)],
        )
        assert foes_at_large(session, cid) == [
            "Wolf 1 and Wolf 2 (you fled from them: Battle with Wolves)",
            "Captain Rusk (fled: Conflict with Captain Rusk)",
        ]
        # beaten later: no longer at large
        _fight(session, cid, "Conflict with Captain Rusk", "victory", [("Captain Rusk", {}, True)])
        assert foes_at_large(session, cid) == [
            "Wolf 1 and Wolf 2 (you fled from them: Battle with Wolves)"
        ]


def test_the_gm_hears_who_got_away(engine) -> None:
    from dndllm26.game.campaigns import build_campaign_context
    from dndllm26.game.prompts import build_dm_prompt
    from tests.game.test_gm_quests import _ready

    with Session(engine) as session:
        cid = _ready(session)
        _fight(
            session,
            cid,
            "Conflict with Captain Rusk",
            "victory",
            [("Captain Rusk", {"fled": True}, True)],
        )
        session.commit()
        _, story = build_dm_prompt(build_campaign_context(session, cid, turn_limit=10), "Look.", [])
    assert "Foes still at large: Captain Rusk (fled: Conflict with Captain Rusk)" in story


def test_named_foes_the_party_killed_or_captured_are_remembered(engine) -> None:
    from dndllm26.game.foes_at_large import fallen_foes, slain_names

    with Session(engine) as session:
        campaign = Campaign(title="T", setting="S", tone="grim")
        session.add(campaign)
        session.flush()
        cid = campaign.id
        _fight(session, cid, "Conflict with Captain Rusk", "victory", [
            ("Captain Rusk", {}, True),
            ("Bandit 1", {}, True),
            ("Sister Mave", {"surrendered": True}, True),
        ])  # fmt: skip
        assert fallen_foes(session, cid) == ["Captain Rusk (slain)", "Sister Mave (captured)"]
        assert slain_names(session, cid) == {"captain rusk"}


def test_the_gm_and_the_journal_know_the_slain(engine) -> None:
    from dndllm26.db.models import NpcMemory
    from dndllm26.game.campaigns import build_campaign_context
    from dndllm26.game.npc_memory import npc_feelings, npc_journal
    from dndllm26.game.prompts import build_dm_prompt
    from tests.game.test_gm_quests import _ready

    with Session(engine) as session:
        cid = _ready(session)
        session.add(NpcMemory(campaign_id=cid, name="Captain Rusk", attitude="hostile"))
        _fight(session, cid, "Conflict with Captain Rusk", "victory", [("Captain Rusk", {}, True)])
        session.commit()
        _, story = build_dm_prompt(build_campaign_context(session, cid, turn_limit=10), "Look.", [])
        assert "Foes the party has dealt with: Captain Rusk (slain)" in story
        assert "Captain Rusk: dead (slain by the party)" in npc_feelings(session, cid)
        assert npc_journal(session, cid)[0]["note"] == "Slain by the party."
