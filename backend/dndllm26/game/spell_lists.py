"""Which spells a hero has ready: cantrips known, spells prepared, a wizard's spellbook.

By the 2024 tables. A hero who has never chosen gets a sensible list by itself, and any place left
open is filled the same way, so nobody is ever stuck with a choice to make. Choices are kept on
the sheet ("prepared", "cantrips", "spellbook"); swaps cost what the class pays for them:
clerics, druids and wizards choose afresh after a long rest, paladins and rangers swap one spell
then, and bards, sorcerers and warlocks swap one with each new level.
"""

from __future__ import annotations

import json
from functools import lru_cache
from typing import Any

from sqlmodel import Session

from dndllm26.core.errors import ConflictError, ValidationError
from dndllm26.db.models import Character, Turn
from dndllm26.game.catalog import THIRD_CASTERS, magic_of
from dndllm26.game.dice import RandomSource, roll_formula
from dndllm26.game.spells import SPELLS as FIGHTING
from dndllm26.game.story_spells import EVERY_SPELL as SPELLS
from dndllm26.game.story_spells import STORY
from dndllm26.game.story_spells import on_story_list as on_list

FULL = (4, 5, 6, 7, 9, 10, 11, 12, 14, 15, 16, 16, 17, 17, 18, 18, 19, 20, 21, 22)
THIRD = (0, 0, 3, 4, 4, 4, 5, 6, 6, 7, 8, 8, 9, 10, 10, 11, 11, 11, 12, 13)
HALF = (2, 3, 4, 5, 6, 6, 7, 7, 9, 9, 10, 10, 11, 11, 12, 12, 14, 14, 15, 15)
PREPARED = {
    "Bard": FULL, "Cleric": FULL, "Druid": FULL, "Paladin": HALF, "Ranger": HALF,
    "Sorcerer": (2, 4, *FULL[2:]),
    "Warlock": (2, 3, 4, 5, 6, 7, 8, 9, 10, 10, 11, 11, 12, 12, 13, 13, 14, 14, 15, 15),
    "Wizard": (4, 5, 6, 7, 9, 10, 11, 12, 14, 15, 16, 16, 17, 18, 19, 21, 22, 23, 24, 25),
    "Eldritch Knight": THIRD, "Arcane Trickster": THIRD,
}  # fmt: skip
# The same paths' spells for the story.
PATH_STORY: dict[str, tuple[tuple[int, tuple[str, ...]], ...]] = {
    "life": ((9, ("greater_restoration",)),),
    "light": ((3, ("see_invisibility",)), (5, ("daylight",)), (7, ("arcane_eye",)),
              (9, ("scrying",))),
    "trickery": ((3, ("charm_person", "disguise_self", "pass_without_trace")),
                 (7, ("dimension_door",))),
    "war": ((7, ("freedom_of_movement",)),),
    "devotion": ((5, ("zone_of_truth",)), (13, ("freedom_of_movement",)), (17, ("commune",))),
    "ancients": ((3, ("speak_with_animals",)), (17, ("commune_with_nature",))),
    "glory": ((5, ("enhance_ability",)), (13, ("freedom_of_movement",)), (17, ("legend_lore",))),
    "vengeance": ((13, ("dimension_door",)), (17, ("scrying",))),
    "fey_wanderer": ((3, ("charm_person",)), (13, ("dimension_door",))),
    "gloom_stalker": ((3, ("disguise_self",)), (5, ("rope_trick",))),
    "polar": ((7, ("freedom_of_movement",)),),
    "temperate": ((7, ("freedom_of_movement",)),),
    "stars": ((3, ("guidance",)),),
    "glamour": ((3, ("charm_person",)),),
    "aberrant": ((3, ("calm_emotions", "detect_thoughts")), (5, ("sending",)),
                 (9, ("telepathic_bond", "telekinesis"))),
    "clockwork": ((3, ("alarm",)), (7, ("freedom_of_movement",)), (9, ("greater_restoration",))),
    "draconic": ((3, ("alter_self",)), (5, ("fly",)), (9, ("legend_lore",))),
    "celestial": ((3, ("light",)), (5, ("daylight",)), (9, ("greater_restoration",))),
    "great_old_one": ((3, ("detect_thoughts",)), (5, ("clairvoyance",)), (9, ("telekinesis",))),
    "fiend": ((9, ("geas",)),),
    "archfey": ((3, ("calm_emotions",)),),
}  # fmt: skip
CANTRIPS_KNOWN = {
    "Bard": 2, "Cleric": 3, "Druid": 2, "Sorcerer": 4, "Warlock": 2, "Wizard": 3,
}  # fmt: skip
AT_REST = frozenset({"Cleric", "Druid", "Wizard"})
ONE_AT_REST = frozenset({"Paladin", "Ranger"})
CHANGES = "spell_changes"
ANY = 99
ARCANUM_LEVELS = {6: 11, 7: 13, 8: 15, 9: 17}  # a warlock's Mystic Arcanum
ARCANUM_USED = "arcanum_used"
ALWAYS = {
    "Paladin": (("divine_smite", 2), ("find_steed", 5)), "Ranger": (("hunters_mark", 1),),
    "Druid": (("speak_with_animals", 1), ("find_familiar", 2)), "Warlock": (("contact_other_plane", 9),),
}  # fmt: skip
# Spells a path keeps ready, by hero level. They don't count against the number prepared.
PATH_SPELLS: dict[str, tuple[tuple[int, tuple[str, ...]], ...]] = {
    "life": (
        (3, ("aid", "bless", "cure_wounds", "lesser_restoration")), (5, ("mass_healing_word",)),
        (7, ("death_ward",)), (9, ("mass_cure_wounds",)),
    ),
    "war": (
        (3, ("guiding_bolt", "magic_weapon", "shield_of_faith", "spiritual_weapon")),
        (5, ("crusaders_mantle", "spirit_guardians")), (7, ("fire_shield",)),
        (9, ("hold_monster", "steel_wind_strike")),
    ),
    "devotion": (
        (3, ("protection_from_evil", "shield_of_faith")), (5, ("aid",)),
        (13, ("guardian_of_faith",)), (17, ("flame_strike",)),
    ),
    "vengeance": (
        (3, ("bane", "hunters_mark")), (5, ("hold_person", "misty_step")),
        (9, ("haste", "protection_from_energy")), (13, ("banishment",)), (17, ("hold_monster",)),
    ),
    "gloom_stalker": ((9, ("fear",)), (13, ("greater_invisibility",))),
    "moon": (
        (3, ("cure_wounds", "moonbeam", "starry_wisp")), (5, ("conjure_animals",)),
        (9, ("mass_cure_wounds",)),
    ),
    "arid": (
        (3, ("blur", "burning_hands", "fire_bolt")), (5, ("fireball",)), (7, ("blight",)),
    ),
    "polar": (
        (3, ("hold_person", "ray_of_frost")), (7, ("ice_storm",)), (9, ("cone_of_cold",)),
    ),
    "temperate": (
        (3, ("misty_step", "shocking_grasp", "sleep")), (5, ("lightning_bolt",)),
    ),
    "tropical": (
        (3, ("acid_splash", "ray_of_sickness", "web")), (5, ("stinking_cloud",)),
        (7, ("polymorph",)), (9, ("insect_plague",)),
    ),
    "sea": (
        (3, ("ray_of_frost", "shatter", "thunderwave")), (5, ("lightning_bolt",)),
        (7, ("ice_storm",)), (9, ("hold_monster",)),
    ),
    "stars": ((3, ("guiding_bolt",)),),
    "light": (
        (3, ("burning_hands", "faerie_fire", "scorching_ray")), (5, ("fireball",)),
        (7, ("wall_of_fire",)), (9, ("flame_strike",)),
    ),
    "trickery": (
        (3, ("invisibility",)), (5, ("hypnotic_pattern",)), (7, ("confusion",)),
        (9, ("dominate_person",)),
    ),
    "glamour": ((3, ("mirror_image",)),),
    "aberrant": (
        (3, ("arms_of_hadar", "dissonant_whispers", "mind_sliver")), (5, ("hunger_of_hadar",)),
        (7, ("black_tentacles",)),
    ),
    "clockwork": (
        (3, ("aid", "lesser_restoration", "protection_from_evil")),
        (5, ("protection_from_energy",)),
    ),
    "celestial": (
        (3, ("aid", "cure_wounds", "guiding_bolt", "lesser_restoration", "sacred_flame")),
        (7, ("guardian_of_faith", "wall_of_fire")),
    ),
    "great_old_one": (
        (3, ("dissonant_whispers", "hideous_laughter", "phantasmal_force")),
        (5, ("hunger_of_hadar",)), (7, ("confusion",)), (10, ("hex",)),
    ),
    "abjuration": ((10, ("counterspell",)),),
    "draconic": ((3, ("chromatic_orb", "command")), (5, ("fear",))),
    "fiend": (
        (3, ("burning_hands", "command", "scorching_ray", "suggestion")),
        (5, ("fireball", "stinking_cloud")), (7, ("fire_shield", "wall_of_fire")),
        (9, ("insect_plague",)),
    ),
    "archfey": (
        (3, ("faerie_fire", "misty_step", "phantasmal_force", "sleep")), (5, ("blink",)),
        (7, ("greater_invisibility",)), (9, ("dominate_person",)),
    ),
}  # fmt: skip
# What each class fills its places with when nothing was chosen, best first.
SUGGESTED = {
    "Wizard": (
        "fire_bolt ray_of_frost light mage_hand mind_sliver shocking_grasp toll_the_dead "
        "magic_missile shield mage_armor detect_magic sleep feather_fall fireball misty_step "
        "counterspell scorching_ray hold_person knock comprehend_languages tiny_hut web fly "
        "find_familiar mirror_image haste thunderwave burning_hands "
        "lightning_bolt hypnotic_pattern slow ice_storm greater_invisibility polymorph wall_of_fire "
        "cone_of_cold hold_monster cloudkill chain_lightning disintegrate freezing_sphere "
        "finger_of_death delayed_blast_fireball prismatic_spray sunburst maze meteor_swarm "
        "power_word_kill invisibility blur shatter fear confusion chromatic_orb false_life"
    ),
    "Sorcerer": (
        "fire_bolt sorcerous_burst ray_of_frost light shocking_grasp prestidigitation "
        "acid_splash mind_sliver "
        "shield magic_missile fireball misty_step counterspell scorching_ray chromatic_orb "
        "enhance_ability fly "
        "hold_person burning_hands haste lightning_bolt mirror_image cone_of_cold ice_storm "
        "greater_invisibility polymorph chain_lightning disintegrate delayed_blast_fireball "
        "sunburst meteor_swarm hold_monster web blur mage_armor thunderwave sleep slow"
    ),
    "Cleric": (
        "sacred_flame guidance toll_the_dead light word_of_radiance thaumaturgy "
        "healing_word guiding_bolt bless cure_wounds spiritual_weapon spirit_guardians "
        "detect_magic prayer_of_healing speak_with_dead augury "
        "hold_person shield_of_faith mass_healing_word aid lesser_restoration guardian_of_faith "
        "banishment death_ward mass_cure_wounds flame_strike heal harm fire_storm sunburst "
        "mass_heal bestow_curse sanctuary bane command insect_plague holy_aura"
    ),
    "Druid": (
        "produce_flame guidance starry_wisp thorn_whip poison_spray "
        "healing_word entangle thunderwave cure_wounds moonbeam call_lightning goodberry "
        "pass_without_trace faerie_fire "
        "conjure_animals hold_person flaming_sphere spike_growth ice_storm mass_cure_wounds "
        "conjure_woodland_beings barkskin polymorph insect_plague cone_of_cold heal sunbeam "
        "wall_of_thorns fire_storm sunburst incendiary_cloud foresight lesser_restoration aid"
    ),
    "Bard": (
        "vicious_mockery minor_illusion starry_wisp light thunderclap blade_ward "
        "healing_word dissonant_whispers faerie_fire charm_person sleep hold_person shatter "
        "knock detect_magic hideous_laughter enhance_ability "
        "hypnotic_pattern cure_wounds mass_healing_word invisibility heroism confusion "
        "greater_invisibility polymorph mass_cure_wounds hold_monster irresistible_dance "
        "mass_suggestion prismatic_spray power_word_stun power_word_kill power_word_heal "
        "suggestion fear slow bane synaptic_static eyebite phantasmal_force aid"
    ),
    "Warlock": (
        "eldritch_blast minor_illusion toll_the_dead mind_sliver chill_touch "
        "hex armor_of_agathys hold_person misty_step counterspell hunger_of_hadar hellish_rebuke "
        "fear mirror_image banishment blight hypnotic_pattern hold_monster synaptic_static "
        "invisibility vampiric_touch arms_of_hadar witch_bolt suggestion crown_of_madness "
        "circle_of_death finger_of_death power_word_stun foresight"
    ),
    "Paladin": (
        "bless cure_wounds shield_of_faith searing_smite thunderous_smite aid magic_weapon "
        "wrathful_smite blinding_smite crusaders_mantle aura_of_vitality lesser_restoration "
        "divine_favor staggering_smite death_ward banishment destructive_wave banishing_smite "
        "heroism shining_smite command protection_from_evil"
    ),
    "Ranger": (
        "cure_wounds ensnaring_strike hail_of_thorns entangle spike_growth lesser_restoration "
        "conjure_barrage lightning_arrow barkskin aid conjure_animals magic_weapon silence "
        "stoneskin conjure_woodland_beings swift_quiver conjure_volley steel_wind_strike "
        "elemental_weapon protection_from_energy"
    ),
    "Eldritch Knight": (
        "fire_bolt mind_sliver ray_of_frost shocking_grasp shield magic_missile thunderwave "
        "mirror_image misty_step scorching_ray blur haste fireball counterspell burning_hands "
        "hold_person magic_weapon slow fire_shield greater_invisibility ice_storm stoneskin"
    ),
    "Arcane Trickster": (
        "mind_sliver fire_bolt ray_of_frost shield sleep hideous_laughter mirror_image "
        "invisibility misty_step hold_person blur hypnotic_pattern haste counterspell fear "
        "color_spray magic_missile phantasmal_force greater_invisibility confusion"
    ),
}  # fmt: skip


