"""Subclass features at work in real fights and rests."""

from __future__ import annotations

import json

from sqlmodel import Session, select

from dndllm26.db.models import Character, Combatant, DiceRoll, Encounter
from dndllm26.game.combat import (
    apply_combat_roll,
    dragon_breath,
    encounter_detail,
    prepare_combat_action,
    start_encounter,
)
from tests.game.test_barbarian_paladin import _fight


class Fours:
    def randint(self, _low: int, high: int) -> int:
        return min(4, high)


def _fixed_dice(monkeypatch) -> None:
    from dndllm26.game import combat

    from dndllm26.game import subclasses

    real = combat.roll_formula
    fixed = lambda formula, *a, **k: real(formula, random_source=Fours())  # noqa: E731
    monkeypatch.setattr(combat, "roll_formula", fixed)
    monkeypatch.setattr(subclasses, "roll_formula", fixed)


def _with_path(session, character_class: str, level: int, path: str, foes=("bandit",)):
    """A fresh fight for a hero who already follows a path (set before the fight starts)."""
    first, me = _fight(session, character_class, level=level)
    first.status = "victory"
    session.add(first)
    hero = session.get(Character, me.id)
    resources = json.loads(hero.resources_json or "{}")
    resources["subclass"] = path
    if path == "battle_master":
        resources.setdefault("class_uses", {})["superiority"] = 4
    hero.resources_json = json.dumps(resources)
    session.add(hero)
    session.commit()
    encounter = start_encounter(session, first.campaign_id, list(foes))
    session.commit()
    return encounter, hero


def _party(session, encounter) -> Combatant:
    return session.exec(
        select(Combatant).where(Combatant.encounter_id == encounter.id, Combatant.side == "party")
    ).first()


def _foe(session, encounter) -> Combatant:
    return next(
        c
        for c in session.exec(select(Combatant).where(Combatant.encounter_id == encounter.id)).all()
        if c.side == "enemy"
    )


def _act(session, encounter, action_id, target_id=None, natural=15, key="k"):
    pending, _ = prepare_combat_action(
        session,
        campaign_id=encounter.campaign_id,
        encounter_id=encounter.id,
        idempotency_key=key,
        action_id=action_id,
        target_id=target_id,
        destination_lane=None,
    )
    roll = DiceRoll(
        campaign_id=encounter.campaign_id,
        pending_roll_id=pending.id,
        formula=pending.formula,
        rolls_json=json.dumps([natural]),
        modifier=0,
        total=natural + 10,
        dc=pending.dc,
        outcome="success",
        reason=pending.reason,
    )
    session.add(roll)
    session.flush()
    events = apply_combat_roll(session, pending.id, roll)
    pending.status = "resolved"
    session.add(pending)
    session.commit()
    return pending, events


def test_a_champion_crits_on_nineteen_but_a_battle_master_does_not(engine) -> None:
    with Session(engine) as session:
        encounter, _ = _with_path(session, "Fighter", 3, "champion")
        _, events = _act(session, encounter, "weapon_attack", _foe(session, encounter).id, 19)
        assert "Critical hit!" in events
    with Session(engine) as session:
        encounter, _ = _with_path(session, "Fighter", 3, "battle_master")
        _, events = _act(session, encounter, "weapon_attack", _foe(session, encounter).id, 19, "b")
        assert "Critical hit!" not in events


def test_a_battle_master_spends_a_superiority_die_on_a_hit(engine, monkeypatch) -> None:
    _fixed_dice(monkeypatch)
    with Session(engine) as session:
        encounter, hero = _with_path(session, "Fighter", 3, "battle_master")
        foe = _foe(session, encounter)
        foe.current_hp = foe.max_hp = 40
        session.add(foe)
        session.commit()
        _act(session, encounter, "weapon_attack", foe.id)
        session.refresh(foe)
        assert foe.current_hp == 40 - (7 + 4)  # 1d8+3 at all 4s, plus a d8 superiority die
        session.refresh(hero)
        assert json.loads(hero.resources_json)["class_uses"]["superiority"] == 3


def test_paths_that_change_the_numbers_at_the_start_of_a_fight(engine) -> None:
    with Session(engine) as session:
        encounter, hero = _with_path(session, "Paladin", 3, "devotion")
        plain_attack = hero.strength  # just to touch the sheet
        assert plain_attack
        devotion = _party(session, encounter)
    with Session(engine) as session:
        encounter, _ = _with_path(session, "Paladin", 3, "vengeance")
        vengeance = _party(session, encounter)
        assert devotion.attack_bonus == vengeance.attack_bonus + 2
    with Session(engine) as session:
        encounter, hero = _with_path(session, "Bard", 3, "valor")
        assert _party(session, encounter).armor_class == hero.armor_class + 2
    with Session(engine) as session:
        encounter, hero = _with_path(session, "Wizard", 3, "abjuration")
        ward = json.loads(_party(session, encounter).resources_json)["ward_hp"]
        assert ward == 3 + (hero.intelligence - 10) // 2


