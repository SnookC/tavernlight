"""What casters' paths do to a spell as it's cast: more damage, other kinds of it, harder saves, and
what follows once it's done. spell_effects.py asks at each step; the paths themselves are described
in paths.py, and what they do as foes attack is in caster_paths.py.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import TYPE_CHECKING, Any

from dndllm26.db.models import Character, Combatant
from dndllm26.game.damage_types import temper
from dndllm26.game.edges import conditions_of
from dndllm26.game.path_choices import picked, picks
from dndllm26.game.path_fights import Scene, foe_saves, pay, up
from dndllm26.game.path_pools import POOLS, left, spend
from dndllm26.game.scores import modifier
from dndllm26.game.spell_states import add_state, drop_state, hold, holds, key_of, sheet_of, write
from dndllm26.game.story_spells import EVERY_SPELL
from dndllm26.game.subclasses import subclass_of

if TYPE_CHECKING:
    from dndllm26.game.spell_effects import Casting

HARMS = frozenset({"attack", "save", "bolt"})
EVOCATION = frozenset(
    """acid_splash fire_bolt ray_of_frost shocking_grasp sorcerous_burst starry_wisp thunderclap
    magic_missile burning_hands chromatic_orb witch_bolt thunderwave guiding_bolt scorching_ray
    shatter moonbeam fireball lightning_bolt ice_storm wall_of_fire vitriolic_sphere fire_shield
    arcane_hand cone_of_cold chain_lightning freezing_sphere sunbeam arcane_sword
    delayed_blast_fireball prismatic_spray fire_storm sunburst meteor_swarm""".split()
)
ENCHANTMENT = frozenset(
    """bane bless command compelled_duel dissonant_whispers heroism hex hideous_laughter sleep
    crown_of_madness hold_person suggestion vicious_mockery mind_sliver confusion dominate_person
    hold_monster synaptic_static irresistible_dance mass_suggestion befuddlement power_word_stun
    power_word_kill power_word_heal psychic_scream""".split()
)
ILLUSION = frozenset(
    """color_spray blur invisibility mirror_image phantasmal_force silence fear hypnotic_pattern
    greater_invisibility phantasmal_killer weird""".split()
)
ABJURATION = frozenset(
    """aid armor_of_agathys banishment blade_ward counterspell death_ward mage_armor
    protection_from_energy protection_from_evil sanctuary shield shield_of_faith
    stoneskin""".split()
)
DIVINATION = frozenset({"mind_spike", "hunters_mark", "foresight"})
FEY_ARTS = ENCHANTMENT | ILLUSION


def path_at(c: Casting, path: str, level: int = 3) -> bool:
    return c.character is not None and c.level >= level and (
        subclass_of(c.caster.resources_json) == path
    )  # fmt: skip


def scene_of(c: Casting) -> Scene:
    return Scene(c.session, c.encounter, c.everyone, c.events, c.roll)


# --- Dice -------------------------------------------------------------------------------------


def highest(dice: str) -> int:
    """The most a formula can show: '8d6+3' is 51."""
    if dice.startswith("="):
        return int(dice[1:])
    total = 0
    for sign, count, sides, flat in re.findall(r"([+-]?)(?:(\d*)d(\d+)|(\d+))", dice):
        value = int(count or 1) * int(sides) if sides else int(flat)
        total += -value if sign == "-" else value
    return total


def at_full(c: Casting) -> bool:
    """Whether this casting's dice all show their highest. What makes it so is used up."""
    if c.again or c.character is None:
        return False
    spell, states = c.spell, conditions_of(c.caster)
    if spell.does == "heal":
        return path_at(c, "life", 17)
    if spell.does not in HARMS or not spell.dice:
        return False
    if "brimming" in states:
        drop_state(c.caster, "brimming")
        c.events.append(f"The wild magic in {c.caster.name} bursts out all at once.")
        return True
    if "overchannel" in states and 1 <= c.slot <= 5:
        _overchannel(c)
        return True
    return False