def _sheet(character: Character) -> dict[str, Any]:
    return json.loads(character.resources_json or "{}")


def prepared_limit(character_class: str, level: int) -> int:
    row = PREPARED.get(character_class)
    return row[min(max(level, 1), len(row)) - 1] if row else 0


def cantrips_known(character_class: str, level: int) -> int:
    if character_class in THIRD_CASTERS.values():
        return 2 + (level >= 10) if level >= 3 else 0
    first = CANTRIPS_KNOWN.get(character_class)
    return first + (level >= 4) + (level >= 10) if first else 0


@lru_cache(maxsize=512)
def top_level(character_class: str, level: int) -> int:
    """The highest level of spell this hero can prepare."""
    from dndllm26.game.catalog import spell_slots

    return max((int(key) for key in spell_slots(character_class, level)), default=0)


def class_list(character_class: str) -> list[str]:
    """Every spell on the class's list, the suggested ones first."""
    return list(_class_list(character_class))


@lru_cache(maxsize=32)
def _class_list(character_class: str) -> tuple[str, ...]:
    first = SUGGESTED.get(character_class, "").split()
    letters = "Wizard" if character_class in THIRD_CASTERS.values() else character_class
    rest = [key for key in SPELLS if on_list(key, letters) and key not in first]
    return (*first, *rest)


