"""Real rules for damage spells: foes caught by Fireball, Cone of Cold and the like make a saving
throw against the caster's spell save DC and take half damage on a success. They used to take
full damage every time. Magic Missile still always hits in full."""

from __future__ import annotations


import pytest
from sqlmodel import Session, select

from dndllm26.db.models import Combatant
from dndllm26.game.catalog import COMBAT_ACTIONS
from dndllm26.game.combat import HALF_ON_SAVE
from tests.game.test_barbarian_paladin import _fight
from tests.game.test_bonus_actions import _act


def test_the_book_save_spells_are_listed() -> None:
    assert {"fireball", "cone_of_cold", "lightning_bolt", "meteor_swarm", "finger_of_death",
            "moonbeam", "spirit_guardians", "breath_weapon"} <= HALF_ON_SAVE  # fmt: skip
    assert "magic_missile" not in HALF_ON_SAVE
    assert all(
        COMBAT_ACTIONS[key]["kind"] in {"area_damage", "auto_damage"} for key in HALF_ON_SAVE
    )


def _blast(engine, monkeypatch, saved: bool, spell: str, klass: str, level: int):
    from dndllm26.game import bosses

    monkeypatch.setattr(bosses, "_foe_save_roll", lambda *a, **k: 99 if saved else -99)
    with Session(engine) as session:
        encounter, _hero = _fight(session, klass, level=level)
        foes = [
            c
            for c in session.exec(
                select(Combatant).where(Combatant.encounter_id == encounter.id)
            ).all()
            if c.side == "enemy"
        ]
        for foe in foes:
            foe.max_hp = foe.current_hp = 300
            session.add(foe)
        session.commit()
        events = _act(session, encounter, spell, f"{spell}-{saved}", target_id=foes[0].id, total=40)
        session.refresh(foes[0])
        return 300 - foes[0].current_hp, events


@pytest.mark.parametrize(
    ("spell", "klass", "level"), [("fireball", "Wizard", 5), ("finger_of_death", "Warlock", 13)]
)
def test_a_save_halves_the_damage(engine, monkeypatch, spell, klass, level) -> None:
    full, _ = _blast(engine, monkeypatch, False, spell, klass, level)
    half, events = _blast(engine, monkeypatch, True, spell, klass, level)
    assert half == full // 2, (full, half, events)
    assert any("half" in e for e in events), events


def test_magic_missile_never_halves(engine, monkeypatch) -> None:
    full, _ = _blast(engine, monkeypatch, False, "magic_missile", "Wizard", 3)
    same, _ = _blast(engine, monkeypatch, True, "magic_missile", "Wizard", 3)
    assert full == same
