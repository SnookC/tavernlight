"""Signature monster tricks: wolf packs, spider venom, zombie toughness, dragon breath."""

from __future__ import annotations

import json

from dndllm26.db.models import Combatant
from dndllm26.game.combat import dragon_breath, undead_fortitude
from dndllm26.game.edges import swing_edges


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
        resources_json=json.dumps({"enemy_key": key}),
        **extra,
    )


def test_wolves_hunt_better_in_packs() -> None:
    def hunts(one, *others) -> bool:
        prey = _c("", side="party")
        return swing_edges(one, prey, [one, prey, *others], melee=True) == (["Pack"], [])

    wolf, other, bandit = _c("wolf"), _c("wolf"), _c("bandit")
    assert hunts(wolf, other)
    assert not hunts(wolf, bandit)
    assert hunts(_c("kobold"), _c("kobold"))
    other.defeated = True
    assert not hunts(wolf, other)


def test_a_zombie_can_shrug_off_a_killing_blow_but_not_a_critical() -> None:
    zombie = _c("zombie")
    assert undead_fortitude(zombie, damage=6, critical=False, dice=Rolls(10)) is True  # 10+3 >= 11
    assert undead_fortitude(zombie, damage=6, critical=False, dice=Rolls(2)) is False
    assert undead_fortitude(zombie, damage=6, critical=True, dice=Rolls(20)) is False
    assert undead_fortitude(_c("bandit"), damage=1, critical=False, dice=Rolls(20)) is False


def test_a_dragon_breathes_fire_over_the_party_then_must_recharge() -> None:
    dragon = _c("young_dragon", hp=136)
    hero = _c("hero", side="party", hp=60, dexterity_modifier=2)
    friend = _c("friend", side="party", hp=60, dexterity_modifier=0)
    events: list[str] = []
    # breath ready; hero saves (18+2), friend fails (3+0); damage 16d6 all 3s = 48
    assert dragon_breath(dragon, [hero, friend], events, dice=Rolls(18, 3, *[3] * 16)) is True
    assert friend.current_hp == 12 and hero.current_hp == 36
    assert any("breathes" in e for e in events)
    # next turn: recharge roll 4 fails, so no breath
    assert dragon_breath(dragon, [hero, friend], [], dice=Rolls(4)) is False
    # recharge on a 6
    assert dragon_breath(dragon, [hero, friend], [], dice=Rolls(6, 20, 20, *[1] * 16)) is True


def test_a_wights_touch_drains_life_until_a_long_rest(engine) -> None:
    from sqlmodel import Session, select

    from dndllm26.db.models import Character
    from dndllm26.game.combat import life_drain
    from dndllm26.game.progression import rest_party
    from tests.game.test_clock import _ready

    with Session(engine) as session:
        campaign_id = _ready(session)
        hero = session.exec(select(Character).where(Character.campaign_id == campaign_id)).one()
        full = hero.max_hp
        target = _c("hero", side="party", hp=full)
        target.character_id = hero.id
        events: list[str] = []
        life_drain(session, _c("wight"), target, 4, events)
        assert target.max_hp == full - 4 and hero.max_hp == full - 4
        assert any("drains" in e for e in events)
        life_drain(session, _c("bandit"), target, 4, [])
        assert hero.max_hp == full - 4
        session.commit()
        rest_party(session, campaign_id, "long", 0, dice=Rolls(6))
        session.refresh(hero)
        assert hero.max_hp == full and hero.current_hp == full


def test_archers_shoot_past_the_front_line_while_brutes_fight_whoever_is_in_front() -> None:
    from dndllm26.game.combat import enemy_target

    front = _c("hero", side="party", hp=30)
    front.lane = "front"
    back = _c("wizard", side="party", hp=8)
    back.lane = "back"
    assert enemy_target(_c("goblin"), [front, back]) is back
    assert enemy_target(_c("bandit"), [front, back]) is front
    front.current_hp = 0
    assert enemy_target(_c("bandit"), [front, back]) is back