def _spread(pool: list[str]) -> list[str]:
    """The best of each spell level first, from the highest down, so a hero's big slots always
    have something to go into; then the rest in the order they're suggested."""
    first: dict[int, str] = {}
    for key in pool:
        first.setdefault(SPELLS[key].level, key)
    tops = [first[level] for level in sorted(first, reverse=True)]
    return [*tops, *(key for key in pool if key not in tops)]


def _fill(chosen: list[str], pool: list[str], size: int) -> list[str]:
    kept = [key for key in dict.fromkeys(chosen) if key in pool][:size]
    return [*kept, *(key for key in pool if key not in kept)][: max(size, 0)]


def always_ready(character: Character) -> list[str]:
    """Spells the class or path keeps prepared on top of the rest."""
    level = character.level
    own = [key for key, at in ALWAYS.get(magic_of(character), ()) if level >= at]
    from dndllm26.game.path_choices import picked, picks

    path = str(_sheet(character).get("subclass") or "")
    if path == "land":  # by the land they've chosen
        path = next(iter(picks(character, "terrain")), "temperate")
    if picked(character, "armor_of_shadows"):
        own.append("mage_armor")
    if picked(character, "fiendish_vigor"):
        own.append("false_life")
    from dndllm26.game.feat_magic import feat_spells
    from dndllm26.game.folk import born_magic
    from dndllm26.game.path_magic import AT_WILL

    own += born_magic(character)
    own += feat_spells(character)
    own += [key for key, invocation in AT_WILL.items() if picked(character, invocation)]
    if character.character_class == "Bard" and level >= 20:  # Words of Creation
        own += ["power_word_heal", "power_word_kill"]
    for at, keys in (*PATH_SPELLS.get(path, ()), *PATH_STORY.get(path, ())):
        if level >= at:
            own.extend(keys)
    for choice in ("discoveries", "tome", "signature"):
        own.extend(picks(character, choice))
    return list(dict.fromkeys(own))


