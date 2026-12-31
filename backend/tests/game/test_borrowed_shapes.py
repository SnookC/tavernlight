"""Polymorph on a friend, Animal Shapes, Shapechange and True Polymorph: borrowed shapes in fights."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.db.models import Character, Combatant
from dndllm26.game import combat
from dndllm26.game.beasts import BEASTS, shape_named
from dndllm26.game.borrowed import breathe, lend, lent, shapes_for, strikes, take_off
from dndllm26.game.challenge import CHALLENGE
from dndllm26.game.combat import encounter_detail, ward_absorb
from dndllm26.game.path_fights import Scene
from dndllm26.game.spell_effects import cast
from dndllm26.game.spell_states import conditions_of, defense, sheet_of
from dndllm26.game.wild_shape import form_of
from tests.game.test_bonus_actions import _act
from tests.game.test_magic_in_fights import actions, begin, foe
from tests.game.test_spells_in_fights import Table, _foes, _ready


def _friend(c, klass: str = "Fighter", name: str = "Brom") -> Combatant:
    """A companion at the hero's side."""
    who = Character(
        campaign_id=c.character.campaign_id, name=name, role="companion", ancestry="Human",
        character_class=klass, level=c.character.level, current_hp=60, max_hp=60, armor_class=18,
        strength=18, dexterity=12, constitution=14, intelligence=10, wisdom=10, charisma=10,
    )  # fmt: skip
    c.session.add(who)
    c.session.flush()
    friend = Combatant(
        encounter_id=c.encounter.id, character_id=who.id, name=name, side="party", max_hp=60,
        current_hp=60, armor_class=18, lane="front", initiative=5, attack_bonus=8,
        damage_formula="1d8+4",
    )  # fmt: skip
    c.session.add(friend)
    c.session.flush()
    c.everyone.append(friend)
    return friend


def _scene(c, roll=None) -> Scene:
    return Scene(c.session, c.encounter, c.everyone, c.events, roll or Table())


def test_the_ratings_are_the_books() -> None:
    assert CHALLENGE["troll"] == 5 and CHALLENGE["adult_gold_dragon"] == 17
    assert CHALLENGE["goblin"] == 0.25 and BEASTS["giant_ape"].hp == 168


def test_polymorph_goes_by_level() -> None:
    assert shapes_for("beast_friend", 7)[0] == "giant_ape"
    assert "tyrannosaurus_rex" in shapes_for("beast_friend", 8)
    assert all(BEASTS[key].challenge <= 7 for key in shapes_for("beast_friend", 7))
    assert any(BEASTS[key].flies for key in shapes_for("beast_friend", 9))
    small = shapes_for("wild_friends", 15)
    assert all(BEASTS[key].challenge <= 4 and BEASTS[key].size != "huge" for key in small)


def test_shapechange_wants_a_creature_that_has_been_seen() -> None:
    assert not [key for key in shapes_for("another_shape", 17) if key.startswith("seen:")]
    seen = shapes_for("another_shape", 17, ["adult_gold_dragon", "lich", "goblin", "iron_golem"])
    assert seen[0] == "seen:adult_gold_dragon" and "seen:lich" not in seen
    assert "seen:iron_golem" not in seen
    assert "seen:ancient_red_dragon" not in shapes_for("another_shape", 17, ["ancient_red_dragon"])


def test_a_friend_becomes_an_ape_and_the_caster_holds_on(engine) -> None:
    with Session(engine) as session:
        c = _ready(session, "Wizard", ["ogre"], "beast_friend")
        friend = _friend(c)
        c.shape = "giant_ape"
        cast(c, friend)
        form = form_of(friend)
        assert form and form.name == "Giant Ape" and sheet_of(friend)["temp_hp"] == 168
        assert defense(friend, friend.armor_class) == form.ac and friend.current_hp == 60
        assert sheet_of(c.caster)["concentrating"]["spell"] == "beast_friend"
        assert "Brom becomes a giant ape" in " ".join(c.events)


def test_it_is_over_when_its_hit_points_are(engine) -> None:
    with Session(engine) as session:
        c = _ready(session, "Wizard", ["ogre"], "beast_friend")
        friend = _friend(c)
        c.shape = "giant_ape"
        cast(c, friend)
        assert ward_absorb(friend, 100, c.events) == 0 and lent(friend)
        assert ward_absorb(friend, 100, c.events) == 32  # what is left over still hurts
        assert lent(friend) is None and "wild_shape" not in conditions_of(friend)
        assert "polymorphed" not in conditions_of(friend)
        assert "concentrating" not in sheet_of(c.caster)


def test_it_is_over_when_the_caster_lets_go(engine) -> None:
    with Session(engine) as session:
        c = _ready(session, "Wizard", ["ogre"], "beast_friend")
        friend = _friend(c)
        c.shape = "giant_ape"
        cast(c, friend)
        combat._end_concentration(c.caster, c.everyone, c.events, "{name} loses {spell}.")
        assert lent(friend) is None and "temp_hp" not in sheet_of(friend)
        assert "Brom is back in their own shape." in c.events


def test_shapechange_outlives_its_hit_points(engine) -> None:
    with Session(engine) as session:
        c = _ready(session, "Wizard", ["ogre"], "another_shape", level=17)
        c.shape = "seen:adult_gold_dragon"
        cast(c, None)
        assert sheet_of(c.caster)["temp_hp"] == 243
        ward_absorb(c.caster, 250, c.events)
        assert lent(c.caster) and form_of(c.caster).name == "Adult Gold Dragon"