def _overchannel(c: Casting) -> None:
    """Overchannel: free the first time each day, then 2d12 a slot level, and a d12 more each
    time after."""
    caster = c.caster
    drop_state(caster, "overchannel")
    sheet = sheet_of(caster)
    before = int(sheet.get("overchanneled", 0))
    sheet["overchanneled"] = before + 1
    write(caster, sheet)
    if not before:
        c.events.append(f"{caster.name} pours everything into {c.spell.name} (Overchannel).")
        return
    burn = c.roll(f"{(before + 1) * c.slot}d12").total
    caster.current_hp = max(0, caster.current_hp - burn)
    c.events.append(
        f"{caster.name} pours everything into {c.spell.name}, and it burns them for {burn} "
        "(Overchannel)."
    )


# --- Damage -----------------------------------------------------------------------------------


def kinds(c: Casting, foe: Combatant, types: tuple[str, ...]) -> tuple[str, ...]:
    """The damage a spell deals, once the caster's path has had its say."""
    if not types or c.character is None:
        return types
    if path_at(c, "draconic", 6) and c.spell.choose:
        own = picks(c.character, "element")[0]
        if own in c.spell.types and temper(key_of(foe), 100, (own,))[0] >= 100:
            return (own,)
    if path_at(c, "great_old_one") and "psychic" not in types:
        if temper(key_of(foe), 100, ("psychic",))[0] > temper(key_of(foe), 100, types)[0]:
            return ("psychic",)
    return _transmuted(c, foe, types)


def _transmuted(c: Casting, foe: Combatant, types: tuple[str, ...]) -> tuple[str, ...]:
    """Transmuted Spell: another element, once a foe shrugs off the first."""
    from dndllm26.game.class_fights import has_trait
    from dndllm26.game.spells import ANY_ELEMENT

    if c.new_kind:
        return (c.new_kind,)
    if (
        not has_trait(c.caster, "transmuted_spell") or c.character is None or c.slot <= 0
        or not set(types) <= set(ANY_ELEMENT) or temper(key_of(foe), 100, types)[0] >= 100
    ):  # fmt: skip
        return types
    best = max(ANY_ELEMENT, key=lambda kind: temper(key_of(foe), 100, (kind,))[0])
    if not pay(c.caster, c.character, (("sorcery", 1),)):
        return types
    c.new_kind = best
    c.events.append(f"{c.caster.name} turns the spell to {best} (Transmuted Spell).")
    return (best,)


def more_damage(c: Casting, types: Sequence[str]) -> int:
    """What the caster's class and path add to one damage roll of the spell."""
    if c.character is None or c.again:
        return 0
    if c.spell.level == 0 and picked(c.character, "potent_spellcasting"):
        return max(0, c.mod)
    if path_at(c, "evocation", 10) and c.key in EVOCATION:
        return max(0, c.mod)
    if path_at(c, "draconic", 6) and picks(c.character, "element")[0] in types:
        return max(0, c.mod)
    if path_at(c, "celestial", 6) and {"fire", "radiant"} & set(types):
        return max(0, c.mod)
    return 0


def potent(c: Casting) -> bool:
    """Potent Cantrip: half damage even when the foe gets away."""
    return path_at(c, "evocation") and c.spell.level == 0 and bool(c.spell.dice)


def rattles(c: Casting, foe: Combatant) -> bool:
    """Whether the path gives this foe disadvantage on its save against the spell."""
    mine = conditions_of(c.caster)
    if "corona" in mine and {"fire", "radiant"} & set(c.spell.types):
        return True
    if {"unsettling", "heightened"} & mine:  # used up by this casting
        return True
    hexed = (holds(foe).get("marked") or {}).get("by") == c.caster.id
    return hexed and "marked" in conditions_of(foe) and path_at(c, "great_old_one", 10)


# --- Castings that take no slot ---------------------------------------------------------------


