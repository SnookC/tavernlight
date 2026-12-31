"""Paths on the sheet: four for each warrior, their pools, their choices, and what rests bring."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session

from dndllm26.core.errors import ConflictError, ValidationError
from dndllm26.db.models import WorldState
from dndllm26.game.feats import FEATS
from dndllm26.game.folk import FOLK
from dndllm26.game.path_choices import choose, learn, path_card, picks
from dndllm26.game.path_moves import MOVES, moves_of
from dndllm26.game.path_pools import OWN_POOLS, POOLS, left, most, pools_of, short_rest, spend
from dndllm26.game.paths import PATHS, features_at, gained
from dndllm26.game.subclasses import SUBCLASSES, choose_subclass
from tests.game.party import make_party, protagonist

WARRIORS = ("Barbarian", "Fighter", "Monk", "Paladin", "Ranger", "Rogue")


def _hero(session: Session, klass: str, path: str, level: int = 3, **more):
    campaign_id = make_party(session, companions=0)
    hero = protagonist(session, campaign_id)
    hero.character_class, hero.level = klass, level
    for name, value in more.items():
        setattr(hero, name, value)
    hero.resources_json = json.dumps({"subclass": path})
    session.add(hero)
    session.commit()
    return hero


@pytest.mark.parametrize("klass", WARRIORS)
def test_every_warrior_has_four_paths_with_features_at_every_step(klass) -> None:
    paths = PATHS[klass]
    assert len(paths) == 4
    for key, path in paths.items():
        levels = [level for level, _name, _text in path.features]
        assert levels[0] == 3 and levels == sorted(levels) and max(levels) >= 14, key
        assert SUBCLASSES[klass][key]["features"][0]["level"] == 3


def test_every_move_belongs_to_a_path_and_every_pool_it_costs_exists() -> None:
    known = {key for paths in PATHS.values() for key in paths} | set(PATHS) | set(FOLK) | set(FEATS)
    known.add("shape")  # what a borrowed body can do: see borrowed.py
    for key, move in MOVES.items():
        assert {move.path, *move.also} <= known, key
        for pool, _count in (*move.cost, *move.or_else):
            assert pool in POOLS or pool in OWN_POOLS, key


def test_features_and_moves_come_with_levels() -> None:
    assert [name for _level, name, _text in features_at("champion", 9)][-1] == (
        "Additional Fighting Style"
    )
    assert gained("champion", 6, 7) == ["Additional Fighting Style"]
    assert gained(None, 1, 20) == []
    assert "shadow_step" not in moves_of("shadow", 5) and "shadow_step" in moves_of("shadow", 6)


def test_pools_grow_with_level_and_ability(engine) -> None:
    with Session(engine) as session:
        hero = _hero(session, "Fighter", "battle_master", 7)
        assert most(hero, "superiority") == 5 and most(hero, "psi") == 0
        hero.level = 15
        assert most(hero, "superiority") == 6
        monk = _hero(session, "Monk", "mercy", 11, wisdom=18)
        assert most(monk, "mercy") == 4 and most(monk, "focus") == 11
        paladin = _hero(session, "Paladin", "devotion", 11)
        assert most(paladin, "channel") == 3


def test_what_is_spent_comes_back_as_the_book_says(engine) -> None:
    with Session(engine) as session:
        hero = _hero(session, "Fighter", "battle_master", 7)
        sheet = json.loads(hero.resources_json)
        spend(sheet, hero, "superiority", 3)
        spend(sheet, hero, "insight")
        assert left(sheet, hero, "superiority") == 2 and left(sheet, hero, "insight") == 0
        assert short_rest(sheet, hero) == ["Superiority dice"]
        assert left(sheet, hero, "superiority") == 5 and left(sheet, hero, "insight") == 0
        psi = _hero(session, "Fighter", "psi_warrior", 5)
        sheet = json.loads(psi.resources_json)
        spend(sheet, psi, "psi", 3)
        short_rest(sheet, psi)
        assert left(sheet, psi, "psi") == 4
        assert {"name": "Psionic dice", "left": 4, "most": 6} in pools_of(psi, sheet)


def test_a_long_rest_brings_everything_back_and_keeps_the_choices(engine) -> None:
    from sqlmodel import select

    from dndllm26.game.progression import rest_party

    with Session(engine) as session:
        hero = _hero(session, "Fighter", "battle_master", 7)
        choose(session, hero.campaign_id, hero.id, "maneuvers", ["rally", "parry"])
        sheet = json.loads(hero.resources_json)
        spend(sheet, hero, "superiority", 4)
        spend(sheet, hero, "insight")
        hero.resources_json = json.dumps(sheet)
        state = session.exec(select(WorldState)).first()
        state.current_location = "The Stonehill Inn"
        session.add_all([hero, state])
        session.commit()
        rest_party(session, hero.campaign_id, "short", 0)
        session.refresh(hero)
        sheet = json.loads(hero.resources_json)
        assert left(sheet, hero, "superiority") == 5 and left(sheet, hero, "insight") == 0
        rest_party(session, hero.campaign_id, "long", 0)
        session.refresh(hero)
        sheet = json.loads(hero.resources_json)
        assert left(sheet, hero, "insight") == 1
        assert picks(hero, "maneuvers")[:2] == ["rally", "parry"]


def test_a_battle_master_picks_maneuvers_and_open_places_fill_themselves(engine) -> None:
    with Session(engine) as session:
        hero = _hero(session, "Fighter", "battle_master", 3)
        assert picks(hero, "maneuvers") == ["precision_attack", "trip_attack", "riposte"]
        hero = choose(session, hero.campaign_id, hero.id, "maneuvers", ["rally"])
        assert picks(hero, "maneuvers") == ["rally", "precision_attack", "trip_attack"]
        with pytest.raises(ConflictError, match="swapped"):
            choose(session, hero.campaign_id, hero.id, "maneuvers", ["parry"])
        with pytest.raises(ValidationError):
            choose(session, hero.campaign_id, hero.id, "maneuvers", ["fireball"])
        with pytest.raises(ValidationError):
            choose(session, hero.campaign_id, hero.id, "maneuvers",
                   ["rally", "parry", "riposte", "trip_attack"])  # fmt: skip
        hero.level = 7
        learn(hero, 6, 7)
        session.add(hero)
        session.commit()
        hero = choose(session, hero.campaign_id, hero.id, "maneuvers", ["parry", "riposte"])
        assert len(picks(hero, "maneuvers")) == 5 and "rally" not in hero.resources_json


def test_a_hunter_changes_prey_between_fights(engine) -> None:
    with Session(engine) as session:
        hero = _hero(session, "Ranger", "hunter", 3)
        assert picks(hero, "prey") == ["colossus_slayer"] and picks(hero, "tactics") == []
        hero = choose(session, hero.campaign_id, hero.id, "prey", ["horde_breaker"])
        assert picks(hero, "prey") == ["horde_breaker"]
        with pytest.raises(ConflictError):
            choose(session, hero.campaign_id, hero.id, "tactics", ["escape_the_horde"])


def test_the_card_shows_what_is_here_and_what_is_to_come(engine) -> None:
    with Session(engine) as session:
        hero = _hero(session, "Fighter", "battle_master", 7)
        card = path_card(hero)
        assert card["name"] == "Battle Master"
        reached = {one["name"]: one["reached"] for one in card["features"]}
        assert reached["Know Your Enemy"] and not reached["Relentless"]
        assert card["choices"][0]["count"] == 5 and len(card["choices"][0]["chosen"]) == 5
        assert card["pools"][0] == {"name": "Superiority dice", "left": 5, "most": 5}
        hero.resources_json = "{}"
        assert path_card(hero) is None


def test_levels_bring_the_news_of_the_path(engine) -> None:
    from dndllm26.db.models import Campaign
    from dndllm26.game.progression import apply_levels

    with Session(engine) as session:
        hero = _hero(session, "Fighter", "champion", 6)
        campaign = session.get(Campaign, hero.campaign_id)
        from dndllm26.game.progression import LEVEL_THRESHOLDS

        campaign.milestone_points = LEVEL_THRESHOLDS[7]
        news = " ".join(apply_levels(session, campaign))
        assert "Additional Fighting Style" in news


def test_a_path_that_teaches_a_skill_leaves_it_to_be_chosen(engine) -> None:
    with Session(engine) as session:
        campaign_id = make_party(session, companions=0)
        hero = protagonist(session, campaign_id)
        hero.level = 3
        hero.resources_json = "{}"
        session.add(hero)
        session.commit()
        hero = choose_subclass(session, campaign_id, hero.id, "battle_master")
        sheet = json.loads(hero.resources_json)
        assert sheet["skill_picks"] == 1 and "Athletics" in sheet["skill_pool"]


def test_an_assassin_gets_the_tools_of_the_trade(engine) -> None:
    with Session(engine) as session:
        campaign_id = make_party(session, companions=0)
        hero = protagonist(session, campaign_id)
        hero.character_class, hero.level = "Rogue", 3
        hero.resources_json = "{}"
        session.add(hero)
        session.commit()
        hero = choose_subclass(session, campaign_id, hero.id, "assassin")
        pack = json.loads(hero.inventory_json)
        assert "disguise kit" in pack and "poisoner's kit" in pack


def test_paths_help_with_checks_out_of_fights(engine) -> None:
    from dndllm26.game.skills import feat_edge

    with Session(engine) as session:
        champion = _hero(session, "Fighter", "champion")
        assert feat_edge(champion, "Athletics", "I shove the door open") == "Remarkable Athlete"
        thief = _hero(session, "Rogue", "thief")
        assert feat_edge(thief, "Acrobatics", "I climb the wall") == "Second-Story Work"
        assert feat_edge(thief, "Acrobatics", "I dodge the cart") is None
        liar = _hero(session, "Rogue", "assassin", 9)
        assert feat_edge(liar, "Deception", "I pretend to be a guard") == "Infiltration Expertise"
        assert feat_edge(liar, "Deception", "I lie about the gold") is None


def test_paths_shape_saves_speed_and_sight(engine) -> None:
    from dndllm26.game.armor import speed_for
    from dndllm26.game.attunement import most_items
    from dndllm26.game.path_fights import sees_by_path
    from dndllm26.game.saves import dex_save_profile, trained_saves

    with Session(engine) as session:
        stalker = _hero(session, "Ranger", "gloom_stalker", 7)
        assert "wisdom" in trained_saves(stalker) and sees_by_path(stalker)
        assert dex_save_profile(_hero(session, "Barbarian", "zealot", 6), aura=0)["reroll"]
        glory = _hero(session, "Paladin", "glory", 7)
        assert speed_for(glory) == int(glory.speed) + 10
        assert most_items(_hero(session, "Rogue", "thief", 13)) == 4
        assert most_items(_hero(session, "Rogue", "thief", 12)) == 3
        assert not sees_by_path(_hero(session, "Barbarian", "bear", 3))


def test_a_champion_chooses_a_second_style(engine) -> None:
    from dndllm26.game.fighting_styles import choose_style, knows_style, needs_style

    with Session(engine) as session:
        hero = _hero(session, "Fighter", "champion", 6)
        hero.resources_json = json.dumps({"subclass": "champion", "fighting_style": "defense"})
        session.add(hero)
        session.commit()
        assert not needs_style(hero)
        with pytest.raises(ConflictError, match="already has"):
            choose_style(session, hero.campaign_id, hero.id, "archery")
        hero.level = 7
        session.add(hero)
        session.commit()
        assert needs_style(hero)
        hero = choose_style(session, hero.campaign_id, hero.id, "archery")
        assert knows_style(hero.resources_json, "defense")
        assert knows_style(hero.resources_json, "archery") and not needs_style(hero)


def test_third_casters_get_slots_when_they_choose_the_path(engine) -> None:
    from dndllm26.game.catalog import normalise_resources, spell_slots

    assert spell_slots("Eldritch Knight", 2) == {} and spell_slots("Eldritch Knight", 3) == {"1": 2}
    assert spell_slots("Arcane Trickster", 20) == {"1": 4, "2": 3, "3": 3, "4": 1}
    sheet = normalise_resources("Rogue", 7, {"subclass": "arcane_trickster"})
    assert sheet["spell_slots"] == {"1": 4, "2": 2}
    assert normalise_resources("Rogue", 7, {"subclass": "thief"})["spell_slots"] == {}


def test_the_master_knows_what_the_path_can_do(engine) -> None:
    from dndllm26.game.spellcasting import feature_list

    with Session(engine) as session:
        told = " ".join(feature_list(_hero(session, "Rogue", "arcane_trickster", 3)))
        assert "Mage Hand Legerdemain" in told and "Spell Thief" not in told