def test_an_assassin_crits_in_the_first_round(engine) -> None:
    with Session(engine) as session:
        encounter, _ = _with_path(session, "Rogue", 3, "assassin")
        _, events = _act(session, encounter, "weapon_attack", _foe(session, encounter).id, 12)
        assert "Critical hit!" in events


def test_vengeance_and_wild_magic_bring_advantage(engine) -> None:
    with Session(engine) as session:
        encounter, _ = _with_path(session, "Paladin", 3, "vengeance")
        foe = _foe(session, encounter)
        pending, _ = prepare_combat_action(
            session,
            campaign_id=encounter.campaign_id,
            encounter_id=encounter.id,
            idempotency_key="v1",
            action_id="weapon_attack",
            target_id=foe.id,
            destination_lane=None,
        )
        assert "helped_by" not in json.loads(pending.context_json)  # the foe is unhurt
    with Session(engine) as session:
        encounter, _ = _with_path(session, "Paladin", 3, "vengeance")
        foe = _foe(session, encounter)
        foe.current_hp = 2
        session.add(foe)
        session.commit()
        pending, _ = prepare_combat_action(
            session,
            campaign_id=encounter.campaign_id,
            encounter_id=encounter.id,
            idempotency_key="v2",
            action_id="weapon_attack",
            target_id=foe.id,
            destination_lane=None,
        )
        assert json.loads(pending.context_json)["helped_by"] == "Vow of Enmity"
    with Session(engine) as session:
        encounter, _ = _with_path(session, "Sorcerer", 3, "wild_magic")
        foe = _foe(session, encounter)
        foe.current_hp = foe.max_hp = 60
        session.add(foe)
        session.commit()
        first, _ = _act(session, encounter, "fire_bolt", foe.id, 15, "w1")
        assert json.loads(first.context_json)["helped_by"] == "Tides of Chaos"
        second, _ = prepare_combat_action(
            session,
            campaign_id=encounter.campaign_id,
            encounter_id=encounter.id,
            idempotency_key="w2",
            action_id="fire_bolt",
            target_id=foe.id,
            destination_lane=None,
        )
        assert "helped_by" not in json.loads(second.context_json)


def test_life_clerics_heal_more_and_thieves_drink_deep(engine) -> None:
    from dndllm26.game.field_healing import field_heal
    from tests.game.party import make_party, protagonist

    class Ones:
        def randint(self, _low: int, _high: int) -> int:
            return 1

    with Session(engine) as session:
        campaign_id = make_party(session, companions=0)
        hero = protagonist(session, campaign_id)
        hero.character_class, hero.level = "Cleric", 3
        hero.max_hp, hero.current_hp = 30, 5
        hero.resources_json = json.dumps({"subclass": "life"})
        hero.inventory_json = json.dumps(["healing potion"])
        session.add(hero)
        session.commit()
        field_heal(session, campaign_id, hero.id, "cure_wounds", hero.id, dice=Ones())
        session.refresh(hero)
        assert hero.current_hp == 5 + (1 + 3) + 3
        hero.character_class = "Rogue"
        hero.resources_json = json.dumps({"subclass": "thief"})
        session.add(hero)
        session.commit()
        field_heal(session, campaign_id, hero.id, "potion", hero.id, dice=Ones())
        session.refresh(hero)
        assert hero.current_hp == 12 + 10


def test_moon_druids_and_shadow_monks_and_archfey_warlocks(engine, monkeypatch) -> None:
    with Session(engine) as session:
        encounter, _ = _with_path(session, "Druid", 3, "moon")
        _act(session, encounter, "wild_shape", None, 15, "m1")
        assert json.loads(_party(session, encounter).resources_json)["wild_hp"] >= 1
        assert json.loads(_party(session, encounter).resources_json).get("wild_beast") == "wolf"
    with Session(engine) as session:
        encounter, _ = _with_path(session, "Monk", 3, "shadow")
        ids = {a["id"] for a in encounter_detail(session, encounter.campaign_id)["legal_actions"]}
        assert "cunning_hide" in ids
    with Session(engine) as session:
        encounter, _ = _with_path(session, "Warlock", 3, "archfey", foes=("bandit", "bandit"))
        ids = {a["id"] for a in encounter_detail(session, encounter.campaign_id)["legal_actions"]}
        assert "fey_presence" in ids
        from dndllm26.game import bosses, combat

        monkeypatch.setattr(bosses, "_spell_save", lambda *_a, **_k: -99)  # nobody resists
        monkeypatch.setattr(combat, "_run_automatic_turns", lambda *_a, **_k: None)
        _, events = _act(session, encounter, "fey_presence", None, 15, "f1")
        foes = [
            c
            for c in session.exec(
                select(Combatant).where(Combatant.encounter_id == encounter.id)
            ).all()
            if c.side == "enemy" and not c.defeated
        ]
        assert foes and all("hindered" in json.loads(c.conditions_json) for c in foes)


