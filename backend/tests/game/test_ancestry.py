"""Ancestries matter: halflings are lucky, half-orcs refuse to fall, tieflings shrug off fire and
dwarves poison."""

from __future__ import annotations

import json

from sqlmodel import Session, select

from dndllm26.db.models import Character, Combatant
from dndllm26.game.ancestry import lucky, relentless_endurance
from dndllm26.game.combat import dragon_breath
from dndllm26.game.folk import born_resistances, set_lineage, trait_lines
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


def _born(ancestry: str, lineage: str | None = None) -> Character:
    resources: dict = {}
    set_lineage(resources, ancestry, lineage)
    return Character(campaign_id=1, name="Pip", role="protagonist", ancestry=ancestry,
                     character_class="Rogue", level=1, speed=30, max_hp=9, current_hp=9,
                     armor_class=14, inventory_json="[]",
                     resources_json=json.dumps(resources))  # fmt: skip


def test_ancestry_resistances() -> None:
    assert born_resistances(_born("Tiefling", "infernal")) == {"fire"}
    assert born_resistances(_born("Tiefling", "chthonic")) == {"necrotic"}
    assert born_resistances(_born("Dwarf")) == {"poison"}
    assert born_resistances(_born("Human")) == set()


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
        hero.resources_json = _born("Tiefling", "infernal").resources_json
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
    # Both fail their saves (2s), then 16d6 of 3s = 48.
    assert dragon_breath(dragon, [tiefling, human], events, dice=Rolls(2, 2, *[3] * 16))
    assert human.current_hp == 80 - 48
    assert tiefling.current_hp == 80 - 24
    assert "resists" in events[-1]


def test_the_sheet_lists_ancestry_traits() -> None:
    assert any("Luck" in trait for trait in trait_lines(_born("Halfling")))
    assert any("Relentless" in trait for trait in trait_lines(_born("Half-Orc")))
    assert any("Resourceful" in trait for trait in trait_lines(_born("Human")))
    with_sheet = _born("Halfling")
    from dndllm26.game.hero_sheet import sheet_markdown

    assert "Luck" in sheet_markdown(None, with_sheet)  # type: ignore[arg-type]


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


def _dragonborn_fight(session: Session, level: int = 1):
    from tests.game.test_barbarian_paladin import _fight

    encounter, me = _fight(session, "Fighter", level=level)
    me.ancestry = "Dragonborn"
    session.add(me)
    session.commit()
    return encounter, me


def test_a_dragonborn_breathes_on_every_foe_a_few_times_a_long_rest(engine, monkeypatch) -> None:
    from dndllm26.game import bosses
    from dndllm26.game.combat import encounter_detail
    from tests.game.test_bonus_actions import _act

    monkeypatch.setattr(bosses, "_foe_save_roll", lambda *a, **k: -99)  # the foe fails its save

    with Session(engine) as session:
        encounter, me = _dragonborn_fight(session)
        actions = {
            a["id"]: a for a in encounter_detail(session, encounter.campaign_id)["legal_actions"]
        }
        assert actions["breath_weapon"]["resource"] == "2 uses left"
        foe = session.exec(
            select(Combatant).where(
                Combatant.encounter_id == encounter.id, Combatant.side == "enemy"
            )
        ).one()
        foe.max_hp = foe.current_hp = 50
        session.add(foe)
        session.commit()
        events = _act(session, encounter, "breath_weapon", "breathe-1", target_id=foe.id, total=7)
        assert any("Breath Weapon" in e for e in events), events
        session.refresh(foe)
        assert foe.current_hp == 43
        assert json.loads(session.get(Character, me.id).resources_json)["breath_weapon_used"] == 1


def test_breath_grows_with_level_and_runs_out(engine) -> None:
    from dndllm26.game.combat import breath_dice, encounter_detail

    assert breath_dice(1) == "1d10" and breath_dice(5) == "2d10" and breath_dice(11) == "3d10"
    with Session(engine) as session:
        encounter, me = _dragonborn_fight(session)
        me.resources_json = json.dumps({**json.loads(me.resources_json), "breath_weapon_used": 2})
        session.add(me)
        session.commit()
        ids = {a["id"] for a in encounter_detail(session, encounter.campaign_id)["legal_actions"]}
        assert "breath_weapon" not in ids


def test_other_ancestries_have_no_breath(engine) -> None:
    from dndllm26.game.combat import encounter_detail
    from tests.game.test_barbarian_paladin import _fight

    with Session(engine) as session:
        encounter, _me = _fight(session, "Fighter", level=1)
        ids = {a["id"] for a in encounter_detail(session, encounter.campaign_id)["legal_actions"]}
        assert "breath_weapon" not in ids


def test_a_long_rest_brings_back_breath_and_relentless(engine) -> None:
    from dndllm26.game.clock import advance_clock
    from dndllm26.game.progression import rest_party
    from tests.game.test_careers import Calm

    with Session(engine) as session:
        cid, hero = _hero(session, "Dragonborn")
        hero.resources_json = json.dumps(
            {**json.loads(hero.resources_json), "breath_weapon_used": 2, "relentless_used": True}
        )
        session.add(hero)
        session.commit()
        advance_clock(session, cid, "night")
        rest_party(session, cid, "long", 0, dice=Calm())
        session.refresh(hero)
        kept = json.loads(hero.resources_json)
    assert "breath_weapon_used" not in kept and "relentless_used" not in kept


def test_a_damage_roll_reads_as_a_total_in_the_story(engine) -> None:
    from dndllm26.db.models import Turn
    from dndllm26.game.combat import prepare_combat_action
    from dndllm26.game.play import prepare_roll_resolution

    with Session(engine) as session:
        encounter, _me = _dragonborn_fight(session)
        foe = session.exec(
            select(Combatant).where(
                Combatant.encounter_id == encounter.id, Combatant.side == "enemy"
            )
        ).one()
        pending, _ = prepare_combat_action(
            session, campaign_id=encounter.campaign_id, encounter_id=encounter.id,
            idempotency_key="breath-story", action_id="breath_weapon", target_id=foe.id,
            destination_lane=None,
        )  # fmt: skip
        prepare_roll_resolution(
            session, campaign_id=encounter.campaign_id, pending_roll_id=pending.id,
            idempotency_key="breath-story-roll", random_source=Rolls(6),
        )  # fmt: skip
        line = session.exec(
            select(Turn.content).where(Turn.speaker == "Roll").order_by(Turn.id.desc())
        ).first()
    assert line.startswith("Combat (Breath Weapon): 1d10 -> [6] = 6")
    assert "DC" not in line


def test_the_gm_is_told_about_ancestry_traits(engine) -> None:
    from dndllm26.game.campaigns import build_campaign_context
    from dndllm26.game.prompts import build_dm_prompt

    with Session(engine) as session:
        cid, _halfling = _hero(session, "Halfling")
        context = build_campaign_context(session, cid, turn_limit=10)
    _system, user = build_dm_prompt(context, "I look around.", [])
    assert user.count("Luck (A natural 1") == 1