def freely(
    character: Character, sheet: dict[str, Any], key: str, *, slot: bool
) -> tuple[str, int, str] | None:  # fmt: skip
    """How this spell can be cast without a slot: (pool, how much, what the button says)."""
    from dndllm26.game.spell_lists import always_ready

    path, spell = subclass_of(character.resources_json), EVERY_SPELL[key]
    if found := _class_gift(character, sheet, key):
        return found
    from dndllm26.game.folk import born_pool

    if (pool := born_pool(character, key)) and left(sheet, character, pool):
        return pool, 1, "Free once a day (born with it)"
    from dndllm26.game.feat_magic import feat_pools

    for pool in feat_pools(character, key):
        if left(sheet, character, pool):
            name = "Quick Ritual" if pool == "quick_ritual" else feat_named(POOLS[pool].paths[0])
            return pool, 1, f"Free once a day ({name})"
    if path == "stars" and key == "guiding_bolt" and (more := left(sheet, character, "star_map")):
        return "star_map", 1, f"Free (Star Map) · {more} left"
    if path == "aberrant" and character.level >= 6 and not slot and 0 < spell.level <= 5:
        points = left(sheet, character, "sorcery")
        if key in always_ready(character) and points >= spell.level:
            return "sorcery", spell.level, f"{spell.level} sorcery points · {points} left"
    return None


def feat_named(key: str) -> str:
    from dndllm26.game.feats import FEATS

    return FEATS[key].name


# Spells an Invocation lets a warlock cast as often as they like.
AT_WILL = {
    "disguise_self": "mask_of_many_faces", "silent_image": "misty_visions",
    "jump": "otherworldly_leap", "levitate": "ascendant_step",
    "speak_with_dead": "whispers_of_the_grave", "arcane_eye": "visions_of_distant_realms",
}  # fmt: skip


def _class_gift(
    character: Character, sheet: dict[str, Any], key: str
) -> tuple[str, int, str] | None:  # fmt: skip
    """Castings a class gives for nothing: a paladin's first smite, a ranger's marks, a wizard's
    mastered spells, a warlock's Invocations. No pool means as often as you like."""
    klass = character.character_class
    if klass == "Paladin" and key == "divine_smite" and left(sheet, character, "smite"):
        return "smite", 1, "Free once a day"
    if klass == "Paladin" and key == "find_steed" and left(sheet, character, "steed"):
        return "steed", 1, "Free once a day (Faithful Steed)"
    if klass == "Druid" and key == "find_familiar" and (more := left(sheet, character, "shape")):
        return "shape", 1, f"A use of Wild Shape (Wild Companion) · {more} left"
    if klass == "Ranger" and key == "hunters_mark" and (more := left(sheet, character, "favored")):
        return "favored", 1, f"Free (Favored Enemy) · {more} left"
    if klass == "Warlock" and key == "contact_other_plane" and left(sheet, character, "patron"):
        return "patron", 1, "Free once a day (Contact Patron)"
    if klass == "Warlock" and (
        (key == "mage_armor" and picked(character, "armor_of_shadows"))
        or (key == "false_life" and picked(character, "fiendish_vigor"))
        or (AT_WILL.get(key) and picked(character, AT_WILL[key]))
    ):
        return "", 0, "As often as you like"
    if klass == "Wizard":
        if key in (*picks(character, "mastered_1"), *picks(character, "mastered_2")):
            return "", 0, "As often as you like"
        for index, spell in enumerate(picks(character, "signature"), 1):
            if key == spell and left(sheet, character, f"signature_{index}"):
                return f"signature_{index}", 1, "Free once between rests"
    return None


# --- Once it's cast ---------------------------------------------------------------------------


def ward_most(character: Character) -> int:
    if subclass_of(character.resources_json) != "abjuration" or character.level < 3:
        return 0
    return max(1, 2 * character.level + modifier(character, "intelligence"))


def mend_ward(caster: Combatant, slot: int, events: list[str]) -> None:
    """An abjuration cast with a slot knits the Arcane Ward."""
    sheet = sheet_of(caster)
    most = int(sheet.get("ward_most", 0))
    now = int(sheet.get("arcane_ward", most))
    if not most or now >= most or slot <= 0:
        return
    sheet["arcane_ward"] = min(most, now + 2 * slot)
    write(caster, sheet)
    events.append(f"{caster.name}'s Arcane Ward knits to {sheet['arcane_ward']}.")


