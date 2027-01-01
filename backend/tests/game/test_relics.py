"""The rest of the 2024 magic items: each one used in a real fight, and what the odd ones do."""

from __future__ import annotations

import json
import random

import pytest
from sqlmodel import Session, select

from dndllm26.db.models import Character, Combatant
from dndllm26.game import combat, relics
from dndllm26.game.casting import casting_by
from dndllm26.game.combat import hero_initiative, refresh_hero_damage
from dndllm26.game.gear_fights import (
    cover,
    draws_fire,
    lashes_out,
    lessened,
    light_burns,
    loses_temper,
    swallows,
)
from dndllm26.game.scores import score, settle_hit_points
from dndllm26.game.scrolls import SCROLLS
from dndllm26.game.spell_effects import cast, strike_again
from dndllm26.game.spell_states import add_state, conditions_of, defense, holds, sheet_of
from dndllm26.game.spells import POWERS, SPELLS
from dndllm26.game.story_spells import EVERY_SPELL
from dndllm26.game.treasury import BY_NAME, identify, weapon_in_hand
from dndllm26.game.weapons import main_weapon
from dndllm26.game.wondrous import castings, charges_left, regain_charges, spend
from tests.game.test_barbarian_paladin import _resolve
from tests.game.test_magic_in_fights import actions, begin, foe, held, me
from tests.game.test_spells_in_fights import Table, _foes, foes_roll  # noqa: F401

FOES = {
    "people": "bandit",
    "water": "water_elemental",
    "beast": "brown_bear",
    "outsider": "dretch",
    "elemental": "fire_elemental",
}
WEAPONS = ("dancing longsword", "defender longsword", "luck blade longsword", "berserker greataxe",
           "nine lives stealer longsword", "longsword of warning")  # fmt: skip


def _hero(session: Session, encounter) -> Combatant:
    return session.exec(
        select(Combatant).where(
            Combatant.encounter_id == encounter.id, Combatant.character_id.is_not(None)
        )
    ).one()


def _every_use() -> list[tuple[str, str]]:
    return [
        (item.name, spell)
        for item in (*BY_NAME.values(), *filter(None, map(identify, WEAPONS)))
        for spell, _cost in (*item.spells, *item.pools)
        if spell in SPELLS and spell != "flask_release"
    ]


@pytest.mark.parametrize(("name", "spell"), _every_use())
def test_every_item_does_its_work_in_a_real_fight(engine, name: str, spell: str) -> None:
    """Pressed as a button, rolled for, and told: nothing may break, and the price is paid."""
    item = identify(name)
    assert item is not None
    random.seed(7)
    with Session(engine) as session:
        klass = (
            item.classes[0]
            if item.classes
            else "Wizard"
            if item.kind in {"wand", "staff"}
            else "Fighter"
        )
        against = FOES.get(SPELLS[spell].only, "ogre")
        encounter, who = begin(session, [against, against], name, klass=klass, level=17,
                               resources={"attuned": [name]}, max_hp=900, current_hp=900)  # fmt: skip
        assert spell in castings(who), "the item offers it"
        button = actions(session, encounter).get(f"wand_{spell}")
        assert button is not None and button["description"]
        target = (
            foe(session, encounter).id
            if button["requires_target"] and button["target_type"] == "enemy"
            else None
        )
        before = json.dumps(held(me(session, encounter)).get("wand_charges"))
        events = _resolve(session, encounter, f"wand_{spell}", target)
        assert len(events) >= 2, events
        cost = next((price for key, price in item.spells if key == spell), 1)
        if spell == "retributive_strike":
            return  # the bearer may not be with us any more
        fighter = _hero(session, encounter)
        still = [one.casefold() for one in json.loads(who.inventory_json)]
        if cost and name in still:
            assert json.dumps(held(fighter).get("wand_charges")) != before


def test_powers_are_nobodys_spells() -> None:
    assert not set(POWERS) & set(EVERY_SPELL)
    assert not set(POWERS) & set(SCROLLS)
    used = {spell for item in (*BY_NAME.values(), *filter(None, map(identify, WEAPONS)))
            for spell, _cost in (*item.spells, *item.pools)}  # fmt: skip
    assert set(POWERS) <= used, set(POWERS) - used
    for item in BY_NAME.values():
        for spell, _cost in (*item.spells, *item.pools, *item.at):
            assert spell in EVERY_SPELL or spell in POWERS, (item.name, spell)


@pytest.mark.parametrize(
    ("said", "known"),
    [
        ("Figurine of Wondrous Power (Golden Lions)", "golden lions figurines"),
        ("figurine of wondrous power (onyx dog)", "onyx dog figurine"),
        ("Quaal's Feather Token (whip)", "whip feather token"),
        ("bag of tricks (tan)", "tan bag of tricks"),
        ("Bag of Tricks", "gray bag of tricks"),
        ("Deck of Many Things", "mysterious deck"),
        ("horn of valhalla (iron)", "iron horn of valhalla"),
        ("ring of elemental command (air)", "ring of air elemental command"),
        ("elemental gem (emerald)", "elemental gem of water"),
        ("Heward's Handy Haversack", "handy haversack"),
        ("iron bands of Bilarro", "iron bands"),
    ],
)
def test_items_are_known_by_their_other_names(said: str, known: str) -> None:
    item = identify(said)
    assert item is not None and item.name == known


