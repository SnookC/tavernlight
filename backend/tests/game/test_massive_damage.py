"""Real rules: when a blow takes a hero to 0 HP and the damage left over is at least their hit
point maximum, they die outright, no death saves. The story already did this; fights now too."""

from __future__ import annotations

from types import SimpleNamespace

from dndllm26.game.combat import massive_damage_kills


def _hero(hp: int, max_hp: int):
    return SimpleNamespace(side="party", current_hp=hp, max_hp=max_hp)


def test_a_blow_past_twice_the_hit_points_kills() -> None:
    assert massive_damage_kills(_hero(4, 9), 13)  # 9 left over >= 9 max
    assert not massive_damage_kills(_hero(4, 9), 12)  # 8 left over
    assert not massive_damage_kills(_hero(9, 9), 13)


def test_foes_are_not_counted() -> None:
    assert not massive_damage_kills(SimpleNamespace(side="enemy", current_hp=1, max_hp=5), 50)


def test_a_huge_hit_in_a_fight_kills_outright(engine, monkeypatch) -> None:

    from sqlmodel import Session, select

    from dndllm26.db.models import Combatant, FallenHero
    from dndllm26.game import combat
    from tests.game.test_barbarian_paladin import _fight

    class Max:
        def randint(self, _low: int, high: int) -> int:
            return high

    real = combat.roll_formula
    monkeypatch.setattr(combat, "roll_formula", lambda f, *a, **k: real(f, random_source=Max()))
    with Session(engine) as session:
        encounter, me = _fight(session, "Wizard", level=1)
        hero = next(
            c
            for c in session.exec(
                select(Combatant).where(Combatant.encounter_id == encounter.id)
            ).all()
            if c.side == "party"
        )
        hero.current_hp, hero.max_hp = 2, 6
        hero.initiative = 1
        foe = next(
            c
            for c in session.exec(
                select(Combatant).where(Combatant.encounter_id == encounter.id)
            ).all()
            if c.side == "enemy"
        )
        foe.damage_formula, foe.attack_bonus, foe.initiative = "2d8+4", 20, 99
        encounter.turn_index = 0
        session.add_all([hero, foe, encounter])
        session.commit()
        events: list[str] = []
        combat._run_automatic_turns(session, encounter, events)
        session.refresh(hero)
        assert hero.defeated, events
        assert any("outright" in e for e in events), events
        assert session.exec(select(FallenHero)).first() is not None