def after_cast(c: Casting, target: Combatant | None) -> None:
    """What a path makes of a spell cast with a slot, once it has done its work."""
    from dndllm26.game.surges import surge_after

    caster, character = c.caster, c.character
    spent = ["quickened", "twinned"] + (["unsettling", "heightened"] if c.spell.save else [])
    for state in (*spent, *(["empowered"] if c.spell.dice and c.spell.does in HARMS else [])):
        drop_state(caster, state)
    if c.spell.level:
        drop_state(caster, "intervening")
    if character is not None and c.spell.level == 0 and c.spell.does in HARMS and c.dealt:
        _lift_a_friend(c, character)
    if character is None or c.slot <= 0 or caster.current_hp <= 0:
        return
    scene = scene_of(c)
    if c.spell.does == "heal":
        after_healing(scene, caster, character, target, c.slot)
    if c.key in ABJURATION and path_at(c, "abjuration"):
        mend_ward(caster, c.slot, c.events)
    if c.key in FEY_ARTS and path_at(c, "glamour"):
        _beguile(scene, caster, character, target)
    if c.key in FEY_ARTS and path_at(c, "archfey", 14) and caster.lane == "front":
        caster.lane = "back"
        drop_state(caster, "restrained")
        c.events.append(f"{caster.name} is suddenly in the back lane (Bewitching Magic).")
    if c.key in ILLUSION and path_at(c, "illusion", 14):
        friends = [item for item in scene.party() if "bulwark" not in conditions_of(item)]
        for friend in friends:
            add_state(friend, "bulwark")
        if friends:
            c.events.append("A wall in the illusion turns out to be real: +2 AC for the party "
                            "(Illusory Reality).")  # fmt: skip
    if c.key in DIVINATION and c.spell.level >= 2 and path_at(c, "divination", 6):
        _expert(c)
    if path_at(c, "wild_magic"):
        surge_after(scene, caster, character)


def _lift_a_friend(c: Casting, character: Character) -> None:
    """Improved Potent Spellcasting: a cleric's cantrip that hurts gives heart to a friend."""
    from dndllm26.game.spell_effects import give_vigor

    if character.character_class != "Cleric" or character.level < 14 or not picked(
        character, "potent_spellcasting"
    ):  # fmt: skip
        return
    friends = [item for item in c.everyone if item.side == "party" and up(item)]
    friend = min(friends, key=lambda item: item.current_hp / max(1, item.max_hp))
    pool = give_vigor(friend, max(1, 2 * c.mod))
    c.events.append(f"{friend.name} takes heart: {pool} temporary HP (Potent Spellcasting).")


def after_healing(
    scene: Scene, healer: Combatant, character: Character, patient: Combatant | None, slot: int
) -> None:
    """Blessed Healer, and the Chalice of a druid's starry form."""
    path, wise = subclass_of(healer.resources_json), max(0, modifier(character, "wisdom"))
    if path == "life" and character.level >= 6 and patient is not healer:
        healed = min(2 + slot, healer.max_hp - healer.current_hp)
        if healed > 0:
            healer.current_hp += healed
            scene.tell(f"{healer.name} recovers {healed} HP too (Blessed Healer).")
    if "chalice" in conditions_of(healer):
        worst = min(
            (item for item in scene.party() if item.current_hp < item.max_hp),
            key=lambda item: item.current_hp / max(1, item.max_hp), default=None,
        )  # fmt: skip
        if worst is not None:
            amount = scene.d("2d8" if character.level >= 10 else "1d8") + wise
            healed = min(amount, worst.max_hp - worst.current_hp)
            worst.current_hp += healed
            scene.tell(f"The Chalice brims over: {worst.name} recovers {healed} HP.")


def _beguile(
    scene: Scene, bard: Combatant, character: Character, target: Combatant | None
) -> None:  # fmt: skip
    """Beguiling Magic: whoever watches the spell may be terrified by it."""
    from dndllm26.game.spell_effects import immune_to_state

    foes = [foe for foe in scene.foes() if not immune_to_state(foe, "frightened")
            and "frightened" not in conditions_of(foe)]  # fmt: skip
    if not foes or not left(sheet_of(bard), character, "beguiling"):
        return
    foe = target if target in foes else max(foes, key=lambda item: item.current_hp)
    pay(bard, character, (("beguiling", 1),))
    dc = 8 + modifier(character, "charisma") + _proficiency(character)
    if foe_saves(scene, foe, "wisdom", dc):
        scene.tell(f"{foe.name} looks away in time (Beguiling Magic).")
        return
    hold(foe, "frightened", lasts="save", dc=dc, ability="wisdom", label="Beguiling Magic")
    scene.tell(f"{foe.name} is frightened by what it sees (Beguiling Magic).")


