from __future__ import annotations

import json

from sqlmodel import Session

from dndllm26.db.models import Campaign, Combatant, Encounter
from dndllm26.game.bestiary import foes_faced


def _foe(session, encounter_id, key, **state):
    resources = {"enemy_key": key, **{k: True for k in ("fled", "surrendered") if state.get(k)}}
    session.add(
        Combatant(
            encounter_id=encounter_id,
            name=key.title(),
            side="enemy",
            initiative=1,
            max_hp=11,
            current_hp=0,
            armor_class=12,
            defeated=state.get("defeated", True),
            resources_json=json.dumps(resources),
        )
    )


def test_foes_faced_counts_each_kind_and_reveals_numbers_after_two_kills(engine) -> None:
    with Session(engine) as session:
        campaign = Campaign(title="B", setting="x", tone="grim")
        session.add(campaign)
        session.flush()
        first = Encounter(campaign_id=campaign.id, name="One", status="victory")
        second = Encounter(campaign_id=campaign.id, name="Two", status="victory")
        session.add_all([first, second])
        session.flush()
        _foe(session, first.id, "bandit")
        _foe(session, first.id, "bandit", fled=True)
        _foe(session, second.id, "bandit")
        _foe(session, second.id, "bandit", surrendered=True)
        _foe(session, second.id, "wolf")
        session.commit()
        faced = {row["name"]: row for row in foes_faced(session, campaign.id)}
    bandit = faced["Bandit"]
    assert (bandit["met"], bandit["defeated"], bandit["fled"], bandit["surrendered"]) == (
        4,
        2,
        1,
        1,
    )
    assert bandit["known"] == "About 11 HP, AC 12, hits for 1d6+1."
    assert faced["Wolf"]["known"].startswith(
        "Hunts in packs"
    )  # tricks are noted from the first meeting
    assert list(faced) == ["Bandit", "Wolf"]  # most met first
