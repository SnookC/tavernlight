"""Big monsters attack more than once a turn, as their stat blocks say."""

from __future__ import annotations

from sqlmodel import Session, select

from dndllm26.db.models import Character
from dndllm26.game.catalog import ENEMIES
from dndllm26.game.combat import attacks_for
from tests.game.party import make_party


def test_stat_blocks_give_multiattack() -> None:
    assert ENEMIES["troll"].get("attacks") == 3
    assert ENEMIES["veteran"].get("attacks") == 3
    assert ENEMIES["bandit"].get("attacks", 1) == 1


def test_a_troll_strikes_three_times_in_a_real_round(engine, monkeypatch) -> None:
    from dndllm26.game import combat, edges

    class High:
        def randint(self, _low: int, high: int) -> int:
            return high

    real = combat.roll_formula
    for module in (combat, edges):
        monkeypatch.setattr(
            module, "roll_formula", lambda f, *a, **k: real(f, random_source=High())
        )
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
    from dndllm26.game import combat, edges

    class High:
        def randint(self, _low: int, high: int) -> int:
            return high

    real = combat.roll_formula
    for module in (combat, edges):
        monkeypatch.setattr(
            module, "roll_formula", lambda f, *a, **k: real(f, random_source=High())
        )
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


def test_the_heros_extra_attack_is_its_own_roll_and_finds_a_new_foe(engine) -> None:

    from dndllm26.game import combat

    class Rolls:
        def __init__(self, *values: int) -> None:
            self.values = list(values)

        def randint(self, _low: int, _high: int) -> int:
            return self.values.pop(0)

    with Session(engine) as session:
        cid = make_party(session, companions=0)
        for member in session.exec(select(Character).where(Character.campaign_id == cid)).all():
            member.level = 5
            session.add(member)
        session.commit()
        encounter = combat.start_encounter(session, cid, ["goblin", "goblin"])
        everyone = combat._combatants(session, encounter.id)
        hero = next(c for c in everyone if c.side == "party")
        first, second = [c for c in everyone if c.side == "enemy"]
        first.defeated, first.current_hp = True, 0
        session.add(first)
        session.flush()
        events: list[str] = []
        # natural 18 hits; weapon dice all 3s
        combat.extra_attack(session, encounter, hero, first, events, dice=Rolls(18, 3, 3, 3))
        assert second.current_hp < combat.ENEMIES["goblin"]["hp"]
        assert any("Extra Attack" in e and second.name in e for e in events)


def test_a_natural_twenty_from_a_monster_is_a_critical_hit_and_a_one_always_misses(
    engine, monkeypatch
) -> None:
    from dndllm26.game import combat, edges

    class Fixed:
        def __init__(self, value: int) -> None:
            self.value = value

        def randint(self, low: int, high: int) -> int:
            return max(low, min(high, self.value))

    real = combat.roll_formula
    for face, expect_crit, expect_hit in ((20, True, True), (1, False, False)):
        for module in (combat, edges):
            monkeypatch.setattr(
                module, "roll_formula", lambda f, *a, _v=face, **k: real(f, random_source=Fixed(_v))
            )
        with Session(engine) as session:
            cid = make_party(session, companions=0)
            for member in session.exec(select(Character).where(Character.campaign_id == cid)).all():
                member.max_hp = member.current_hp = 300
                member.armor_class = 1 if face == 1 else 30
                session.add(member)
            session.commit()
            encounter = combat.start_encounter(session, cid, ["bandit"])
            events: list[str] = []
            combat._run_automatic_turns(session, encounter, events)
            assert any("critical hit" in e for e in events) is expect_crit
            assert any(e.startswith("Bandit hits") for e in events) is expect_hit