def _using(session: Session, name: str, spell: str, foes: list[str], *, klass: str = "Fighter", level: int = 9,
           roll=None, pack: tuple[str, ...] = (), **more):  # fmt: skip
    """The casting an item makes, ready to be let go."""
    encounter, who = begin(
        session, foes, name, *pack, klass=klass, level=level, resources={"attuned": [name]}, **more
    )
    everyone = list(
        session.exec(select(Combatant).where(Combatant.encounter_id == encounter.id)).all()
    )
    mine = next(item for item in everyone if item.side == "party")
    spark = castings(who)[spell]
    c = casting_by(session, encounter, mine, who, everyone, spell, [], dc=spark.dc or None, attack=spark.attack,
                   extra=spark.extra, roll=roll or Table())  # fmt: skip
    c.item = spark.item
    return c, who, encounter


# --- Weapons with a will of their own -------------------------------------------------------------


def test_a_dancing_sword_fights_four_times_and_comes_back(engine) -> None:
    with Session(engine) as session:
        c, who, encounter = _using(session, "dancing longsword", "dancing_blade", ["ogre"], pack=("dagger",),
                                   roll=Table(d20=15))  # fmt: skip
        c.own_dice, c.attack = c.caster.damage_formula, 9
        ogre = _foes(c)[0]
        ogre.max_hp = ogre.current_hp = 500
        assert weapon_in_hand(who).name == "dancing longsword"
        cast(c, ogre)
        assert ogre.current_hp < 500
        who.resources_json = c.caster.resources_json
        assert main_weapon(who)[0] == "dagger", "the hero fights on with something else"
        for turn in range(3):
            assert "The sword has danced enough" not in " ".join(c.events), turn
            strike_again(c, ogre)
        assert "The sword has danced enough" in c.events[-1]
        who.resources_json = c.caster.resources_json
        assert main_weapon(who)[0] == "longsword"


def test_the_defender_guards_or_strikes(engine) -> None:
    with Session(engine) as session:
        c, who, encounter = _using(session, "defender longsword", "guarding_stance", ["ogre"])
        aim, armour = c.caster.attack_bonus, defense(c.caster, 16)
        cast(c, None)
        session.commit()
        refresh_hero_damage(session, encounter.id)
        assert defense(c.caster, 16) == armour + 3
        assert c.caster.attack_bonus == aim - 3
        assert actions(session, encounter)["wand_guarding_stance"]["label"] == "Defender Longsword"
        cast(c, None)
        session.commit()
        refresh_hero_damage(session, encounter.id)
        assert c.caster.attack_bonus == aim and "defending" not in conditions_of(c.caster)


def test_turning_the_defender_costs_no_time(engine) -> None:
    with Session(engine) as session:
        encounter, _who = begin(session, ["ogre"], "defender longsword")
        _resolve(session, encounter, "wand_guarding_stance", None)
        assert not held(me(session, encounter)).get("bonus_used")
        assert "weapon_attack" in actions(session, encounter)


def test_a_staff_of_striking_spends_its_charges_only_on_a_hit(engine) -> None:
    with Session(engine) as session:
        encounter, who = begin(session, ["ogre"], "staff of striking", level=9)
        target = foe(session, encounter).id
        events = _resolve(
            session, encounter, "wand_staff_strike", target, rolls=(2,), total=5, hit=False
        )
        assert any("saved for a blow that lands" in line for line in events)
        session.refresh(who)
        assert charges_left(who, "staff of striking") == 10


def test_a_staff_blow_that_lands_is_paid_for_and_hurts(engine) -> None:
    with Session(engine) as session:
        encounter, who = begin(
            session, ["hill_giant"], "staff of striking", level=9, max_hp=500, current_hp=500
        )
        events = _resolve(session, encounter, "wand_staff_strike", foe(session, encounter).id)
        assert any("(Striking Blow)" in line for line in events)
        session.refresh(who)
        assert charges_left(who, "staff of striking") == 7


def test_an_oathbow_knows_its_enemy(engine) -> None:
    with Session(engine) as session:
        encounter, who = begin(
            session,
            ["ogre", "goblin"],
            "oathbow",
            klass="Rogue",
            level=5,
            dexterity=18,
            max_hp=500,
            current_hp=500,
        )
        everyone = list(
            session.exec(select(Combatant).where(Combatant.encounter_id == encounter.id)).all()
        )
        small = next(item for item in everyone if item.name.startswith("Goblin"))
        big = next(item for item in everyone if item.name.startswith("Ogre"))
        _resolve(session, encounter, "weapon_attack", small.id, hit=False)
        session.refresh(small)
        assert "sworn" not in conditions_of(small)
        from tests.game.test_magic_in_fights import _dice_put_away

        _dice_put_away(session)
        pending, _ = combat.prepare_combat_action(
            session, campaign_id=encounter.campaign_id, encounter_id=encounter.id, idempotency_key="again",
            action_id="weapon_attack", target_id=big.id, destination_lane=None,
        )  # fmt: skip
        session.refresh(big)
        assert "sworn" in conditions_of(big)
        assert "Sworn enemy" in json.loads(pending.context_json)["helped_by"]


