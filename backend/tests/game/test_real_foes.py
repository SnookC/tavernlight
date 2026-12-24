"""A dragon is a dragon. Foes used to be swapped for a bandit's stats when they were too strong for
the party, so a level 1 hero could kill a "dragon" with 11 hit points."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.db.models import Combatant
from dndllm26.game import style
from dndllm26.game.combat import balanced_enemy_keys, start_encounter
from tests.game.party import make_party


def _foes(session: Session, encounter) -> list[Combatant]:
    return list(
        session.exec(
            select(Combatant).where(
                Combatant.encounter_id == encounter.id, Combatant.side == "enemy"
            )
        )
    )


def test_pick_a_fight_with_a_dragon_and_you_get_a_dragon(engine) -> None:
    with Session(engine) as session:
        campaign_id = make_party(session, companions=0)
        events: list[str] = []
        encounter = start_encounter(
            session, campaign_id, ["young_dragon"], ["The Red Wyrm"], events, picked=True
        )
        foe = _foes(session, encounter)[0]
        assert foe.name == "The Red Wyrm" and foe.max_hp > 150
        assert json.loads(foe.resources_json)["enemy_key"] == "young_dragon"
        assert any("far beyond you" in e for e in events), events


def test_the_easy_style_still_scales_foes_down(engine) -> None:
    style.configure("easy")
    try:
        with Session(engine) as session:
            campaign_id = make_party(session, companions=0)
            encounter = start_encounter(session, campaign_id, ["young_dragon"], picked=True)
            assert _foes(session, encounter)[0].max_hp < 60
    finally:
        style.configure("true")


def test_a_foe_the_gm_springs_on_you_is_a_weaker_one_of_its_kind(engine) -> None:
    """A fair GM doesn't drop a wight on a level 1 hero: it's something weaker, and it says so."""
    with Session(engine) as session:
        campaign_id = make_party(session, companions=0)
        assert balanced_enemy_keys(session, campaign_id, ["wight"]) == ["skeleton"]
        events: list[str] = []
        encounter = start_encounter(session, campaign_id, ["wight"], ["The Barrow King"], events)
        foe = _foes(session, encounter)[0]
        assert foe.name == "The Barrow King"
        assert json.loads(foe.resources_json)["enemy_key"] == "skeleton"
        assert any("no stronger than a Skeleton" in e for e in events), events


def test_a_fight_within_reach_says_nothing(engine) -> None:
    with Session(engine) as session:
        campaign_id = make_party(session, companions=0)
        events: list[str] = []
        encounter = start_encounter(session, campaign_id, ["goblin"], ["Snag"], events, picked=True)
        assert _foes(session, encounter)[0].name == "Snag"
        assert not any("beyond you" in e or "no stronger" in e for e in events)


@pytest.mark.real_initiative
def test_foes_who_win_initiative_take_their_whole_turn(engine, monkeypatch) -> None:
    """They used to get a single plain attack before the hero; the book gives them a full turn."""
    from dndllm26.game import combat

    monkeypatch.setattr(combat, "hero_initiative", lambda *a, **k: -5)
    with Session(engine) as session:
        campaign_id = make_party(session, companions=0)
        events: list[str] = []
        start_encounter(session, campaign_id, ["mage"], ["Iarno"], events, picked=True)
        assert any("fireball" in e for e in events), events


@pytest.mark.parametrize(
    ("said", "model", "key", "name"),
    [
        ("I attack the goblin", "bandit", "goblin", "Goblin"),
        ("I attack the ogre", "bandit", "ogre", "Ogre"),
        ("I attack the dire wolf", "wolf", "dire_wolf", "Dire Wolf"),
        ("I attack the bandit captain", "bandit", "bandit_captain", "Bandit Captain"),
        ("I attack the mage", "bandit", "mage", "Mage"),
        ("I attack the guard", "veteran", "veteran", "Guard"),  # a tougher guard: the GM's call
        ("I attack the wolf", "dire_wolf", "wolf", "Wolf"),
    ],
)
def test_the_foe_you_name_is_the_foe_you_fight(said, model, key, name) -> None:
    from dndllm26.game.combat import assess_combat

    found = assess_combat(said, model_enemy_keys=(model,))
    assert found.enemy_keys == (key,) and found.display_names == (name,)
    alone = assess_combat(said)
    assert alone.display_names == (name,)


def test_no_monster_is_mistaken_for_scenery() -> None:
    from dndllm26.game.catalog import ENEMIES
    from dndllm26.game.fate import PLURAL
    from dndllm26.game.text import harmless_strike

    for key, stats in ENEMIES.items():
        for name in (stats["name"], PLURAL[key]):
            assert not harmless_strike(f"I attack the {name}"), name
            assert not harmless_strike(f"I shoot an arrow at the {name}"), name
    for thing in ("I kick the stone wall", "I strike a match", "I hit the rock", "I punch the ice"):
        assert harmless_strike(thing), thing


def test_an_old_foes_name_doesnt_shorten_a_new_ones() -> None:
    from dndllm26.game.combat import assess_combat

    found = assess_combat("I attack the winter wolf", known_npcs=("Wolf", "Mara"))
    assert found.display_names == ("Winter Wolf",) and found.enemy_keys == ("winter_wolf",)
    kept = assess_combat("I attack Garrick the guard", known_npcs=("Garrick",))
    assert kept.display_names == ("Garrick",)


def test_attacking_several_brings_several() -> None:
    from dndllm26.game.combat import assess_combat

    found = assess_combat("I attack the wolves", model_enemy_keys=("bandit",))
    assert found.enemy_keys == ("wolf", "wolf") and found.display_names == ("Wolf 1", "Wolf 2")


class _NoOnes:
    def __init__(self, dice) -> None:
        self.dice = dice

    def randint(self, low: int, high: int) -> int:
        return self.dice.randint(max(2, low), high)


@pytest.mark.real_initiative
def test_a_hero_knocked_down_before_their_first_turn_stands_up_for_it(engine, monkeypatch) -> None:
    from dndllm26.game import combat

    monkeypatch.setattr(combat, "hero_initiative", lambda *a, **k: -5)
    monkeypatch.setattr(
        combat, "trip", lambda actor, target, *a, **k: combat._add_condition(target, "prone")
    )
    from random import Random

    real = combat.roll_formula
    # Nobody rolls the natural 1 that misses whatever the armour.
    monkeypatch.setattr(
        combat,
        "roll_formula",
        lambda formula, *, random_source=None: real(formula, random_source=_NoOnes(Random(3))),
    )
    monkeypatch.setattr(combat, "_effective_defense", lambda _item: -20)  # every bite lands
    with Session(engine) as session:
        campaign_id = make_party(session, companions=0)
        from tests.game.party import protagonist

        hero = protagonist(session, campaign_id)
        hero.max_hp = hero.current_hp = 300
        session.add(hero)
        session.commit()
        encounter = start_encounter(session, campaign_id, ["wolf"], picked=True)
        me = next(c for c in combat._combatants(session, encounter.id) if c.side == "party")
        assert me.current_hp < 300 and "prone" not in json.loads(me.conditions_json)