def book_size(level: int, copied: int = 0) -> int:
    return 6 + 2 * (max(1, level) - 1) + copied


def spellbook(character: Character) -> list[str]:
    """A wizard's book: six spells, two more each level, and whatever was copied from scrolls."""
    return list(_book(character.character_class, character.level, character.resources_json or "{}"))


@lru_cache(maxsize=64)
def _book(character_class: str, level: int, resources: str) -> tuple[str, ...]:
    """Asked for a thousand times when a screen is drawn, and the same every time until the sheet changes."""
    character = Character(
        campaign_id=0,
        name="",
        character_class=character_class,
        level=level,
        resources_json=resources,
    )
    sheet = _sheet(character)
    copied = [key for key in sheet.get("copied", []) if key in SPELLS]
    best = top_level("Wizard", level)
    pool = [
        key for key in class_list("Wizard")
        if 0 < SPELLS[key].level <= best and key not in copied
    ]  # fmt: skip
    school, free = savant_pages(character)
    chosen = [key for key in dict.fromkeys(sheet.get("spellbook", [])) if key in pool]
    own = [key for key in chosen if key in school][:free]
    others = [key for key in pool if key not in own]
    book = _fill(
        [key for key in chosen if key not in own], _spread(others), book_size(character.level)
    )
    # The school's own pages, on top: the best of each level that the book doesn't have yet.
    more = [key for key in others if key in school and key not in book]
    return (*book, *_fill(own, [*own, *_spread(more)], free), *copied)


