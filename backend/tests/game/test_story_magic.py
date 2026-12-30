"""Magic outside fights: paid for, rolled for, remembered, and helping where it should."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError, ValidationError
from dndllm26.db.models import CampaignOpening, Character, Turn, WorldState
from dndllm26.game import story_magic
from dndllm26.game.casting import spell_options
from dndllm26.game.clock import advance_clock
from dndllm26.game.spell_lists import class_list, magic_known, spell_card, spells_of
from dndllm26.game.spells import SPELLS
from dndllm26.game.story_magic import (
    at_work,
    cast_in_words,
    cast_now,
    castable,
    described,
    help_on_check,
    let_go,
    magic_menu,
)
from dndllm26.game.story_spells import EVERY_SPELL, STORY
from tests.game.party import make_party


class Rolls:
    def __init__(self, *values: int) -> None:
        self.values = list(values)

    def randint(self, low: int, high: int) -> int:
        return self.values.pop(0) if self.values else high


def _party(session: Session, *people: tuple[str, str, int, list[str]], place: str = "Old road"):
    """(name, class, level, spells ready) for the hero and then each companion."""
    campaign_id = make_party(session, companions=len(people) - 1)
    party = session.exec(
        select(Character).where(Character.campaign_id == campaign_id).order_by(Character.id)
    ).all()
    party = sorted(party, key=lambda one: one.role != "protagonist")
    for one, (name, klass, level, ready) in zip(party, people, strict=True):
        one.name, one.character_class, one.level = name, klass, level
        one.max_hp = one.current_hp = 20
        one.ancestry, one.inventory_json, one.conditions_json = "Human", "[]", "[]"
        one.wisdom = one.charisma = one.intelligence = 16
        one.resources_json = json.dumps({
            "prepared": [key for key in ready if EVERY_SPELL[key].level],
            "cantrips": [key for key in ready if not EVERY_SPELL[key].level],
            "spellbook": [key for key in ready if EVERY_SPELL[key].level],
        })  # fmt: skip
        session.add(one)
    state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first()
    state = state or WorldState(campaign_id=campaign_id)
    state.current_location = place
    session.add(state)
    for opening in session.exec(select(CampaignOpening)):
        opening.status = "complete"
        session.add(opening)
    session.commit()
    return campaign_id, *party


def _sheet(character: Character) -> dict:
    return json.loads(character.resources_json)


def _slots(character: Character) -> dict:
    return _sheet(character).get("spell_slots", {})


# --- The spells -----------------------------------------------------------------------------------


def test_story_spells_are_learned_like_the_rest_but_stay_out_of_fights(engine) -> None:
    assert not set(STORY) & set(SPELLS)
    for key, spell in STORY.items():
        assert spell.name and len(spell.text) > 30 and spell.classes, key
        assert set(spell.classes) <= set("BCDPRSKW") and 0 <= spell.level <= 9
        assert spell.span in {"", "scene", "hour", "day", "ever"}
        assert not spell.focus or spell.span or key == "guidance", key
    assert class_list("Wizard").index("fire_bolt") < class_list("Wizard").index("knock")
    with Session(engine) as session:
        _cid, wizard = _party(session, ("Ash", "Wizard", 3, ["knock", "detect_magic", "shield"]))
        assert {"knock", "detect_magic", "shield"} <= set(magic_known(wizard))
        assert "knock" not in spells_of(wizard) and "shield" in spells_of(wizard)
        card = {one["key"]: one for one in spell_card(wizard)["options"]}
        assert "for the story" in card["knock"]["tags"] and "ritual" in card["detect_magic"]["tags"]
        assert "ritual" not in card["knock"]["tags"]


def test_casters_start_with_a_little_magic_for_the_story(engine) -> None:
    with Session(engine) as session:
        for klass in ("Bard", "Cleric", "Druid", "Sorcerer", "Warlock", "Wizard"):
            _cid, caster = _party(session, ("Ash", klass, 5, []))
            known = magic_known(caster)
            assert 0 < sum(key in STORY for key in known) < len(known) / 2, klass
        # A wizard's rituals come from the book, so none takes a prepared place unasked.
        assert "detect_magic" not in known and "detect_magic" in castable(caster)


# --- Paying ---------------------------------------------------------------------------------------


def test_a_ritual_takes_no_slot_and_a_wizard_reads_it_from_the_book(engine) -> None:
    with Session(engine) as session:
        cid, wizard = _party(session, ("Ash", "Wizard", 3, ["knock", "shield", "detect_magic"]))
        sheet = _sheet(wizard)
        sheet["prepared"] = ["shield"] + ["magic_missile"] * 0
        wizard.resources_json = json.dumps(sheet)
        told = cast_in_words(session, cid, None, "I cast Detect Magic on the altar.")
        assert "as a ritual" in told[0] and "sense magic within 30 feet" in told[0]
        assert "spell_slots" not in _sheet(wizard)
        told = cast_in_words(session, cid, None, "I quickly cast Detect Magic.")
        assert "as a ritual" in told[0] or "slot" in told[0]


def test_a_slot_is_spent_and_when_there_is_none_nothing_comes(engine) -> None:
    with Session(engine) as session:
        cid, bard = _party(session, ("Ash", "Bard", 3, ["knock"]))
        told = cast_in_words(session, cid, None, "I cast Knock on the chest.")
        assert "level 2 slot, 1 left" in told[0] and "300 feet" in told[0]
        cast_in_words(session, cid, None, "I cast Knock again")
        told = cast_in_words(session, cid, None, "I cast knock on the last door")
        assert "No magic comes" in told[0] and _slots(bard)["2"] == 0
        notes = [t.content for t in session.exec(select(Turn).where(Turn.speaker == "System"))]
        assert any("can't cast Knock: no spell slot left" in note for note in notes)


def test_someone_who_never_learned_it_can_only_wave_their_hands(engine) -> None:
    with Session(engine) as session:
        cid, _rogue = _party(session, ("Mira", "Rogue", 1, []))
        told = cast_in_words(session, cid, None, "I cast Fly and leap off the wall")
        assert told == ("Mira doesn't have Fly ready. No magic comes.",)
        assert cast_in_words(session, cid, None, "I cast a glance at the light") == ()
        assert cast_in_words(session, cid, None, "I light a torch") == ()


def test_a_companion_casts_when_asked(engine) -> None:
    with Session(engine) as session:
        cid, mira, brin = _party(
            session, ("Mira", "Rogue", 3, []), ("Brin", "Druid", 3, ["pass_without_trace"])
        )
        told = cast_in_words(session, cid, None, "I ask Brin to cast Pass without Trace.")
        assert told[0].startswith("Brin casts Pass without Trace (level 2 slot, 1 left)")
        assert help_on_check(session, cid, mira, "dexterity", "Stealth", "I sneak").flat == 10
        assert story_magic.party_stealth(session, cid) == 10
        assert help_on_check(session, cid, mira, "wisdom", "Perception", "I look").flat == 0


def test_an_invocation_costs_nothing(engine) -> None:
    with Session(engine) as session:
        cid, warlock = _party(session, ("Ash", "Warlock", 5, []))
        sheet = _sheet(warlock)
        sheet["path_picks"] = {"invocations": ["mask_of_many_faces"]}
        warlock.resources_json = json.dumps(sheet)
        assert "disguise_self" in castable(warlock)
        told = cast_in_words(session, cid, None, "I cast Disguise Self to look like the guard.")
        assert "without a slot" in told[0] and "spell_slots" not in _sheet(warlock)


# --- Saves ----------------------------------------------------------------------------------------


def test_a_charm_has_to_take_hold(engine) -> None:
    with Session(engine) as session:
        cid, bard = _party(session, ("Ash", "Bard", 3, ["charm_person"]))
        told = cast_in_words(session, cid, None, "I cast Charm Person on the guard", Rolls(19))
        assert "resisted it" in told[0] and at_work(session, cid) == []
        assert help_on_check(session, cid, bard, "charisma", "Persuasion", "I ask").edge == ""
        told = cast_in_words(session, cid, None, "I cast Charm Person on the guard", Rolls(3))
        assert "Wisdom save: 3 + 1 = 4 against DC 13. It takes hold." in told[0]
        helped = help_on_check(session, cid, bard, "charisma", "Persuasion", "I ask")
        assert helped.edge == "Charm Person" and helped.dice == {}


# --- How long it lasts ----------------------------------------------------------------------------


def test_spells_end_when_their_time_is_up(engine) -> None:
    with Session(engine) as session:
        cid, druid = _party(
            session, ("Ash", "Druid", 5, ["speak_with_animals", "longstrider", "enhance_ability"])
        )
        cast_in_words(session, cid, None, "I cast Speak with Animals")
        cast_in_words(session, cid, None, "I cast Longstrider on myself")
        assert [one["name"] for one in described(session, cid)] == [
            "Speak with Animals", "Longstrider",
        ]  # fmt: skip
        for _move in range(5):
            session.add(Turn(campaign_id=cid, speaker="Player", content="I walk on."))
        session.flush()
        assert [one["name"] for one in described(session, cid)] == ["Longstrider"]
        advance_clock(session, cid, "afternoon")
        assert described(session, cid) == []


def test_only_one_spell_is_held_at_a_time(engine) -> None:
    with Session(engine) as session:
        cid, druid = _party(session, ("Ash", "Druid", 5, ["enhance_ability", "pass_without_trace"]))
        line = cast_now(session, cid, druid.id, "enhance_ability", choice="strength")
        assert "advantage on Strength checks" in line
        assert help_on_check(session, cid, druid, "strength", "Athletics", "I push").edge == (
            "Enhance Ability"
        )
        line = cast_now(session, cid, druid.id, "pass_without_trace")
        assert "lets go of Enhance Ability" in line
        assert [one["key"] for one in described(session, cid)] == ["pass_without_trace"]
        let_go(session, cid, druid.id, "pass_without_trace")
        assert described(session, cid) == []


# --- What the game does by itself -----------------------------------------------------------------


def test_guidance_helps_when_there_is_time_and_no_need_to_hide(engine) -> None:
    with Session(engine) as session:
        cid, mira, brin = _party(
            session, ("Mira", "Rogue", 3, []), ("Brin", "Cleric", 3, ["guidance"])
        )
        assert help_on_check(session, cid, mira, "dexterity", None, "I pick it").dice == {
            "Guidance": "1d4"
        }
        assert not help_on_check(session, cid, mira, "dexterity", "Stealth", "I hide").dice
        assert not help_on_check(session, cid, mira, "charisma", "Deception", "I lie").dice
        brin.current_hp = 0
        session.flush()
        assert not help_on_check(session, cid, mira, "wisdom", "Perception", "I look").dice


def test_spells_the_game_carries_out(engine) -> None:
    with Session(engine) as session:
        cid, druid, friend = _party(
            session, ("Ash", "Druid", 5, ["goodberry", "darkvision"]),
            ("Brin", "Wizard", 5, ["mage_armor", "false_life", "tiny_hut", "alarm"]),
        )  # fmt: skip
        cast_now(session, cid, druid.id, "goodberry")
        assert json.loads(druid.inventory_json) == ["goodberry (10)"]
        cast_now(session, cid, druid.id, "darkvision", target_id=friend.id)
        assert story_magic.sees_by_magic(session, cid) == {friend.id}
        cast_now(session, cid, friend.id, "mage_armor", target_id=druid.id)
        assert "mage_armor" in druid.conditions_json
        cast_now(session, cid, friend.id, "false_life", dice=Rolls(2, 3))
        assert _sheet(friend)["temp_hp"] == 9
        with pytest.raises(ValidationError, match="in the story"):
            cast_now(session, cid, druid.id, "speak_with_animals")
        with pytest.raises(ConflictError, match="ready"):
            cast_now(session, cid, druid.id, "tiny_hut")


def test_aid_and_a_feast_lend_hit_points_until_a_long_rest(engine) -> None:
    from dndllm26.game.progression import rest_party

    with Session(engine) as session:
        cid, cleric = _party(
            session, ("Ash", "Cleric", 11, ["heroes_feast", "aid"]), place="Town inn"
        )
        cleric.inventory_json = '["1500 gp"]'
        cast_now(session, cid, cleric.id, "aid", slot_level=3)
        cast_now(session, cid, cleric.id, "heroes_feast", dice=Rolls(6, 7))
        assert cleric.inventory_json == '["500 gp"]'  # the bowl is used up
        assert (cleric.max_hp, cleric.current_hp) == (20 + 10 + 13, 43)
        advance_clock(session, cid, "night")
        rest_party(session, cid, "long", 0)
        session.refresh(cleric)
        assert (cleric.max_hp, cleric.current_hp) == (20, 20)


def test_prayer_heals_and_counts_as_a_short_rest_once(engine) -> None:
    with Session(engine) as session:
        cid, cleric, fighter = _party(
            session, ("Ash", "Cleric", 5, ["prayer_of_healing"]), ("Brin", "Fighter", 5, [])
        )
        fighter.current_hp = 1
        sheet = {"class_uses": {"action_surge": 0}}
        fighter.resources_json = json.dumps(sheet)
        session.commit()
        line = cast_now(session, cid, cleric.id, "prayer_of_healing", dice=Rolls(4, 4, 4, 4))
        session.refresh(fighter)
        assert "Brin +11 HP" in line and fighter.current_hp == 12
        assert _sheet(fighter)["class_uses"]["action_surge"] == 1
        with pytest.raises(ConflictError, match="already had"):
            cast_now(session, cid, cleric.id, "prayer_of_healing")


def test_a_hut_makes_the_wild_safe_to_sleep_in_but_not_a_town(engine) -> None:
    from dndllm26.game.progression import _keep_watch, _safe_to_rest, in_the_wild, sheltered

    with Session(engine) as session:
        cid, wizard = _party(
            session, ("Ash", "Wizard", 5, ["tiny_hut", "alarm"]), place="Neverwinter Wood"
        )
        assert not _safe_to_rest(session, cid)
        cast_now(session, cid, wizard.id, "tiny_hut", ritual=True)
        assert _safe_to_rest(session, cid) and in_the_wild(session, cid)
        assert not sheltered(session, cid) and "spell_slots" not in _sheet(wizard)
        cast_now(session, cid, wizard.id, "alarm", ritual=True)
        assert "Alarm wakes everyone" in _keep_watch(session, cid, None)


def test_goodberries_feed_the_party_and_fade_by_morning(engine) -> None:
    from dndllm26.game.progression import party_rations, rest_party

    with Session(engine) as session:
        cid, druid = _party(session, ("Ash", "Druid", 5, ["goodberry"]), place="Neverwinter Wood")
        cast_now(session, cid, druid.id, "goodberry")
        assert party_rations(session, cid) == 10
        advance_clock(session, cid, "night")
        events = " ".join(rest_party(session, cid, "long", 0, dice=Rolls(6)))
        session.refresh(druid)
        assert "eats a ration" in events and json.loads(druid.inventory_json) == []


def test_feather_fall_catches_a_falling_friend(engine) -> None:
    from dndllm26.game.harm import apply_harm
    from dndllm26.game.types import WorldUpdate

    def fell(cause: str) -> WorldUpdate:
        return WorldUpdate(location="x", objective="x", summary="x", choices=(),
                           harm=(f"Mira: 3d6 - {cause}",))  # fmt: skip

    with Session(engine) as session:
        cid, mira, brin = _party(
            session, ("Mira", "Rogue", 3, []), ("Brin", "Wizard", 3, ["feather_fall"])
        )
        apply_harm(session, cid, fell("a fall from the wall"), Rolls(5, 5, 5))
        assert mira.current_hp == 20 and _slots(brin)["1"] == 3
        apply_harm(session, cid, fell("a swinging blade"), Rolls(5, 5, 5))
        assert mira.current_hp == 5


# --- Into a fight ---------------------------------------------------------------------------------


def test_invisibility_and_light_come_along_into_a_fight(engine) -> None:
    from dndllm26.game.combat import start_encounter
    from dndllm26.game.spell_states import conditions_of, sheet_of

    with Session(engine) as session:
        cid, wizard = _party(
            session, ("Ash", "Wizard", 5, ["invisibility", "detect_magic"]), place="Deep cave"
        )
        sheet = _sheet(wizard)
        sheet["cantrips"] = ["light"]
        wizard.resources_json = json.dumps(sheet)
        cast_now(session, cid, wizard.id, "light")
        cast_in_words(session, cid, None, "I cast Invisibility on myself")
        encounter = start_encounter(session, cid, ["orc"])
        from dndllm26.game.combat import _combatants

        me = next(one for one in _combatants(session, encounter.id) if one.side == "party")
        assert "invisible" in conditions_of(me) and "unseeing" not in conditions_of(me)
        assert sheet_of(me)["concentrating"]["spell"] == "invisibility"
        everyone = _combatants(session, encounter.id)
        ids = {o["id"] for o in spell_options(wizard, me, everyone, bonus_spent=False)}
        assert not ids & set(STORY)


# --- The whole move -------------------------------------------------------------------------------


def test_a_move_that_casts_tells_the_gm_and_is_not_charged_twice(engine) -> None:
    from dndllm26.game.play import persist_narrative, prepare_action
    from dndllm26.game.prompts import _context_block
    from dndllm26.game.types import WorldUpdate

    with Session(engine) as session:
        cid, bard = _party(session, ("Ash", "Bard", 3, ["knock"]))
        ready = prepare_action(
            session, campaign_id=cid, idempotency_key="k", action="I cast Knock on the gate."
        )
        assert "300 feet" in ready.context.world.just_cast[0]
        assert "ask for no check" in _context_block(ready.context)
        assert _slots(bard)["2"] == 1
        update = WorldUpdate(location="Gate", objective="In", summary="Open.", choices=("Go",),
                             spells_cast=("Ash: Knock",))  # fmt: skip
        persist_narrative(session, request_id=ready.request_id, dm_text="It opens.",
                          world_update=update)  # fmt: skip
        session.commit()
        session.refresh(bard)
        assert _slots(bard)["2"] == 1


def test_casting_needs_no_check_of_its_own() -> None:
    from types import SimpleNamespace

    from dndllm26.game.rules import _just_casting

    cast = SimpleNamespace(world=SimpleNamespace(just_cast=("Ash casts Knock.",)))
    idle = SimpleNamespace(world=SimpleNamespace(just_cast=()))
    arcana, stealth = SimpleNamespace(skill="Arcana"), SimpleNamespace(skill="Stealth")
    assert _just_casting(arcana, cast) and not _just_casting(arcana, idle)
    assert not _just_casting(stealth, cast)


def test_the_menu_says_what_each_costs(engine) -> None:
    with Session(engine) as session:
        _cid, cleric = _party(session, ("Ash", "Cleric", 3, ["guidance", "light", "augury"]))
        menu = {one["key"]: one for one in magic_menu(cleric)}
        assert menu["light"]["cost"] == "Cantrip" and menu["light"]["now"]
        assert menu["augury"]["ritual"] and menu["augury"]["cost"] == "Level 2 slot · 2 left"
        assert not menu["augury"]["now"]


def test_aid_in_a_fight_lends_the_same(engine) -> None:
    from dndllm26.game.spell_effects import cast
    from tests.game.test_caster_paths import _casting
    from tests.game.test_path_fights import _set

    with Session(engine) as session:
        scene, mine, who, _foe = _set(session, ["ogre"], "Cleric", None, 5)
        most, stood = mine.max_hp, who.max_hp
        cast(_casting(scene, mine, who, "aid", slot=2), mine)
        assert (mine.max_hp, who.max_hp) == (most + 5, stood + 5)
        who.resources_json = mine.resources_json
        story_magic.give_back(who)
        assert who.max_hp == stood


def test_restoring_someone_who_is_well_costs_nothing(engine) -> None:
    with Session(engine) as session:
        cid, cleric = _party(session, ("Ash", "Cleric", 3, ["lesser_restoration"]))
        with pytest.raises(ConflictError, match="nothing Lesser Restoration would end"):
            cast_now(session, cid, cleric.id, "lesser_restoration")
        session.rollback()
        cleric.conditions_json = '["poisoned"]'
        session.commit()
        line = cast_now(session, cid, cleric.id, "lesser_restoration")
        assert "no longer poisoned" in line and cleric.conditions_json == "[]"