def test_moon_wild_shape_has_half_again_the_hp(engine) -> None:
    with Session(engine) as session:
        encounter, _ = _with_path(session, "Druid", 3, "moon")
        me = _party(session, encounter)
        from dndllm26.game.combat import start_wild_shape

        events: list[str] = []
        start_wild_shape(me, events, level=3, subclass="moon")
        assert json.loads(me.resources_json)["wild_hp"] == 16


def test_open_hand_flurry_knocks_foes_prone(engine) -> None:
    with Session(engine) as session:
        encounter, _ = _with_path(session, "Monk", 3, "open_hand")
        foe = _foe(session, encounter)
        foe.current_hp = foe.max_hp = 60
        session.add(foe)
        session.commit()
        _act(session, encounter, "flurry_of_blows", foe.id, 15, "o1")
        session.refresh(foe)
        events = encounter_detail(session, encounter.campaign_id)["recent_events"]
        assert any("knocked prone" in e for e in events)


def test_a_fiend_warlock_drinks_from_a_kill(engine) -> None:
    with Session(engine) as session:
        encounter, hero = _with_path(session, "Warlock", 3, "fiend", foes=("bandit", "bandit"))
        me = _party(session, encounter)
        me.current_hp = 3
        session.add(me)
        foe = _foe(session, encounter)
        foe.current_hp = 1
        session.add(foe)
        session.commit()
        _, events = _act(session, encounter, "eldritch_blast", foe.id, 15, "d1")
        assert any("Dark One's Blessing" in e for e in events)


def test_bear_totem_halves_dragon_fire_while_raging(engine) -> None:
    from dndllm26.game.combat import bear_totem_refund

    hero = Combatant(
        encounter_id=1,
        name="Gor",
        side="party",
        initiative=1,
        max_hp=60,
        current_hp=60,
        armor_class=14,
        conditions_json=json.dumps(["raging"]),
        resources_json=json.dumps({"subclass": "bear"}),
    )
    assert bear_totem_refund(hero, 20) == 10
    hero.conditions_json = "[]"
    assert bear_totem_refund(hero, 20) == 0
    other = Combatant(
        encounter_id=1,
        name="Ann",
        side="party",
        initiative=1,
        max_hp=60,
        current_hp=60,
        armor_class=14,
        conditions_json=json.dumps(["raging"]),
        resources_json=json.dumps({"subclass": "berserker"}),
    )
    assert bear_totem_refund(other, 20) == 0
    assert dragon_breath  # imported for the real fight wiring


def test_cutting_words_blunt_an_enemy_hit(engine) -> None:
    from dndllm26.game.combat import cutting_words

    bard = Combatant(
        id=5,
        encounter_id=1,
        name="Lyra",
        side="party",
        initiative=1,
        max_hp=20,
        current_hp=20,
        armor_class=13,
        resources_json=json.dumps({"subclass": "lore", "class_uses": {"bardic_inspiration": 1}}),
    )
    events: list[str] = []
    used: set[str] = set()
    assert cutting_words([bard], 10, used, events, dice=Fours()) == 6
    assert json.loads(bard.resources_json)["class_uses"]["bardic_inspiration"] == 0
    assert cutting_words([bard], 10, set(), [], dice=Fours()) == 10  # no inspiration left
    assert any("Cutting Words" in e for e in events)


