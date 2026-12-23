"""Help in a fight: distract a foe so a companion's next attack on it has advantage."""

from __future__ import annotations

import json

from sqlmodel import Session, select

from dndllm26.db.models import Character, Combatant
from dndllm26.game import combat
from dndllm26.game.combat import encounter_detail
from tests.game.party import make_party
from tests.game.test_bonus_actions import _act


def _fight(session: Session, companions: int):
    cid = make_party(session, companions=companions)
    for character in session.exec(select(Character).where(Character.campaign_id == cid)):
        character.max_hp = character.current_hp = 300
        session.add(character)
    session.commit()
    encounter = combat.start_encounter(session, cid, ["ogre"])
    foe = session.exec(
        select(Combatant).where(Combatant.encounter_id == encounter.id, Combatant.side == "enemy")
    ).first()
    foe.current_hp = foe.max_hp = 500
    session.add(foe)
    session.commit()
    return encounter, foe


def test_help_needs_a_friend_to_help(engine) -> None:
    with Session(engine) as session:
        encounter, _foe = _fight(session, companions=0)
        ids = {a["id"] for a in encounter_detail(session, encounter.campaign_id)["legal_actions"]}
    assert "help" not in ids


def test_helping_marks_the_foe_for_a_companion(engine) -> None:
    with Session(engine) as session:
        encounter, foe = _fight(session, companions=1)
        legal = {
            a["id"]: a for a in encounter_detail(session, encounter.campaign_id)["legal_actions"]
        }
        assert legal["help"]["requires_target"] is True
        events = _act(session, encounter, "help", "help-1", target_id=foe.id)
        assert any("distracts" in e for e in events)


def test_a_companion_strikes_a_distracted_foe_with_advantage() -> None:
    class Rolls:
        def __init__(self, *values: int) -> None:
            self.values = list(values)

        def randint(self, _low: int, _high: int) -> int:
            return self.values.pop(0)

    foe = Combatant(encounter_id=1, name="Ogre", side="enemy", initiative=1, max_hp=50,
                    current_hp=50, armor_class=11, conditions_json=json.dumps(["distracted"]))  # fmt: skip
    ally = Combatant(encounter_id=1, name="Mara", side="party", initiative=1, max_hp=20,
                     current_hp=20, armor_class=14, attack_bonus=4)  # fmt: skip
    events: list[str] = []
    natural = combat.helped_attack_roll(ally, foe, events, dice=Rolls(3, 17))
    assert natural == 17
    assert "distracted" not in json.loads(foe.conditions_json)
    assert any("advantage" in e for e in events)
    assert combat.helped_attack_roll(ally, foe, [], dice=Rolls(3, 17)) == 3  # used up