def test_animal_shapes_leaves_the_casters_alone(engine) -> None:
    with Session(engine) as session:
        c = _ready(session, "Druid", ["ogre"], "wild_friends", level=15)
        fighter, priest = _friend(c), _friend(c, "Cleric", "Ysolde")
        c.shape = "giant_scorpion"
        cast(c, None)
        assert lent(fighter) and not lent(priest) and not lent(c.caster)
        assert "concentrating" not in sheet_of(c.caster)


def test_an_ape_strikes_twice_and_a_dragon_bites_with_fire(engine) -> None:
    with Session(engine) as session:
        c = _ready(session, "Wizard", ["ogre"], "any_friend", level=17)
        friend, ogre = _friend(c), _foes(c)[0]
        ogre.max_hp = ogre.current_hp = 500
        c.shape = "giant_ape"
        lend(c, friend)
        strikes(_scene(c, Table(d20=15)), friend, ogre)
        assert sum("the giant ape, hits" in line for line in c.events) == BEASTS["giant_ape"].swings
        take_off(friend, c.events)
        c.shape = "seen:adult_gold_dragon"
        lend(c, friend)
        before = ogre.current_hp
        strikes(_scene(c, Table(d20=15)), friend, ogre)
        # Three blows of 2d8+8 and 1d8 fire, at threes.
        assert before - ogre.current_hp == 3 * (14 + 3)


def test_breath_has_to_gather_again(engine) -> None:
    from dndllm26.game.borrowed import another_round, breath_ready

    with Session(engine) as session:
        c = _ready(session, "Wizard", ["ogre"], "another_shape", level=17)
        ogre = _foes(c)[0]
        ogre.max_hp = ogre.current_hp = 500
        c.shape = "seen:adult_gold_dragon"
        lend(c, None)
        assert breath_ready(c.caster)
        breathe(_scene(c, Table(rest=5)), c.caster)
        assert ogre.current_hp < 500 and not breath_ready(c.caster)
        assert "breathes fire (60)" in c.events[-1]
        another_round(c.caster)
        assert breath_ready(c.caster)


@pytest.mark.parametrize("shape", sorted(f"seen:{key}" for key in CHALLENGE))
def test_every_creature_makes_a_body(shape: str) -> None:
    form = shape_named(shape)
    assert form.hp > 0 and form.ac > 4 and "d" in form.damage or form.damage.isdigit()
    assert form.text and form.name


def _wizard(session: Session, *foes: str):
    encounter, who = begin(session, list(foes), "dagger", klass="Wizard", level=9)
    sheet = json.loads(who.resources_json)
    sheet["prepared"] = ["polymorph", "fireball"]
    sheet["copied"] = ["polymorph", "fireball"]
    who.resources_json = json.dumps(sheet)
    session.add(who)
    session.commit()
    return encounter, who


def _mine(session: Session, encounter) -> Combatant:
    session.expire_all()
    return next(
        item for item in session.exec(select(Combatant)).all()
        if item.encounter_id == encounter.id and item.side == "party"
    )  # fmt: skip


def test_the_buttons_from_first_to_last(engine, monkeypatch) -> None:
    monkeypatch.setattr(combat, "enemy_target", lambda *_a, **_k: None)  # the ogre looks on
    with Session(engine) as session:
        encounter, who = _wizard(session, "ogre")
        legal = actions(session, encounter)
        into = [key for key in legal if key.startswith("into:beast_friend:")]
        rex = "into:beast_friend:tyrannosaurus_rex"
        assert rex in into and len(into) == 3 and "polymorph" in legal
        assert legal[rex]["label"] == "Polymorph: Tyrannosaurus Rex"
        assert "136 temporary HP" in legal[rex]["description"]
        _act(session, encounter, rex, "one", target_id=_mine(session, encounter).id)
        assert form_of(_mine(session, encounter)).name == "Tyrannosaurus Rex"
        session.refresh(who)
        assert json.loads(who.resources_json)["spell_slots"]["4"] == 2  # of three
        legal = actions(session, encounter)
        assert {"shape_strike", "shape_off", "move_lane"} <= set(legal)
        assert not {"weapon_attack", "fireball", "shape_breath"} & set(legal)
        assert not [key for key in legal if key.startswith(("into:", "scroll_"))]
        ogre = foe(session, encounter)
        before = ogre.current_hp
        lines = _act(session, encounter, "shape_strike", "two", target_id=ogre.id, total=25)
        assert "the tyrannosaurus rex, hits Ogre" in " ".join(lines)
        assert foe(session, encounter).current_hp < before


def test_out_of_it_again(engine, monkeypatch) -> None:
    monkeypatch.setattr(combat, "enemy_target", lambda *_a, **_k: None)
    with Session(engine) as session:
        encounter, _who = _wizard(session, "ogre")
        _act(session, encounter, "into:beast_friend:giant_ape", "one",
             target_id=_mine(session, encounter).id)  # fmt: skip
        round_now = encounter_detail(session, encounter.campaign_id)["round_number"]
        _act(session, encounter, "shape_off", "two")
        mine = _mine(session, encounter)
        assert form_of(mine) is None and not sheet_of(mine).get("concentrating")
        detail = encounter_detail(session, encounter.campaign_id)
        assert detail["round_number"] == round_now  # it costs nothing
        assert "fireball" in {one["id"] for one in detail["legal_actions"]}


def test_nothing_is_left_of_it_after_the_fight(engine) -> None:
    with Session(engine) as session:
        encounter, who = _wizard(session, "goblin")
        _act(session, encounter, "into:beast_friend:giant_ape", "one",
             target_id=_mine(session, encounter).id)  # fmt: skip
        combat._finish_victory(session, encounter, [])
        session.commit()
        session.refresh(who)
        sheet = json.loads(who.resources_json)
        assert not {"temp_hp", "lent_shape", "wild_form"} & set(sheet)
        assert "wild_shape" not in who.conditions_json and "polymorphed" not in who.conditions_json