def _proficiency(character: Character) -> int:
    from dndllm26.game.catalog import proficiency_bonus

    return proficiency_bonus(character.level)


def _expert(c: Casting) -> None:
    """Expert Divination: a slot below the one just spent comes back."""
    from dndllm26.game.catalog import magic_of, spell_slots

    assert c.character is not None
    sheet = sheet_of(c.caster)
    full = spell_slots(magic_of(c.character), c.level)
    slots = sheet.get("spell_slots", {})
    spent = [int(one) for one in full if int(one) < min(6, c.slot)
             and int(slots.get(one, full[one])) < full[one]]  # fmt: skip
    if not spent:
        return
    best = str(max(spent))
    slots[best] = int(slots.get(best, 0)) + 1
    sheet["spell_slots"] = slots
    write(c.caster, sheet)
    c.events.append(f"{c.caster.name} gets back a level {best} slot (Expert Divination).")


def spend_free(sheet: dict[str, Any], character: Character, pool: str, count: int) -> None:
    spend(sheet, character, pool, count)


def rescued(c: Casting, foe: Combatant, total: int, defense: int, natural: int) -> bool:
    """Whether somebody's path, or a Seeking Spell, turns a spell that missed into one that
    lands."""
    from dndllm26.game.caster_paths import nudged
    from dndllm26.game.class_fights import has_trait

    if natural != 1 and nudged(
        scene_of(c), c.caster, foe, total=total, defense=defense, natural=natural
    ):
        return True
    from dndllm26.game.feat_acts import fate_lifts

    if natural != 1 and (gap := defense - total) > 0:
        if fate_lifts(c.caster, gap, c.events, c.roll) >= gap:
            return True
    if (
        c.character is None or c.sought or c.spell.level == 0
        or not has_trait(c.caster, "seeking_spell")
        or not pay(c.caster, c.character, (("sorcery", 1),))
    ):  # fmt: skip
        return False
    c.sought = True
    again = c.roll("1d20").total
    lands = again == 20 or (again != 1 and again + c.attack >= defense)
    c.events.append(
        f"{c.caster.name} sends the spell round again (Seeking Spell): "
        + ("it finds its mark." if lands else "it misses once more.")
    )
    return lands


def struck(c: Casting, foe: Combatant) -> None:
    """A spell attack has hit."""
    from dndllm26.game.caster_paths import hurled
    from dndllm26.game.class_fights import has_trait
    from dndllm26.game.path_fights import too_big

    if up(foe):
        hurled(scene_of(c), c.caster, c.character, foe)
    if (
        c.key == "eldritch_blast" and up(foe) and foe.lane == "front" and not too_big(foe)
        and has_trait(c.caster, "repelling_blast")
        and not any(item.lane == "front" and item is not c.caster for item in c.everyone
                    if item.side == "party" and up(item))
    ):  # fmt: skip
        foe.lane = "back"
        c.events.append(f"The beam throws {foe.name} to the back lane (Repelling Blast).")


def reroll_low(c: Casting, dice: str, rolls: Sequence[int]) -> int:
    """Empowered Spell: the poorest dice again, as many as the Charisma bonus. Returns the
    difference it makes."""
    sides: list[int] = []
    for count, faces in re.findall(r"(\d*)d(\d+)", dice):
        sides += [int(faces)] * int(count or 1)
    poor = sorted(
        ((value - (faces + 1) / 2, value, faces) for value, faces in zip(rolls, sides, strict=False)
         if value * 2 <= faces),
    )[: max(1, c.mod)]  # fmt: skip
    change = sum(c.roll(f"1d{faces}").total - value for _gap, value, faces in poor)
    if poor:
        c.events.append(f"{len(poor)} poor dice roll again (Empowered Spell): {change:+d}.")
    return change
