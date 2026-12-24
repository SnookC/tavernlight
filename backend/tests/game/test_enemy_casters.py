"""Enemy spellcasters: a mage who opens with a fireball, and a priest who heals the enemy side."""

from __future__ import annotations

import json

from dndllm26.db.models import Combatant
from dndllm26.game.catalog import ENEMIES, ENEMY_GUIDE
from dndllm26.game.combat import ARCHERS, _enemy_template, dragon_breath, enemy_heals
from dndllm26.game.fate import FATE_BY_ENEMY, PLURAL
from dndllm26.game.loot import LOOT, PEOPLE


class Rolls:
    def __init__(self, *values: int) -> None:
        self.values = list(values)

    def randint(self, _low: int, _high: int) -> int:
        return self.values.pop(0)


def _c(key: str, side: str = "enemy", hp: int = 20, **extra) -> Combatant:
    return Combatant(
        encounter_id=1,
        name=key.replace("_", " ").title(),
        side=side,
        initiative=1,
        max_hp=hp,
        current_hp=hp,
        armor_class=12,
        resources_json=json.dumps({"enemy_key": key}) if side == "enemy" else "{}",
        **extra,
    )


def test_the_casters_are_full_monsters() -> None:
    for key in ("mage", "priest"):
        assert key in ENEMIES and key in ENEMY_GUIDE and key in LOOT
        assert key in FATE_BY_ENEMY and key in PLURAL and key in PEOPLE
    assert "mage" in ARCHERS
    assert _enemy_template("Evil Wizard") == "mage"
    assert _enemy_template("the Necromancer") == "mage"
    assert _enemy_template("Priest of Bane") == "priest"
    assert _enemy_template("acolyte") == "cultist"


def test_a_mage_throws_one_fireball_per_fight() -> None:
    mage = _c("mage", hp=40)
    hero = _c("hero", side="party", hp=40, dexterity_modifier=2)
    friend = _c("friend", side="party", hp=40)
    events: list[str] = []
    # hero saves (13+2 >= 14), friend fails (3); 8d6 all 3s = 24
    assert dragon_breath(mage, [hero, friend], events, dice=Rolls(13, 3, *[3] * 8)) is True
    assert friend.current_hp == 16 and hero.current_hp == 28
    assert any("fireball" in e for e in events)
    assert dragon_breath(mage, [hero, friend], [], dice=Rolls(6, 6, 6)) is False  # spent


def test_a_priest_heals_the_most_hurt_ally_twice_per_fight() -> None:
    priest = _c("priest", hp=27)
    orc = _c("orc", hp=15)
    orc.current_hp = 4
    events: list[str] = []
    assert enemy_heals(priest, [priest, orc], events, dice=Rolls(4, 4)) is True  # 2d8+2 = 10
    assert orc.current_hp == 14
    assert any("heals" in e for e in events)
    orc.current_hp = 3
    assert enemy_heals(priest, [priest, orc], [], dice=Rolls(1, 1)) is True
    orc.current_hp = 3
    assert enemy_heals(priest, [priest, orc], [], dice=Rolls(1, 1)) is False  # out of spells
    healthy = _c("priest")
    assert enemy_heals(healthy, [healthy, _c("orc")], [], dice=Rolls(4, 4)) is False
    assert enemy_heals(_c("orc"), [orc], [], dice=Rolls(4, 4)) is False


def test_mixed_groups_get_clear_names(engine) -> None:
    from sqlmodel import Session, select

    from dndllm26.game.combat import start_encounter
    from tests.game.party import make_party, protagonist

    with Session(engine) as session:
        campaign_id = make_party(session, companions=1)  # a party of two may face four foes
        hero = protagonist(session, campaign_id)
        hero.level = 8
        session.add(hero)
        session.commit()
        encounter = start_encounter(session, campaign_id, ["priest", "orc", "orc"])
        names = sorted(
            c.name
            for c in session.exec(
                select(Combatant).where(Combatant.encounter_id == encounter.id)
            ).all()
            if c.side == "enemy"
        )
        assert names == ["Orc 1", "Orc 2", "Priest"]
        assert encounter.name == "Battle with a Priest and Orcs"
