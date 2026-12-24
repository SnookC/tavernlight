"""Wondrous items: boots and cloaks of elvenkind, eyes of the eagle, gloves of thievery,
goggles of night. They work as long as they are in the hero's pack."""

from __future__ import annotations

import json

from dndllm26.db.models import Character
from dndllm26.game.magic_items import describe_item
from dndllm26.game.hoard import treasure_pool
from dndllm26.game.skills import skill_bonus
from dndllm26.game.wondrous import advantage_item, sees_in_dark_with


def _hero(items: list[str]) -> Character:
    return Character(campaign_id=1, name="Mira", character_class="Rogue", ancestry="Human",
                     dexterity=16, wisdom=12, inventory_json=json.dumps(items))  # fmt: skip


def test_elven_boots_give_advantage_on_stealth_only() -> None:
    hero = _hero(["boots of elvenkind", "rope"])
    assert advantage_item(hero, "Stealth") == "Boots of elvenkind"
    assert advantage_item(hero, "stealth") == "Boots of elvenkind"
    assert advantage_item(hero, "Perception") is None
    assert advantage_item(_hero(["eyes of the eagle"]), "Perception") == "Eyes of the eagle"
    assert advantage_item(_hero([]), "Stealth") is None


def test_gloves_of_thievery_add_five_to_sleight_of_hand() -> None:
    plain = skill_bonus(_hero([]), "Sleight of Hand")
    assert skill_bonus(_hero(["gloves of thievery"]), "Sleight of Hand") == plain + 5
    assert skill_bonus(_hero(["gloves of thievery"]), "Stealth") == skill_bonus(
        _hero([]), "Stealth"
    )


def test_goggles_of_night_see_in_the_dark() -> None:
    assert sees_in_dark_with(_hero(["goggles of night"])) is True
    assert sees_in_dark_with(_hero(["torch"])) is False


def test_the_items_explain_themselves_and_can_turn_up_as_treasure() -> None:
    assert "advantage on Stealth" in describe_item("boots of elvenkind")
    assert "+5" in describe_item("gloves of thievery")
    assert "dark" in describe_item("goggles of night")
    assert {"boots of elvenkind", "goggles of night"} <= set(treasure_pool("uncommon"))


def test_a_stealth_check_with_elven_boots_rolls_with_advantage(engine) -> None:
    from sqlmodel import Session, select

    from dndllm26.game.play import create_pending_roll, prepare_action
    from dndllm26.game.schemas import RollDecisionOutput
    from tests.game.test_help_action import _party

    with Session(engine) as session:
        cid, _friend = _party(session)
        hero = session.exec(
            select(Character).where(Character.campaign_id == cid, Character.role == "protagonist")
        ).one()
        hero.inventory_json = json.dumps(["boots of elvenkind"])
        session.add(hero)
        session.commit()
        prep = prepare_action(session, campaign_id=cid, idempotency_key="a-sneak",
                              action="I sneak past the guard.", prompt_history_limit=10,
                              stale_seconds=900)  # fmt: skip
        pending = create_pending_roll(
            session,
            request_id=prep.request_id,
            decision=RollDecisionOutput(
                requires_roll=True, ability="Dexterity", skill="Stealth", dc=15, reason="Sneak"
            ),
        )
    assert pending.helped_by == "Boots of elvenkind"


def test_a_wand_of_magic_missiles_fires_without_a_slot_and_uses_charges(engine) -> None:
    from sqlmodel import Session, select

    from dndllm26.db.models import Combatant
    from dndllm26.game.combat import encounter_detail
    from tests.game.test_barbarian_paladin import _fight
    from tests.game.test_bonus_actions import _act

    with Session(engine) as session:
        encounter, me = _fight(session, "Fighter", level=1)
        me.inventory_json = json.dumps(["longsword", "wand of magic missiles"])
        session.add(me)
        foe = session.exec(
            select(Combatant).where(
                Combatant.encounter_id == encounter.id, Combatant.side == "enemy"
            )
        ).first()
        foe.current_hp = foe.max_hp = 300
        session.add(foe)
        session.commit()
        legal = encounter_detail(session, encounter.campaign_id)["legal_actions"]
        wand = next(a for a in legal if a["id"] == "wand_magic_missile")
        assert wand["label"] == "Wand of Magic Missiles" and wand["resource"] == "7 charges"
        events = _act(session, encounter, "wand_magic_missile", "wand-zap-1", target_id=foe.id)
        assert any("wand" in e.casefold() for e in events)
        session.refresh(me)
        assert json.loads(me.resources_json)["wand_charges"]["wand of magic missiles"] == 6
        assert "wand of magic missiles" in json.loads(me.inventory_json)


def test_no_charges_no_zap_and_a_long_rest_recharges() -> None:
    from dndllm26.game.wondrous import wands_in_pack

    hero = _hero(["wand of magic missiles"])
    hero.resources_json = json.dumps({"wand_charges": {"wand of magic missiles": 0}})
    assert wands_in_pack(hero) == {}
    hero.resources_json = "{}"  # what a long rest leaves: fully charged again
    assert wands_in_pack(hero) == {"magic_missile": ("wand of magic missiles", 7)}
