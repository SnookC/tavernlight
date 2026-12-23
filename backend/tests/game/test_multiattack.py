"""Big monsters attack more than once a turn, as their stat blocks say."""

from __future__ import annotations

from sqlmodel import Session, select

from dndllm26.db.models import Character
from dndllm26.game.catalog import ENEMIES
from dndllm26.game.combat import attacks_for
from tests.game.party import make_party


def test_stat_blocks_give_multiattack() -> None:
    assert ENEMIES["troll"].get("attacks") == 3
    assert ENEMIES["veteran"].get("attacks") == 2
    assert ENEMIES["bandit"].get("attacks", 1) == 1


def test_a_troll_strikes_three_times_in_a_real_round(engine, monkeypatch) -> None:
    from dndllm26.game import combat

    class High:
        def randint(self, _low: int, high: int) -> int:
            return high

    real = combat.roll_formula
    monkeypatch.setattr(combat, "roll_formula", lambda f, *a, **k: real(f, random_source=High()))
    monkeypatch.setattr(combat, "regenerate", lambda *a, **k: None)
    with Session(engine) as session:
        cid = make_party(session, companions=0)
        for member in session.exec(select(Character).where(Character.campaign_id == cid)).all():
            member.level, member.max_hp, member.current_hp = 10, 500, 500
            session.add(member)
        session.commit()
        encounter = combat.start_encounter(session, cid, ["troll"])
        troll = next(c for c in combat._combatants(session, encounter.id) if c.side == "enemy")
        assert attacks_for(troll) == 3
        events: list[str] = []
        combat._run_automatic_turns(session, encounter, events)
    assert sum(e.startswith("Troll hits") for e in events) == 3


def test_a_level_five_companion_fighter_gets_extra_attack(engine, monkeypatch) -> None:
    from dndllm26.game import combat

    class High:
        def randint(self, _low: int, high: int) -> int:
            return high

    real = combat.roll_formula
    monkeypatch.setattr(combat, "roll_formula", lambda f, *a, **k: real(f, random_source=High()))
    with Session(engine) as session:
        cid = make_party(session, companions=1)
        for member in session.exec(select(Character).where(Character.campaign_id == cid)).all():
            member.level, member.max_hp, member.current_hp = 5, 500, 500
            if member.role != "protagonist":
                member.character_class = "Fighter"
            session.add(member)
        session.commit()
        encounter = combat.start_encounter(session, cid, ["ogre"])
        foe = next(c for c in combat._combatants(session, encounter.id) if c.side == "enemy")
        foe.max_hp = foe.current_hp = 500
        session.add(foe)
        session.flush()
        events: list[str] = []
        combat._run_automatic_turns(session, encounter, events)
    assert sum(e.startswith("Ally0 hits") for e in events) == 2
