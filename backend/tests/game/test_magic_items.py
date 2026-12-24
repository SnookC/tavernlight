"""Magic items in the pack work in fights: +1 weapons, +1 armour and shields, cloaks and rings."""

from __future__ import annotations

import json

from sqlmodel import Session, select

from dndllm26.db.models import Character, Combatant
from dndllm26.game.combat import start_encounter
from dndllm26.game.loot import roll_loot
from dndllm26.game.magic_items import describe_item, worn_bonuses
from tests.game.party import make_party, protagonist
from tests.game.test_treasury import hero


class Rolls:
    def __init__(self, *values: int) -> None:
        self.values = list(values)

    def randint(self, _low: int, _high: int) -> int:
        return self.values.pop(0) if self.values else 1


def test_a_magic_weapon_adds_to_attack_and_damage() -> None:
    assert worn_bonuses(hero("+1 longsword", "rope")) == {"attack": 1, "damage": 1, "armor": 0}
    assert worn_bonuses(hero("+1 dagger", "+2 longbow"))["attack"] == 1  # the one in hand


def test_protection_stacks_like_the_rules() -> None:
    bonus = worn_bonuses(
        hero("+1 chain mail", "+1 shield", "cloak of protection", "ring of protection")
    )
    assert bonus["armor"] == 4
    assert worn_bonuses(hero("bracers of defense"))["armor"] == 2
    assert worn_bonuses(hero("bracers of defense", "chain mail"))["armor"] == 0
    assert worn_bonuses(hero("Cloak of Protection (1)"))["armor"] == 1


def test_ordinary_gear_does_nothing() -> None:
    assert worn_bonuses(hero("longsword", "shield", "cloak", "+1 ration")) == {
        "attack": 0,
        "damage": 0,
        "armor": 0,
    }


def test_items_explain_themselves() -> None:
    assert describe_item("+1 longsword") == "Uncommon: +1 to hit and damage."
    assert "+1 AC" in describe_item("cloak of protection")
    assert describe_item("rope") == ""


def test_a_fighter_carries_the_bonus_into_a_fight(engine) -> None:
    with Session(engine) as session:
        campaign_id = make_party(session, companions=0)
        hero = protagonist(session, campaign_id)
        hero.inventory_json = json.dumps(["+1 longsword", "cloak of protection"])
        from dndllm26.game.armor import armor_class_for

        base_ac = armor_class_for(hero)  # no armour in this pack: the cloak's +1 goes on top
        session.add(hero)
        session.commit()
        encounter = start_encounter(session, campaign_id, ["bandit"])
        me = session.exec(
            select(Combatant).where(
                Combatant.encounter_id == encounter.id, Combatant.side == "party"
            )
        ).one()
        assert me.armor_class == base_ac + 1
        assert me.damage_formula == "1d10+4"  # longsword in two hands, Str +3, magic +1


def test_a_wizard_gains_armour_but_not_sword_skill(engine) -> None:
    with Session(engine) as session:
        campaign_id = make_party(session, companions=0)
        hero = protagonist(session, campaign_id)
        hero.character_class = "Wizard"
        hero.inventory_json = json.dumps(["+1 longsword"])
        session.add(hero)
        session.commit()
        encounter = start_encounter(session, campaign_id, ["bandit"])
        me = session.exec(
            select(Combatant).where(
                Combatant.encounter_id == encounter.id, Combatant.side == "party"
            )
        ).one()
        assert me.damage_formula == "1d10+4"  # two hands, Strength +3, and the magic
        assert me.attack_bonus == 4  # no training with it: Strength and the magic only


def test_great_foes_sometimes_carry_a_magic_item() -> None:
    found = roll_loot(["troll"], dice=Rolls(*[3] * 4, 6, 1))  # coin, then 6 = magic, then pick 1
    assert any(describe_item(item) for item in found)
    plain = roll_loot(["troll"], dice=Rolls(*[3] * 4, 2))
    assert not any(describe_item(item) for item in plain)
    assert not any(describe_item(item) for item in roll_loot(["bandit"], dice=Rolls(3, 3, 3, 1)))


def test_the_heros_own_attack_uses_the_magic_weapon(engine, monkeypatch) -> None:
    from dndllm26.game import combat
    from dndllm26.game.combat import encounter_detail
    from tests.game.test_barbarian_paladin import _fight, _resolve

    with Session(engine) as session:
        encounter, me = _fight(session, "Fighter")
        session.commit()
        hero = session.get(Character, me.id)
        hero.inventory_json = json.dumps(["+1 longsword"])
        session.add(hero)
        # Start a fresh fight so the pack is read.
        encounter.status = "victory"
        session.add(encounter)
        session.commit()
        encounter = start_encounter(session, encounter.campaign_id, ["bandit"])
        actions = {
            a["id"]: a for a in encounter_detail(session, encounter.campaign_id)["legal_actions"]
        }
        assert "1d10+4 damage" in actions["weapon_attack"]["description"]  # in two hands
        seen: list[str] = []
        real = combat.roll_formula

        def spy(formula, *args, **kwargs):
            seen.append(formula)
            return real(formula, *args, **kwargs)

        monkeypatch.setattr(combat, "roll_formula", spy)
        bandit = next(
            c
            for c in session.exec(
                select(Combatant).where(Combatant.encounter_id == encounter.id)
            ).all()
            if c.side == "enemy"
        )
        _resolve(session, encounter, "weapon_attack", bandit.id, rolls=(15,), total=25)
        assert "1d10" in seen  # longsword in two hands
