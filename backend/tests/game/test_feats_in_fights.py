"""What feats and fighting styles do when swords are out."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session

from dndllm26.game import combat, feat_fights
from dndllm26.game.combat import _run_automatic_turns, encounter_detail
from dndllm26.game.edges import swing_edges
from tests.game.test_barbarian_paladin import _resolve
from tests.game.test_magic_in_fights import Fixed, begin, foe, held, me
from tests.game.test_two_dice import Rolls


def _with(session: Session, foes: list[str], *pack: str, feats=(), style: str = "", **rest):
    sheet = {"feats": list(feats), "origin_picks": 0}
    if style:
        sheet["fighting_style"] = style
    return begin(session, foes, *pack, resources=sheet, **rest)


def _states(item) -> list[str]:
    return json.loads(item.conditions_json)


def test_a_sharpshooter_isnt_put_off_by_a_foe_up_close(engine) -> None:
    with Session(engine) as session:
        encounter, who = _with(session, ["ogre"], "longbow", feats=["sharpshooter"])
        mine = me(session, encounter)
        mine.lane = "front"
        session.add(mine)
        session.commit()
        shot = next(
            action
            for action in encounter_detail(session, encounter.campaign_id)["legal_actions"]
            if action["id"] == "weapon_attack"
        )
        assert "edge" not in shot
        who.resources_json = json.dumps({"feats": []})
        assert not feat_fights.aims_true(who)


def test_heavy_weapons_hit_harder_for_their_master(engine) -> None:
    with Session(engine) as session:
        encounter, who = _with(session, ["ogre"], "greatsword", feats=["great_weapon_master"])
        mine = me(session, encounter)
        assert feat_fights.extra_damage(mine, who, natural=12) == (3, ["Great Weapon Master"])
        encounter, who = _with(session, ["ogre"], "longsword", feats=["great_weapon_master"])
        assert feat_fights.extra_damage(me(session, encounter), who, natural=12) == (0, [])


def test_a_charge_counts_once(engine) -> None:
    with Session(engine) as session:
        encounter, who = _with(session, ["ogre"], "longsword", feats=["charger"])
        mine = me(session, encounter)
        assert feat_fights.extra_damage(mine, who, natural=12, dice=Rolls(6)) == (6, ["Charger"])
        assert feat_fights.extra_damage(mine, who, natural=12, dice=Rolls(6)) == (0, [])


def test_a_defensive_duelist_parries_near_hits(engine) -> None:
    with Session(engine) as session:
        encounter, who = _with(session, ["ogre"], "rapier", feats=["defensive_duelist"])
        mine, used = me(session, encounter), set()
        blow = {"defense": 14, "natural": 12, "melee": True, "used": used}
        assert not feat_fights.parries(who, mine, attack_total=17, **blow)  # beaten by 3
        assert feat_fights.parries(who, mine, attack_total=16, **blow)
        assert feat_fights.parries(
            who, mine, attack_total=14, **blow
        )  # it lasts until the next turn


def test_plates_soften_blows_for_a_master_of_heavy_armor(engine) -> None:
    with Session(engine) as session:
        _encounter, who = _with(session, ["ogre"], "chain mail", feats=["heavy_armor_master"])
        assert feat_fights.armor_soak(who, 10) == 3
        who.inventory_json = json.dumps(["leather armor"])
        assert feat_fights.armor_soak(who, 10) == 0


@pytest.mark.parametrize(
    ("feat", "weapon", "state"),
    [("slasher", "longsword", "sapped"), ("crusher", "mace", "opened"), ("slasher", "mace", "")],
)
def test_criticals_leave_a_mark(engine, feat, weapon, state) -> None:
    with Session(engine) as session:
        encounter, who = _with(session, ["ogre"], weapon, feats=[feat])
        ogre = foe(session, encounter)
        feat_fights.after_hit(
            me(session, encounter), who, ogre, key="ogre", critical=True, events=[]
        )
        assert (state in _states(ogre)) if state else not _states(ogre)
        if state == "opened":
            assert swing_edges(me(session, encounter), ogre, [], melee=True)[0] == ["Knocked open"]


def test_a_shield_master_slams_once_a_turn(engine) -> None:
    with Session(engine) as session:
        encounter, who = _with(session, ["ogre"], "longsword", "shield", feats=["shield_master"])
        mine, ogre = me(session, encounter), foe(session, encounter)
        events: list[str] = []
        blow = {"key": "ogre", "critical": False, "events": events}
        feat_fights.after_hit(mine, who, ogre, dice=Fixed(2), **blow)
        assert "prone" in _states(ogre) and "slams" in events[0]
        ogre.conditions_json = "[]"
        feat_fights.after_hit(mine, who, ogre, dice=Fixed(2), **blow)
        assert "prone" not in _states(ogre)
        feat_fights.new_turn(mine)
        feat_fights.after_hit(mine, who, ogre, dice=Fixed(2), **blow)
        assert "prone" in _states(ogre)


def test_a_poisoned_blade_bites_once(engine) -> None:
    with Session(engine) as session:
        encounter, _who = _with(session, ["ogre"], "dagger", "poisoner's kit", klass="Rogue",
                                feats=["poisoner"])  # fmt: skip
        offered = {
            action["id"]: action
            for action in encounter_detail(session, encounter.campaign_id)["legal_actions"]
        }
        assert offered["poison_blade"]["bonus"] is True
        assert "3 uses" in offered["poison_blade"]["resource"]
        _resolve(session, encounter, "poison_blade", None)
        mine = me(session, encounter)
        assert "envenomed" in _states(mine)
        assert held(mine)["poison_used"] == 1


def test_a_polearm_master_strikes_with_the_other_end(engine) -> None:
    with Session(engine) as session:
        encounter, _who = _with(session, ["ogre"], "glaive", feats=["polearm_master"])
        offered = {
            action["id"]: action
            for action in encounter_detail(session, encounter.campaign_id)["legal_actions"]
        }
        assert offered["pole_strike"]["bonus"] is True
        assert "1d4+3" in offered["pole_strike"]["description"]
        encounter, _who = _with(session, ["ogre"], "longsword", feats=["polearm_master"])
        ids = {a["id"] for a in encounter_detail(session, encounter.campaign_id)["legal_actions"]}
        assert "pole_strike" not in ids


def test_magic_initiates_have_a_cantrip_and_one_spell_a_day(engine) -> None:
    with Session(engine) as session:
        encounter, _who = _with(session, ["ogre"], "longsword", feats=["magic_initiate_wizard"],
                                intelligence=14)  # fmt: skip
        offered = {
            action["id"]: action
            for action in encounter_detail(session, encounter.campaign_id)["legal_actions"]
        }
        assert offered["fire_bolt"]["resource"] is None
        assert offered["magic_missile"]["resource"].startswith("Free once a day")
        pending, _ = combat.prepare_combat_action(
            session, campaign_id=encounter.campaign_id, encounter_id=encounter.id,
            idempotency_key="bolt", action_id="fire_bolt",
            target_id=foe(session, encounter).id, destination_lane=None,
        )  # fmt: skip
        assert pending.formula == "1d20+5"  # Int +2, proficiency +3


def test_durable_heroes_catch_their_breath(engine) -> None:
    with Session(engine) as session:
        encounter, who = _with(session, ["bandit"], "longsword", feats=["durable"])
        mine = me(session, encounter)
        mine.current_hp = who.current_hp = 20
        session.add_all([mine, who])
        session.commit()
        offered = {
            action["id"]: action
            for action in encounter_detail(session, encounter.campaign_id)["legal_actions"]
        }
        assert offered["speedy_recovery"]["bonus"] is True
        _resolve(session, encounter, "speedy_recovery", None, rolls=(6,), total=6)
        session.refresh(who)
        assert json.loads(who.resources_json)["hit_dice"] == 4


def test_a_boon_turns_one_miss_a_turn_into_a_hit(engine) -> None:
    with Session(engine) as session:
        encounter, _who = _with(session, ["ogre"], "longsword", feats=["boon_combat_prowess"])
        mine = me(session, encounter)
        assert feat_fights.turns_miss_to_hit(mine) is True
        assert feat_fights.turns_miss_to_hit(mine) is False


def test_a_boon_of_recovery_stands_you_back_up_once(engine) -> None:
    with Session(engine) as session:
        encounter, who = _with(session, ["ogre"], "longsword", feats=["boon_recovery"])
        mine = me(session, encounter)
        mine.current_hp = 0
        events: list[str] = []
        combat._stays_up(session, mine, events)
        assert mine.current_hp == 30 and "Boon of Recovery" in events[0]
        mine.current_hp = 0
        combat._stays_up(session, mine, events)
        assert mine.current_hp == 0


@pytest.mark.parametrize(
    ("style", "said"), [("protection", "covers"), ("interception", "steps in")]
)
def test_a_companion_guards_whoever_stands_beside_them(engine, monkeypatch, style, said) -> None:
    from dndllm26.db.models import Character
    from dndllm26.game.combat import start_encounter
    from sqlmodel import select
    from tests.game.party import make_party

    real = combat.roll_formula
    monkeypatch.setattr(combat, "roll_formula", lambda f, **_k: real(f, random_source=Fixed(18)))
    with Session(engine) as session:
        campaign_id = make_party(session, companions=1)
        for who in session.exec(select(Character).where(Character.campaign_id == campaign_id)):
            who.max_hp = who.current_hp = 200
            who.inventory_json = json.dumps(["longsword", "shield"])
            who.character_class = "Fighter"
            chosen = style if who.role != "protagonist" else "archery"
            who.resources_json = json.dumps({"fighting_style": chosen, "origin_picks": 0})
            session.add(who)
        session.commit()
        encounter = start_encounter(session, campaign_id, ["ogre"], picked=True)
        monkeypatch.setattr(
            combat, "enemy_target",
            lambda _actor, party: next(item for item in party if item.name == "Ash"),
        )  # fmt: skip
        events: list[str] = []
        _run_automatic_turns(session, encounter, events)
        assert any(said in line for line in events), events


def test_a_dual_wielder_swings_any_one_handed_weapon_beside_a_light_one(engine) -> None:
    from dndllm26.db.models import Character
    from dndllm26.game.weapons import offhand_weapon

    def second(main: str, *feats: str):
        with Session(engine) as session:
            cid, _eid = _with(session, ["bandit"], main, "longsword", feats=feats)
            return offhand_weapon(session.get(Character, me(session, cid).character_id))

    assert second("shortsword") is None
    assert second("shortsword", "dual_wielder") == ("longsword", "1d8")
    assert second("scimitar", "dual_wielder") == ("longsword", "1d8")  # Nick on top of it
