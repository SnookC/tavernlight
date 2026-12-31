"""Weather in fights: fog hides your back line from archers; storms feed Call Lightning."""

from __future__ import annotations

import json

from dndllm26.db.models import Combatant
from dndllm26.game.combat import enemy_target, weather_effects


def test_weather_effects_outdoors_only() -> None:
    assert weather_effects("thick fog", "The King's Road") == {"fog"}
    assert weather_effects("a thunderstorm", "Open Fields") == {"storm", "rain"}
    assert weather_effects("a thunderstorm", "The Stonehill Inn") == set()
    assert weather_effects("thick fog", "Wave Echo Cave") == set()
    assert weather_effects("clear skies", "Fields") == set()


def test_in_fog_archers_cannot_pick_out_the_weak() -> None:
    goblin = Combatant(
        encounter_id=1,
        name="Goblin",
        side="enemy",
        initiative=1,
        max_hp=7,
        current_hp=7,
        armor_class=15,
        resources_json=json.dumps({"enemy_key": "goblin", "fogbound": True}),
    )
    front = Combatant(
        encounter_id=1,
        name="Tank",
        side="party",
        initiative=1,
        max_hp=30,
        current_hp=30,
        armor_class=18,
        lane="front",
    )
    back = Combatant(
        encounter_id=1,
        name="Mage",
        side="party",
        initiative=1,
        max_hp=6,
        current_hp=6,
        armor_class=12,
        lane="back",
    )
    assert enemy_target(goblin, [front, back]) is front
    goblin.resources_json = json.dumps({"enemy_key": "goblin"})
    assert enemy_target(goblin, [front, back]) is back


def test_a_storm_strengthens_call_lightning(engine, monkeypatch) -> None:
    from sqlmodel import Session, select

    from dndllm26.db.models import WorldState
    from dndllm26.game import combat
    from dndllm26.game.combat import start_encounter
    from tests.game.party import make_party

    monkeypatch.setattr(combat, "sky_now", lambda session, campaign_id: "a thunderstorm")
    with Session(engine) as session:
        campaign_id = make_party(session, companions=0)
        state = session.exec(
            select(WorldState).where(WorldState.campaign_id == campaign_id)
        ).first()
        state.current_location = "Open Fields"
        session.add(state)
        session.commit()
        encounter = start_encounter(session, campaign_id, ["goblin"])
        session.commit()
        hero = session.exec(
            select(Combatant).where(
                Combatant.encounter_id == encounter.id, Combatant.side == "party"
            )
        ).one()
        assert json.loads(hero.resources_json).get("storm") is True


def test_call_lightning_in_a_storm_adds_a_die(engine, monkeypatch) -> None:
    from sqlmodel import Session, select

    from dndllm26.db.models import DiceRoll
    from dndllm26.game import combat
    from dndllm26.game.combat import apply_combat_roll, prepare_combat_action, start_encounter
    from tests.game.test_barbarian_paladin import _fight

    class Fours:
        def randint(self, _low: int, high: int) -> int:
            return min(4, high)

    from dndllm26.game import spell_effects

    real = combat.roll_formula
    monkeypatch.setattr(combat, "roll_formula", lambda f, *a, **k: real(f, random_source=Fours()))
    monkeypatch.setattr(
        spell_effects, "_foe_save_roll", lambda *a, **k: -99
    )  # the foe fails its save
    with Session(engine) as session:
        first, me = _fight(session, "Druid", level=5)
        first.status = "victory"
        session.add(first)
        session.commit()
        encounter = start_encounter(session, first.campaign_id, ["thug"])
        session.commit()
        party = session.exec(
            select(Combatant).where(
                Combatant.encounter_id == encounter.id, Combatant.side == "party"
            )
        ).one()
        party.resources_json = json.dumps({**json.loads(party.resources_json), "storm": True})
        ogre = session.exec(
            select(Combatant).where(
                Combatant.encounter_id == encounter.id, Combatant.side == "enemy"
            )
        ).one()
        ogre.current_hp = ogre.max_hp = 80
        session.add_all([party, ogre])
        session.commit()
        pending, _ = prepare_combat_action(
            session,
            campaign_id=encounter.campaign_id,
            encounter_id=encounter.id,
            idempotency_key="cl",
            action_id="call_lightning",
            target_id=ogre.id,
            destination_lane=None,
        )
        party = session.exec(
            select(Combatant).where(
                Combatant.encounter_id == encounter.id, Combatant.side == "party"
            )
        ).one()
        party.resources_json = json.dumps({**json.loads(party.resources_json), "storm": True})
        session.add(party)
        roll = DiceRoll(
            campaign_id=encounter.campaign_id,
            pending_roll_id=pending.id,
            formula=pending.formula,
            rolls_json="[4, 4, 4]",
            modifier=0,
            total=12,
            dc=pending.dc,
            outcome="success",
            reason=pending.reason,
        )
        session.add(roll)
        session.flush()
        events = apply_combat_roll(session, pending.id, roll)
        session.refresh(ogre)
        assert "The storm overhead feeds the lightning." in events
        assert ogre.current_hp == 80 - (12 + 4)