def savant_pages(character: Character) -> tuple[frozenset[str], int]:
    """The spells of a wizard's own school, and how many of them their book has for nothing."""
    from dndllm26.game.savants import SCHOOLS, free_pages

    path = str(_sheet(character).get("subclass") or "")
    best = top_level("Wizard", character.level)
    if character.character_class != "Wizard":
        return frozenset(), 0
    return SCHOOLS.get(path, frozenset()), free_pages(path, character.level, best)


MAGICAL_SECRETS = 10


def open_list(character: Character) -> list[str]:
    """Every spell this hero may learn: their class's list, and from level 10 a bard's from the
    cleric, druid and wizard lists too (Magical Secrets)."""
    klass = magic_of(character)
    found = class_list(klass)
    if klass == "Bard" and character.level >= MAGICAL_SECRETS:
        more = [key for other in ("Wizard", "Cleric", "Druid") for key in class_list(other)
                if SPELLS[key].level]  # fmt: skip
        found = list(dict.fromkeys([*found, *more]))
    return found


def _pool(character: Character) -> list[str]:
    """What this hero may prepare from."""
    best = top_level(magic_of(character), character.level)
    ready = set(always_ready(character))
    if magic_of(character) == "Wizard":
        return spellbook(character)
    return [
        key for key in open_list(character) if 0 < SPELLS[key].level <= best and key not in ready
    ]


def prepared(character: Character) -> list[str]:
    limit = prepared_limit(magic_of(character), character.level)
    pool = _spread(_pool(character))
    if magic_of(character) == "Wizard":  # rituals come straight from the book: no need of a place
        pool.sort(key=lambda key: bool(getattr(SPELLS[key], "ritual", False)))
    return _fill(_sheet(character).get("prepared", []), pool, limit)


def cantrips(character: Character) -> list[str]:
    pool = [key for key in class_list(magic_of(character)) if SPELLS[key].level == 0]
    return _fill(_sheet(character).get("cantrips", []), pool, cantrip_places(character))


def cantrip_places(character: Character) -> int:
    """How many cantrips this hero knows; a Thaumaturge or Magician one more."""
    from dndllm26.game.path_choices import picked

    more = picked(character, "thaumaturge") or picked(character, "magician")
    return cantrips_known(magic_of(character), character.level) + bool(more)


