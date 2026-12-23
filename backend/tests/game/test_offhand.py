"""Two light weapons: a bonus-action swing with the off hand (no ability bonus to its damage)."""

from __future__ import annotations

import json

from sqlmodel import Session, select

from dndllm26.db.models import Character, Combatant
from dndllm26.game.combat import encounter_detail
from dndllm26.game.weapons import offhand_formula, offhand_weapon
from tests.game.test_barbarian_paladin import _fight
from tests.game.test_bonus_actions import _act


def _hero(items: list[str], dex: int = 16, klass: str = "Bard", strength: int = 10) -> Character:
    return Character(campaign_id=1, name="Mira", character_class=klass, ancestry="Human",
                     dexterity=dex, strength=strength, inventory_json=json.dumps(items))  # fmt: skip


def test_a_second_light_weapon_is_needed() -> None:
    assert offhand_weapon(_hero(["shortsword", "dagger"])) == ("dagger", "1d4")
    assert offhand_weapon(_hero(["dagger (2)"])) == ("dagger", "1d4")
    assert offhand_weapon(_hero(["dagger"])) is None
    assert offhand_weapon(_hero(["longsword", "dagger"])) is None  # the main hand isn't light
    assert offhand_weapon(_hero(["shortbow", "dagger", "dagger"])) is None  # a bow takes both hands


def test_the_off_hand_adds_no_ability_bonus_but_keeps_a_penalty() -> None:
    assert offhand_formula(_hero(["shortsword", "scimitar"])) == "1d6"
    weak = _hero(["shortsword", "dagger"], dex=8, klass="Rogue", strength=8)
    assert offhand_formula(weak) == "1d4-1"


def test_a_rogue_with_two_blades_swings_twice(engine) -> None:
    with Session(engine) as session:
        encounter, me = _fight(session, "Rogue", level=1)
        me.inventory_json = json.dumps(["shortsword", "dagger", "10 gp"])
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
        swing = next(a for a in legal if a["id"] == "offhand_attack")
        assert swing.get("bonus") is True and "1d4" in swing["description"]
        events = _act(session, encounter, "offhand_attack", "off-hand-1", target_id=foe.id)
        hit = next(e for e in events if "hits Bandit" in e)
        assert int(hit.split(" for ")[1].split()[0]) <= 4  # 1d4 and no Dexterity bonus
        assert any("still has an action" in e for e in events)
        legal = encounter_detail(session, encounter.campaign_id)["legal_actions"]
        ids = [a["id"] for a in legal]
    assert "weapon_attack" in ids and "offhand_attack" not in ids  # the turn goes on


def test_two_weapon_fighting_puts_the_bonus_back() -> None:
    hero = _hero(["shortsword", "dagger"])
    hero.resources_json = json.dumps({"fighting_style": "two_weapon_fighting"})
    assert offhand_formula(hero) == "1d4+3"


def test_two_weapon_fighting_is_a_style_to_choose() -> None:
    from dndllm26.game.fighting_styles import STYLES

    assert STYLES["two_weapon_fighting"]["name"] == "Two-Weapon Fighting"


def test_nick_already_gives_the_off_hand_swing() -> None:
    fighter = _hero(["dagger", "dagger"])
    fighter.character_class = "Fighter"
    assert offhand_weapon(fighter) is None  # Nick: the extra swing is part of the attack
