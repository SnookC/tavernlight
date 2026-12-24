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


def test_a_companion_strikes_a_distracted_foe_with_advantage(engine) -> None:
    from dndllm26.game.edges import swing_edges
    from tests.game.party import make_party

    with Session(engine) as session:
        campaign_id = make_party(session, companions=1)
        encounter = combat.start_encounter(session, campaign_id, ["ogre"])
        everyone = combat._combatants(session, encounter.id)
        ogre = next(item for item in everyone if item.side == "enemy")
        ally = next(item for item in everyone if item.name.startswith("Ally"))
        combat._add_condition(ogre, "distracted")
        ogre.max_hp = ogre.current_hp = 500
        session.add(ogre)
        assert "Help" in swing_edges(ally, ogre, everyone, melee=True)[0]
        friend = session.get(Character, ally.character_id)
        friend.character_class = "Fighter"  # a cleric would spend the turn on Bless
        session.add(friend)
        events: list[str] = []
        combat._run_automatic_turns(session, encounter, events)
        assert any("takes the opening" in line for line in events)
        assert "distracted" not in json.loads(ogre.conditions_json)  # used up
