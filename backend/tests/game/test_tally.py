from __future__ import annotations

import json

from sqlmodel import Session

from dndllm26.db.models import Campaign, Combatant, DiceRoll, Encounter, GameEvent, Turn
from dndllm26.game.tally import campaign_tally


def test_the_tally_counts_moves_fights_foes_dice_and_coin(engine) -> None:
    with Session(engine) as session:
        campaign = Campaign(title="Tally", setting="A road.", tone="grim")
        session.add(campaign)
        session.flush()
        cid = campaign.id
        for speaker in ("DM", "Player", "DM", "Player", "Roll", "Player"):
            session.add(Turn(campaign_id=cid, speaker=speaker, content="x"))
        won = Encounter(campaign_id=cid, name="Ambush", status="victory")
        ran = Encounter(campaign_id=cid, name="Ogre", status="fled")
        session.add_all([won, ran])
        session.flush()
        for name, defeated, resources in [
            ("Bandit", True, {}),
            ("Bandit", True, {"fled": True}),
            ("Ogre", False, {}),
        ]:
            session.add(
                Combatant(
                    encounter_id=won.id if name == "Bandit" else ran.id,
                    name=name,
                    side="enemy",
                    initiative=10,
                    max_hp=10,
                    current_hp=0 if defeated else 10,
                    armor_class=12,
                    attack_bonus=3,
                    damage_formula="1d6",
                    defeated=defeated,
                    resources_json=json.dumps(resources),
                )
            )
        for formula, rolls in [
            ("1d20+5", [20]),
            ("2d20kh1+3", [1, 20]),
            ("1d20+1", [1]),
            ("2d20kh1+3", [1, 1]),
            ("2d6", [1, 1]),
        ]:
            session.add(
                DiceRoll(campaign_id=cid, formula=formula, rolls_json=json.dumps(rolls), total=0)
            )
        # A dodge's d20 can't fail, so a 20 on it isn't a lucky roll.
        session.add(DiceRoll(campaign_id=cid, formula="1d20", rolls_json="[20]", total=20, dc=1))
        session.add(
            GameEvent(
                campaign_id=cid,
                event_type="loot_found",
                payload_json=json.dumps({"items": ["12 sp", "3 gp", "healing potion"]}),
            )
        )
        session.commit()
        tally = campaign_tally(session, cid)
    assert tally.pop("fortune") >= 0  # what's in the purse; the find above was only an event
    assert tally == {
        "moves": 3,
        "fights_won": 1,
        "fights_fled": 1,
        "foes_defeated": 1,
        "natural_20s": 2,
        "natural_1s": 2,
        "gold_found": 4,
    }
