"""Who has which spells ready: the 2024 tables, choices, spellbooks and swaps."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session

from dndllm26.core.errors import ConflictError, ValidationError
from dndllm26.game.path_magic import AT_WILL
from dndllm26.game.spell_lists import (
    arcana_left,
    cantrips_known,
    copy_scroll,
    magic_known,
    prepared_limit,
    refresh_choices,
    set_spells,
    spell_card,
    spells_of,
)
from dndllm26.game.spells import CLASS_LETTERS, SPELLS
from dndllm26.game.story_spells import EVERY_SPELL, on_story_list
from tests.game.party import make_party, protagonist


def _hero(session: Session, klass: str, level: int, **sheet):
    campaign_id = make_party(session, companions=0)
    hero = protagonist(session, campaign_id)
    assert hero is not None
    hero.character_class, hero.level = klass, level
    hero.resources_json = json.dumps({"origin_picks": 0, **sheet})
    session.add(hero)
    session.commit()
    return campaign_id, hero


@pytest.mark.parametrize(
    ("klass", "level", "count", "cantrips"),
    [("Wizard", 1, 4, 3), ("Wizard", 5, 9, 4), ("Sorcerer", 1, 2, 4), ("Sorcerer", 20, 22, 6),
     ("Cleric", 9, 14, 4), ("Bard", 3, 6, 2), ("Druid", 10, 15, 4), ("Warlock", 2, 3, 2),
     ("Warlock", 11, 11, 4), ("Paladin", 1, 2, 0), ("Ranger", 9, 9, 0), ("Rogue", 5, 0, 0)],
)  # fmt: skip
def test_how_many_spells_a_class_prepares(klass, level, count, cantrips) -> None:
    assert prepared_limit(klass, level) == count
    assert cantrips_known(klass, level) == cantrips


@pytest.mark.parametrize("klass", CLASS_LETTERS)
def test_every_caster_starts_with_a_full_and_fitting_list(engine, klass) -> None:
    for level in (1, 5, 11, 20):
        with Session(engine) as session:
            _campaign_, hero = _hero(session, klass, level)
            mine = magic_known(hero)
            assert len(mine) == len(set(mine))
            cantrips = [key for key in mine if EVERY_SPELL[key].level == 0]
            pool = [key for key in EVERY_SPELL if on_story_list(key, klass)]
            assert len(cantrips) == min(
                cantrips_known(klass, level), sum(EVERY_SPELL[key].level == 0 for key in pool)
            )
            leveled = [key for key in mine if 0 < EVERY_SPELL[key].level <= 5 or klass != "Warlock"]
            assert len(leveled) - (0 if klass == "Warlock" else len(cantrips)) >= min(
                prepared_limit(klass, level), 1
            )
            given = (
                {"mage_armor", "false_life", *AT_WILL}
                if klass == "Warlock"
                else {"find_familiar"}
                if klass == "Druid"
                else set()
            )  # invocations, and a Wild Companion
            assert all(on_story_list(key, klass) for key in mine if key not in given), klass


def test_a_wizard_keeps_a_spellbook_and_prepares_from_it(engine) -> None:
    with Session(engine) as session:
        campaign, wizard = _hero(session, "Wizard", 1)
        card = spell_card(wizard)
        assert card["book_size"] == 6 and len(card["book"]) == 6
        assert set(card["prepared"]) <= set(card["book"])
        with pytest.raises(ValidationError, match="spellbook"):
            outside = next(
                key for key in ("ice_knife", "witch_bolt", "grease") if key not in card["book"]
            )
            set_spells(session, campaign, wizard.id, prepared=[outside])


def test_choosing_spells_and_what_a_swap_costs(engine) -> None:
    with Session(engine) as session:
        campaign, bard = _hero(session, "Bard", 1)
        first = ["bane", "command", "sleep", "heroism"]
        set_spells(session, campaign, bard.id, prepared=first)
        session.refresh(bard)
        assert set(first) <= set(spells_of(bard))
        with pytest.raises(ConflictError, match="level"):
            set_spells(
                session, campaign, bard.id, prepared=["bane", "command", "sleep", "cure_wounds"]
            )
        refresh_choices(bard, "level")  # one swap with each new level
        session.add(bard)
        session.commit()
        set_spells(session, campaign, bard.id, prepared=["bane", "command", "sleep", "cure_wounds"])
        session.refresh(bard)
        assert "cure_wounds" in spells_of(bard) and "heroism" not in spells_of(bard)
        with pytest.raises(ValidationError, match="at most"):
            set_spells(session, campaign, bard.id, prepared=[*first, "cure_wounds", "faerie_fire"])
        with pytest.raises(ValidationError, match="list"):
            set_spells(session, campaign, bard.id, prepared=["fireball"])


def test_a_cleric_chooses_afresh_after_a_long_rest(engine) -> None:
    with Session(engine) as session:
        campaign, cleric = _hero(session, "Cleric", 1)
        set_spells(session, campaign, cleric.id, prepared=["bless", "bane", "command", "sanctuary"])
        session.refresh(cleric)
        with pytest.raises(ConflictError, match="long rest"):
            set_spells(session, campaign, cleric.id, prepared=["cure_wounds"])
        refresh_choices(cleric, "long")
        session.add(cleric)
        session.commit()
        set_spells(
            session,
            campaign,
            cleric.id,
            prepared=["cure_wounds", "healing_word", "guiding_bolt", "bless"],
        )


def test_subclasses_and_classes_bring_spells_that_dont_count(engine) -> None:
    with Session(engine) as session:
        _c, cleric = _hero(session, "Cleric", 5, subclass="life")
        mine = magic_known(cleric)
        assert {"aid", "bless", "cure_wounds", "lesser_restoration", "mass_healing_word"} <= set(
            mine
        )
        assert len([key for key in mine if EVERY_SPELL[key].level]) == 9 + 5
        _c, ranger = _hero(session, "Ranger", 1)
        assert "hunters_mark" in spells_of(ranger)
        _c, warlock = _hero(session, "Warlock", 5, subclass="fiend")
        assert "fireball" in spells_of(warlock)


def test_a_warlock_has_one_spell_of_each_high_level_a_day(engine) -> None:
    with Session(engine) as session:
        _c, warlock = _hero(session, "Warlock", 13)
        high = [key for key in spells_of(warlock) if SPELLS[key].level > 5]
        assert sorted(SPELLS[key].level for key in high) == [6, 7]
        assert arcana_left(warlock) == {6, 7}
        warlock.resources_json = json.dumps({"arcanum_used": [6]})
        assert arcana_left(warlock) == {7}


def test_a_wizard_copies_a_scroll_into_the_book(engine) -> None:
    class High:
        def randint(self, _low, high):
            return high

    class Low:
        def randint(self, low, _high):
            return low

    with Session(engine) as session:
        campaign, wizard = _hero(session, "Wizard", 5)
        wizard.inventory_json = json.dumps(["scroll of slow", "400 gp"])
        session.add(wizard)
        session.commit()
        assert "slow" not in spell_card(wizard)["book"]
        line = copy_scroll(session, campaign, wizard.id, "slow", dice=High())
        session.refresh(wizard)
        assert "slow" in spell_card(wizard)["book"] and "150 gp" in line
        assert json.loads(wizard.inventory_json) == ["250 gp"]
        wizard.inventory_json = json.dumps(["scroll of blink", "400 gp"])
        session.add(wizard)
        session.commit()
        line = copy_scroll(session, campaign, wizard.id, "blink", dice=Low())
        session.refresh(wizard)
        assert "blink" not in spell_card(wizard)["book"] and "fails" in line
        assert "scroll of blink" not in wizard.inventory_json


def test_a_savants_free_pages(engine) -> None:
    from dndllm26.game.savants import SCHOOLS
    from dndllm26.game.spell_lists import class_list, savant_pages, spellbook

    with Session(engine) as session:
        cid, hero = _hero(session, klass="Wizard", level=5)
        sheet = json.loads(hero.resources_json)
        hero.resources_json = json.dumps({**sheet, "subclass": "", "spellbook": []})
        plain = spellbook(hero)
        hero.resources_json = json.dumps({**sheet, "subclass": "divination", "spellbook": []})
        assert savant_pages(hero)[1] == 3
        book = spellbook(hero)
        assert len(plain) == 14 and book[:14] == plain and len(set(book)) == 17
        assert set(book[14:]) <= SCHOOLS["divination"]
        session.add(hero)
        session.commit()
        assert spell_card(hero)["book_size"] == 17
        wrong = [key for key in class_list("Wizard") if 0 < EVERY_SPELL[key].level <= 3
                 and key not in SCHOOLS["divination"]][:15]  # fmt: skip
        with pytest.raises(ValidationError, match="own school"):
            set_spells(session, cid, hero.id, book=wrong)
        seen = set_spells(session, cid, hero.id, book=[*wrong[:14], "clairvoyance"])
        assert "clairvoyance" in spellbook(seen) and set(wrong[:14]) <= set(spellbook(seen))
