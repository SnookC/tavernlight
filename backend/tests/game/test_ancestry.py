"""Ancestries matter: halflings are lucky, half-orcs refuse to fall, tieflings shrug off fire and
dwarves poison."""

from __future__ import annotations

import json

from sqlmodel import Session, select

from dndllm26.db.models import Character, Combatant
from dndllm26.game.ancestry import ancestry_traits, lucky, relentless_endurance, resistances
from dndllm26.game.combat import dragon_breath
from dndllm26.game.saves import dex_save_profile
from tests.game.party import make_party, protagonist


class Rolls:
    def __init__(self, *values: int) -> None:
        self.values = list(values)

    def randint(self, _low: int, _high: int) -> int:
        return self.values.pop(0)


def test_a_halfling_rerolls_a_natural_one() -> None:
    assert lucky("Halfling", "1d20+3", [1], Rolls(14)) == ([14], "Lucky: the 1 is rolled again")
    assert lucky("Halfling", "2d20kh1+3", [1, 1], Rolls(9))[0] == [9, 1]
    assert lucky("Halfling", "1d20+3", [7], Rolls()) == ([7], "")
    assert lucky("Human", "1d20+3", [1], Rolls()) == ([1], "")
    assert lucky("Halfling", "2d6", [1, 1], Rolls()) == ([1, 1], "")  # only the d20


def test_ancestry_resistances() -> None:
    assert resistances("Tiefling") == {"fire"}
    assert resistances("Dwarf") == {"poison"}
    assert resistances("Human") == set()


def _hero(session: Session, ancestry: str) -> tuple[int, Character]:
    campaign_id = make_party(session, companions=0)
    hero = protagonist(session, campaign_id)
    assert hero is not None
    hero.ancestry = ancestry
    session.add(hero)
    session.commit()
    return campaign_id, hero


def test_a_half_orc_stays_up_with_one_hp_once_a_long_rest(engine) -> None:
    with Session(engine) as session:
        _cid, hero = _hero(session, "Half-Orc")
        body = Combatant(encounter_id=1, character_id=hero.id, name=hero.name, side="party",
                         initiative=1, max_hp=12, current_hp=0, armor_class=12)  # fmt: skip
        events: list[str] = []
        relentless_endurance(session, body, events)
        assert body.current_hp == 1
        assert "Relentless Endurance" in events[0]
        body.current_hp = 0
        relentless_endurance(session, body, events)
        assert body.current_hp == 0  # once until a long rest
        assert json.loads(hero.resources_json)["relentless_used"] is True


def test_others_simply_fall(engine) -> None:
    with Session(engine) as session:
        _cid, hero = _hero(session, "Human")
        body = Combatant(encounter_id=1, character_id=hero.id, name=hero.name, side="party",
                         initiative=1, max_hp=12, current_hp=0, armor_class=12)  # fmt: skip
        relentless_endurance(session, body, [])
        assert body.current_hp == 0


def test_a_tiefling_takes_half_from_fire_breath(engine) -> None:
    with Session(engine) as session:
        _cid, hero = _hero(session, "Tiefling")
        profile = dex_save_profile(hero, aura=0)
        assert profile["resist"] == ["fire"]
    dragon = Combatant(encounter_id=1, name="Dragon", side="enemy", initiative=1, max_hp=100,
                       current_hp=100, armor_class=18,
                       resources_json=json.dumps({"enemy_key": "young_dragon"}))  # fmt: skip
    tiefling = Combatant(encounter_id=1, name="Tia", side="party", initiative=1, max_hp=80,
                         current_hp=80, armor_class=12,
                         resources_json=json.dumps({"dex_save": profile}))  # fmt: skip
    human = Combatant(encounter_id=1, name="Hal", side="party", initiative=1, max_hp=80,
                      current_hp=80, armor_class=12,
                      resources_json=json.dumps({"dex_save": {"bonus": 0}}))  # fmt: skip
    events: list[str] = []
    # Both fail their saves (2s), then 8d6 of 3s = 24.
    assert dragon_breath(dragon, [tiefling, human], events, dice=Rolls(2, 2, *[3] * 8))
    assert human.current_hp == 80 - 24
    assert tiefling.current_hp == 80 - 12
    assert "resists" in events[-1]


def test_the_sheet_lists_ancestry_traits() -> None:
    assert any("Lucky" in trait for trait in ancestry_traits("Halfling"))
    assert any("Relentless" in trait for trait in ancestry_traits("Half-Orc"))
    assert ancestry_traits("Human") == []
    with_sheet = Character(campaign_id=1, name="Pip", role="protagonist", ancestry="Halfling",
                           character_class="Rogue", level=1, speed=25, max_hp=9, current_hp=9,
                           armor_class=14, inventory_json="[]")  # fmt: skip
    from dndllm26.game.hero_sheet import sheet_markdown

    assert "Lucky" in sheet_markdown(None, with_sheet)  # type: ignore[arg-type]


def test_lucky_applies_to_the_heros_rolls(engine) -> None:
    from dndllm26.game.play import create_pending_roll, prepare_action, prepare_roll_resolution
    from dndllm26.game.schemas import RollDecisionOutput
    from tests.game.test_help_action import _party

    with Session(engine) as session:
        cid, _friend = _party(session)
        hero = session.exec(
            select(Character).where(Character.campaign_id == cid, Character.role == "protagonist")
        ).one()
        hero.ancestry = "Halfling"
        session.add(hero)
        session.commit()
        prep = prepare_action(session, campaign_id=cid, idempotency_key="lucky-a",
                              action="I try it.", prompt_history_limit=10, stale_seconds=900)  # fmt: skip
        pending = create_pending_roll(
            session,
            request_id=prep.request_id,
            decision=RollDecisionOutput(
                requires_roll=True, ability="Dexterity", skill="Acrobatics", dc=10, reason="Try"
            ),
        )
        roll = prepare_roll_resolution(
            session,
            campaign_id=cid,
            pending_roll_id=pending.id,
            idempotency_key="lucky-r",
            random_source=Rolls(1, 15),
        ).dice_roll
    assert list(roll.rolls) == [15]
    assert roll.outcome == "success"
    assert roll.total == 15 + roll.modifier


def test_the_party_panel_lists_ancestry_traits_and_a_spent_relentless() -> None:
    from dndllm26.game.spellcasting import feature_list

    orc = Character(campaign_id=1, name="Grot", role="protagonist", ancestry="Half-Orc",
                    character_class="Fighter", level=1, speed=30, max_hp=12, current_hp=12,
                    armor_class=16, inventory_json="[]")  # fmt: skip
    assert any(f.startswith("Relentless Endurance") for f in feature_list(orc))
    orc.resources_json = json.dumps({"relentless_used": True})
    assert any("used until a long rest" in f for f in feature_list(orc))