def _strikes(who: Character, key: str, hp: int, **more) -> object:
    from dndllm26.game.enchantments import enchanted_blow

    return enchanted_blow(who, key, "It", hp, critical=False, dice=random.Random(3), **more)


def test_a_nine_lives_stealer_takes_a_life_for_a_charge() -> None:
    from tests.game.test_treasury import hero as bearer

    who = bearer(
        "nine lives stealer longsword", resources={"attuned": ["nine lives stealer longsword"]}
    )
    blow = _strikes(who, "ogre", 60, natural=20, con_save=-10)
    assert blow.damage == 60 and "tears the life out" in blow.lines[0]
    assert charges_left(who, "nine lives stealer longsword") == 4
    assert _strikes(who, "ogre", 150, natural=20, con_save=-10).damage < 60
    assert _strikes(who, "skeleton", 13, natural=20, con_save=-10).damage == 0
    assert _strikes(who, "ogre", 60, natural=19, con_save=-10).damage == 0


def test_a_hammer_of_thunderbolts_wants_a_giants_belt() -> None:
    from tests.game.test_treasury import hero as bearer

    alone = bearer("hammer of thunderbolts", resources={"attuned": ["hammer of thunderbolts"]})
    assert score(alone, "strength") < 21
    assert _strikes(alone, "hill_giant", 105, natural=20, con_save=-10).damage < 105
    both = ["hammer of thunderbolts", "belt of hill giant strength"]
    strong = bearer(*both, resources={"attuned": both})
    assert score(strong, "strength") == 25
    assert _strikes(strong, "hill_giant", 105, natural=20, con_save=-10).damage == 105


# --- Curses ---------------------------------------------------------------------------------------


def test_a_berserker_axe_gives_hit_points_and_takes_your_temper(engine) -> None:
    from tests.game.test_treasury import hero as bearer

    who = bearer("berserker greataxe", resources={"attuned": ["berserker greataxe"]}, level=9)
    before = who.max_hp
    assert settle_hit_points(who) and who.max_hp == before + 9
    with Session(engine) as session:
        encounter, _who = begin(session, ["ogre"], "berserker greataxe", wisdom=1,
                                resources={"attuned": ["berserker greataxe"]})  # fmt: skip
        hero = me(session, encounter)
        events: list[str] = []
        for _hit in range(40):
            loses_temper(session, hero, 5, events)
        assert "berserk" in conditions_of(hero)
        friend = Combatant(encounter_id=encounter.id, name="Bo", side="party", lane=hero.lane, initiative=1,
                           max_hp=30, current_hp=30, armor_class=2)  # fmt: skip
        lashes_out([hero, friend, foe(session, encounter)], events, Table(d20=18, rest=1))
        assert friend.current_hp < 30 and "berserk, strikes Bo" in events[-1]


def test_missiles_find_whoever_carries_the_cursed_shield(engine) -> None:
    with Session(engine) as session:
        encounter, _who = begin(session, ["goblin"], "longsword", "shield of missile attraction",
                                resources={"attuned": ["shield of missile attraction"]})  # fmt: skip
        hero, archer = me(session, encounter), foe(session, encounter)
        friend = Combatant(encounter_id=encounter.id, name="Bo", side="party", lane=hero.lane, initiative=1,
                           max_hp=30, current_hp=30, armor_class=12)  # fmt: skip
        assert draws_fire(archer, friend, [hero, friend], melee=False) is hero
        assert draws_fire(archer, friend, [hero, friend], melee=True) is friend
        assert lessened(session, hero, 9, set(), [], melee=False) == 4
        assert lessened(session, hero, 9, set(), [], melee=True) == 9


# --- Worn, and quietly at work --------------------------------------------------------------------


def test_shields_shells_and_gloves_take_the_sting_out(engine) -> None:
    with Session(engine) as session:
        encounter, _who = begin(session, ["ogre"], "longsword", "arrow-catching shield",
                                "gloves of missile snaring", dexterity=16,
                                resources={"attuned": ["arrow-catching shield", "gloves of missile snaring"]})  # fmt: skip
        hero = me(session, encounter)
        assert cover(hero, melee=False) == 2 and cover(hero, melee=True) == 0
        used: set[int] = set()
        events: list[str] = []
        assert lessened(session, hero, 20, used, events, melee=False, roll=Table(rest=4)) == 13
        assert (
            lessened(session, hero, 20, used, events, melee=False, roll=Table(rest=4)) == 20
        )  # one reaction
        add_state(hero, "metal_shell")
        assert lessened(session, hero, 20, set(), events, melee=True) == 0


def test_a_helm_of_brilliance_burns_the_dead(engine) -> None:
    with Session(engine) as session:
        encounter, _who = begin(session, ["skeleton"], "longsword", "helm of brilliance",
                                resources={"attuned": ["helm of brilliance"]})  # fmt: skip
        bones = foe(session, encounter)
        bones.lane = "front"
        events: list[str] = []
        light_burns(bones, [me(session, encounter), bones], events, Table(rest=3))
        assert bones.max_hp - bones.current_hp == 3 and "helm burns" in events[0]


