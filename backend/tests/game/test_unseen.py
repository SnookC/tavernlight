"""Attacking from hiding: advantage, and it gives you away. Attacking someone hidden:
disadvantage. Companions and foes follow the same rule as the player."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.db.models import Combatant, Turn
from dndllm26.game import combat
from dndllm26.game.combat import _run_automatic_turns, start_encounter, unseen_attack
from dndllm26.game.dice import roll_formula
from tests.game.party import make_party
from tests.game.test_ambush import Rolls, _trouble
from tests.game.test_inspiration import _ready
from tests.game.test_surprise_counterspell import _roll


def _c(name: str, *conditions: str) -> Combatant:
    return Combatant(encounter_id=1, name=name, side="party", initiative=1, max_hp=9, current_hp=9,
                     armor_class=12, conditions_json=json.dumps(conditions))  # fmt: skip


@pytest.mark.parametrize(
    ("actor", "target", "kept"),
    [((), (), 8), (("hidden",), (), 15), ((), ("hidden",), 3), (("hidden",), ("hidden",), 8)],
)
def test_hidden_attackers_and_targets(actor, target, kept) -> None:
    second = 15 if "hidden" in actor else 3
    first = roll_formula("1d20+4", random_source=Rolls(8))
    roll = unseen_attack(_c("A", *actor), _c("B", *target), first, dice=Rolls(second))
    assert roll.rolls == [kept] and roll.total == kept + 4


def _fighters(session: Session, encounter) -> list[Combatant]:
    return list(session.exec(select(Combatant).where(Combatant.encounter_id == encounter.id)))


def test_companions_give_themselves_away_when_they_act(engine) -> None:
    with Session(engine) as session:
        campaign_id = make_party(session, companions=2)
        _roll(session, campaign_id, "Stealth", "success")
        encounter = start_encounter(session, campaign_id, ["ogre"])
        for item in _fighters(session, encounter):
            item.max_hp = item.current_hp = 500
            session.add(item)
        session.commit()
        _run_automatic_turns(session, encounter, [])
        allies = [c for c in _fighters(session, encounter) if c.name.startswith("Ally")]
        assert allies and not any("hidden" in json.loads(c.conditions_json) for c in allies)


@pytest.mark.real_initiative
def test_whoever_acts_before_the_hero_is_no_longer_hidden_or_surprised(engine, monkeypatch) -> None:
    with Session(engine) as session:
        campaign_id = make_party(session, companions=1)
        _roll(session, campaign_id, "Stealth", "success")
        monkeypatch.setattr(combat, "FIGHT_DICE", Rolls(1, 20, 19, 19))  # hero last
        encounter = start_encounter(session, campaign_id, ["ogre"])
        session.commit()
        for item in _fighters(session, encounter):
            held = json.loads(item.conditions_json)
            assert ("hidden" in held) is (item.name == "Ash")
            assert "surprised" not in held


def test_the_ambush_stays_in_the_story(engine, monkeypatch) -> None:
    with Session(engine) as session:
        campaign_id, hero = _ready(session)
        hero.wisdom = 8
        session.add(hero)
        _trouble(session, campaign_id)
        monkeypatch.setattr(combat, "FIGHT_DICE", Rolls(18, 10, 20, 3))
        encounter = start_encounter(session, campaign_id, ["bandit"])
        encounter.status = "victory"
        session.add(encounter)
        session.commit()
        lines = session.exec(select(Turn.content).where(Turn.speaker == "System")).all()
        assert sum(line.startswith("Ambush!") for line in lines) == 1
        # The same trouble can't spring a second ambush.
        monkeypatch.setattr(combat, "FIGHT_DICE", Rolls(18, 10, 20, 3))
        start_encounter(session, campaign_id, ["bandit"])
        lines = session.exec(select(Turn.content).where(Turn.speaker == "System")).all()
        assert sum(line.startswith("Ambush!") for line in lines) == 1
