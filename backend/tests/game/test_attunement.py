"""Attunement: an hour's rest with an item, three at a time, and only for those who may."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session

from dndllm26.core.errors import ConflictError, ValidationError
from dndllm26.game.attunement import attune, attuned, end_attunement, settle_at_rest
from dndllm26.game.scores import modifier, score
from tests.game.party import make_party, protagonist
from tests.game.test_treasury import hero


def _pack(session: Session, *pack: str, resources: dict | None = None, **stats: object):
    campaign_id = make_party(session, companions=0)
    who = protagonist(session, campaign_id)
    who.inventory_json = json.dumps(list(pack))
    if resources is not None:
        who.resources_json = json.dumps({**json.loads(who.resources_json or "{}"), **resources})
    for key, value in stats.items():
        setattr(who, key, value)
    session.add(who)
    session.commit()
    return campaign_id, who


def test_an_old_save_keeps_the_items_it_was_using() -> None:
    """Heroes from before attunement are attuned to the first three they carry."""
    old = hero(
        "cloak of protection", "ring of protection", "bracers of defense", "eyes of the eagle"
    )
    assert attuned(old) == ["cloak of protection", "ring of protection", "bracers of defense"]


def test_attuning_takes_an_hour_and_shows_in_the_story(engine) -> None:
    with Session(engine) as session:
        campaign_id, who = _pack(session, "ring of protection", resources={"attuned": []})
        line = attune(session, campaign_id, who.id, "ring of protection")
        session.refresh(who)
        assert attuned(who) == ["ring of protection"]
        assert "an hour with the ring of protection" in line
        assert "1 of 3" in line


def test_a_fourth_item_is_refused(engine) -> None:
    pack = ["cloak of protection", "ring of protection", "bracers of defense", "robe of stars"]
    with Session(engine) as session:
        campaign_id, who = _pack(session, *pack, resources={"attuned": pack[:3]})
        with pytest.raises(ConflictError, match="three"):
            attune(session, campaign_id, who.id, "robe of stars")
        end_attunement(session, campaign_id, who.id, "bracers of defense")
        attune(session, campaign_id, who.id, "robe of stars")
        session.refresh(who)
        assert attuned(who) == ["cloak of protection", "ring of protection", "robe of stars"]


def test_a_fighter_cannot_attune_to_a_wand_for_casters(engine) -> None:
    with Session(engine) as session:
        campaign_id, who = _pack(session, "wand of fireballs", "+1 longsword", "rope",
                                 resources={"attuned": []})  # fmt: skip
        with pytest.raises(ValidationError, match="spellcaster"):
            attune(session, campaign_id, who.id, "wand of fireballs")
        with pytest.raises(ValidationError, match="doesn't need"):
            attune(session, campaign_id, who.id, "+1 longsword")
        with pytest.raises(ValidationError, match="isn't carrying"):
            attune(session, campaign_id, who.id, "robe of stars")


def test_a_rest_fills_the_free_places_but_not_what_was_given_up() -> None:
    who = hero("cloak of protection", "ring of protection", resources={"attuned": []})
    lines = settle_at_rest(who)
    assert attuned(who) == ["cloak of protection", "ring of protection"]
    assert lines == ["Mira attunes to the cloak of protection and the ring of protection."]
    given_up = hero(
        "cloak of protection", resources={"attuned": [], "set_aside": ["cloak of protection"]}
    )
    assert settle_at_rest(given_up) == []
    assert attuned(given_up) == []


def test_giving_an_item_away_ends_the_bond() -> None:
    who = hero("rope", resources={"attuned": ["cloak of protection"]})
    assert attuned(who) == []


def test_a_belt_sets_strength_and_a_stone_adds_to_it() -> None:
    belt = hero(
        "belt of hill giant strength", resources={"attuned": ["belt of hill giant strength"]}
    )
    assert score(belt, "strength") == 21
    assert modifier(belt, "strength") == 5
    assert score(belt, "dexterity") == 14
    strong = hero("gauntlets of ogre power", strength=20,
                  resources={"attuned": ["gauntlets of ogre power"]})  # fmt: skip
    assert score(strong, "strength") == 20  # no effect if yours is already higher
    stone = hero("ioun stone of agility", dexterity=19,
                 resources={"attuned": ["ioun stone of agility"]})  # fmt: skip
    assert score(stone, "dexterity") == 20


def test_a_potion_of_giant_strength_works_while_it_lasts() -> None:
    who = hero(resources={"attuned": [], "elixirs": ["potion of hill giant strength"]})
    assert score(who, "strength") == 21


def test_an_amulet_of_health_brings_its_hit_points(engine) -> None:
    from dndllm26.game.armor import sync_armor_class

    with Session(engine) as session:
        campaign_id, who = _pack(session, "amulet of health", constitution=14, level=5,
                                 max_hp=40, current_hp=40, resources={"attuned": []})  # fmt: skip
        sync_armor_class(session, campaign_id)
        session.refresh(who)
        assert who.max_hp == 40
        attune(session, campaign_id, who.id, "amulet of health")
        sync_armor_class(session, campaign_id)
        session.refresh(who)
        assert (who.max_hp, who.current_hp) == (50, 50)  # +4 instead of +2, five levels
        end_attunement(session, campaign_id, who.id, "amulet of health")
        sync_armor_class(session, campaign_id)
        session.refresh(who)
        assert (who.max_hp, who.current_hp) == (40, 40)