def arcana(character: Character) -> list[str]:
    """A warlock's Mystic Arcanum: one spell of each level above 5th."""
    if magic_of(character) != "Warlock":
        return []
    chosen = _sheet(character).get("arcana", [])
    picks = []
    for level, at in ARCANUM_LEVELS.items():
        if character.level >= at:
            pool = [key for key in class_list("Warlock") if SPELLS[key].level == level]
            picks.extend(_fill([key for key in chosen if key in pool], pool, 1))
    return picks


def arcana_left(character: Character) -> set[int]:
    used = set(_sheet(character).get(ARCANUM_USED, []))
    return {SPELLS[key].level for key in arcana(character)} - used


def spells_of(character: Character) -> list[str]:
    """Every spell this hero can cast in a fight, cantrips first."""
    return [key for key in magic_known(character) if key in FIGHTING]


def magic_known(character: Character) -> list[str]:
    """Every spell this hero has ready, for fights and for the story, cantrips first."""
    found = [
        *cantrips(character), *prepared(character), *always_ready(character), *arcana(character),
    ]  # fmt: skip
    return sorted(dict.fromkeys(found), key=lambda key: SPELLS[key].level)


def refresh_choices(character: Character, when: str) -> None:
    """A long rest or a new level lets a caster change what they have ready."""
    sheet = _sheet(character)
    klass = magic_of(character)
    if when == "long":
        sheet.pop(ARCANUM_USED, None)
        if klass in AT_REST:
            sheet[CHANGES] = ANY
        elif klass in ONE_AT_REST:
            sheet[CHANGES] = max(1, int(sheet.get(CHANGES, 0)))
    elif when == "short" and klass == "Wizard" and character.level >= 5:
        sheet[CHANGES] = max(1, int(sheet.get(CHANGES, 0)))  # Memorize Spell
    elif when == "level" and klass in PREPARED:
        sheet[CHANGES] = min(ANY, int(sheet.get(CHANGES, 0)) + 1)
    elif when == "fight" and int(sheet.get(CHANGES, 0)) >= ANY and "prepared" in sheet:
        sheet[CHANGES] = 0  # the morning's choice stands once the day's fighting starts
    character.resources_json = json.dumps(sheet)


def _caster(session: Session, campaign_id: int, character_id: int) -> Character:
    character = session.get(Character, character_id)
    if character is None or character.campaign_id != campaign_id:
        raise ConflictError("That hero is not in this campaign.")
    if magic_of(character) not in PREPARED:
        raise ConflictError(f"{character.name} doesn't cast spells.")
    return character


def _wait_line(character: Character) -> str:
    if magic_of(character) in AT_REST | ONE_AT_REST:
        return "Spells can be changed after a long rest."
    return "A spell can be swapped with each new level."


def _choose(sheet: dict[str, Any], field: str, wanted: list[str]) -> int:
    """Write a choice; returns how many earlier picks it gives up."""
    before = [key for key in sheet.get(field, [])]
    sheet[field] = wanted
    return len([key for key in before if key not in wanted])


def set_spells(
    session: Session,
    campaign_id: int,
    character_id: int,
    *,
    prepared: list[str] | None = None,
    cantrips: list[str] | None = None,
    book: list[str] | None = None,
    arcana: list[str] | None = None,
) -> Character:
    """Choose spells. Filling an open place is free; giving one up costs a change."""
    character = _caster(session, campaign_id, character_id)
    klass, sheet = magic_of(character), _sheet(character)
    on_class = set(open_list(character))
    lost = 0
    school, free = savant_pages(character)
    pages = book_size(character.level) + min(free, len(school & set(book or ())))
    if book is not None and len(set(book)) > pages and free:
        raise ValidationError("The pages that are left are for spells of your own school.")
    for field, wanted, size in (
        ("spellbook", book, pages),
        ("cantrips", cantrips, cantrip_places(character)),
        ("prepared", prepared, prepared_limit(klass, character.level)),
        ("arcana", arcana, len(ARCANUM_LEVELS)),
    ):
        if wanted is None:
            continue
        wanted = list(dict.fromkeys(wanted))
        if len(wanted) > size:
            raise ValidationError(f"{character.name} can have at most {size} of those.")
        if unknown := [key for key in wanted if key not in on_class]:
            raise ValidationError(f"{_name(unknown[0])} isn't on the {klass} list.")
        fits = {
            "cantrips": lambda key: SPELLS[key].level == 0,
            "arcana": lambda key: SPELLS[key].level > 5,
        }.get(field, lambda key: 0 < SPELLS[key].level <= top_level(klass, character.level))
        if wrong := [key for key in wanted if not fits(key)]:
            raise ValidationError(f"{character.name} can't have {_name(wrong[0])} yet.")
        gone = _choose(sheet, field, wanted)
        if field == "spellbook" and gone:
            raise ConflictError("Spells written in a spellbook stay there.")
        if field == "prepared" and klass == "Wizard":
            character.resources_json = json.dumps(sheet)
            known = spellbook(character)
            if absent := [key for key in wanted if key not in known]:
                raise ValidationError(f"{_name(absent[0])} isn't in the spellbook.")
        lost += gone
    changes = int(sheet.get(CHANGES, 0))
    if lost > changes:
        session.rollback()
        raise ConflictError(_wait_line(character))
    if lost and changes < ANY:
        sheet[CHANGES] = changes - lost
    character.resources_json = json.dumps(sheet)
    session.add(character)
    session.commit()
    session.refresh(character)
    return character