def test_an_ioun_stone_swallows_spells_until_it_is_full(engine) -> None:
    with Session(engine) as session:
        encounter, who = begin(session, ["mage"], "longsword", "ioun stone of absorption",
                               resources={"attuned": ["ioun stone of absorption"]})  # fmt: skip
        hero, mage = me(session, encounter), foe(session, encounter)
        events: list[str] = []
        for _spell in range(6):
            assert swallows(session, [hero], events, mage, set())
        assert not swallows(session, [hero], events, mage, {hero.id or 0})
        assert held(hero)["wand_charges"]["ioun stone of absorption"] == 2
        assert not swallows(
            session, [hero], events, mage, set()
        )  # two levels aren't enough for a third


# --- Horns, flasks and broken staffs --------------------------------------------------------------


def test_a_horn_of_blasting_may_burst(engine, foes_roll) -> None:  # noqa: F811
    with Session(engine) as session:
        c, who, _encounter = _using(
            session, "horn of blasting", "horn_blast", ["ogre"], roll=Table(rest=3)
        )
        before = c.caster.current_hp
        cast(c, _foes(c)[0])
        assert c.caster.current_hp == before - 30 and "The horn bursts" in " ".join(c.events)
        assert "horn of blasting" not in who.inventory_json


def test_warriors_answer_a_horn_and_then_it_sleeps_a_week(engine) -> None:
    with Session(engine) as session:
        c, who, _encounter = _using(session, "bronze horn of valhalla", "valhalla", ["ogre"])
        cast(c, None)
        warriors = [one for one in c.everyone if sheet_of(one).get("creature") == "berserker"]
        assert len(warriors) == 4 and all(one.side == "party" for one in warriors)
        spend(who, "valhalla", castings(who)["valhalla"])
        assert "valhalla" not in castings(who)
        for night in range(7):
            assert "valhalla" not in castings(who), night
            regain_charges(who)
        assert "valhalla" in castings(who)


def test_the_iron_horn_turns_on_whoever_isnt_a_warrior(engine) -> None:
    with Session(engine) as session:
        c, _who, _encounter = _using(
            session, "iron horn of valhalla", "valhalla", ["ogre"], klass="Wizard"
        )
        cast(c, None)
        assert sum(one.side == "enemy" and one.name == "Berserker" for one in c.everyone) == 5


def test_a_flask_holds_a_fiend_and_lets_it_out_tame(engine, foes_roll) -> None:  # noqa: F811
    with Session(engine) as session:
        c, who, _encounter = _using(session, "iron flask", "flask_trap", ["dretch", "ogre"])
        demon = next(one for one in _foes(c) if one.name == "Dretch")
        cast(c, demon)
        assert demon.defeated and sheet_of(c.caster)["iron_flask"] == "dretch"
        who.resources_json = c.caster.resources_json
        assert "flask_release" in castings(who) and "flask_trap" not in castings(who)
        c.key = "flask_release"
        cast(c, None)
        assert any(one.side == "party" and one.name == "Dretch" for one in c.everyone)
        assert "iron_flask" not in sheet_of(c.caster)


def test_a_rift_swallows_a_foe_whole(engine, foes_roll) -> None:  # noqa: F811
    with Session(engine) as session:
        c, _who, _encounter = _using(
            session, "talisman of ultimate evil", "ultimate_end", ["troll"]
        )
        cast(c, _foes(c)[0])
        assert _foes(c)[0].defeated and "nothing is left" in " ".join(c.events)


def test_breaking_a_staff_of_power(engine, foes_roll) -> None:  # noqa: F811
    with Session(engine) as session:
        c, who, _encounter = _using(session, "staff of power", "retributive_strike", ["ogre", "ogre"],
                                    klass="Wizard", level=17, roll=Table(rest=2))  # fmt: skip
        cast(c, None)
        assert all(one.defeated for one in _foes(c)), "four times every charge, on a failed save"
        assert "staff of power" not in who.inventory_json
        assert "out of the world altogether" in " ".join(c.events)
        assert c.caster.current_hp == c.caster.max_hp


@pytest.mark.parametrize("fate", range(1, 101))
def test_every_wonder_of_the_wand(engine, monkeypatch, fate: int) -> None:
    with Session(engine) as session:
        c, _who, _encounter = _using(
            session, "wand of wonder", "wonder", ["ogre", "goblin"], klass="Wizard"
        )
        rolled = c.roll

        def roll(formula: str, *args, **kwargs):  # type: ignore[no-untyped-def]
            shown = rolled(formula, *args, **kwargs)
            if formula != "1d100":
                return shown
            from dataclasses import replace

            return replace(shown, total=fate)

        c.roll = roll
        cast(c, _foes(c)[0])
        assert c.events and c.key == "wonder"


