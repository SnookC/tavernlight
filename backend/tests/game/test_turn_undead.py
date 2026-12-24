"""Clerics can Turn Undead: skeletons, zombies and wights that fail a Wisdom save flee."""

from __future__ import annotations

from sqlmodel import Session, select

from dndllm26.db.models import Combatant
from dndllm26.game.action_help import describe_action
from dndllm26.game.combat import encounter_detail, turn_undead
from tests.game.test_barbarian_paladin import _fight
from tests.game.test_monster_traits import Rolls, _c


def test_failed_saves_send_the_undead_running_and_the_living_ignore_it() -> None:
    skeleton, zombie, bandit = _c("skeleton"), _c("zombie"), _c("bandit")
    events: list[str] = []
    turned = turn_undead([skeleton, zombie, bandit], dc=13, events=events, dice=Rolls(5, 18))
    assert turned == 1
    assert skeleton.defeated and not zombie.defeated and not bandit.defeated
    assert any("flees" in e for e in events)


def test_clerics_can_turn_undead_from_level_two(engine) -> None:
    with Session(engine) as session:
        encounter, _me = _fight(session, "Cleric", level=2)
        ids = {a["id"] for a in encounter_detail(session, encounter.campaign_id)["legal_actions"]}
        assert "turn_undead" not in ids  # only offered when undead are in the fight
        foe = session.exec(
            select(Combatant).where(
                Combatant.encounter_id == encounter.id, Combatant.side == "enemy"
            )
        ).first()
        foe.resources_json = '{"enemy_key": "skeleton"}'
        session.add(foe)
        session.commit()
        ids = {a["id"] for a in encounter_detail(session, encounter.campaign_id)["legal_actions"]}
        assert "turn_undead" in ids
    assert "undead" in describe_action("turn_undead").lower()


def test_from_level_five_the_undead_burn_as_they_flee() -> None:
    skeleton, wight = _c("skeleton"), _c("wight")
    skeleton.current_hp, wight.current_hp = 5, 40
    events: list[str] = []
    turn_undead([skeleton, wight], dc=14, events=events, dice=Rolls(4, 4, 2, 2), sear=2)
    assert skeleton.defeated and '"fled"' not in skeleton.resources_json
    assert wight.defeated and '"fled": true' in wight.resources_json
    assert any("burns to ash" in e for e in events)