def reactions_off(sheet: dict[str, Any]) -> list[str]:
    """Reaction spells the hero holds back. A Hellish Rebuke costs a precious slot for no
    defence, so it waits until the player says otherwise."""
    return [str(key) for key in sheet.get("reactions_off", ["hellish_rebuke"])]


def set_reaction(
    session: Session, campaign_id: int, character_id: int, spell: str, on: bool
) -> Character:
    """Let a reaction spell go off by itself when it helps, or hold it back."""
    character = _caster(session, campaign_id, character_id)
    if spell not in SPELLS or not SPELLS[spell].reaction:
        raise ValidationError("That spell isn't a reaction.")
    sheet = _sheet(character)
    sheet["reactions_off"] = [
        *(key for key in reactions_off(sheet) if key != spell), *([] if on else [spell]),
    ]  # fmt: skip
    character.resources_json = json.dumps(sheet)
    session.add(character)
    session.commit()
    session.refresh(character)
    return character


def _name(key: str) -> str:
    return SPELLS[key].name if key in SPELLS else key


def copy_scroll(
    session: Session,
    campaign_id: int,
    character_id: int,
    spell: str,
    *,
    dice: RandomSource | None = None,
) -> str:
    """A wizard copies a scroll into the book: 50 gp a level and an Arcana check against 10 + the
    spell's level. The scroll is used up either way."""
    from dndllm26.game.inventory import apply_inventory_changes
    from dndllm26.game.market import purse_copper
    from dndllm26.game.scrolls import scrolls_in_pack
    from dndllm26.game.skills import skill_bonus

    character = _caster(session, campaign_id, character_id)
    if magic_of(character) != "Wizard":
        raise ConflictError("Only a wizard keeps a spellbook.")
    found = scrolls_in_pack(character).get(spell)
    if not found:
        raise ValidationError("That scroll isn't in the pack.")
    level = SPELLS[spell].level
    if not on_list(spell, "Wizard") or not 0 < level <= top_level("Wizard", character.level):
        raise ConflictError(f"{character.name} can't make sense of {_name(spell)} yet.")
    if spell in spellbook(character) and spell in _sheet(character).get("copied", []):
        raise ConflictError(f"{_name(spell)} is already in the spellbook.")
    price = 50 * level
    if purse_copper(character) < price * 100:
        raise ConflictError(f"The inks cost {price} gp.")
    pack = json.loads(character.inventory_json or "[]")
    character.inventory_json = json.dumps(
        apply_inventory_changes(pack, [], [found[0], f"{price} gp"])
    )
    total = roll_formula("1d20", random_source=dice).total + skill_bonus(character, "Arcana")
    if total >= 10 + level:
        sheet = _sheet(character)
        sheet["copied"] = [*sheet.get("copied", []), spell]
        character.resources_json = json.dumps(sheet)
        line = f"{character.name} copies {_name(spell)} into the spellbook"
    else:
        line = f"{character.name} fails to make sense of {_name(spell)}, and the scroll crumbles"
    line += f" (Arcana {total} vs DC {10 + level}, {price} gp of inks)."
    session.add(character)
    session.add(Turn(campaign_id=campaign_id, speaker="System", content=line))
    session.commit()
    return line


