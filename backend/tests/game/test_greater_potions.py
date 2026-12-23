"""Potions of greater healing (4d4+4): rarer, stronger, drunk in fights or between them."""

from __future__ import annotations

import json

from sqlmodel import Session

from dndllm26.game.combat import encounter_detail, potions_in_pack
from dndllm26.game.field_healing import field_heal, heal_options
from dndllm26.game.loot import roll_loot
from dndllm26.game.prices import PRICES
from tests.game.party import make_party, protagonist
from tests.game.test_barbarian_paladin import _fight


class Rolls:
    def __init__(self, *values: int) -> None:
        self.values = list(values)

    def randint(self, _low: int, _high: int) -> int:
        return self.values.pop(0) if self.values else 1


def test_greater_potions_are_counted_apart(engine) -> None:
    with Session(engine) as session:
        campaign_id = make_party(session, companions=0)
        hero = protagonist(session, campaign_id)
        hero.inventory_json = json.dumps(["healing potion", "potion of greater healing x2"])
        assert potions_in_pack(hero) == ("healing potion", 1)
        assert potions_in_pack(hero, greater=True) == ("potion of greater healing", 2)


def test_drinking_one_between_fights(engine) -> None:
    with Session(engine) as session:
        campaign_id = make_party(session, companions=0)
        hero = protagonist(session, campaign_id)
        hero.max_hp, hero.current_hp = 40, 5
        hero.inventory_json = json.dumps(["potion of greater healing"])
        session.add(hero)
        session.commit()
        assert (hero.id, "greater_potion") in {
            (o["healer_id"], o["method"]) for o in heal_options(session, campaign_id)
        }
        field_heal(session, campaign_id, hero.id, "greater_potion", hero.id, dice=Rolls(1, 1, 1, 1))
        session.refresh(hero)
        assert hero.current_hp == 5 + 8
        assert "greater" not in hero.inventory_json


def test_drinking_one_in_a_fight(engine) -> None:
    with Session(engine) as session:
        encounter, me = _fight(session, "Fighter")
        me.inventory_json = json.dumps(["potion of greater healing"])
        me.current_hp = 3
        session.add(me)
        session.commit()
        from sqlmodel import select

        from dndllm26.db.models import Combatant

        fighter = session.exec(
            select(Combatant).where(
                Combatant.encounter_id == encounter.id, Combatant.side == "party"
            )
        ).one()
        fighter.current_hp = 3
        session.add(fighter)
        session.commit()
        ids = {a["id"] for a in encounter_detail(session, encounter.campaign_id)["legal_actions"]}
        assert "drink_greater_potion" in ids


def test_great_foes_sometimes_carry_one_and_shops_price_it() -> None:
    found = roll_loot(["troll"], dice=Rolls(3, 3, 3, 3, 2, 5))  # coin, no magic item, then 5
    assert "potion of greater healing" in found
    assert "potion of greater healing" not in roll_loot(["troll"], dice=Rolls(3, 3, 3, 3, 2, 2))
    assert PRICES["Potion of greater healing"] == "150 gp"