def test_choking_dust_is_no_respecter_of_persons(engine, foes_roll) -> None:  # noqa: F811
    with Session(engine) as session:
        c, _who, _encounter = _using(session, "dust of sneezing and choking", "choking_dust",
                                     ["ogre", "skeleton"], constitution=1)  # fmt: skip
        cast(c, None)
        ogre, bones = _foes(c)
        assert "choking" in conditions_of(ogre) and holds(ogre)["choking"]["dc"] == 15
        assert "choking" not in conditions_of(bones)


def test_a_bag_of_tricks_throws_a_beast(engine) -> None:
    with Session(engine) as session:
        c, _who, _encounter = _using(
            session, "tan bag of tricks", "fuzzy_beast", ["ogre"], roll=Table(rest=8)
        )
        cast(c, None)
        assert any(sheet_of(one).get("creature") == "tiger" for one in c.everyone)


def test_a_staff_whose_snake_dies_is_broken(engine) -> None:
    with Session(engine) as session:
        c, who, _encounter = _using(session, "staff of the python", "staff_serpent", ["ogre"])
        cast(c, None)
        snake = next(
            one for one in c.everyone if sheet_of(one).get("creature") == "giant_constrictor"
        )
        relics.after_the_fight(session, c.everyone)
        assert "staff of the python" in who.inventory_json
        snake.current_hp, snake.defeated = 0, True
        relics.after_the_fight(session, c.everyone)
        assert "staff of the python" not in who.inventory_json


def test_items_cast_above_a_spells_own_level(engine) -> None:
    with Session(engine) as session:
        encounter, who = begin(session, ["ogre"], "staff of power", klass="Wizard", level=17,
                               resources={"attuned": ["staff of power"]})  # fmt: skip
        spark = castings(who)["fireball"]
        assert (spark.cost, spark.extra) == (5, 2)
        button = actions(session, encounter)["wand_fireball"]
        assert "at level 5" in button["description"] and "10d6" in button["description"]


def test_prayer_beads_take_only_a_moment(engine) -> None:
    with Session(engine) as session:
        encounter, _who = begin(session, ["ogre"], "mace", "necklace of prayer beads", klass="Cleric",
                                resources={"attuned": ["necklace of prayer beads"]})  # fmt: skip
        assert actions(session, encounter)["wand_bless"].get("bonus")
        _resolve(session, encounter, "wand_bless", None)
        assert held(me(session, encounter)).get("bonus_used")
        assert "weapon_attack" in actions(session, encounter)


def test_a_weapon_of_warning_wakes_everybody() -> None:
    from tests.game.test_treasury import hero as bearer

    who = bearer("longsword")
    plain = [hero_initiative(who, random.Random(seed)) for seed in range(200)]
    warned = [hero_initiative(who, random.Random(seed), warned=True) for seed in range(200)]
    assert sum(warned) > sum(plain)


def test_a_luck_blade_is_one_more_chance_a_day() -> None:
    from dndllm26.game.inspiration import luck_left
    from tests.game.test_treasury import hero as bearer

    who = bearer("luck blade rapier", resources={"attuned": ["luck blade rapier"]})
    assert luck_left(who) == 1
    who.resources_json = json.dumps({"attuned": ["luck blade rapier"], "luck_used": 1})
    assert luck_left(who) == 0


# --- What they do in the story --------------------------------------------------------------------


def _bearer(
    session: Session, *pack: str, klass: str = "Fighter", level: int = 9
) -> tuple[int, Character]:
    from tests.game.party import make_party, protagonist

    campaign_id = make_party(session, companions=0)
    who = protagonist(session, campaign_id)
    who.character_class, who.level = klass, level
    who.inventory_json = json.dumps([*pack, "20 gp"])
    who.resources_json = json.dumps({"attuned": list(pack)})
    session.add(who)
    session.commit()
    return campaign_id, who


def test_a_fighter_can_teleport_with_the_right_hat_on(engine) -> None:
    from dndllm26.game.story_magic import cast_in_words, castable, magic_menu

    with Session(engine) as session:
        campaign_id, who = _bearer(session, "helm of teleportation", "hat of disguise")
        assert {"teleport", "disguise_self"} <= set(castable(who))
        entry = next(one for one in magic_menu(who) if one["key"] == "teleport")
        assert entry["ready"] and entry["cost"] == "Helm of Teleportation · 3 charges"
        told = cast_in_words(
            session, campaign_id, None, "I cast Teleport and take us to Hollowmere."
        )
        assert "casts Teleport (from the helm of teleportation, 2 left)" in told[0]
        assert charges_left(who, "helm of teleportation") == 2


def test_using_an_item_by_name_casts_its_spell(engine) -> None:
    from dndllm26.game.story_magic import cast_in_words, items_used

    with Session(engine) as session:
        campaign_id, who = _bearer(
            session, "crystal ball", "staff of the magi", klass="Wizard", level=17
        )
        assert [
            key
            for _who, key, _rest in items_used(
                [who], "I gaze into the crystal ball, looking for Ama."
            )
        ] == ["scrying"]
        assert not items_used([who], "I sell the crystal ball to Ama.")
        assert not items_used([who], "I use the staff of the magi to scare him.")  # which spell?
        told = cast_in_words(session, campaign_id, None, "I gaze into my crystal ball to find Ama.")
        assert "against DC 17" in told[0]