def spell_card(character: Character) -> dict[str, Any] | None:
    """What the Party sheet shows of a caster's magic, or None for those without any."""
    from dndllm26.game.scrolls import scrolls_in_pack

    klass = magic_of(character)
    if klass not in PREPARED:
        return None
    sheet = _sheet(character)
    best = top_level(klass, character.level)
    wizard = klass == "Wizard"
    book = spellbook(character) if wizard else []
    options = [
        key
        for key in open_list(character)
        if SPELLS[key].level <= best and (SPELLS[key].level or cantrips_known(klass, 1))
    ]
    for level, at in ARCANUM_LEVELS.items():
        if klass == "Warlock" and character.level >= at:
            options += [key for key in class_list(klass) if SPELLS[key].level == level]
    copied = set(sheet.get("copied", []))
    return {
        "cantrips": cantrips(character),
        "cantrip_limit": cantrip_places(character),
        "prepared": prepared(character),
        "prepared_limit": prepared_limit(klass, character.level),
        "always": always_ready(character),
        "arcana": arcana(character),
        "chosen": [*sheet.get("cantrips", []), *sheet.get("prepared", []),
                   *sheet.get("arcana", [])],
        "changes": min(ANY, int(sheet.get(CHANGES, 0))),
        "when": _wait_line(character),
        "reactions": {
            key: key not in reactions_off(sheet)
            for key in spells_of(character)
            if SPELLS[key].reaction
        },
        "book": book,
        "book_size": book_size(character.level) + savant_pages(character)[1] if wizard else 0,
        "book_chosen": [*sheet.get("spellbook", []), *copied],
        "scrolls": [
            {"key": key, "name": _name(key), "price": 50 * SPELLS[key].level}
            for key in scrolls_in_pack(character)
            if wizard and on_list(key, "Wizard") and key not in copied
            and 0 < SPELLS[key].level <= best
        ],
        "options": [
            {"key": key, "name": SPELLS[key].name, "level": SPELLS[key].level,
             "text": _worded(key, character.level), "tags": tags(key)}
            for key in dict.fromkeys(options)
        ],
    }  # fmt: skip


def _worded(key: str, level: int) -> str:
    """What the spell does, with its dice at this hero's level."""
    from dndllm26.game.spell_effects import ray_count, spell_dice

    spell = SPELLS[key]
    if key in STORY:
        return spell.text
    dice = spell_dice(key, level).lstrip("=")
    if not dice or spell.does in {"vigor", "word"}:
        return spell.text
    if spell.does == "heal":
        return f"{spell.text} {dice}{' + your ability bonus' if spell.mod else ''} HP."
    rays = ray_count(key, level, 0)
    kinds = "any element" if spell.choose else " and ".join(spell.types)
    return f"{spell.text} {f'{rays} × ' if rays > 1 else ''}{dice} {kinds} damage."


def tags(key: str) -> list[str]:
    """The small print beside a spell's name."""
    spell = SPELLS[key]
    marks = ["for the story"] if key in STORY else []
    if getattr(spell, "ritual", False) or key == "silence":
        marks.append("ritual")
    if spell.bonus:
        marks.append("bonus action")
    if spell.reaction:
        marks.append("reaction")
    if spell.focus:
        marks.append("concentration")
    if spell.save:
        marks.append(f"{spell.save.title()} save")
    if not spell.far:
        marks.append("up close")
    return marks


def level_news(character_class: str, old_level: int, new_level: int) -> list[str]:
    """What a new level brings to a caster: more places, and the pick of a new spell level."""
    news = []
    more = prepared_limit(character_class, new_level) - prepared_limit(character_class, old_level)
    if more > 0:
        news.append(f"{more} more spell{'s' if more > 1 else ''} ready")
    if cantrips_known(character_class, new_level) > cantrips_known(character_class, old_level):
        news.append("another cantrip")
    for level in range(top_level(character_class, old_level) + 1,
                       top_level(character_class, new_level) + 1):  # fmt: skip
        best = [key for key in class_list(character_class) if SPELLS[key].level == level][:3]
        if best:
            news.append(f"level {level} spells such as {', '.join(_name(key) for key in best)}")
    for key, at in ALWAYS.get(character_class, ()):
        if old_level < at <= new_level:
            news.append(_name(key))
    return news