def test_a_seasoned_rogue_halves_the_first_hit_each_round(engine) -> None:
    from sqlmodel import Session

    from dndllm26.game.combat import uncanny_dodge

    with Session(engine):
        target = _c("vex", side="party", hp=30)
        used: set[int] = set()
        assert uncanny_dodge("Rogue", 5, target, 10, used) == 5
        assert uncanny_dodge("Rogue", 5, target, 10, used) == 10  # only once a round
        assert uncanny_dodge("Rogue", 4, _c("b", side="party"), 10, set()) == 10
        assert uncanny_dodge("Fighter", 9, _c("c", side="party"), 10, set()) == 10


def test_a_monks_stunning_strike_can_cost_a_foe_its_turn() -> None:
    from dndllm26.game.combat import stunning_strike

    foe = _c("bandit")
    events: list[str] = []
    assert stunning_strike(5, 16, foe, events, dice=Rolls(3)) is True  # DC 8+3+3=14 vs 3+2
    assert "stunned" in json.loads(foe.conditions_json)
    assert stunning_strike(4, 16, _c("bandit"), [], dice=Rolls(1)) is False  # not yet level 5
    assert stunning_strike(5, 16, _c("bandit"), [], dice=Rolls(15)) is False  # saved


def test_a_druid_in_wolf_form_takes_hits_on_the_wolf_first() -> None:
    from dndllm26.game.combat import WILD_SHAPE_HP, start_wild_shape, wild_shape_absorb

    druid = _c("druid", side="party", hp=12)
    events: list[str] = []
    start_wild_shape(druid, events)
    assert "wild_shape" in json.loads(druid.conditions_json) and WILD_SHAPE_HP == 11
    assert wild_shape_absorb(druid, 6, events) == 0  # wolf takes it all
    assert wild_shape_absorb(druid, 8, events) == 3  # 5 left on the wolf, 3 spill over
    assert "wild_shape" not in json.loads(druid.conditions_json)
    assert any("wolf form" in e for e in events)
    assert wild_shape_absorb(druid, 4, []) == 4  # back in own shape


def test_druids_can_wild_shape_from_level_two(engine) -> None:
    from sqlmodel import Session

    from dndllm26.game.combat import encounter_detail
    from tests.game.test_barbarian_paladin import _fight

    with Session(engine) as session:
        encounter, _me = _fight(session, "Druid", level=2)
        ids = {a["id"] for a in encounter_detail(session, encounter.campaign_id)["legal_actions"]}
        assert "wild_shape" in ids


def test_companion_casters_fight_with_their_cantrips() -> None:
    from dndllm26.game.combat import companion_cantrip_hit

    troll = _c("troll", hp=84)
    troll.current_hp = 60
    events: list[str] = []
    assert companion_cantrip_hit("Wizard", "Bryn", troll, 7, events) is True
    assert events == ["Bryn hits Troll with Fire Bolt for 7 damage."]
    assert "burned" in json.loads(troll.conditions_json)  # fire stops the troll healing
    other: list[str] = []
    bandit = _c("bandit")
    assert companion_cantrip_hit("Cleric", "Ana", bandit, 5, other) is True
    assert other == ["Ana hits Bandit with Sacred Flame for 5 damage."]
    assert "burned" not in json.loads(bandit.conditions_json or "[]")
    assert companion_cantrip_hit("Fighter", "Gar", bandit, 5, []) is False


def test_wild_shape_beasts_grow_with_the_druid() -> None:
    from dndllm26.game.combat import _weapon_formula, start_wild_shape, wild_shape_beast

    assert wild_shape_beast(2) == ("wolf", 11, "2d4+2")
    assert wild_shape_beast(4) == ("black bear", 19, "2d6+2")
    assert wild_shape_beast(8) == ("brown bear", 34, "2d6+4")
    druid = _c("druid", side="party", hp=40)
    events: list[str] = []
    start_wild_shape(druid, events, level=8)
    assert json.loads(druid.resources_json)["wild_hp"] == 34
    assert _weapon_formula(druid) == "2d6+4"
    assert "brown bear" in events[0]