def test_an_item_spares_the_slot_and_the_materials(engine) -> None:
    from dndllm26.game.story_magic import cast_in_words

    with Session(engine) as session:
        campaign_id, who = _bearer(session, "gem of seeing", klass="Wizard", level=13)
        told = cast_in_words(session, campaign_id, None, "I cast True Seeing on myself.")
        assert "from the gem of seeing" in told[0] and "mushroom" not in told[0]


def test_the_amulet_of_the_planes_has_ideas_of_its_own(engine) -> None:
    from dndllm26.game.story_magic import cast_in_words

    with Session(engine) as session:
        campaign_id, _who = _bearer(session, "amulet of the planes")
        low = cast_in_words(
            session, campaign_id, None, "I cast Plane Shift to the Feywild.", Fixed(2)
        )
        assert "ideas of its own" in low[0]
        high = cast_in_words(
            session, campaign_id, None, "I cast Plane Shift to the Feywild.", Fixed(20)
        )
        assert "The amulet obeys" in high[0]


class Fixed:
    """A die that always shows the same face."""

    def __init__(self, face: int) -> None:
        self.face = face

    def randint(self, low: int, high: int) -> int:
        return max(low, min(high, self.face))


# --- Curses, and how to be rid of them ------------------------------------------------------------


def test_a_curse_shows_only_once_you_are_bound_and_holds_on(engine) -> None:
    from dndllm26.core.errors import ConflictError
    from dndllm26.game.attunement import attune, attuned, end_attunement, settle_at_rest
    from dndllm26.game.hired_spells import hire, hired_named
    from dndllm26.game.magic_card import magic_card

    with Session(engine) as session:
        campaign_id, who = _bearer(session, "shield of missile attraction")
        who.resources_json, who.inventory_json = (
            "{}",
            json.dumps(["shield of missile attraction", "900 gp"]),
        )
        session.commit()
        assert attuned(who) == [], "nobody is bound to it without asking"
        assert settle_at_rest(who) == []
        assert "curse" not in magic_card(who)["items"]["shield of missile attraction"]
        line = attune(session, campaign_id, who.id, "shield of missile attraction")
        assert "It is cursed" in line
        assert magic_card(who)["items"]["shield of missile attraction"]["curse"]
        with pytest.raises(ConflictError, match="Remove Curse"):
            end_attunement(session, campaign_id, who.id, "shield of missile attraction")
        said = hire(session, campaign_id, who.id, hired_named("Remove Curse"))
        assert "is free of the shield of missile attraction" in said
        assert attuned(who) == []


# --- Cards, beans and patches ---------------------------------------------------------------------


@pytest.mark.parametrize("face", range(1, 101))
def test_every_card_can_be_drawn(engine, face: int) -> None:
    """The full deck and the small one, whatever turns up."""
    from dndllm26.game import curios

    with Session(engine) as session:
        for full in (True, False):
            campaign_id, who = _bearer(session, "mysterious deck", "cloak of protection", level=11)
            who.resources_json = json.dumps({"deck": {"full": full, "gone": []}})

            class Rigged(random.Random):
                first = True

                def randint(self, low: int, high: int) -> int:
                    if high == 100 and Rigged.first:
                        Rigged.first = False
                        return face
                    return super().randint(low, high)

            Rigged.first = True
            told = curios.draw_cards(session, who, 1, Rigged(4))
            assert told and all(len(line) > 12 for line in told)
            assert curios.fated(who)["drawn"]
            curios.fate_line(who)
            session.commit()


def test_a_card_drawn_from_the_hero_card(engine) -> None:
    from dndllm26.core.errors import ConflictError
    from dndllm26.game.curios import button
    from dndllm26.game.elixirs import use_item

    with Session(engine) as session:
        campaign_id, who = _bearer(session, "deck of many things")
        assert button(who, identify("mysterious deck"))["use"] == "Draw a card"
        line = use_item(
            session, campaign_id, who.id, "deck of many things", choice="2", dice=random.Random(8)
        )
        assert "draws two cards" in line
        with pytest.raises(ConflictError):
            use_item(session, campaign_id, who.id, "deck of many things", choice="1")


def test_the_ruin_leaves_only_magic(engine) -> None:
    from dndllm26.game.curios import _ruin
    from dndllm26.game.holdings import HOLDINGS, owned, take_over

    with Session(engine) as session:
        campaign_id, who = _bearer(session, "cloak of protection")
        who.inventory_json = json.dumps(["cloak of protection", "900 gp", "diamond (2)", "rope"])
        take_over(session, campaign_id, next(one.key for one in HOLDINGS if one.for_sale))
        session.commit()
        said = _ruin(session, who, None)
        assert "10,900 gp" in said and "deeds" in said
        assert json.loads(who.inventory_json) == ["cloak of protection", "rope"]
        assert owned(session, campaign_id) == []