def test_short_rests_refill_superiority_and_natural_recovery(engine) -> None:
    from dndllm26.game.catalog import normalise_resources
    from dndllm26.game.progression import rest_party
    from tests.game.party import make_party, protagonist

    with Session(engine) as session:
        campaign_id = make_party(session, companions=0)
        hero = protagonist(session, campaign_id)
        hero.level = 3
        hero.resources_json = json.dumps(
            {"subclass": "battle_master", "class_uses": {"superiority": 0}}
        )
        session.add(hero)
        session.commit()
        rest_party(session, campaign_id, "short", 0)
        session.refresh(hero)
        assert json.loads(hero.resources_json)["class_uses"]["superiority"] == 4
    with Session(engine) as session:
        campaign_id = make_party(session, companions=0)
        hero = protagonist(session, campaign_id)
        hero.character_class, hero.level = "Druid", 4
        resources = normalise_resources("Druid", 4, {})
        resources["spell_slots"] = {key: 0 for key in resources["spell_slots"]}
        resources["subclass"] = "land"
        hero.resources_json = json.dumps(resources)
        session.add(hero)
        session.commit()
        rest_party(session, campaign_id, "short", 0)
        session.refresh(hero)
        after = json.loads(hero.resources_json)
        assert sum(after["spell_slots"].values()) >= 1
        assert after["natural_recovery_used"] is True


def test_draconic_hit_points_grow_with_each_level(engine) -> None:
    from dndllm26.db.models import Campaign
    from dndllm26.game.progression import apply_levels
    from tests.game.party import make_party, protagonist

    with Session(engine) as session:
        campaign_id = make_party(session, companions=0)
        hero = protagonist(session, campaign_id)
        hero.character_class, hero.level = "Sorcerer", 3
        hero.resources_json = json.dumps({"subclass": "draconic"})
        session.add(hero)
        campaign = session.get(Campaign, campaign_id)
        campaign.milestone_points = 4  # level 4
        session.add(campaign)
        session.commit()
        before = hero.max_hp
        apply_levels(session, campaign)  # the caller commits; read the sheet as it now stands
        con = (hero.constitution - 10) // 2
        assert hero.max_hp == before + max(1, 4 + con) + 1


def test_evocation_adds_intelligence_to_fire_bolt(engine, monkeypatch) -> None:
    _fixed_dice(monkeypatch)
    with Session(engine) as session:
        encounter, hero = _with_path(session, "Wizard", 3, "evocation")
        foe = _foe(session, encounter)
        foe.current_hp = foe.max_hp = 60
        session.add(foe)
        session.commit()
        _act(session, encounter, "fire_bolt", foe.id, 15, "e1")
        session.refresh(foe)
        int_mod = (hero.intelligence - 10) // 2
        assert foe.current_hp == 60 - (4 + int_mod)  # 1d10 at 4, plus Intelligence


def test_companions_pick_paths_when_a_fight_starts(engine) -> None:
    from tests.game.party import make_party, protagonist

    with Session(engine) as session:
        campaign_id = make_party(session, companions=1)
        ally = session.exec(
            select(Character).where(
                Character.campaign_id == campaign_id, Character.role != "protagonist"
            )
        ).one()
        ally.level = 3
        hero = protagonist(session, campaign_id)
        hero.level = 3
        session.add_all([ally, hero])
        session.commit()
        start_encounter(session, campaign_id, ["bandit"])
        session.commit()
        session.refresh(ally)
        assert json.loads(ally.resources_json)["subclass"] == "life"
        assert Encounter  # keep the import honest


def test_companions_use_their_paths_in_their_own_attacks(engine, monkeypatch) -> None:
    from dndllm26.game.combat import companion_path_bonus

    _fixed_dice(monkeypatch)
    with Session(engine):
        ally = Combatant(
            encounter_id=1,
            name="Sera",
            side="party",
            initiative=1,
            max_hp=20,
            current_hp=20,
            armor_class=12,
            resources_json=json.dumps({"subclass": "war"}),
        )
        foe = Combatant(
            encounter_id=1,
            name="Orc",
            side="enemy",
            initiative=1,
            max_hp=15,
            current_hp=15,
            armor_class=13,
        )
        assert companion_path_bonus(ally, "Cleric", foe, round_number=2, int_mod=0) == 4
        ally.resources_json = json.dumps({"subclass": "evocation"})
        assert companion_path_bonus(ally, "Wizard", foe, round_number=2, int_mod=3) == 3
        ally.resources_json = json.dumps({"subclass": "life"})
        assert companion_path_bonus(ally, "Cleric", foe, round_number=2, int_mod=0) == 0


def test_the_arcane_ward_survives_the_heros_first_action(engine) -> None:
    with Session(engine) as session:
        encounter, hero = _with_path(session, "Wizard", 3, "abjuration")
        foe = _foe(session, encounter)
        foe.current_hp = foe.max_hp = 60
        session.add(foe)
        session.commit()
        prepare_combat_action(
            session,
            campaign_id=encounter.campaign_id,
            encounter_id=encounter.id,
            idempotency_key="ward",
            action_id="fire_bolt",
            target_id=foe.id,
            destination_lane=None,
        )
        assert json.loads(_party(session, encounter).resources_json).get("ward_hp", 0) > 0