def test_the_fates_undo_a_death_and_the_moon_grants_a_wish(engine) -> None:
    from dndllm26.game.story_magic import cast_in_words

    with Session(engine) as session:
        encounter, _who = begin(session, ["ogre"], "longsword", resources={"fated": {"fates": 1}})
        hero = me(session, encounter)
        hero.current_hp = 0
        events: list[str] = []
        combat._stays_up(session, hero, events)
        assert hero.current_hp == hero.max_hp and "never happened" in events[0]
        hero.current_hp = 0
        combat._stays_up(session, hero, events)
        assert hero.current_hp == 0
    with Session(engine) as session:
        campaign_id, who = _bearer(session, "longsword")
        who.resources_json = json.dumps({"fated": {"wishes": 2}})
        session.commit()
        told = cast_in_words(session, campaign_id, None, "I cast Wish: I wish for my brother back.")
        assert "from the card of the Moon, 1 left" in told[0]


def test_a_knight_and_a_golem_walk_into_every_fight_until_they_fall(engine) -> None:
    from dndllm26.game.curios import retinue

    serving = [
        {"creature": "knight", "name": "Ser Maren Tol"},
        {"creature": "stone_golem", "name": "Mira's golem"},
    ]
    with Session(engine) as session:
        encounter, who = begin(session, ["ogre"], "longsword", resources={"retinue": serving})
        everyone = list(
            session.exec(select(Combatant).where(Combatant.encounter_id == encounter.id)).all()
        )
        knight = next(one for one in everyone if one.name == "Ser Maren Tol")
        assert knight.side == "party" and any(one.name == "Mira's golem" for one in everyone)
        knight.current_hp, knight.defeated = 0, True
        relics.after_the_fight(session, everyone)
        assert [one["name"] for one in retinue(who)] == ["Mira's golem"]


@pytest.mark.parametrize("face", [1, 5, 15, 25, 35, 45, 55, 65, 75, 85, 93, 98])
def test_every_kind_of_bean(engine, face: int) -> None:
    from dndllm26.game.curios import _plant

    with Session(engine) as session:
        _campaign_id, who = _bearer(session, "bag of beans")
        line, foes = _plant(session, who, Fixed(face))
        assert len(line) > 20
        assert foes == {65: ["bulette"]}.get(face, [])
        if face == 85:
            assert "rainbow egg (7)" in who.inventory_json


def test_a_bean_may_want_a_fight(engine) -> None:
    from dndllm26.game.combat import active_encounter
    from dndllm26.game.elixirs import use_item

    with Session(engine) as session:
        campaign_id, who = _bearer(session, "bag of beans")
        use_item(session, campaign_id, who.id, "bag of beans", dice=Fixed(65))
        assert active_encounter(session, campaign_id) is not None
        session.refresh(who)
        assert charges_left(who, "bag of beans") == 7


def test_death_comes_with_half_your_strength(engine) -> None:
    from dndllm26.game.combat import active_encounter
    from dndllm26.game.elixirs import use_item

    with Session(engine) as session:
        campaign_id, who = _bearer(session, "mysterious deck")
        who.max_hp = who.current_hp = 80
        session.commit()

        class Skull(random.Random):
            faces = [50, 70]

            def randint(self, low: int, high: int) -> int:
                return self.faces.pop(0) if self.faces else super().randint(low, high)

        use_item(session, campaign_id, who.id, "mysterious deck", choice="1", dice=Skull())
        fight = active_encounter(session, campaign_id)
        death = foe(session, fight)
        assert death.name == "Avatar of Death" and death.max_hp == 40
        assert combat.attacks_for(death) == 2


def test_patches_become_things(engine) -> None:
    from dndllm26.game.curios import _patch

    with Session(engine) as session:
        _campaign_id, who = _bearer(session, "robe of useful items")
        for seed in range(120):
            assert "The patch comes away" in _patch(who, random.Random(seed))
        assert "healing potion" in who.inventory_json and "scroll of" in who.inventory_json


def test_a_golem_takes_gold_and_weeks_and_a_caster(engine) -> None:
    from dndllm26.game.curios import GOLEMS, golem_of, retinue
    from dndllm26.game.elixirs import use_item
    from dndllm26.game.clock import current_time

    with Session(engine) as session:
        campaign_id, who = _bearer(session, "manual of golems")
        line = use_item(session, campaign_id, who.id, "manual of golems")
        assert "psychic damage" in line and "manual of golems" in who.inventory_json
        who.character_class, who.level, who.current_hp = "Wizard", 17, who.max_hp
        who.inventory_json = json.dumps(["manual of golems", "120000 gp"])
        who.resources_json = "{}"
        from dndllm26.db.models import WorldState

        state = session.exec(
            select(WorldState).where(WorldState.campaign_id == campaign_id)
        ).first()
        state.current_location = "The Copper Kettle Inn"
        session.add_all([who, state])
        session.commit()
        kind = golem_of(who)
        _most, gold, days = GOLEMS[kind]
        before = current_time(session, campaign_id)[0]
        line = use_item(session, campaign_id, who.id, "manual of golems")
        assert "opens its eyes" in line
        assert retinue(who) == [{"creature": f"{kind}_golem", "name": f"{who.name}'s {kind} golem"}]
        assert f"{120_000 - gold} gp" in who.inventory_json
        assert current_time(session, campaign_id)[0] == before + days


def test_a_ring_holds_a_friends_spell(engine) -> None:
    from dndllm26.game.curios import button, room_left, storable
    from dndllm26.game.elixirs import use_item

    with Session(engine) as session:
        campaign_id, who = _bearer(session, "ring of spell storing", klass="Wizard", level=9)
        ring = identify("ring of spell storing")
        assert button(who, ring)["choices"]
        spell, slot = next(
            pair for pair in storable(who, ring) if pair[0] in SPELLS and SPELLS[pair[0]].dice
        )
        line = use_item(session, campaign_id, who.id, "ring of spell storing", choice=spell)
        assert "into the ring of spell storing" in line and room_left(who, ring) == 5 - slot
        spark = castings(who)[spell]
        assert spark.stored and spark.dc > 10
        assert spend(who, spell, spark) == "" and spell not in castings(who)
        assert room_left(who, ring) == 5


def test_a_periapt_heals_once_a_day_and_poison_is_poison(engine) -> None:
    from dndllm26.core.errors import ConflictError
    from dndllm26.game.elixirs import use_item

    with Session(engine) as session:
        campaign_id, who = _bearer(session, "periapt of health", "potion of poison")
        who.current_hp = 10
        session.commit()
        assert "HP)" in use_item(session, campaign_id, who.id, "periapt of health")
        assert who.current_hp > 10
        with pytest.raises(ConflictError):
            use_item(session, campaign_id, who.id, "periapt of health")
        assert "It's poison" in use_item(session, campaign_id, who.id, "potion of poison")


def test_magic_arrows_are_spent_when_they_hit() -> None:
    from dndllm26.game.ammunition import best_shot, missile, shot_lands
    from dndllm26.game.magic_items import worn_bonuses
    from tests.game.test_treasury import hero as bearer

    assert missile("+2 arrows") == ("arrow", 2, "") and missile("+1 crossbow bolt") == (
        "bolt",
        1,
        "",
    )
    assert missile("arrow of dragon slaying") == ("arrow", 0, "dragon")
    assert missile("arrows of slaying (undead)") == ("arrow", 0, "undead")
    assert missile("arrows") is None and missile("arrow of slaying") is None
    who = bearer("longbow", "+1 arrow (2)", "+1 bolt (5)", "arrow of dragon slaying")
    assert best_shot(who) == 1 and worn_bonuses(who)["attack"] == 1
    more, said = shot_lands(who, "dragon", "the wyrm", 250, 5, random.Random(1))
    assert more > 5 and "made for the wyrm" in said[0]
    assert "slaying" not in who.inventory_json and "+1 arrow (2)" in who.inventory_json
    for _shot in range(2):
        assert shot_lands(who, "giant", "a giant", 100, 5) == (0, [])
    assert best_shot(who) == 0 and "+1 bolt (5)" in who.inventory_json
    sword = bearer("longsword", "+3 arrow (9)")
    assert worn_bonuses(sword)["attack"] == 0


def test_magic_arrows_in_a_real_fight(engine) -> None:
    with Session(engine) as session:
        encounter, who = begin(session, ["ogre"], "longbow", "+2 arrow (5)", level=4, dexterity=16)
        aim = me(session, encounter).attack_bonus
        _resolve(session, encounter, "weapon_attack", foe(session, encounter).id)
        session.refresh(who)
        assert "+2 arrow (4)" in who.inventory_json
        who.inventory_json = json.dumps(["longbow", "arrows (20)"])
        session.commit()
        refresh_hero_damage(session, encounter.id)
        assert me(session, encounter).attack_bonus == aim - 2


def test_a_tower_in_a_pocket_and_a_stone_instead_of_supper(engine) -> None:
    from dndllm26.db.models import WorldState
    from dndllm26.game.progression import _feed_party, _safe_to_rest

    with Session(engine) as session:
        campaign_id, who = _bearer(session, "instant fortress", "ioun stone of sustenance")
        state = session.exec(
            select(WorldState).where(WorldState.campaign_id == campaign_id)
        ).first()
        state.current_location = "The Wolfwood"
        session.commit()
        assert _safe_to_rest(session, campaign_id)
        assert _feed_party([who]) == (set(), [])
        who.inventory_json, who.resources_json = "[]", "{}"
        session.commit()
        assert not _safe_to_rest(session, campaign_id)
        assert _feed_party([who])[0] == {who.name}


def test_nobody_sells_a_curse_but_a_hoard_may_hold_one() -> None:
    from dndllm26.game.hoard import pick_treasure, treasure_pool
    from tests.game.test_treasury import hero as bearer

    assert "shield of missile attraction" not in treasure_pool("rare")
    assert "shield of missile attraction" in treasure_pool("rare", cursed=True)
    found = {pick_treasure([bearer("longsword", level=level)], random.Random(seed))
             for level in (5, 12, 18) for seed in range(700)}  # fmt: skip
    assert all(identify(name) for name in found)
    assert (
        "dragon orb" not in found and "rainbow egg" not in found and "potion of poison" not in found
    )
    assert len(found) > 150
