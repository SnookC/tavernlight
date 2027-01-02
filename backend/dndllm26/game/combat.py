from __future__ import annotations

import json
import re
from dataclasses import dataclass, replace
from functools import partial
from random import SystemRandom
from typing import Callable, Sequence

from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, col, select

from dndllm26.game.lifecycle import playable_campaign
from dndllm26.core.errors import ConflictError, NotFoundError, ValidationError
from dndllm26.db.models import (
    ActionRequest,
    Character,
    Combatant,
    DiceRoll,
    Encounter,
    GameEvent,
    PendingRoll,
    Turn,
    WorldState,
    now_utc,
)
from dndllm26.game.catalog import (
    CLASSES,
    COMBAT_ACTIONS,
    ENEMIES,
    ENEMY_GUIDE,
    magic_of,
    slot_for,
    ability_modifier,
    attack_ability,
    normalise_resources,
    proficiency_bonus,
)
from dndllm26.game import by_hand, nemesis, style
from dndllm26.game.feat_fights import (
    CHARGING,
    POISON_USES,
    POLES,
    after_hit,
    aims_true,
    armor_soak,
    extra_damage,
    fights_in_the_dark,
    grip_of,
    guards_mind,
    new_turn,
    note,
    parries,
    protector,
    second_life,
    turns_miss_to_hit,
)
from dndllm26.game.feat_acts import (
    answers_foul_shot,
    blinks_away,
    fate_lifts,
    fortified,
    guardian,
    in_the_saddle,
    interposes,
    meets_the_charge,
    one_shot,
    parting_shots,
    recalls,
    shadowy,
    swap_places,
)
from dndllm26.game.feats import feats_of, has_feat
from dndllm26.game.venoms import VENOMS, coat, dose_named, takes_hold, venom_action
from dndllm26.game.venoms import buttons as venom_buttons
from dndllm26.game.venoms import fumes as choked
from dndllm26.game.weapon_damage import Grip, weapon_roll
from dndllm26.game.fighting_styles import (
    armor_bonus as style_armor_bonus,
    assign_companion_styles,
    attack_bonus as style_attack_bonus,
    damage_bonus as style_damage_bonus,
    knows_style,
)
from dndllm26.game.edges import edge_line, helpless_hit, roll_swing, swing_edges
from dndllm26.game.elixirs import (
    QUAFF_PREFIX,
    FIGHT_CONDITIONS,
    HEALING,
    elixir_action,
    elixirs_in_pack,
    fight_conditions,
    slug,
    soak,
    spend_fight_elixirs,
    take_effect,
    taken,
)
from dndllm26.game.enchantments import dice_only, enchanted_blow
from dndllm26.game.flasks import BURN, FLASKS, HOLY, NET_DC, OIL_BURNS, flask_in_pack, throw_dc
from dndllm26.game.magic_items import save_bonus, save_edge, wears, worn_bonuses, mastery
from dndllm26.game.scores import modifier as score_modifier
from dndllm26.game.scores import score
from dndllm26.game.treasury import identify
from dndllm26.game.subclasses import (
    assign_companion_subclasses,
    crit_threshold,
    heal_bonus,
    subclass_of,
)
from dndllm26.game.allies import bring_beast, is_creature, keep_beasts
from dndllm26.game.gear_fights import (
    SWORN,
    cover,
    draws_fire,
    lashes_out,
    lessened,
    light_burns,
    loses_temper,
    swallows,
    swears,
)
from dndllm26.game.gear_fights import flags as gear_notes
from dndllm26.game.delves import run as delves
from dndllm26.game.evening import pit
from dndllm26.game.hunts import run as hunts
from dndllm26.game.waters import dive, is_wet
from dndllm26.game.mercy import alive_wanted, fate_of, note_the_sleepers, stayed
from dndllm26.game.guards import globed, new_round, out_of_reach, spared
from dndllm26.game.materials import MATERIALS, use_up
from dndllm26.game.servants import bring_servants, count_servants, dismiss
from dndllm26.game.staff_magic import staff_numbers, staff_ready, true_strike_edge
from dndllm26.game.ancestry import relentless_endurance, save_advantage
from dndllm26.game.open_air import about_us, sky_now
from dndllm26.game.path_acts import (
    act as path_act,
    beast_of,
    beast_strikes,
    fitting,
    known_moves,
    move_dice,
    offered,
    resource_line,
)
from dndllm26.game.class_acts import levels_for
from dndllm26.game.class_fights import (
    has_trait,
    missed,
    rouse,
    second_try,
    slippery,
    turns_a_miss,
)
from dndllm26.game.caster_paths import (
    beast_types,
    evades,
    evens_out,
    halves_weapons,
    inspired,
    lucky_save,
    slips_away,
    spell_proof,
    tandem,
)
from dndllm26.game.path_magic import after_healing, highest, mend_ward
from dndllm26.game.path_pools import left, spend
from dndllm26.game.plagues import LAUGH_DC, laughs
from dndllm26.game.wild_shape import (
    FORMS,
    fighting_shapes,
    fights_as,
    known_shapes,
    Form,
    form_of,
    is_moon,
    leave_shape,
    take_shape,
    vigor_of,
)
from dndllm26.game.path_fights import (
    Scene,
    ELEMENTS,
    answered,
    avenged,
    best_element,
    blow,
    foe_saves,
    fearless,
    foe_turn,
    hero_turn,
    initiative_lift,
    initiative_twice,
    keeps_up,
    landed,
    marked,
    note_turn,
    on_rage,
    pay as pay_pool,
    rescues,
    sees_by_path,
    shrugs,
    smite_landed,
    softened,
    spoils,
    starting_sheet,
    turned_aside,
    twist_fear,
    vow_passes,
    wipe_turn,
)
from dndllm26.game.path_choices import picked
from dndllm26.game.path_moves import (
    BONUS_MOVES,
    BRUTAL,
    CLASS_NAMES,
    CUNNING,
    FREE_MOVES,
    MOVES,
    STRIKES,
)
from dndllm26.game.dice import RandomSource, roll_formula
from dndllm26.game.exhaustion import exhaustion_penalty
from dndllm26.game.ammunition import shot_lands
from dndllm26.game.curios import fated
from dndllm26.game.damage_types import blow_types, submerged, temper, temper_line, weapon_type
from dndllm26.game.monsters import HUGE, MONSTERS, defence_line, keys_where, kind_of
from dndllm26.game.weapons import main_weapon as weapon_of
from dndllm26.game.weapons import (
    hero_damage,
    holds_blade,
    pact_blade,
    weapon_ability,
    is_ranged,
    martial_arts_die,
    offhand_formula,
    offhand_weapon,
)
from dndllm26.game.skills import skill_bonus
from dndllm26.game.upcast import merge_dice
from dndllm26.game.relics import after_the_fight
from dndllm26.game.saves import aura_bonus, dex_save_profile, trained_saves
from dndllm26.game.masteries import (
    mastery_note,
    mastery_on_hit,
    mastery_on_miss,
    weapon_dice,
    weapon_mastery,
)
from dndllm26.game.casting import (
    BIG_FOE_HP,
    SLOT_SPENT,
    SPELL_ABILITY,
    casting_by,
    check_target,
    companion_cantrip,
    companion_casts,
    copy_back,
    free_casting,
    pay,
    pending_formula,
    refund,
    spell_numbers,
    spell_options,
    standing_casting,
)
from dndllm26.game.spell_effects import (
    Casting,
    cast,
    concentration_states,
    dark_blessing,
    drop_ward,
    end_standing,
    field_harm,
    give_vigor,
    fits,
    image_takes_it,
    marked_bonus,
    retort,
    smite_after,
    smite_dice,
    smite_lands,
    spell_dice,
    spell_line,
    strike_again,
)
from dndllm26.game.spell_lists import CANTRIPS_KNOWN, arcana, reactions_off, spells_of
from dndllm26.game.stunts import IMPROVISE, Stunt, carry_out
from dndllm26.game.stunts import edges as stunt_edges
from dndllm26.game.spell_states import add_state as _add_condition
from dndllm26.game.spell_states import (
    CASTERS,
    attack_shift,
    away,
    blow_bonus,
    blow_weakened,
    defense as spell_defense,
    hold,
    holds,
    idle_turn,
    immune_to_state,
    keen,
    maddened_turn,
    next_turn,
    OUT_OF_IT,
    ongoing_harm,
    shake_off,
    strike,
)
from dndllm26.game.spell_states import drop_state as _remove_condition
from dndllm26.game.folk import FOLK, born_pool, lineage
from dndllm26.game.story_magic import has_light, into_the_fight, sees_by_magic
from dndllm26.game.spells import HAND_SPELLS, LASTING_STATES, SPELLS, again_action, is_bonus
from dndllm26.game.scrolls import PREFIX as SCROLL_PREFIX
from dndllm26.game.scrolls import can_read, scroll_action, scrolls_in_pack
from dndllm26.game.wondrous import spend as spend_item
from dndllm26.game.wondrous import (
    WAND_PREFIX,
    castings,
    item_line,
    wand_action,
    wands_in_pack,
)
from dndllm26.game.book_2024 import blast_save, drops, rider_of, sickens, sting_of
from dndllm26.game.borrowed import (
    AS_A_BEAST,
    TAUGHT_BY,
    another_round,
    body_save,
    keeps_magic,
    lent,
    shape_blurb,
    take_off,
    takes_turn,
    worn_through,
)
from dndllm26.game.borrowed import PREFIX as INTO
from dndllm26.game.borrowed import parent as parent_spell
from dndllm26.game.bosses import (
    SPELL_SAVE_ABILITY,
    foes_saving_for_half,
    DISABLED as BOSS_DISABLED,
    foe_save_bonus,
    legendary_actor,
    legendary_resistance,
    legendary_strikes,
    spell_save_targets,
)
from dndllm26.game.inventory import apply_inventory_changes, parse_entry

_ENCOUNTER_CONDITIONS = {
    *(spell.state for spell in SPELLS.values() if spell.state not in LASTING_STATES),
    "abjured",
    "berserk",
    "shrunken",
    "sworn",
    "withered",
    "inner_radiance",
    "large_form",
    "revealed",
    "archer",
    "ill_luck",
    "blink_ready",
    "attuned",
    "avenger",
    "awed",
    "brimming",
    "bulwark",
    "chalice",
    "corona",
    "dazed",
    "dragonstar",
    "duplicity",
    "elder",
    "empowered",
    "fended",
    "flying",
    "footwork",
    "foretold",
    "heightened",
    "hellbound",
    "intervening",
    "knitting",
    "legend",
    "majestic",
    "natures_veil",
    "nimbus",
    "overchannel",
    "plant",
    "poised",
    "proof",
    "quickened",
    "quivering",
    "read",
    "sacred",
    "seastorm",
    "shadowed",
    "sized_up",
    "smite_guard",
    "staggered",
    "sundered",
    "taunted",
    "trance",
    "twinned",
    "unbreakable",
    "unguarded",
    "unsettling",
    "vanished",
    "unseen",
    "vowed",
    "wolf_rage",
    "zealous",
    "envenomed",
    "coated",
    "oiled",
    "opened",
    "confused",
    "ablaze",
    "hasted",
    "chilled",
    "corroded",
    "terrified",
    "sapped",
    "vexing",
    "steady",
    "slowed",
    "grappled",
    "distracted",
    "blessed",
    "in_darkness",
    "reckless",
    "hidden",
    "paralyzed",
    "dodging",
    "exposed",
    "hindered",
    "inspired",
    "burned",
    "wild_shape",
    "marked",
    "raging",
    "restrained",
    "shielded",
    "sleeping",
    "entranced",
    "surging",
}


@dataclass(frozen=True)
class CombatAssessment:
    starts: bool
    enemy_keys: tuple[str, ...] = ()
    display_names: tuple[str, ...] = ()
    trigger: str = "none"
    evidence: str = ""
    duel: bool = False


_COMMITTED_ACTION_RE = re.compile(
    r"\b(?:attack|engage(?![^.]{0,40}\b(?:conversation|chat|talk|dialogue|discussion|banter))"
    r"(?!\s+with\b)|strike|stab|slash|shoot|fire\s+(?:at|on)|kill|(?<!\ban )(?<!\bof )(?<!\bfor )(?<!\bthe )ambush(?=\s+(?:the|him|her|them|it|his|their|a|an|[A-Z]\w+)\b)|"
    r"grapple|tackle|punch|kick|charge|lunge|"
    r"fight(?:s|ing)?(?!\s+(?:for|alongside|beside|through|on|to|back\s+tears|off\s+(?:sleep|fatigue|exhaustion|the\s+cold)|"
    r"(?:the\s+|an?\s+)?(?:urge|temptation|tears|sleep|fatigue|exhaustion|feeling)))|"
    r"accept(?:ing|ed)?\b[^.]{0,40}\b"
    r"(?:duel|challenge|fight)|cast\s+(?:fire|bolt|missile|blast|ray)|"
    # "I roar and swing my warhammer, aiming for the boar's head"
    r"swing\s+(?:my|the|a|an)\s+(?:[\w'’-]+\s+){1,3}?(?:at|toward|towards|into|against)|swing\b[^.!?]{1,45}\baiming\s+(?:for|at))\b",
    re.IGNORECASE,
)
_PREPARATORY_ACTION_RE = re.compile(
    r"\b(?:look|wait|watch|search)\s+for\s+(?:an?\s+)?opening\b|"
    r"\b(?:prepare|ready|plan|consider|threaten|warn|challenge)\b|"
    r"\b(?:draw|unsheathe|raise|aim)\b(?![^.]{0,45}\b(?:attack|shoot|fire|strike)\b)",
    re.IGNORECASE,
)
# "I'd rather bribe it than fight it", "the men who fight there", "before they attack".
_NOT_YET_RE = re.compile(
    r"(?:\b(?:not|never|don't|won't|can't|cannot|didn't|rather than|than|instead of|avoid\w*|without|refuse|"
    r"how|whether|would|might|afraid|scared|(?:if|until|before|when|while|in case) (?:\w+ ){1,3}|"
    r"what happens?|happened)\b(?:(?!\bI\b)[^.!?;:,]){0,24}|"
    # "now the trap has nothing left to shoot"
    r"\b(?:nothing|anything|something|nobody|no one|somebody|someone|enough|too \w+)(?:\s+\w+){0,3}\s+to\s+|"
    r"\b(?:they|he|she|it|who|that|people|guards?|men|wolves|others|the|any|this|that|his|her|their|"
    r"its|your|last|first|next|(?<!start )(?<!pick )(?<!begin )(?<!want )a)\s+)$",
    re.IGNORECASE,
)
_ACCEPTS_RE = re.compile(r"\baccept", re.IGNORECASE)


_AT_THEM = re.compile(
    r"\b(?:him|her|them|it|they|you|both|all of|every(?:one|body)|whoever|the (?:first|nearest|biggest|leader|other)\w*)\b|"
    r"\bI (?:\w+ly )?(?:attack|strike|fight|charge)\b(?=\s*(?:[.!,;]|$|with|first|at once|now|again|back))", re.I,
)  # fmt: skip


def _means_to_fight(action: str) -> bool:
    """Whether the player strikes, and doesn't only speak of it."""
    said = re.sub(r"[\"“][^\"“”]*[\"”]", " ", action.replace("’", "'"))
    for sentence in re.split(r"(?<=[.!?;:])\s+", said):
        if sentence.rstrip().endswith("?") and not re.search(
            r"\b(?:can|may|could) (?:I|we)\b", sentence, re.I
        ):
            continue
        for found in _COMMITTED_ACTION_RE.finditer(sentence):
            if _ACCEPTS_RE.match(found.group(0)) or not _NOT_YET_RE.search(
                sentence[: found.start()]
            ):
                return True
    return False


_DUEL_RE = re.compile(
    r"\b(?:duel|one[ -]on[ -]one|1\s*on\s*1|single combat|"
    r"accept(?:ing|ed)?\s+(?:the\s+)?(?:challenge|fight))\b",
    re.IGNORECASE,
)
_NPC_ATTACK_RE = re.compile(
    r"\b(?:attacks?|strikes?|stabs?|slashes?|shoots?|grapples?|tackles?|"
    r"(?:charges?|lunges?)\s+(?:at|toward|forward|in|with|for)\b|lunges?(?=\s*[,;.])|"
    r"you\s+(?:barely|narrowly|just|only\s+just)\s+(?:manage\s+to\s+)?(?:avoid|dodge|escape|evade|duck)\b[^.!?]{0,30}\b(?:bite|fangs|claws?|blow|blade|strike|jaws|teeth|sting|swing|axe|sword)\b|"
    r"swings?\s+(?:at|a\s+weapon|(?:his|her|their|its)\s+(?:\w+\s+){1,2}?at)\b|"
    r"(?:swings?|brings?\s+down)\s+(?:his|her|their|its)\s+weapon\b|claws?\s+at\s+you\b|(?:goes|springs?|leaps?|throws\s+itself|hurls\s+itself)\s+(?:for|at)\s+you\b|"
    r"(?:springs?|leaps?|pounces)\s+(?:towards?|on(?:to)?)\s+you\b|"
    r"bites?\s+you\b|sinks\s+its\s+\w+\s+into\b|"
    r"(?:the|its|his|her|their|an?|one)\s+(?:\w+\s+)?(?:blade|sword|axe|claws?|teeth|fangs|arrow|bolt|spear|knife|dagger|club|mace|tusks?|jaws)\s+(?:\w+ly\s+)?(?:grazes?|cuts?|slices?|bites?|rakes?|catch(?:es)?|nicks?|opens?|misses|whistles?\s+past|scrapes?)\s+(?:into\s+|past\s+|across\s+)?(?:you|your)\b|"
    r"fires?\s+(?:at|upon)\b|casts?\s+(?:fire|bolt|missile|blast|ray))\b",
    re.IGNORECASE,
)
# "He makes no move to attack", "ready to strike", "the attack": nobody has struck yet.
_HOLDS_BACK_RE = re.compile(
    r"(?:\b(?:no|not|never|nor|without|cannot|if|unless|before|would|could|might|may|should|can|will|"
    r"threat\w*|ready|readiness|chance|moment|opportunity|urge|prepar\w*|poised|about|refus\w*|hesitat\w*|instead of|rather than|stop\w*|avoid\w*|"
    r"expect\w*|fear\w*|wait\w*|tempted|unsure)\b|n['’]t\b)[^.!?;,]{0,28}$"
    r"|\b(?:the|an|any|this|that|these|those|of|by|recent|last|first|next|another|his|her|their|its|"
    r"your)\s+$",
    re.IGNORECASE,
)
_AT_THE_PARTY_RE = re.compile(
    r"\b(?:you|your|yours|the party|your companions?|the (?:two|three|four) of you)\b",
    re.IGNORECASE,
)
_TARGET_ROLE_RE = re.compile(
    r"\b(?:(?:closest|nearest|arena|city|armed|hostile|enemy)\s+)?"
    r"(guard|soldier|gladiator|knight|warrior|archer|mage|thug|raider|bandit|"
    r"goblin|wolf|skeleton|cultist|ogre)(s)?\b",
    re.IGNORECASE,
)


def normalise_npc_identity(value: str) -> str:
    """Return a stable NPC identity while discarding changing descriptors."""
    identity = re.split(r"[,:(]", value, maxsplit=1)[0].strip()
    words = identity.split()
    if words and words[-1].casefold() in {
        "soldiers",
        "guards",
        "bandits",
        "goblins",
        "wolves",
        "skeletons",
        "cultists",
        "ogres",
    }:
        singular = {
            "soldiers": "Soldier",
            "guards": "Guard",
            "bandits": "Bandit",
            "goblins": "Goblin",
            "wolves": "Wolf",
            "skeletons": "Skeleton",
            "cultists": "Cultist",
            "ogres": "Ogre",
        }[words[-1].casefold()]
        words[-1] = singular if words[-1][:1].isupper() else singular.casefold()
    return " ".join(words)[:120]


_TEMPLATE_WORDS = (
    # Most specific first: "dire wolf" before "wolf", "hobgoblin" before "goblin". The monster
    # pack goes grandest first, so "mummy lord" is tried before "mummy".
    *((key, monster.words) for key, monster in reversed(MONSTERS.items()) if monster.guide),
    ("adult_dragon", r"(?:adult|ancient|elder|great) (?:red |old )?(?:dragons?|wyrms?)"),
    ("young_white_dragon", r"(?:white|frost|ice) (?:dragons?|wyrms?|drakes?)"),
    ("young_blue_dragon", r"blue (?:dragons?|wyrms?|drakes?)"),
    ("young_green_dragon", r"green (?:dragons?|wyrms?|drakes?)"),
    ("young_black_dragon", r"black (?:dragons?|wyrms?|drakes?)"),
    ("young_dragon", r"dragons?|wyrms?|wyrmlings?|drakes?"),
    ("giant_scorpion", r"(?:giant )?scorpions?"),
    ("hell_hound", r"hell ?hounds?|fire hounds?"),
    ("manticore", r"manticores?"),
    ("wyvern", r"wyverns?"),
    ("gelatinous_cube", r"gelatinous cubes?|cubes? of jelly"),
    ("basilisk", r"basilisks?"),
    ("fire_giant", r"fire giants?"),
    ("hill_giant", r"giants?(?! (?:spiders?|rats?))"),
    ("troll", r"trolls?"),
    ("owlbear", r"owlbears?"),
    ("werewolf", r"were(?:wol(?:f|ves)|rats?|boars?|bears?)|lycanthropes?"),
    ("brown_bear", r"(?:brown |black |grizzly |cave )?bears?"),
    ("boar", r"(?:wild )?boars?|wild pigs?"),
    ("lizardfolk", r"lizard ?folk|lizard ?m[ae]n"),
    ("ghoul", r"ghouls?"),
    ("wight", r"wights?"),
    ("specter", r"spect(?:er|re)s?|spirits?|phantoms?|banshees?"),
    ("shadow", r"shadows?(?!\s+[a-z])"),  # not "Shadow Cultist" or "Shadow Thief"
    ("minotaur", r"minotaurs?"),
    ("gargoyle", r"gargoyles?"),
    ("mimic", r"mimics?"),
    ("harpy", r"harp(?:y|ies)"),
    ("gnoll", r"gnolls?"),
    ("veteran", r"veterans?|mercenar(?:y|ies)"),
    ("dire_wolf", r"dire wol(?:f|ves)|worgs?"),
    ("giant_spider", r"spiders?"),
    ("giant_rat", r"rats?"),
    ("hobgoblin", r"hobgoblins?"),
    ("bugbear", r"bugbears?"),
    ("goblin", r"goblins?"),
    ("kobold", r"kobolds?"),
    ("orc", r"orcs?"),
    ("zombie", r"zombies?"),
    ("skeleton", r"skeletons?"),
    ("wolf", r"wol(?:f|ves)"),
    ("guard", r"guards?|watchm[ae]n|soldiers?|sentr(?:y|ies)"),
    ("thug", r"thugs?|ruffians?|enforcers?|redbrands?"),
    ("vampire_spawn", r"vampires?(?: spawn)?"),
    ("bandit_captain", r"(?:bandit|brigand|pirate) captains?"),
    ("ettin", r"ettins?"),
    ("mage", r"mages?|wizards?|sorcer(?:er|ers|ess|esses)|warlocks?|necromancers?|magi"),
    ("priest", r"priests?|priestess(?:es)?|clerics?"),
    ("cultist", r"cultists?|acolytes?"),
    ("ogre", r"ogres?"),
    ("bandit", r"bandits?"),
)


def attack_damage_formula(action_id: str, base: str, level: int, also: str = "") -> str:
    """Sneak Attack's dice grow with the rogue's level; other blows stay as they are."""
    if action_id in SNEAK_ATTACKS:
        dice = sneak_dice(level) - sum(
            CUNNING[key][1] for key in (action_id, also) if key in CUNNING
        )
        return merge_dice(base, f"{dice}d6") if dice > 0 else base
    return base


def sneak_dice(level: int) -> int:
    return 1 + (level - 1) // 2


def cunning_pairs(action_id: str, character: Character, path: str | None) -> list[str]:
    """Improved Cunning Strike: the second effects that go with this one."""
    if action_id not in CUNNING or character.level < 11:
        return []
    found = []
    for key, (_label, cost) in CUNNING.items():
        if key == action_id or character.level < int(COMBAT_ACTIONS[key].get("min_level") or 1):
            continue
        if key == "cunning_stealth" and path != "thief":
            continue
        if key == "cunning_poison" and not carries_poisoners_kit(character):
            continue
        if cost + CUNNING[action_id][1] <= sneak_dice(character.level):
            found.append(key)
    return found


def natural_d20(formula: str, rolls: list[int]) -> int:
    """The d20 that decides a hit: the single die, or the kept die of an inspired roll."""
    if not rolls:
        return 0
    if formula.startswith("2d20kh1"):
        return max(int(value) for value in rolls)
    if formula.startswith("2d20kl1"):
        return min(int(value) for value in rolls)
    return int(rolls[0]) if formula.startswith("1d20") else 0


# The creatures that the referee has no list of: they are known by their names in the story.
_BY_NAME = tuple(
    (key, re.compile(rf"\b(?:{monster.words})\b", re.I), monster.shy)
    for key, monster in MONSTERS.items()
    if not monster.guide
)
_WHAT_KIND = (
    r"(?:(?:the|an?|that|this|those|these|one|two|three|four|some|all|its|his|her|their|big|huge|small|little|angry|"
    r"hungry|wild|rabid|stray|starving|wounded|trained|feral|enormous|monstrous|guard|pet|giant|snarling|"
    r"growling|savage|vicious|maddened|frightened|first|second|other|nearest) )*"
)
_AT_A_BEAST = {
    key: re.compile(
        r"\b(?:attack|fight|stab|strike|hit|shoot|charge|kill|punch|kick|slash|swing at|lunge at|go for|"
        rf"hunt|slay|spear|throw \w+ at|aim (?:at|for))(?:s|ing|ed)? (?:at |down )?{_WHAT_KIND}(?P<beast>{monster.words})\b"
    )
    for key, monster in MONSTERS.items()
    if monster.shy
}


def _in_the_menagerie(name: str) -> tuple[str, int]:
    """The creature a name means, if it isn't one on the referee's list, and how many letters say so:
    "Giant Crab", "the old otyugh". An everyday animal has to be the whole name: Raven Vale is a person."""
    plain = re.sub(r"\s*#?\d+$", "", name.strip())
    best, length = "", 0
    for key, words, shy in _BY_NAME:
        found = words.search(plain)
        if not found or (
            shy
            and not (
                found.end() == len(plain)
                and re.fullmatch(_WHAT_KIND, plain[: found.start()].casefold())
            )
        ):
            continue
        if len(found[0]) > length:
            best, length = key, len(found[0])
    return best, length


def _on_the_list(lower: str) -> tuple[str, int]:
    """The first of the referee's monsters that a text names, and how many letters say so."""
    for key, words in _TEMPLATE_WORDS:
        if found := re.search(rf"\b(?:{words})\b", lower):
            return key, len(found[0])
    return "", 0


def _rarely_seen(name: str) -> str:
    """The menagerie's creature, unless the referee's list knows the name better: in a fight, a
    spider is a giant one."""
    rare, letters = _in_the_menagerie(name)
    usual = _on_the_list(name.casefold())[1]
    return rare if rare and letters >= usual + MONSTERS[rare].shy else ""


def _enemy_template(value: str) -> str:
    lower = value.casefold()
    if len(value) <= 60:  # a name, not a whole scene
        if rare := _rarely_seen(value):
            return rare
    for key, words in _TEMPLATE_WORDS:
        if re.search(rf"\b(?:{words})\b", lower):
            return key
    return "bandit"


def enemy_key(combatant: Combatant) -> str:
    """The enemy's statistics template (wolf, goblin, ...), stored when the fight starts."""
    try:
        stored = json.loads(combatant.resources_json or "{}").get("enemy_key")
    except (ValueError, AttributeError):
        stored = None
    if stored in ENEMIES:
        return stored
    if re.search(r"\bwolves\b", combatant.name, re.I):
        return "wolf"
    return _enemy_template(combatant.name)


def _mentioned_npc(text: str, known_npcs: Sequence[str]) -> str:
    lower = text.casefold()
    matches: list[str] = []
    for raw in known_npcs:
        identity = normalise_npc_identity(raw)
        if not identity:
            continue
        terms = {identity.casefold(), identity.casefold().removesuffix("s")}
        last = identity.split()[-1].casefold().removesuffix("s")
        terms.add(last)
        if any(re.search(rf"\b{re.escape(term)}s?\b", lower) for term in terms if term):
            if identity.casefold() not in {item.casefold() for item in matches}:
                matches.append(identity)
    return matches[0] if len(matches) == 1 else ""


_AT_SOMEBODY = re.compile(
    r"\b(?:attack|fight|stab|strike|hit|shoot|charge|kill|punch|kick|slash|lunge at|swing at|throw myself at|"
    r"run through|go for|aim (?:at|for))(?:s|ing)? (?:at )?"
    r"(?P<who>[A-Z][\w'’-]+(?: [A-Z][\w'’-]+)?)"
)


def _called_by_name(action: str, scenes: str) -> str:
    """ "I attack Kellen": somebody the last scenes have named, whether or not anyone wrote him down."""
    found = _AT_SOMEBODY.search(re.sub(r"[\"“][^\"“”]*[\"”]", " ", action))
    if not found:
        return ""
    who = re.sub(r"['’]s?$", "", found["who"])
    if not re.search(rf"\b{re.escape(who)}\b", scenes):
        who = who.split()[0]
    return who if re.search(rf"\b{re.escape(who)}\b", scenes) else ""


PLAIN_FOLK = frozenset({"guard", "thug", "bandit", "cultist", "mage", "knight", "gladiator"})


def _explicit_target(text: str) -> tuple[str, bool]:
    match = _TARGET_ROLE_RE.search(text)
    named = _monster_target(text)
    if not match:
        return named
    role = match.group(1)
    if role.casefold() in named[0].casefold() and len(named[0]) > len(role):
        return named  # "the dire wolf", "the bandit captain": the whole name, not just "wolf"
    return role.capitalize(), bool(match.group(2))


def _rare_target(text: str) -> tuple[str, str]:
    """A creature from the menagerie that a move names, and the words that name it. An ordinary
    animal only counts as the thing that is attacked."""
    named, best = "", ""
    for key, words, shy in _BY_NAME:
        found = _AT_A_BEAST[key].search(text) if shy else words.search(text)
        word = "" if not found else found["beast"] if shy else found[0]
        if len(word) > len(best):
            named, best = key, word.casefold()
    return named, best


def _monster_target(text: str) -> tuple[str, bool]:
    """A monster the action names ("I attack the troll"): its name, and whether there are many."""
    lower = text.casefold()
    rare, called = _rare_target(text)
    if rare and len(called) >= _on_the_list(lower)[1] + MONSTERS[rare].shy:
        monster = MONSTERS[rare]
        many = called == monster.plural.casefold() != monster.name.casefold() or (
            called.endswith("s") and re.fullmatch(monster.words, called[:-1]) is not None
        )
        single = called[:-1] if many and re.fullmatch(monster.words, called[:-1]) else called
        return (monster.name if called == monster.plural.casefold() else single.title()), many
    for _key, words in _TEMPLATE_WORDS:
        match = re.search(rf"\b(?:{words})\b", lower)
        if not match:
            continue
        word = match.group(0)
        plural = (
            word.endswith("s")
            and not word.endswith(("ss", "us"))
            and " of " not in word  # a swarm of insects is one foe
        )
        if plural:
            # wolves -> wolf, harpies -> harpy, liches -> lich, zombies -> zombie: keep a form
            # the list knows.
            forms = [word[:-3] + "f", word[:-3] + "y", word[:-1], word[:-2]]
            word = next((form for form in forms if re.fullmatch(rf"(?:{words})", form)), word[:-1])
        return word.title(), plural
    return "", False


def npc_attacks(narration: str, known_npcs: Sequence[str] = ()) -> bool:
    """Whether somebody in the scene strikes: not in what people say, not a thing they might do, and
    not one of the people here at another."""
    told = re.sub(r"[\"“][^\"“”]*[\"”]", ". ", narration)
    for sentence in re.split(r"(?<=[.!?;])\s+", told):
        for found in _NPC_ATTACK_RE.finditer(sentence):
            if _HOLDS_BACK_RE.search(sentence[: found.start()]):
                continue
            struck = sentence[found.end() : found.end() + 40]
            if _AT_THE_PARTY_RE.search(struck) or not _mentioned_npc(struck, known_npcs):
                return True
    return False


_THANKS = re.compile(
    r"\b(?:thank\w*|relie[fv]\w*|grateful\w*|gratitude|need (?:a hand|your help|help|somebody|someone)|please|help me|bless you|smiles? (?:at you|warmly)|welcome)\b", re.I,
)  # fmt: skip


def _is_thankful(npc: str, told: str) -> bool:
    """Whether the last scene has this one glad of the hero."""
    from dndllm26.game.jobs import is_called

    name = normalise_npc_identity(npc)
    return any(is_called(name, one) and _THANKS.search(one) for one in told.split("\n\n"))


def assess_combat(
    action: str,
    narration: str = "",
    *,
    model_enemy_keys: Sequence[str] = (),
    model_names: Sequence[str] = (),
    known_npcs: Sequence[str] = (),
    context_text: str = "",
) -> CombatAssessment:
    """Combine deterministic evidence with model hints; model output is never the sole gate."""
    from dndllm26.game.schemas import a_blow_at_somebody, throws_magic
    from dndllm26.game.text import harmless_strike

    committed = (
        (_means_to_fight(action) or a_blow_at_somebody(action, tuple(known_npcs)))
        and not bool(_PREPARATORY_ACTION_RE.search(action))
        and not harmless_strike(action)
    ) or throws_magic(action, tuple(known_npcs))
    npc_attack = npc_attacks(narration, known_npcs)
    if not committed and not npc_attack:
        return CombatAssessment(starts=False)

    duel = bool(_DUEL_RE.search(action))
    combined_text = f"{action}\n{narration}\n{context_text}"
    trigger_text = action if committed else narration
    role_target, plural_target = _explicit_target(trigger_text)
    # Resolve an explicit target before considering names from the surrounding scene.
    target = (
        _mentioned_npc(trigger_text, known_npcs)
        or (_called_by_name(action, f"{context_text}\n{narration}") if committed else "")
        or role_target
    )
    if target and target.casefold() in role_target.casefold():
        target = role_target  # "the winter wolf" is not the plain Wolf from an earlier fight
    if not target:
        # Nobody strikes whoever has just thanked them: a man with a scar stepped forward, and the sergeant who had asked for help was killed.
        strangers = [one for one in known_npcs if not _is_thankful(one, context_text)]
        target = _mentioned_npc(combined_text, strangers)
    cleaned_model_names = tuple(
        name for raw in model_names if (name := normalise_npc_identity(raw))
    )
    valid_model_keys = tuple(key for key in model_enemy_keys if key in ENEMIES)

    if duel:
        name = target or (cleaned_model_names[0] if cleaned_model_names else "Opponent")
        key = _enemy_template(name or combined_text)
        return CombatAssessment(
            starts=True,
            enemy_keys=(key,),
            display_names=(name,),
            trigger="player_commitment" if committed else "npc_attack",
            evidence="duel",
            duel=True,
        )

    if committed and not (target or valid_model_keys or _monster_target(combined_text)[0]
                          or _AT_THEM.search(action)):  # fmt: skip
        return CombatAssessment(starts=False)  # nobody named, nobody there: that's no fight
    named_monster = _monster_target(trigger_text)[0]
    if named_monster and len(valid_model_keys) == 1:
        # The foe the player names is the foe they fight. For ordinary people the referee may
        # know better (this guard is a veteran), unless it only shrugged and said "bandit".
        sure = _enemy_template(named_monster)
        if sure not in PLAIN_FOLK or valid_model_keys[0] == "bandit":
            valid_model_keys = (sure,) * (2 if plural_target else 1)
    if valid_model_keys:
        names = cleaned_model_names[: len(valid_model_keys)]
        if target and len(valid_model_keys) == 1:
            names = (target,)
        elif target and plural_target and not names:
            names = tuple(f"{target} {index}" for index in range(1, len(valid_model_keys) + 1))
        people = {normalise_npc_identity(raw).casefold() for raw in known_npcs}
        valid_model_keys = tuple(
            # The referee can only pick the closest from its list; the name says what it really is.
            _rarely_seen(names[at]) or key
            if at < len(names) and names[at].casefold() not in people
            else key
            for at, key in enumerate(valid_model_keys)
        )
        return CombatAssessment(
            starts=True,
            enemy_keys=valid_model_keys,
            display_names=names,
            trigger="player_commitment" if committed else "npc_attack",
            evidence="action" if committed else "narration",
        )

    name = target or "Opponent"
    key = _enemy_template(name or combined_text)
    count = 2 if plural_target else 1
    return CombatAssessment(
        starts=True,
        enemy_keys=(key,) * count,
        display_names=tuple(
            f"{name} {index}" if count > 1 else name for index in range(1, count + 1)
        ),
        trigger="player_commitment" if committed else "npc_attack",
        evidence="action" if committed else "narration",
    )


def _moved_on(session: Session, encounter: Encounter) -> bool:
    """Whether the hero has done something else since this fight."""
    return (
        session.exec(
            select(Turn.id).where(
                Turn.campaign_id == encounter.campaign_id,
                Turn.speaker == "Player",
                Turn.created_at > encounter.created_at,
            )
        ).first()
        is not None
    )


def encounter_detail(session: Session, campaign_id: int) -> dict[str, object] | None:
    encounter = session.exec(
        select(Encounter)
        .where(Encounter.campaign_id == campaign_id)
        .order_by(Encounter.created_at.desc(), Encounter.id.desc())
    ).first()
    if not encounter or encounter.id is None:
        return None
    if encounter.status == "active":
        refresh_hero_damage(session, encounter.id)
        settled: list[str] = []
        if _no_foes_standing(session, encounter):  # e.g. left open by older versions
            _finish_victory(session, encounter, settled)
            session.add(Turn(campaign_id=campaign_id, speaker="Roll", content=" ".join(settled)))
            _record_combat_events(session, campaign_id, encounter.id, settled)
            session.commit()
    recent_events: list[str] = []
    event_rows = session.exec(
        select(GameEvent)
        .where(GameEvent.campaign_id == campaign_id)
        .where(GameEvent.event_type == "combat_resolved")
        .where(GameEvent.created_at >= encounter.created_at)
        .order_by(GameEvent.created_at.desc(), GameEvent.id.desc())
        .limit(4)
    ).all()
    for row in reversed(event_rows):
        try:
            values = json.loads(row.payload_json).get("events", [])
        except (json.JSONDecodeError, AttributeError):
            values = []
        recent_events.extend(str(value)[:220] for value in values if str(value).strip())
    recent_events = recent_events[-6:]
    combatants = session.exec(
        select(Combatant)
        .where(Combatant.encounter_id == encounter.id)
        .order_by(Combatant.initiative.desc(), Combatant.id)
    ).all()
    current = combatants[encounter.turn_index % len(combatants)] if combatants else None
    protagonist = next(
        (
            item
            for item in combatants
            if item.character_id
            and (character := session.get(Character, item.character_id))
            and character.role == "protagonist"
        ),
        None,
    )
    legal_actions: list[dict[str, object]] = []
    if encounter.status == "active" and protagonist and current and protagonist.id == current.id:
        character = (
            session.get(Character, protagonist.character_id) if protagonist.character_id else None
        )
        if character:
            resources = normalise_resources(
                character.character_class, character.level, json.loads(character.resources_json)
            )
            action_ids = (
                ["death_save"]
                if protagonist.current_hp == 0
                else [
                    "weapon_attack",
                    "move_lane",
                    "dodge",
                    "shove",
                    "grapple",
                    "help",
                    "study",
                    "disengage",
                    "hide",
                    "improvise",
                    "demand_surrender",
                    "surrender",
                    *(["offhand_attack"] if offhand_weapon(character) else []),
                    *(["breath_weapon"] if breath_uses_left(character) > 0 else []),
                    "flee",
                    *CLASSES[character.character_class]["actions"],
                    *known_moves(character),
                    *(["drink_potion"] if potions_in_pack(character)[1] else []),
                    *(
                        action
                        for action, name in POTION_ACTIONS.items()
                        if action != "drink_potion" and potions_in_pack(character, kind=name)[1]
                    ),
                    *(action for action in FLASKS if flask_in_pack(character, action)[1]),
                ]
            )
            beast = form_of(protagonist)
            if beast:
                action_ids = [one for one in action_ids if one not in NEEDS_HANDS]
            if (
                lent(protagonist) and protagonist.current_hp > 0
            ):  # no weapon, no tricks of the trade
                action_ids = list(AS_A_BEAST)
            if protagonist.current_hp > 0 and not beast:
                action_ids += [
                    f"{SCROLL_PREFIX}{spell}"
                    for spell in scrolls_in_pack(character)
                    if can_read(character, spell)
                ]
                action_ids += [f"{WAND_PREFIX}{spell}" for spell in wands_in_pack(character)]
                action_ids += [f"{QUAFF_PREFIX}{slug(name)}" for name in elixirs_in_pack(character)]
                action_ids += feat_actions(character)
            bonus_spent = bool(_resources_of(protagonist).get("bonus_used"))
            to_hit, save_dc, casting_mod = spell_numbers(character)
            for action_id in dict.fromkeys(action_ids):
                if action_id in {"move_lane", "disengage"} and "restrained" in _conditions(
                    protagonist
                ):
                    continue
                if action_id == "disengage" and protagonist.lane != "front":
                    continue
                if action_id == "study" and not any(
                    item.side == "enemy"
                    and not item.defeated
                    and not _resources_of(item).get("studied")
                    and enemy_key(item) not in studied_keys(session, character.campaign_id)
                    for item in combatants
                ):
                    continue
                if (
                    action_id == "surrender" and not _all_people(combatants)
                    and not pit.bout_of(session, encounter)
                ):  # fmt: skip
                    continue
                if action_id == "grapple" and not any(
                    item.side == "enemy"
                    and not item.defeated
                    and "grappled" not in _conditions(item)
                    for item in combatants
                ):
                    continue
                if action_id == "demand_surrender" and not _can_demand(combatants):
                    continue
                if action_id == "help" and (
                    protagonist.lane != "front"
                    or not any(
                        item.side == "party"
                        and item.id != protagonist.id
                        and not item.defeated
                        and item.current_hp > 0
                        for item in combatants
                    )
                ):
                    continue
                if action_id == "hide" and (
                    not can_hide(character, protagonist, combatants)
                    or "hidden" in _conditions(protagonist)
                ):
                    continue
                if bonus_spent and quick(action_id, character):
                    if not (action_id == "step_of_the_wind" and _fleet(character, protagonist)):
                        continue
                if action_id in MOVES:
                    if offered(action_id, character, protagonist, combatants) and (
                        action_id not in SNEAK_ATTACKS
                        or any(
                            sneak_attack_ready(protagonist, item, combatants)
                            for item in combatants
                            if item.side == "enemy" and not item.defeated
                        )
                    ):
                        legal_actions.append(
                            _move_button(action_id, character, protagonist, combatants)
                        )
                    continue
                if action_id in {"shove", "grapple"} and protagonist.lane != "front":
                    continue
                if action_id in {"shove", "grapple"} and not any(
                    shove_dc(item) is not None
                    for item in combatants
                    if item.side == "enemy" and not item.defeated
                ):
                    continue
                if action_id == "cunning_poison" and not carries_poisoners_kit(character):
                    continue
                if action_id in SNEAK_ATTACKS and not any(
                    sneak_attack_ready(protagonist, item, combatants)
                    for item in combatants
                    if item.side == "enemy" and not item.defeated
                ):
                    continue
                zap = wand_action(action_id)
                if zap and _fitting_targets(zap, combatants) == []:
                    continue
                if zap and bonus_spent and quick(action_id, character):
                    continue
                if zap:
                    spark = castings(character)[zap]
                    magic = identify(spark.item)
                    many = magic is not None and len(magic.spells) + len(magic.pools) > 1
                    many = many or spark.stored
                    spell_def = COMBAT_ACTIONS[zap]
                    target_type = str(spell_def.get("target", "none"))
                    if zap == "guarding_stance" and "defending" in _conditions(protagonist):
                        spell_def = {**spell_def, "label": "Back to the Attack"}
                    legal_actions.append(
                        {
                            "id": action_id,
                            "label": spark.item.title()
                            .replace(" Of ", " of ")
                            .replace(" The ", " the ")
                            + (f": {spell_def['label']}" if many else ""),
                            "target_type": target_type,
                            "requires_target": target_type in {"enemy", "ally"},
                            "description": item_line(zap, spark)
                            + spell_line(zap, character.level, spark.extra, casting_mod),
                            "resource": spark.said,
                            **({"bonus": True} if quick(action_id, character) else {}),
                            **(
                                {"only_targets": fits}
                                if (fits := _fitting_targets(zap, combatants)) is not None
                                else {}
                            ),
                        }
                    )
                    continue
                if brew := elixir_action(action_id):
                    drink = identify(brew)
                    if bonus_spent or drink is None:
                        continue
                    count = elixirs_in_pack(character).get(brew, 0)
                    legal_actions.append(
                        {
                            "id": action_id,
                            "label": brew.capitalize()
                            if brew.startswith("oil") or brew == "antitoxin"
                            else f"Drink {brew.title().replace(' Of ', ' of ')}",
                            "target_type": "self",
                            "requires_target": False,
                            "description": f"{drink.note[0].upper()}{drink.note[1:]}"
                            " · Bonus action: you still get your action",
                            "resource": f"{count} in your pack",
                            "bonus": True,
                        }
                    )
                    continue
                read = scroll_action(action_id)
                if read and _fitting_targets(read, combatants) == []:
                    continue  # nobody here the scroll's spell can work on
                if read:
                    spell_def = COMBAT_ACTIONS[read]
                    target_type = str(spell_def.get("target", "none"))
                    legal_actions.append(
                        {
                            "id": action_id,
                            "label": f"Read Scroll of {spell_def['label']}",
                            "target_type": target_type,
                            "requires_target": target_type in {"enemy", "ally"},
                            "description": "Casts it once without a spell slot; the scroll "
                            "crumbles. " + spell_line(read, character.level, 0, casting_mod),
                            "resource": f"{scrolls_in_pack(character)[read][1]} in your pack",
                            **(
                                {"only_targets": fits}
                                if (fits := _fitting_targets(read, combatants)) is not None
                                else {}
                            ),
                        }
                    )
                    continue
                definition = COMBAT_ACTIONS[action_id]
                if int(definition.get("min_level", 1)) > character.level:
                    continue
                if (
                    definition.get("kind") == "heal"
                    and definition.get("target") == "self"
                    and protagonist.current_hp >= protagonist.max_hp
                ):
                    continue
                if (
                    definition.get("kind") == "condition"
                    and definition.get("target") == "self"
                    and str(definition.get("condition")) in _conditions(protagonist)
                    and action_id != "dodge"
                ):
                    continue  # already raging, shielded, in beast form...
                if action_id == "turn_undead" and not any(
                    item.side == "enemy" and not item.defeated and enemy_key(item) in UNDEAD
                    for item in combatants
                ):
                    continue
                only_targets = _fitting_targets(action_id, combatants)
                if action_id in SNEAK_ATTACKS:
                    only_targets = _openings(protagonist, combatants)
                only_targets = _within_reach(
                    action_id, definition, character, protagonist, combatants, only_targets
                )
                if only_targets == []:
                    continue  # nobody here it can work on (Hold Person against a troll)
                pool = str(definition.get("uses_pool") or action_id)
                if definition.get("uses") and resources.get("class_uses", {}).get(pool, 0) <= 0:
                    continue
                target_type = str(definition.get("target", "none"))
                resource_label = None
                if action_id == "divine_spark" and definition.get("uses"):
                    definition = {**definition, "effect": spark_dice(character)}
                    resource_label = (
                        f"{resources.get('class_uses', {}).get(pool, 0)} uses remaining"
                    )
                elif action_id == "breath_weapon":
                    left = breath_uses_left(character)
                    resource_label = f"{left} use{'s' if left != 1 else ''} left"
                    definition = {**definition, "damage": breath_dice(character.level)}
                elif action_id == "lay_on_hands":
                    resource_label = (
                        f"{resources.get('class_uses', {}).get(action_id, 0)} HP in the pool"
                    )
                elif definition.get("uses"):
                    resource_label = (
                        f"{resources.get('class_uses', {}).get(pool, 0)} uses remaining"
                    )
                elif definition.get("item"):
                    resource_label = f"{potions_in_pack(character, kind=POTION_ACTIONS[action_id])[1]} in your pack"
                elif action_id == "speedy_recovery":
                    definition = {**definition, "effect": hit_die_of(character)}
                    left = int(resources.get("hit_dice", character.level))
                    resource_label = f"{left} hit {'die' if left == 1 else 'dice'} left"
                elif action_id == "poison_blade":
                    resource_label = f"{poison_doses(character)} uses left today"
                elif action_id in FLASKS:
                    resource_label = f"{flask_in_pack(character, action_id)[1]} in your pack"
                    if action_id != "coat_with_poison":
                        dc = throw_dc(character, action_id)
                        definition = {
                            **definition,
                            "blurb": f"{definition['blurb']} (Dexterity save, DC {dc})",
                        }
                legal_actions.append(
                    {
                        "id": action_id,
                        "label": "Rage: Bear"
                        if action_id == "rage" and subclass_of(character.resources_json) == "bear"
                        else f"Wild Shape: {chosen_form(character).name}"
                        if action_id == "wild_shape"
                        else f"{beast.name}'s Attack"
                        if action_id == "weapon_attack" and beast
                        else definition["label"],
                        "target_type": target_type,
                        "requires_target": target_type in {"enemy", "ally"},
                        "description": _action_description(
                            {
                                "blurb": f"{chosen_form(character).text} · "
                                f"{vigor_of(character)} temporary HP"
                            }
                            if action_id == "wild_shape"
                            else {"blurb": beast.text}
                            if action_id == "weapon_attack" and beast
                            else {**definition, "damage": _weapon_formula(protagonist)}
                            if action_id in {"weapon_attack", "reckless_attack"}
                            else {
                                **definition,
                                "damage": f"{_weapon_formula(protagonist)} + "
                                f"{1 + (character.level - 1) // 2 - (action_id != 'sneak_attack')}d6 sneak",
                            }
                            if action_id in SNEAK_ATTACKS
                            else {
                                **definition,
                                "damage": flurry_formula(
                                    character.level, protagonist.dexterity_modifier
                                ),
                            }
                            if action_id == "flurry_of_blows"
                            else {**definition, "damage": offhand_formula(character)}
                            if action_id == "offhand_attack"
                            else {**definition, "damage": pole_formula(character)}
                            if action_id == "pole_strike"
                            else {
                                **definition,
                                "damage": attack_damage_formula(
                                    action_id, str(definition["damage"]), character.level
                                ),
                            }
                            if definition.get("damage")
                            else definition
                        )
                        + (
                            f" · {note}"
                            if action_id in {"weapon_attack", "reckless_attack"}
                            and "wild_shape" not in _conditions(protagonist)
                            and (note := mastery_note(character))
                            else ""
                        )
                        + (
                            " · Loading: one shot an action"
                            if action_id == "weapon_attack"
                            and not beast
                            and one_shot(character)
                            and extra_swings(
                                character.character_class,
                                character.level,
                                subclass_of(character.resources_json),
                            )
                            else ""
                        )
                        + (
                            " · Bonus action: you still get your action"
                            if quick(action_id, character)
                            else ""
                        ),
                        "resource": resource_label,
                        **({"group": "tactics"} if action_id in TACTICS else {}),
                        **_pairs(action_id, character),
                        **({"bonus": True} if quick(action_id, character) else {}),
                        **({"only_targets": only_targets} if only_targets else {}),
                        **_edges_for(action_id, definition, character, protagonist, combatants),
                    }
                )
            if shape := next((one for one in legal_actions if one["id"] == "wild_shape"), None):
                at = legal_actions.index(shape) + 1
                legal_actions[at:at] = _other_shapes(character, shape)
            if protagonist.current_hp > 0 and not beast:
                legal_actions.extend(venom_buttons(character, protagonist, bonus_spent=bonus_spent))
            if protagonist.current_hp > 0:
                spells = spell_options(character, protagonist, combatants, bonus_spent=bonus_spent)
                for option in spells:
                    definition = COMBAT_ACTIONS.get(str(option["id"]), {})
                    option.update(
                        _edges_for(
                            str(option["id"]), definition, character, protagonist, combatants
                        )
                    )
                legal_actions.extend(spells)
    summary = None
    log: list[str] = []
    for row in session.exec(
        select(GameEvent)
        .where(GameEvent.campaign_id == campaign_id)
        .where(GameEvent.event_type == "combat_resolved")
        .where(GameEvent.created_at >= encounter.created_at)
        .order_by(GameEvent.created_at, GameEvent.id)
    ).all():
        try:
            payload = json.loads(row.payload_json)
        except json.JSONDecodeError:
            continue
        if payload.get("encounter_id") == encounter.id:
            log.extend(str(value) for value in payload.get("events", []))
    if encounter.status != "active":
        summary = summarise_fight(
            log,
            party=[item.name for item in combatants if item.side == "party"],
            rounds=max(1, encounter.round_number),
        )
    party_levels = [
        character.level
        for item in combatants
        if item.side == "party"
        and item.character_id
        and (character := session.get(Character, item.character_id))
    ]
    danger = fight_danger(
        [enemy_key(item) for item in combatants if item.side == "enemy"], party_levels or [1]
    )
    return {
        "log": [line[:220] for line in log[-300:]],
        "take_alive": alive_wanted(session, campaign_id),
        "bout": pit.card(session, encounter),
        "by_hand": by_hand.view(session, encounter, combatants),
        "moved_on": encounter.status != "active" and _moved_on(session, encounter),
        "danger": danger,
        "summary": summary,
        "id": encounter.id,
        "name": encounter.name,
        "status": encounter.status,
        "round_number": encounter.round_number,
        "current_combatant_id": current.id if current else None,
        "protagonist_combatant_id": protagonist.id if protagonist else None,
        "legal_actions": legal_actions,
        "recent_events": recent_events,
        "combatants": [
            {
                "id": item.id,
                "character_id": item.character_id,
                "name": item.name,
                "side": item.side,
                "lane": item.lane,
                "initiative": item.initiative,
                "max_hp": item.max_hp,
                "current_hp": item.current_hp,
                "armor_class": _effective_defense(item),
                "conditions": json.loads(item.conditions_json),
                "death_successes": item.death_successes,
                "death_failures": item.death_failures,
                "defeated": item.defeated,
                "fate": fate_of(item) if item.side == "enemy" else "",
                "concentrating": (_resources_of(item).get("concentrating") or {}).get("label"),
                "kind": enemy_key(item)
                if item.side == "enemy"
                else _resources_of(item).get("creature"),
            }
            for item in combatants
        ],
    }


def active_encounter(session: Session, campaign_id: int) -> Encounter | None:
    return session.exec(
        select(Encounter)
        .where(Encounter.campaign_id == campaign_id)
        .where(Encounter.status == "active")
    ).first()


def start_encounter(
    session: Session,
    campaign_id: int,
    enemy_keys: Sequence[str],
    display_names: Sequence[str] = (),
    opening_events: list[str] | None = None,
    *,
    picked: bool = False,
) -> Encounter:
    """Begin a fight. `picked`: the player chose it, so the foe is exactly what it is, however
    far beyond them (in the true style)."""
    playable_campaign(session, campaign_id)
    active = active_encounter(session, campaign_id)
    if active:
        raise ConflictError("An encounter is already active.")
    from dndllm26.game.jobs import foe_names, foes_of_the_job

    from dndllm26.game.lairs import grown
    from dndllm26.game.in_the_dark import who_it_is
    from dndllm26.game.what_waits import whole_muster

    if there := delves.dwellers(session, campaign_id):
        enemy_keys, display_names = there  # whoever lives in this room, and nobody else
    elif prey := hunts.quarry(session, campaign_id):
        enemy_keys, display_names = prey
    else:
        enemy_keys, display_names = who_it_is(session, campaign_id, enemy_keys, display_names)
        enemy_keys = foes_of_the_job(session, campaign_id, enemy_keys, display_names)
        enemy_keys, display_names = whole_muster(session, campaign_id, enemy_keys, display_names)
        enemy_keys = grown(session, campaign_id, enemy_keys, display_names)
        display_names = foe_names(session, campaign_id, enemy_keys, display_names)
        enemy_keys, display_names, themselves = nemesis.musters(
            session, campaign_id, enemy_keys, display_names
        )
        picked = picked or themselves
    keys = balanced_enemy_keys(session, campaign_id, enemy_keys, picked=picked)
    stand_in_for = (
        next((key for key in enemy_keys if key in ENEMIES), "")
        if len(keys) == 1 and keys[0] not in enemy_keys
        else ""
    )
    selected_names: list[str] = []
    unused = list(enumerate(enemy_keys))
    for key in keys:
        match = next(
            ((position, index) for position, (index, value) in enumerate(unused) if value == key),
            None,
        )
        if match is None:
            selected_names.append("")
            continue
        position, original_index = match
        unused.pop(position)
        selected_names.append(
            display_names[original_index].strip() if original_index < len(display_names) else ""
        )
    named = [name for name in selected_names if name]
    if stand_in_for and not named:
        given = next((name.strip() for name in display_names if name.strip()), "")
        named = selected_names = [given or str(ENEMIES[stand_in_for]["name"])]
    encounter_name = (
        f"Conflict with {named[0]}"
        if len(keys) == 1 and named
        else f"Battle with {_group_name(keys)}"
    )
    encounter = Encounter(campaign_id=campaign_id, name=encounter_name)
    session.add(encounter)
    session.flush()
    if encounter.id is None:
        raise RuntimeError("Encounter id was not generated")
    in_the_pit = pit.called(session, campaign_id)
    pit.bell(session, encounter)
    delves.fight_begins(session, campaign_id, encounter.id, theirs=bool(there))
    rng = FIGHT_DICE or SystemRandom()
    characters = session.exec(
        select(Character)
        .where(Character.campaign_id == campaign_id)
        .order_by(Character.role.desc())
    ).all()
    if not any(character.role == "protagonist" for character in characters):
        raise ValidationError("A protagonist is required before starting an encounter.")
    assign_companion_styles(session, campaign_id)
    if assign_companion_subclasses(session, campaign_id):
        session.flush()
    aura = aura_bonus(characters)
    from dndllm26.game.armor import armor_class_for

    dark = _dark_and_unlit(session, campaign_id, characters)
    for character in characters:
        character.armor_class = armor_class_for(character)
        session.add(character)
        primary = attack_ability(character.character_class)
        magic = worn_bonuses(character)
        path = subclass_of(character.resources_json)
        fight_resources = json.loads(character.resources_json or "{}")
        fight_resources["dex_save"] = dex_save_profile(character, aura=aura)
        fight_resources["gear"] = gear_flags(character)
        fight_resources.update(starting_sheet(character, characters, dark=dark))
        if fight_resources["gear"].pop("charges", False):
            fight_resources[CHARGING] = True
        session.add(
            Combatant(
                encounter_id=encounter.id,
                character_id=character.id,
                name=character.name,
                side="party",
                lane="front"
                if character.character_class
                in {"Fighter", "Rogue", "Ranger", "Barbarian", "Paladin", "Monk"}
                and not is_ranged(character)
                else "back",
                initiative=hero_initiative(
                    character, rng, warned=any(wears(one, "warns") for one in characters)
                ),
                max_hp=character.max_hp,
                current_hp=character.current_hp,
                armor_class=character.armor_class + magic["armor"] + style_armor_bonus(character),
                dexterity_modifier=score_modifier(character, "dexterity"),
                attack_bonus=hero_fight_attack(character),
                damage_formula=hero_fight_damage(character),
                save_dc=spell_numbers(character)[1]
                if magic_of(character) in SPELL_ABILITY
                else 8 + proficiency_bonus(character.level) + score_modifier(character, primary),
                conditions_json=json.dumps(
                    list(
                        dict.fromkeys(
                            [
                                *json.loads(character.conditions_json or "[]"),
                                *fight_conditions(character),
                                *(["unseen"] if dark and path == "gloom_stalker" else []),
                            ]
                        )
                    )
                ),
                resources_json=json.dumps(fight_resources),
            )
        )
    session.flush()
    for item in _combatants(session, encounter.id):
        master = session.get(Character, item.character_id) if item.character_id else None
        if master is not None:
            bring_beast(session, encounter, master, item)
    bring_servants(session, campaign_id, encounter, _combatants(session, encounter.id))
    off_guard = not in_the_pit and (
        _party_snuck_up(session, campaign_id) or hunts.lain_in_wait(session, campaign_id)
    )
    if off_guard:
        session.flush()
        for item in _combatants(session, encounter.id):
            # 2024 rules: whoever sneaked up starts the fight unseen.
            if item.side == "party" and "hidden" not in _conditions(item):
                item.conditions_json = json.dumps([*_conditions(item), "hidden"])
                session.add(item)
    _mark_darkness(session, campaign_id, encounter)
    place = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first()
    where = (
        "a cave" if delves.inside(session, campaign_id) else place.current_location if place else ""
    )
    sky = weather_effects(sky_now(session, campaign_id), where)
    for item in _combatants(session, encounter.id):
        rider = session.get(Character, item.character_id) if item.character_id else None
        if rider is not None and in_the_saddle(rider, where):
            note(item, mounted=True)
            session.add(item)
    if sky & {"storm", "wind"}:
        for item in _combatants(session, encounter.id):
            if item.side == "party":
                charged = _resources_of(item)
                charged.update(
                    {
                        key: True
                        for key, felt in (("storm", "storm"), ("windy", "wind"))
                        if felt in sky
                    }
                )
                item.resources_json = json.dumps(charged)
                session.add(item)
    for index, key in enumerate(keys, start=1):
        enemy = ENEMIES[key]
        session.add(
            Combatant(
                encounter_id=encounter.id,
                name=selected_names[index - 1]
                or (
                    f"{enemy['name']} {keys[:index].count(key)}"
                    if keys.count(key) > 1
                    else enemy["name"]
                ),
                side="enemy",
                lane=enemy["lane"],
                initiative=foe_initiative(rng, surprised=off_guard and key != "ettin"),
                max_hp=enemy["hp"],
                current_hp=enemy["hp"],
                armor_class=enemy["ac"],
                dexterity_modifier=2,
                attack_bonus=enemy["attack"],
                damage_formula=enemy["damage"],
                resources_json=json.dumps(
                    {
                        "enemy_key": key,
                        **({"fogbound": True} if "fog" in sky else {}),
                        **({"windy": True} if "wind" in sky else {}),
                    }
                ),
                conditions_json=json.dumps(["surprised"] if off_guard and key != "ettin" else []),
            )
        )
    session.flush()
    if told := dive(session, encounter, _combatants(session, encounter.id)):
        _record_combat_events(session, campaign_id, encounter.id, told)
    if ready := nemesis.takes_the_field(session, encounter, _combatants(session, encounter.id)):
        session.add(Turn(campaign_id=campaign_id, speaker="System", content=" ".join(ready)))
        _record_combat_events(session, campaign_id, encounter.id, ready)
        if opening_events is not None:
            opening_events.extend(ready)
    if ready := hunts.takes_the_field(session, encounter, _combatants(session, encounter.id)):
        session.add(Turn(campaign_id=campaign_id, speaker="System", content=" ".join(ready)))
        _record_combat_events(session, campaign_id, encounter.id, ready)
    word = _measure(session, campaign_id, keys, stand_in_for, named, picked=picked)
    if word and not in_the_pit:  # the odds were on the board
        session.add(Turn(campaign_id=campaign_id, speaker="System", content=word))
        if opening_events is not None:
            opening_events.append(word)
    if not off_guard:
        ambush = _ambush(session, campaign_id, encounter, rng)
        if ambush:
            session.add(Turn(campaign_id=campaign_id, speaker="System", content=ambush))
        if ambush and opening_events is not None:
            opening_events.append(ambush)
    _set_the_pace(session, encounter, opening_events)
    held = into_the_fight(session, campaign_id, _combatants(session, encounter.id))
    fighters = _combatants(session, encounter.id)
    held += fights_as(fighters, partial(session.get, Character))
    session.add_all(fighters)
    if held and opening_events is not None:
        opening_events.extend(held)
    encounter.turn_index = 0
    session.add(encounter)
    resolved_opening = run_opening_turns(session, encounter)
    if opening_events is not None:
        opening_events.extend(resolved_opening)
    return encounter


def _set_the_pace(
    session: Session, encounter: Encounter, opening_events: list[str] | None
) -> None:  # fmt: skip
    """What comes back as initiative is rolled, and a dancing bard's Tandem Footwork."""
    everyone, told = _combatants(session, encounter.id), []
    scene = Scene(session, encounter, everyone, told, roll_formula)
    rouse(scene)
    swap_places(everyone, _sheet_of(session), told)
    lift = tandem(scene)
    for item in everyone:
        if item.side == "party":
            item.initiative += lift
        session.add(item)
    if not told:
        return
    session.add(Turn(campaign_id=encounter.campaign_id, speaker="System", content=" ".join(told)))
    if opening_events is not None:
        opening_events.extend(told)


def _ambushed(session: Session, campaign_id: int) -> bool:
    """Trouble on the road just now: the newest encounter check found trouble, with at most the
    travelling move since."""
    from dndllm26.game.road import NOTE_PREFIX

    rows = session.exec(
        select(Turn.speaker, Turn.content)
        .where(Turn.campaign_id == campaign_id)
        .order_by(col(Turn.id).desc())
        .limit(6)
    ).all()
    moves = 0
    for speaker, content in rows:
        if speaker == "System" and content.startswith(("Ambush!", "The foes try an ambush")):
            return False  # this trouble has already sprung
        if speaker == "System" and content.startswith(NOTE_PREFIX):
            return "Trouble finds" in content and moves <= 1
        moves += speaker == "Player"
    return False


def _ambush(session: Session, campaign_id: int, encounter: Encounter, rng: RandomSource) -> str:
    """The foes' Stealth against each hero's passive Perception (2024 rules). Heroes who miss
    them roll initiative again and keep the lower."""
    if not _ambushed(session, campaign_id):
        return ""
    from dndllm26.game.skills import skill_bonus

    stealth = rng.randint(1, 20) + 2
    caught = []
    for item in _combatants(session, encounter.id):
        character = session.get(Character, item.character_id) if item.character_id else None
        if item.side != "party" or character is None:
            continue
        if stealth > 10 + skill_bonus(character, "Perception"):
            item.initiative = min(item.initiative, hero_initiative(character, rng))
            session.add(item)
            caught.append(item.name)
    if caught:
        who = ", ".join(caught)
        return (
            f"Ambush! The foes' Stealth {stealth} beats {who}'s passive Perception: "
            f"{who} {'is surprised and rolls' if len(caught) == 1 else 'are surprised and roll'} "
            "initiative with disadvantage."
        )
    return f"The foes try an ambush (Stealth {stealth}), but the party spots them in time."


FIGHT_DICE: RandomSource | None = None  # tests swap in fixed dice


def foe_initiative(rng: RandomSource, *, surprised: bool) -> int:
    """A foe's initiative (d20 + 2); a surprised foe rolls with disadvantage (2024 rules)."""
    roll = rng.randint(1, 20)
    if surprised:
        roll = min(roll, rng.randint(1, 20))
    return roll + 2


def _measure(
    session: Session,
    campaign_id: int,
    keys: Sequence[str],
    stand_in_for: str,
    named: Sequence[str],
    *,
    picked: bool,
) -> str:
    """What the table should know about a fight that is out of scale."""
    if stand_in_for:
        weaker = str(ENEMIES[keys[0]]["name"])
        article = "an" if weaker[0] in "AEIOU" else "a"
        return f"{named[0]} is a lesser one of its kind: no stronger than {article} {weaker}."
    levels = [
        character.level
        for character in session.exec(
            select(Character).where(Character.campaign_id == campaign_id)
        ).all()
    ]
    if picked and sum(ENEMY_COSTS.get(key, 1) for key in keys) >= 2 * max(1, sum(levels)) + 1:
        return "This foe is far beyond you. Flee, bargain or fight, but it won't hold back."
    return ""


def run_opening_turns(session: Session, encounter: Encounter) -> list[str]:
    """Whoever beat the hero's initiative takes a whole turn first: every attack, breath and
    spell they have, as in the book."""
    session.flush()
    hero = _protagonist_of(session, encounter)
    if hero is None:
        return []
    events: list[str] = []
    _run_automatic_turns(session, encounter, events, opening=True)
    for item in _combatants(session, encounter.id):
        character = session.get(Character, item.character_id) if item.character_id else None
        if character:
            character.current_hp = item.current_hp
            character.conditions_json = item.conditions_json
            character.resources_json = item.resources_json
            session.add(character)
    if events:
        session.add(
            Turn(campaign_id=encounter.campaign_id, speaker="Roll", content=" ".join(events))
        )
        _record_combat_events(session, encounter.campaign_id, encounter.id, events)
    return events


def _protagonist_of(session: Session, encounter: Encounter) -> Combatant | None:
    for item in _combatants(session, encounter.id):
        character = session.get(Character, item.character_id) if item.character_id else None
        if character and character.role == "protagonist":
            return item
    return None


_HIT_LINE = re.compile(
    r"^(?P<who>.+?)(?:'s [A-Z].+?)? "
    r"(?:hits? |(?:swings|strikes|turns|makes|follows) [^.]*?\([A-Z][^)]*\) and hits |uses |casts )"
    r"(?P<rest>.+?) damage"
)
_DEALT = re.compile(r"\bfor (\d+)")
_FOUND_LINE = re.compile(r"find (?P<items>.+?)\.?$")


def summarise_fight(events: Sequence[str], *, party: Sequence[str], rounds: int) -> dict:
    """Rounds, damage each party member dealt, critical hits and loot, from the fight log."""
    dealt: dict[str, int] = {}
    crits = 0
    found: list[str] = []
    members = set(party)
    for line in events:
        text = str(line).strip()
        if text == "Critical hit!":
            crits += 1
            continue
        if text.startswith("You search the fallen"):
            match = _FOUND_LINE.search(text)
            if match:
                found.extend(
                    item.strip() for item in match.group("items").split(",") if item.strip()
                )
            continue
        match = _HIT_LINE.match(text)
        if match and match.group("who") in members:
            amount = sum(int(number) for number in _DEALT.findall(match.group("rest")))
            dealt[match.group("who")] = dealt.get(match.group("who"), 0) + amount
    return {
        "rounds": rounds,
        "damage": [
            {"name": name, "dealt": total}
            for name, total in sorted(dealt.items(), key=lambda item: -item[1])
        ],
        "crits": crits,
        "found": found,
    }


def _record_combat_events(
    session: Session, campaign_id: int, encounter_id: int | None, events: Sequence[str]
) -> None:
    if not events:
        return
    session.add(
        GameEvent(
            campaign_id=campaign_id,
            event_type="combat_resolved",
            payload_json=json.dumps(
                {"encounter_id": encounter_id, "events": list(events)}, ensure_ascii=False
            ),
        )
    )


def prepare_combat_action(
    session: Session,
    *,
    campaign_id: int,
    encounter_id: int,
    idempotency_key: str,
    action_id: str,
    target_id: int | None,
    destination_lane: str | None,
    slot_level: int | None = None,
    also: str | None = None,
    stunt: Stunt | None = None,
    words: str = "",
) -> tuple[PendingRoll, bool]:
    playable_campaign(session, campaign_id)
    canonical_payload = json.dumps(
        {
            "action_id": action_id,
            **({"also": also} if also else {}),
            **({"words": words} if words else {}),
            **({"slot_level": slot_level} if slot_level else {}),
            "destination_lane": destination_lane,
            "encounter_id": encounter_id,
            "target_id": target_id,
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    existing = session.exec(
        select(ActionRequest)
        .where(ActionRequest.campaign_id == campaign_id)
        .where(ActionRequest.idempotency_key == idempotency_key)
        .where(ActionRequest.operation == "combat_action")
    ).first()
    if existing:
        if existing.request_payload_json != canonical_payload:
            raise ConflictError(
                "The idempotency key was already used for a different combat action."
            )
        if existing.pending_roll_id:
            pending = session.get(PendingRoll, existing.pending_roll_id)
            if pending:
                return pending, True
    detail = encounter_detail(session, campaign_id)
    if not detail or detail["id"] != encounter_id or detail["status"] != "active":
        raise NotFoundError("Active encounter not found.")
    protagonist_id = detail["protagonist_combatant_id"]
    if protagonist_id != detail["current_combatant_id"]:
        raise ConflictError("It is not the protagonist's turn.")
    legal = {str(item["id"]) for item in detail["legal_actions"]}
    if stunt is not None and stunt.does in {"attack", "run"}:
        # "I stab it" is a blow, whatever box it was typed in.
        action_id = "weapon_attack" if stunt.does == "attack" else "flee"
        if action_id == "weapon_attack" and "shape_strike" in legal:
            action_id = "shape_strike"
        target_id, stunt = stunt.target_id if stunt.does == "attack" else None, None
    if stunt is not None and (dose := dose_named(stunt.words, legal)):
        action_id, target_id = dose, target_id or stunt.target_id  # "I blow malice in his face"
        stunt = None
    if action_id not in legal or (action_id == IMPROVISE and stunt is None):
        raise ValidationError("That action is not currently available.")
    actor = session.get(Combatant, protagonist_id)
    if not actor or not actor.character_id:
        raise ConflictError("The protagonist combatant is unavailable.")
    character = session.get(Character, actor.character_id)
    if not character:
        raise ConflictError("The protagonist character is unavailable.")
    if also and also not in cunning_pairs(
        action_id, character, subclass_of(character.resources_json)
    ):
        raise ValidationError("Those two don't go together.")
    scroll_spell = scroll_action(action_id)
    if scroll_spell:
        scroll_entry = scrolls_in_pack(character).get(scroll_spell)
        if not scroll_entry:
            raise ValidationError("That scroll is no longer in your pack.")
        character.inventory_json = json.dumps(
            apply_inventory_changes(
                json.loads(character.inventory_json or "[]"), [], [scroll_entry[0]]
            )
        )
        action_id = scroll_spell
    wand_spell = wand_action(action_id)
    from_item: dict[str, object] = {}
    if action_id.startswith(SHAPE_PREFIX):
        from_item = {"shape": action_id.removeprefix(SHAPE_PREFIX)}
        action_id = "wild_shape"
    if action_id.startswith(INTO):
        action_id, _, shape = action_id.removeprefix(INTO).partition(":")
        from_item = {"shape": shape}
    if wand_spell:
        spark = castings(character).get(wand_spell)
        if not spark:
            raise ValidationError("There aren't enough charges left for that.")
        from_item = {"item": spark.item}
        if spark.dc:
            from_item["item_dc"] = spark.dc
        if spark.attack is not None:
            from_item["item_attack"] = spark.attack
        if wand_spell in {"quick_slash", "dancing_blade"}:
            from_item["item_attack"] = actor.attack_bonus
            from_item["item_dice"] = actor.damage_formula
        if spark.extra:
            from_item["upcast"] = spark.extra
        if spark.quick or is_bonus(wand_spell):
            from_item["item_quick"] = True
        if smite_of(wand_spell):  # a miss costs nothing: remember what to give back
            from_item["refund"] = [spark.item, spark.pool, spark.cost]
        if spent_line := spend_item(character, wand_spell, spark):
            from_item["item_line"] = spent_line
        session.add(character)
        action_id = wand_spell
        scroll_spell = wand_spell  # fired from an item: no slot, no bonus-action rules
    if venom := venom_action(action_id):
        from_item = {"venom": venom.name}
        character.inventory_json = json.dumps(
            apply_inventory_changes(json.loads(character.inventory_json or "[]"), [], [venom.name])
        )
        session.add(character)
        action_id = "venom_blade" if venom.how == "injury" else "venom_powder"
    elixir = elixir_action(action_id)
    if elixir:
        from_item = {"elixir": elixir}
        character.inventory_json = json.dumps(
            apply_inventory_changes(json.loads(character.inventory_json or "[]"), [], [elixir])
        )
        session.add(character)
        action_id = "quaff"
    if action_id in FLASKS:
        flask, count = flask_in_pack(character, action_id)
        if not count:
            raise ValidationError("There are none of those left in your pack.")
        from_item = {"item_dc": throw_dc(character, action_id)}
        character.inventory_json = json.dumps(
            apply_inventory_changes(json.loads(character.inventory_json or "[]"), [], [flask])
        )
        session.add(character)
    if action_id == "weapon_attack" and "sneak_attack" in legal and target_id:
        struck = session.get(Combatant, target_id)
        if (
            struck
            and struck.encounter_id == encounter_id
            and struck.side == "enemy"
            and not struck.defeated
            and sneak_attack_ready(actor, struck, _combatants(session, encounter_id))
        ):
            action_id = "sneak_attack"  # the extra dice cost nothing, so nobody has to ask for them
    definition = COMBAT_ACTIONS[action_id]
    if action_id == "divine_spark":
        definition = {**definition, "effect": spark_dice(character)}
    if action_id == "breath_weapon":
        if breath_uses_left(character) <= 0:
            raise ValidationError("Your breath is spent until a long rest.")
        definition = {**definition, "damage": breath_dice(character.level)}
        from_item["item_dc"] = (
            8 + proficiency_bonus(character.level) + score_modifier(character, "constitution")
        )
        spent = json.loads(character.resources_json or "{}")
        spent[BREATH_FLAG] = int(spent.get(BREATH_FLAG, 0)) + 1
        character.resources_json = json.dumps(spent)
    target = session.get(Combatant, target_id) if target_id else None
    if action_id in {"shove", "grapple"} and actor.lane != "front":
        raise ConflictError("You need to be in the front line to lay hands on a foe.")
    if action_id == "hide" and not can_hide(character, actor, _combatants(session, encounter_id)):
        raise ConflictError("There's nowhere to hide in the thick of the front line.")
    if action_id == "disengage":
        if actor.lane != "front":
            raise ConflictError("Disengage is for backing out of the front line.")
        destination_lane = "back"
    if action_id in {"move_lane", "disengage", "step_of_the_wind"}:
        if "restrained" in _conditions(actor):
            raise ConflictError("A restrained combatant cannot change lanes.")
        if destination_lane not in {"front", "back"}:
            raise ValidationError("Choose the front or back lane.")
    target_type = definition.get("target")
    if target_type == "self":
        target = actor
    elif target_type == "party":
        target = None
    elif target_type == "ally":
        if not target or target.encounter_id != encounter_id or target.side != "party":
            target = actor
    if target_type == "enemy":
        if (
            not target
            or target.encounter_id != encounter_id
            or target.side != "enemy"
            or target.defeated
        ):
            raise ValidationError("Choose a valid enemy target.")
        check_target(action_id, target)
        if action_id == "shove" and shove_dc(target) is None:
            raise ValidationError(f"{target.name} is far too big to shove.")
        if action_id == "study" and _resources_of(target).get("studied"):
            raise ValidationError(f"You already know what {target.name} is.")
        if action_id == "grapple" and shove_dc(target) is None:
            raise ValidationError(f"{target.name} is far too big to grab hold of.")
        if action_id == "grapple" and "grappled" in _conditions(target):
            raise ValidationError(f"{target.name} is already held.")
        if action_id == "cunning_poison" and not carries_poisoners_kit(
            session.get(Character, actor.character_id) if actor.character_id else None
        ):
            raise ValidationError("You need a poisoner's kit for that.")
        if action_id in SNEAK_ATTACKS and not sneak_attack_ready(
            actor, target, _combatants(session, encounter_id)
        ):
            raise ValidationError(
                "No opening for a Sneak Attack on that foe: you need advantage or an ally beside it."
            )
        if action_id in MOVES and target.id not in (
            fitting(action_id, actor, _combatants(session, encounter_id)) or [target.id]
        ):
            raise ValidationError(f"{MOVES[action_id].label} doesn't work on {target.name}.")
        if (
            actor.lane == "front"
            and target.lane == "back"
            and not reaches_back(actor, character, action_id)
        ):
            enemy_front = any(
                item["side"] == "enemy" and item["lane"] == "front" and not item["defeated"]
                for item in detail["combatants"]
            )
            if enemy_front and definition.get("range") != "any":
                raise ValidationError("A front-lane enemy blocks that melee target.")
    if levels := levels_for(action_id, character, actor):
        slot_level = slot_level or levels[0]
        if slot_level not in levels:
            raise ValidationError("There is no slot of that level to trade.")
    resources = normalise_resources(
        character.character_class, character.level, json.loads(character.resources_json)
    )
    upcast = 0
    paid = action_id in SPELLS and not scroll_spell and SPELLS[action_id].level > 0
    free = paid and not slot_level and free_casting(character, actor, action_id)
    if free:
        paid = False
        from_item["free"] = free[0] or True
        if free[0]:
            spend(resources, character, free[0], free[1])
    if paid:
        upcast = pay(character, resources, action_id, slot_level)
        slot = SPELLS[action_id].level + upcast
        if parent_spell(action_id) not in arcana(character) and recalls(
            character, slot, roll_formula
        ):
            resources["spell_slots"][str(slot)] = (
                int(resources["spell_slots"].get(str(slot), 0)) + 1
            )
            from_item["recalled"] = slot
    if action_id == "speedy_recovery":
        definition = {**definition, "effect": hit_die_of(character)}
        resources["hit_dice"] = int(resources.get("hit_dice", character.level)) - 1
    if action_id == "poison_blade":
        resources[POISON_USES] = int(resources.get(POISON_USES, 0)) + 1
    if action_id == "ultimate_mercy" and target is not None and target.current_hp > 0:
        raise ValidationError("That is for a friend who has fallen.")
    if definition.get("uses"):
        pool = str(definition.get("uses_pool") or action_id)
        remaining = resources.get("class_uses", {}).get(pool, 0)
        if remaining <= 0:
            raise ValidationError("That class feature has no uses remaining.")
        if action_id != "lay_on_hands":  # a pool: what is spent depends on the healing given
            resources["class_uses"][pool] = remaining - 1
    if definition.get("item"):
        name, count = potions_in_pack(character, kind=POTION_ACTIONS[action_id])
        if not count:
            raise ValidationError("There is no healing potion in your pack.")
        character.inventory_json = json.dumps(
            apply_inventory_changes(json.loads(character.inventory_json or "[]"), [], [name])
        )
    # Things that only last the fight live on the fighter: keep them.
    resources.update(
        {flag: value for flag, value in _resources_of(actor).items() if flag in CARRIED_IN_FIGHT}
    )
    if paid and parent_spell(action_id) not in arcana(character):
        resources[SLOT_SPENT] = True
    if smite_of(action_id) and SPELLS[action_id].level and (
        not SPELLS[action_id].power or SPELLS[action_id].bonus
    ):  # fmt: skip
        resources["bonus_used"] = True
    if smite_of(action_id):  # a miss gives the slot back anyway
        from_item.pop("recalled", None)
    if paid and action_id in MATERIALS:
        use_up([character], action_id, SPELLS[action_id].name)
    character.resources_json = json.dumps(resources)
    actor.resources_json = character.resources_json
    session.add(character)
    session.add(actor)
    request = ActionRequest(
        campaign_id=campaign_id,
        idempotency_key=idempotency_key,
        operation="combat_action",
        status="processing",
        action_text=action_id,
        request_payload_json=canonical_payload,
    )
    session.add(request)
    session.flush()
    context = {
        "encounter_id": encounter_id,
        "actor_id": actor.id,
        "target_id": target.id if target else None,
        "action_id": action_id,
        "destination_lane": destination_lane,
        "applied": False,
    }
    context.update(from_item)
    if also:
        context["also"] = also
    if stunt is not None:
        context["stunt"] = stunt.as_context()
        helped, hindered = stunt_edges(session, encounter_id, stunt)
        shaken = [one.title() for one in ("poisoned", "frightened") if one in _conditions(actor)]
        context["helped_by"], context["hindered_by"] = (
            helped, ", ".join([*([hindered] if hindered else []), *shaken])
        )  # fmt: skip
    if action_id in MOVES and slot_level:
        context["slot_level"] = slot_level
    if "quickened" in _conditions(actor) and action_id in SPELLS:
        context["quickened"] = True
    if scroll_spell:
        context["wand" if wand_spell else "scroll"] = True
    if upcast > 0:
        context["upcast"] = upcast
    if action_id in WEAPON_ATTACKS and target:
        foes = [one for one in _combatants(session, encounter_id)
                if one.side == "enemy" and not one.defeated]  # fmt: skip
        if oath := swears(character, actor, target, foes):
            context["item_line"] = oath
            character.resources_json = actor.resources_json
            session.add_all([actor, character, target])
    if definition.get("kind") == "attack" and target:
        good, bad = attack_edges(
            action_id, definition, character, actor, target, _combatants(session, encounter_id)
        )
        if "poised" in _conditions(actor):
            _remove_condition(actor, "poised")
            character.resources_json = actor.resources_json
            session.add_all([actor, character])
        if good:
            context["helped_by"] = ", ".join(good)
        if bad:
            context["hindered_by"] = ", ".join(bad)
        if "blessed" in _conditions(actor):
            context["bonus_dice"] = {"Bless": BLESS_DIE}
        if "inspired" in _conditions(actor):
            context["inspiration_die"] = _resources_of(actor).get("inspiration_die", "1d6")
        if "distracted" in _conditions(target):
            _remove_condition(target, "distracted")
            session.add(target)
        _remove_condition(actor, "sapped")
    elif definition.get("kind") in {"shove", "grapple", "hide", "study", "intimidate", "check"}:
        shaken = [
            label
            for state, label in (("poisoned", "Poisoned"), ("frightened", "Frightened"))
            if state in _conditions(actor)
        ]
        if shaken:
            context["hindered_by"] = ", ".join(shaken)
        if definition["kind"] in {"shove", "grapple"} and subclass_of(actor.resources_json) in {
            "champion", "glory",
        }:  # fmt: skip
            context["helped_by"] = "Remarkable Athlete"
        elif definition["kind"] in {"shove", "grapple"} and "raging" in _conditions(actor):
            context["helped_by"] = "Rage"
        elif definition["kind"] in {"shove", "grapple"} and "large_form" in _conditions(actor):
            context["helped_by"] = "Large Form"
    if action_id in VEX_ATTACKS and "vexing" in _conditions(actor):
        _remove_condition(actor, "vexing")
        session.add(actor)
    elif action_id in VEX_ATTACKS and "steady" in _conditions(actor):
        _remove_condition(actor, "steady")
        session.add(actor)
    if action_id == "death_save" and "hopeful" in _conditions(actor):
        context["helped_by"] = "Beacon of Hope"
    if action_id == "death_save" and "durable" in feats_of(character.resources_json):
        context["helped_by"] = "Durable"
    if action_id == "death_save" and fated(character).get("comet") == "won":
        context["helped_by"] = "The Comet"
    survivor = subclass_of(character.resources_json) == "champion" and character.level >= 18
    if action_id == "death_save" and survivor:
        context["helped_by"] = "Survivor"
    if definition.get("kind") == "hide":
        from dndllm26.game.wondrous import advantage_item

        if helper := advantage_item(character, "Stealth") or (
            "Skulker" if "skulker" in feats_of(character.resources_json) else None
        ):
            context["helped_by"] = helper
        from dndllm26.game.armor import stealth_hindrance

        if noisy := stealth_hindrance(character, "Stealth"):
            context["hindered_by"] = noisy
    pending = PendingRoll(
        campaign_id=campaign_id,
        action_request_id=request.id,
        action_text=stunt.words if stunt else action_id.replace("_", " "),
        formula=f"1d20{skill_bonus(character, stunt.skill):+d}"
        if stunt
        else f"1d20{skill_bonus(character, 'Stealth'):+d}"
        if definition.get("kind") == "hide"
        else f"1d20{skill_bonus(character, 'Athletics'):+d}"
        if definition.get("kind") in {"shove", "grapple"}
        else f"1d20{skill_bonus(character, study_skill(target)):+d}"
        if definition.get("kind") == "study" and target
        else f"1d20{skill_bonus(character, 'Intimidation'):+d}"
        if definition.get("kind") == "intimidate"
        else pending_formula(
            action_id,
            character,
            actor,
            extra=upcast or int(str(from_item.get("upcast") or 0)),
            attack=from_item.get("item_attack"),  # type: ignore[arg-type]
        )
        if definition.get("spell") and not smite_of(action_id)
        else move_dice(action_id, character, actor, _combatants(session, encounter_id)) or "1d20"
        if definition.get("kind") == "path"
        else _action_roll_formula(
            actor,
            {**definition, "edge": true_strike_edge(character)}
            if action_id == "true_strike"
            else definition,
        ),
        ability=stunt.ability.title() if stunt else "Combat",
        skill=stunt.skill if stunt else action_id.replace("_", " ").title(),
        dc=(
            stunt.dc
            if stunt
            else _effective_defense(target)
            if target and definition.get("kind") == "attack"
            else 1
            if action_id == "flee" and {"swift_feet", "fogbound"} & set(_conditions(actor))
            else 10
            if definition.get("kind") in {"check", "death_save"}
            else HIDE_DC
            if definition.get("kind") == "hide"
            else (shove_dc(target) or 10)
            if definition.get("kind") in {"shove", "grapple"} and target
            else study_dc(target)
            if definition.get("kind") == "study" and target
            else _demand_dc(session, encounter_id)
            if definition.get("kind") == "intimidate"
            else 1
        ),
        reason=stunt.words[:200] if stunt else f"Resolve {action_id.replace('_', ' ')}.",
        narration="The outcome is ready for your roll.",
        purpose="combat_action",
        context_json=json.dumps(context),
    )
    session.add(pending)
    session.flush()
    request.pending_roll_id = pending.id
    request.status = "roll_required"
    session.add(request)
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        winner = session.exec(
            select(ActionRequest)
            .where(ActionRequest.campaign_id == campaign_id)
            .where(ActionRequest.idempotency_key == idempotency_key)
            .where(ActionRequest.operation == "combat_action")
        ).first()
        if winner and winner.request_payload_json == canonical_payload and winner.pending_roll_id:
            replay = session.get(PendingRoll, winner.pending_roll_id)
            if replay:
                return replay, True
        if winner:
            raise ConflictError(
                "The idempotency key was already used for a different combat action."
            ) from exc
        raise ConflictError("Another campaign operation is already in progress.") from exc
    session.refresh(pending)
    return pending, False


def apply_combat_roll(session: Session, pending_roll_id: int, roll: DiceRoll) -> list[str]:
    pending = session.get(PendingRoll, pending_roll_id)
    if not pending or pending.purpose != "combat_action":
        return []
    context = json.loads(pending.context_json)
    if context.get("applied"):
        return list(context.get("events", []))
    everyone = _combatants(session, context["encounter_id"])
    with submerged(is_wet(everyone)), nemesis.on_their_guard(everyone):
        return _play_it_out(session, pending, context, roll)


def _play_it_out(
    session: Session, pending: PendingRoll, context: dict, roll: DiceRoll
) -> list[str]:
    encounter = session.get(Encounter, context["encounter_id"])
    actor = session.get(Combatant, context["actor_id"])
    target = session.get(Combatant, context.get("target_id")) if context.get("target_id") else None
    if not encounter or not actor:
        raise ConflictError("The encounter state is unavailable.")
    events: list[str] = []
    action_id = context["action_id"]
    definition = COMBAT_ACTIONS[action_id]
    kind = str(definition["kind"])
    smite = smite_of(action_id)
    spell_dc = int(context.get("item_dc") or actor.save_dc)  # a flask's own DC
    if context.get("scroll"):
        events.append(
            f"{actor.name} reads the Scroll of {definition['label']}, and it crumbles to dust."
        )
    if context.get("wand"):
        events.append(f"{actor.name} calls on the {context.get('item') or 'wand'}.")
    if context.get("item_line"):
        events.append(str(context["item_line"]))
    if context.get("inspiration_used"):
        _remove_condition(actor, "inspired")
    if definition.get("spell") and not smite:
        _cast_by_hero(
            session, encounter, actor, target, action_id, context, roll, events,
            defense=int(pending.dc or 10),
        )  # fmt: skip
        if not (context.get("scroll") or context.get("wand")):
            _war_magic(session, encounter, actor, target, action_id, events)
    elif kind == "death_save":
        natural = int(json.loads(roll.rolls_json)[0])
        if natural in {18, 19} and _defies_death(session, actor):
            natural = 20
        if natural != 20 and _gear(actor, "steadies"):
            actor.death_successes = 3
            events.append(f"The periapt of wound closure stops {actor.name}'s bleeding.")
        elif natural == 20:
            actor.current_hp = 1
            actor.death_successes = actor.death_failures = 0
            events.append(f"{actor.name} rolls a natural 20 and rises with 1 HP.")
        elif natural == 1:
            actor.death_failures = min(3, actor.death_failures + 2)
            events.append(f"{actor.name} suffers two death-save failures.")
        elif natural >= 10:
            actor.death_successes = min(3, actor.death_successes + 1)
            events.append(f"{actor.name} succeeds on a death save.")
        else:
            actor.death_failures = min(3, actor.death_failures + 1)
            events.append(f"{actor.name} fails a death save.")
        if actor.death_successes >= 3:
            events.append(f"{actor.name} stabilizes.")
            if not style.is_true():
                _recover_party(
                    session, encounter, events, "The party was rescued after the battle."
                )
        elif actor.death_failures >= 3:
            if style.is_true():
                _kill(session, encounter, actor, events)
            else:
                events.append(f"{actor.name} slips toward death.")
                _recover_party(
                    session, encounter, events, "Defeat leaves a lasting wound and setback."
                )
    elif kind == "venom":
        venom = VENOMS[str(context.get("venom"))]
        if venom.how == "injury":
            coat(actor, venom, events)
        elif target is not None:
            hurt = takes_hold(venom, target, events)
            target.current_hp = max(0, target.current_hp - hurt)
            target.defeated = target.current_hp == 0
            if target.defeated:
                events.append(f"{target.name} falls.")
            session.add(target)
    elif kind == "elixir":
        _quaff(session, actor, str(context.get("elixir") or ""), events)
    elif kind == "path":
        hero = session.get(Character, actor.character_id) if actor.character_id else None
        scene = Scene(session, encounter, _combatants(session, encounter.id), events, roll_formula)
        if hero is not None:
            chosen = int(context.get("slot_level") or 0)
            path_act(scene, actor, hero, action_id, target, chosen or roll.total)
    elif kind == IMPROVISE:
        if carry_out(
            session, encounter, actor, context["stunt"], roll.outcome == "success", events
        ):
            _finish_victory(session, encounter, events, talked=True)
        else:
            _settle_if_decided(session, encounter, events)
    elif action_id == "surrender":
        _yield(session, encounter, actor, events)
    elif kind == "intimidate":
        _demand_surrender(session, encounter, actor, events, roll.outcome == "success")
    elif action_id == "flee" and roll.outcome == "success":
        encounter.status = "fled"
        allies = [
            item
            for item in _combatants(session, encounter.id)
            if item.side == "party" and item.id != actor.id
        ]
        if not pit.lost(session, encounter, events, how="left"):
            events.append(flee_line(actor.name, alone=not allies))
            _aftermath(session, encounter, events)
        _clear_encounter_conditions(session, encounter)
    elif action_id == "flee":
        events.append(f"{actor.name} cannot find a safe route out.")
    elif kind == "turn_undead":
        character = session.get(Character, actor.character_id) if actor.character_id else None
        level = character.level if character else 1
        wisdom = score(character, "wisdom") if character else 10
        foes = _combatants(session, encounter.id)
        turn_undead(
            foes,
            dc=8 + proficiency_bonus(level) + ability_modifier(wisdom),
            events=events,
            sear=max(1, ability_modifier(wisdom)) if level >= 5 else 0,
        )
        for foe in foes:
            session.add(foe)
        _settle_if_decided(session, encounter, events)
    elif kind == "shove" and target:
        if roll.outcome == "success":
            _add_condition(target, "prone")
            events.append(f"{actor.name} knocks {target.name} prone.")
        else:
            events.append(f"{target.name} stands firm against {actor.name}'s shove.")
        session.add(target)
    elif kind == "study" and target:
        skill = study_skill(target)
        if roll.outcome == "success":
            for kin in _combatants(session, encounter.id):
                if kin.side == "enemy" and enemy_key(kin) == enemy_key(target):
                    held = _resources_of(kin)
                    held["studied"] = True
                    kin.resources_json = json.dumps(held)
                    session.add(kin)
            from dndllm26.game.campaigns import add_event as _record

            _record(session, encounter.campaign_id, "foe_studied", {"enemy_key": enemy_key(target)})
            events.append(f"{actor.name} recalls what {skill} teaches of it: {foe_notes(target)}")
        else:
            events.append(f"{actor.name} can't place what {target.name} is ({skill}).")
    elif kind == "help" and target:
        _add_condition(target, "distracted")
        events.append(
            f"{actor.name} distracts {target.name}, opening it up for a friend's next attack."
        )
        session.add(target)
    elif kind == "grapple" and target:
        if roll.outcome == "success":
            _add_condition(target, "grappled")
            held = _resources_of(target)
            held["grappled_by"] = actor.name
            grabber = session.get(Character, actor.character_id) if actor.character_id else None
            held["grapple_dc"] = (
                8
                + proficiency_bonus(grabber.level if grabber else 1)
                + ability_modifier(score(grabber, "strength") if grabber else 10)
            )
            target.resources_json = json.dumps(held)
            events.append(f"{actor.name} grabs hold of {target.name}: it can't get away now.")
        else:
            events.append(f"{target.name} twists out of {actor.name}'s reach.")
        session.add(target)
    elif kind == "hide":
        if roll.outcome == "success":
            _add_condition(actor, "hidden")
            events.append(f"{actor.name} slips out of sight.")
        else:
            events.append(f"{actor.name} can't find anywhere to hide.")
    elif kind == "move":
        destination = str(context.get("destination_lane") or actor.lane)
        if action_id == "move_lane" and actor.lane == "front" and destination == "back":
            everyone = _combatants(session, encounter.id)
            before = actor.current_hp
            if opportunity_attack(actor, everyone, events):
                if actor.current_hp < before:
                    concentration_check(
                        actor,
                        before - actor.current_hp,
                        _con_save(session, actor),
                        everyone,
                        events,
                    )
                if actor.character_id and (mover := session.get(Character, actor.character_id)):
                    mover.current_hp = actor.current_hp
                    session.add(mover)
                session.add_all(everyone)
        if destination == "front" and actor.lane != "front":
            note(actor, **{CHARGING: True})
        actor.lane = destination
        events.append(
            f"{actor.name} backs carefully out of reach, to the back lane."
            if action_id == "disengage"
            else f"{actor.name} moves to the {actor.lane} lane."
        )
    elif kind == "heal" and (target or definition.get("target") == "party"):
        healing_total = roll.total + (
            _character_level(session, actor) if action_id in {"second_wind", "lay_on_hands"} else 0
        )
        healing_total += heal_bonus(subclass_of(actor.resources_json), action_id)
        recipients = (
            [
                item
                for item in _combatants(session, encounter.id)
                if item.side == "party" and not item.defeated
            ]
            if definition.get("target") == "party"
            else [target]
        )
        if action_id == "lay_on_hands":
            pool_holder = _resources_of(actor)
            pool = int(pool_holder.get("class_uses", {}).get("lay_on_hands", 0))
            needed = target.max_hp - target.current_hp if target else 0
            healing_total = min(pool, needed)
            pool_holder.setdefault("class_uses", {})["lay_on_hands"] = pool - healing_total
            actor.resources_json = json.dumps(pool_holder)
            session.add(actor)
            if target is not None:
                _restoring_touch(session, actor, target, events)
        if action_id == "second_wind" and _character_level(session, actor) >= 5:
            note_turn(actor, "winded")  # Tactical Shift
        for recipient in recipients:
            if recipient is None:
                continue
            healed = min(recipient.max_hp - recipient.current_hp, max(1, healing_total))
            if action_id == "lay_on_hands":
                healed = min(recipient.max_hp - recipient.current_hp, healing_total)
                if not healed:
                    continue  # it only ended an ailment
            recipient.current_hp += healed
            if healed and recipient.character_id:
                healed += fortified(recipient, session.get(Character, recipient.character_id))
            recipient.death_successes = recipient.death_failures = 0
            events.append(
                f"{actor.name} drinks a {definition['item']} and recovers {healed} HP."
                if definition.get("item")
                else f"{actor.name} recovers {healed} HP ({definition['label']})."
                if recipient is actor or recipient.id == actor.id
                else f"{actor.name} restores {healed} HP to {recipient.name}."
            )
            session.add(recipient)
    elif kind == "condition":
        targets = (
            [item for item in _combatants(session, encounter.id) if item.side == "party"]
            if definition.get("target") == "party"
            else [
                item
                for item in _combatants(session, encounter.id)
                if item.side == "enemy" and not item.defeated
            ]
            if definition.get("target") == "enemies"
            else [target or actor]
        )
        if action_id == "spill_ball_bearings":
            targets = [item for item in targets if item is not None and item.lane == "front"]
        if definition.get("condition") == "wild_shape":
            druid = session.get(Character, actor.character_id) if actor.character_id else None
            if druid is not None:
                shape = str(context.get("shape") or "")
                usual = (fighting_shapes(druid) or known_shapes(druid))[0]
                take_shape(actor, druid, shape if shape in FORMS else usual, events)
            session.add(actor)
        else:
            if definition.get("save"):
                # Each foe may shake it off: d20+1 against the caster's spell save DC.
                targets = spell_save_targets(
                    targets,
                    spell_dc,
                    str(definition["label"]),
                    events,
                    ability=SPELL_SAVE_ABILITY.get(action_id),
                )
            if action_id == "throw_net":
                for whom_not in [item for item in targets if item and enemy_key(item) in HUGE]:
                    events.append(f"{whom_not.name} is far too big for the net.")
                targets = [item for item in targets if item and enemy_key(item) not in HUGE]
            for recipient in targets:
                _add_condition(recipient, str(definition["condition"]))
                if action_id == "throw_net" and recipient is not None:
                    hold(recipient, "restrained", lasts="tear", dc=NET_DC, label="the net")
                if recipient is not None and recipient.side == "enemy" and definition.get("save"):
                    held = _resources_of(recipient)
                    held[f"{action_id}_dc"] = spell_dc
                    recipient.resources_json = json.dumps(held)
                if action_id == "bardic_inspiration" and recipient is not None:
                    held = _resources_of(recipient)
                    held["inspiration_die"] = bardic_die(_character_level(session, actor))
                    recipient.resources_json = json.dumps(held)
                session.add(recipient)
            whom = targets[0].name if targets and targets[0] is not None else actor.name
            line = STATE_LINES.get(action_id, "{label} takes effect.")
            if line and (targets or action_id not in FLASKS):
                events.append(line.format(who=actor.name, whom=whom, label=definition["label"]))
            if action_id == "patient_defense" and _character_level(session, actor) >= 10:
                die = martial_arts_die(_character_level(session, actor))[1:]
                pool = give_vigor(actor, roll_formula(f"2{die}").total)
                events.append(f"{actor.name} settles in: {pool} temporary HP (Heightened Focus).")
            if action_id in {"rage", "bardic_inspiration"}:
                scene = Scene(
                    session, encounter, _combatants(session, encounter.id), events, roll_formula
                )
                owner = session.get(Character, actor.character_id)
                if action_id == "rage":
                    on_rage(scene, actor, owner)
                elif owner is not None:
                    inspired(scene, actor, owner, targets[0] if targets else None)
                    session.add_all(scene.everyone)
    elif kind in {"auto_damage", "area_damage"}:
        targets = (
            [
                item
                for item in _combatants(session, encounter.id)
                if item.side == "enemy" and not item.defeated
            ]
            if kind == "area_damage"
            else [target]
            if target
            else []
        )
        blast_total = max(1, roll.total)
        halved = (
            foes_saving_for_half(
                [item for item in targets if item is not None],
                spell_dc,
                str(definition["label"]),
                events,
                ability=SPELL_SAVE_ABILITY.get(action_id),
            )
            if action_id in HALF_ON_SAVE
            else set()
        )
        spared: set[int] = set()
        if action_id in SAVE_NEGATES:
            from dndllm26.game.bosses import _foe_save_roll

            for item in targets:
                if (
                    item is not None
                    and item.side == "enemy"
                    and _foe_save_roll(item, ability=SPELL_SAVE_ABILITY.get(action_id)) >= spell_dc
                ):
                    spared.add(item.id)
                    events.append(SAVE_NEGATE_LINES[action_id].format(foe=item.name))
            targets = [item for item in targets if item is not None and item.id not in spared]
            if not targets:
                events.append(
                    f"{actor.name}'s throw goes wide."
                    if action_id in FLASKS
                    else f"{actor.name}'s {definition['label']} has no effect."
                )
        for recipient in targets:
            if definition.get("condition") and recipient.side == "enemy":
                _add_condition(recipient, str(definition["condition"]))
            dealt = blast_total // 2 if recipient.id in halved else blast_total
            dealt = _typed(session, actor, recipient, dealt, action_id, events)
            recipient.current_hp = max(0, recipient.current_hp - dealt)
            _woken(recipient)
            recipient.defeated = recipient.current_hp == 0
            if action_id in FIRE_ACTIONS and not recipient.defeated:
                _add_condition(recipient, "burned")
            session.add(recipient)
        if action_id in FLASKS:
            if targets:
                events.append(f"{definition['label']}: {blast_total} damage.")
            if action_id == "throw_alchemists_fire":
                for item in targets:
                    if item is not None and not item.defeated:
                        _add_condition(item, "ablaze")
                        session.add(item)
        else:
            events.append(f"{actor.name} uses {definition['label']} for {blast_total} damage.")
    elif target:
        rider = action_id if action_id in STRIKES and action_id not in SNEAK_ATTACKS else ""
        scene = Scene(session, encounter, _combatants(session, encounter.id), events, roll_formula)
        fighter = session.get(Character, actor.character_id) if actor.character_id else None
        weapon_id = (
            "weapon_attack"
            if action_id == "reckless_attack" or smite or rider
            else "sneak_attack"
            if action_id in SNEAK_ATTACKS
            else action_id
        )
        if action_id == "reckless_attack" or action_id in BRUTAL:
            _add_condition(actor, "reckless")
        if action_id == "stunning_strike":
            note_turn(actor, "stunning")
        struck = roll.outcome == "success"
        if not struck and turns_miss_to_hit(actor):
            struck = True
            events.append(f"{actor.name}'s blow lands after all (Boon of Combat Prowess).")
        rolled = natural_d20(roll.formula, json.loads(roll.rolls_json))
        if not struck and rolled != 1:
            struck = turns_a_miss(scene, actor, fighter, action_id)
        if not struck and weapon_id in WEAPON_BLOWS:
            struck = rescues(
                scene, actor, fighter, target, total=roll.total, defense=int(pending.dc or 10),
                natural=rolled,
            )  # fmt: skip
        if struck:
            damage_formula = attack_damage_formula(
                action_id,
                _weapon_formula(actor)
                if weapon_id in {"weapon_attack", "sneak_attack"}
                else flurry_formula(_character_level(session, actor), actor.dexterity_modifier)
                if weapon_id == "flurry_of_blows"
                else pole_formula(wielder)
                if weapon_id == "pole_strike"
                and actor.character_id
                and (wielder := session.get(Character, actor.character_id))
                else offhand_formula(wielder)
                if weapon_id == "offhand_attack"
                and actor.character_id
                and (wielder := session.get(Character, actor.character_id))
                else str(definition.get("damage", actor.damage_formula)),
                _character_level(session, actor),
                str(context.get("also") or ""),
            )
            natural = natural_d20(roll.formula, json.loads(roll.rolls_json))
            path = subclass_of(actor.resources_json)
            up_close = (
                strikes_up_close(actor)
                if weapon_id in WEAPON_BLOWS
                else definition.get("range") != "any"
            )
            critical = natural >= crit_threshold(
                path, _character_level(session, actor)
            ) or helpless_hit(target, melee=up_close)
            if weapon_id in WEAPON_BLOWS:
                damage_total = _weapon_damage(
                    session,
                    actor,
                    damage_formula,
                    critical=critical,
                    offhand=weapon_id == "offhand_attack",
                )
            else:
                damage_total = roll_formula(damage_formula).total
                if critical:
                    damage_total += roll_formula(dice_only(damage_formula)).total
            if smite == "true_strike" and fighter is not None:
                damage_total = max(1, damage_total + true_strike_edge(fighter))
            if critical:
                events.append("Critical hit!")
            if "surging" in _conditions(actor):
                damage_total += roll_formula(actor.damage_formula).total
                _remove_condition(actor, "surging")
            damage_total += marked_bonus(actor, target, roll_formula)
            if "raging" in _conditions(actor) and weapon_id in {"weapon_attack", "sneak_attack"}:
                damage_total += rage_damage(_character_level(session, actor))
            swordarm = session.get(Character, actor.character_id) if actor.character_id else None
            if swordarm and weapon_id in WEAPON_BLOWS - {"flurry_of_blows", "offhand_attack"}:
                more, _names = extra_damage(actor, swordarm, natural=natural, roll=roll_formula)
                damage_total += more
            damage_total = _typed(session, actor, target, damage_total, action_id, events)
            if weapon_id in WEAPON_BLOWS:
                damage_total += blow(
                    scene, actor, fighter, target,
                    action=action_id if action_id in SNEAK_ATTACKS else weapon_id,
                    critical=critical, so_far=damage_total, rider=rider,
                )  # fmt: skip
            if weapon_id in WEAPON_BLOWS - {"flurry_of_blows", "offhand_attack"}:
                damage_total += _enchanted(session, actor, target, natural, critical, events)
            if swordarm and weapon_id in WEAPON_BLOWS - {"flurry_of_blows"}:
                damage_total += after_hit(
                    actor,
                    swordarm,
                    target,
                    key=enemy_key(target),
                    critical=critical,
                    events=events,
                )
            blessed = None
            if smite:
                blessed = _smite_casting(session, encounter, actor, smite, context, events)
                if smite == "lightning_arrow":
                    damage_total = 0  # the lightning takes the place of the arrow's own damage
                damage_total += smite_lands(blessed, target, critical=critical)
            strike(target, damage_total)
            events.append(
                f"{actor.name} hits {target.name} for {damage_total} damage"
                + (f" ({SPELLS[smite].name})." if smite else ".")
            )
            if target.current_hp == 0 and undead_fortitude(
                target,
                damage_total,
                critical=critical,
            ):
                target.current_hp = 1
                events.append(f"{target.name} should be down, but staggers on.")
            target.defeated = target.current_hp == 0
            if action_id in FIRE_ACTIONS and not target.defeated:
                _add_condition(target, "burned")
            if target.defeated and not stayed(
                session, encounter.campaign_id, target, events,
                melee=_by_hand(actor, action_id, definition, weapon_id),
            ):  # fmt: skip
                dark_blessing(actor, swordarm, events)
            if definition.get("condition") and not target.defeated and not smite:
                _add_condition(target, str(definition["condition"]))
            if blessed is not None:
                smite_after(blessed, target)
                if smite == "divine_smite":
                    smite_landed(scene, actor, fighter)
            if weapon_id in WEAPON_BLOWS:
                landed(
                    scene, actor, fighter, target,
                    action=action_id if action_id in SNEAK_ATTACKS else weapon_id,
                    total=roll.total, rider=rider,
                )  # fmt: skip
            if (
                swordarm
                and weapon_id == "weapon_attack"
                and (critical or target.defeated)
                and "great_weapon_master" in feats_of(actor.resources_json)
                and grip_of(swordarm).melee
                and not _resources_of(actor).get("bonus_used")
            ):
                note(actor, cleave_ready=True)
            vow_passes(scene, target)
            cunning_strike(session, action_id, actor, target, events)
            if context.get("also"):
                cunning_strike(session, str(context["also"]), actor, target, events)
            _weapon_mastery(session, encounter, actor, target, weapon_id, events, hit=True)
        else:
            events.append(f"{actor.name} misses {target.name}.")
            missed(scene, actor, target)
            _weapon_mastery(session, encounter, actor, target, weapon_id, events, hit=False)
            if smite:
                _smite_missed(session, encounter, actor, target, smite, context, events)
        session.add(target)
        _remove_condition(target, "lit")
        drop_ward(actor, None)
        if weapon_id == "weapon_attack" and smite != "true_strike":
            for _swing in range(
                _more_swings(session, actor)
                + ("hasted" in _conditions(actor))
                + 2 * ("swift" in _conditions(actor))
                + bool(_resources_of(actor).get("cleave_ready"))
            ):
                if encounter.status != "active":
                    break
                extra_attack(
                    session,
                    encounter,
                    actor,
                    target,
                    events,
                    advantage=action_id == "reckless_attack" or action_id in BRUTAL,
                )
                if _no_foes_standing(session, encounter):
                    break
    _remove_condition(actor, "restrained")
    unseen_miss = (
        kind == "attack"
        and roll.outcome != "success"
        and "skulker" in feats_of(actor.resources_json)
    )
    quiet = kind in {"hide", "move", "elixir"} or action_id in {
        "dodge", "patient_defense", "steady_aim", "cunning_stealth",
    } or (kind == "path" and MOVES[action_id].pace != "action")  # fmt: skip
    if not quiet and not unseen_miss:
        _remove_condition(actor, "hidden")  # attacking or casting gives you away
    if slot := context.get("recalled"):
        events.append(f"The level {slot} slot isn't spent after all (Boon of Spell Recall).")
    session.add(actor)
    owner = session.get(Character, actor.character_id) if actor.character_id else None
    from_wand = bool(context.get("wand"))
    bonus = (
        (
            quick(f"{WAND_PREFIX}{action_id}" if from_wand else action_id, owner)
            or bool(context.get("quickened"))
            or bool(context.get("item_quick"))
        )
        and not context.get("scroll")
        and not _resources_of(actor).get("bonus_used")
        and actor.current_hp > 0
    )
    if not quiet and not bonus:
        blinks_away(actor, events)
    if action_id == "step_of_the_wind" and owner and _resources_of(actor).get("bonus_used"):
        note_turn(actor, "fleet")  # Fleet Step: it came on top of another bonus action
    if encounter.status == "active" and _no_foes_standing(session, encounter):
        # A bonus action or surge can drop the last foe: the fight ends there, not a turn later.
        _finish_victory(session, encounter, events)
    held = _resources_of(actor)
    if action_id == "action_surge" and encounter.status == "active":
        # One more action on top of this turn's action: neither costs the turn.
        _remove_condition(actor, "surging")
        held = _resources_of(actor)
        held["surge_ready"] = True
        actor.resources_json = json.dumps(held)
        note_turn(actor, "surged")
        session.add(actor)
        events.append(
            f"{actor.name} pushes beyond their limits (Action Surge): two actions this turn."
        )
    elif encounter.status == "active" and (
        action_id in FREE_MOVES
        or action_id == "guarding_stance"
        or (action_id == "step_of_the_wind" and held.get("path_turn", {}).get("fleet"))
    ):
        session.add(actor)  # it cost nothing: the turn goes on
    elif bonus and encounter.status == "active":
        held["bonus_used"] = True
        actor.resources_json = json.dumps(held)
        session.add(actor)
        events.append(f"{actor.name} still has an action this turn.")
    elif held.get("surge_ready") and encounter.status == "active":
        held.pop("surge_ready")
        actor.resources_json = json.dumps(held)
        session.add(actor)
        events.append(f"{actor.name} still has one more action (Action Surge).")
    elif encounter.status == "active" and _second_turn(encounter, actor, owner):
        session.add(actor)
        events.append(f"{actor.name} is quicker than thought: one more turn (Thief's Reflexes).")
    elif encounter.status == "active":
        _run_automatic_turns(session, encounter, events)
    context["applied"] = True
    context["events"] = events
    pending.context_json = json.dumps(context)
    session.add(pending)
    session.add(encounter)
    for combatant in _combatants(session, encounter.id):
        if combatant.character_id:
            character = session.get(Character, combatant.character_id)
            if character:
                character.current_hp = combatant.current_hp
                character.conditions_json = combatant.conditions_json
                character.resources_json = combatant.resources_json
                session.add(character)
    session.add(Turn(campaign_id=pending.campaign_id, speaker="Roll", content=" ".join(events)))
    _record_combat_events(session, pending.campaign_id, encounter.id, events)
    session.commit()
    return events


TOUCH_COST = 5  # HP of the pool to end one ailment


def touch_ends(level: int) -> list[str]:
    """What Lay on Hands can end: poison, and from level 14 most other ailments."""
    more = ["blinded", "deafened", "frightened", "terrified", "paralyzed", "stunned"]
    return ["poisoned", *(more if level >= 14 else [])]


def _restoring_touch(
    session: Session, paladin: Combatant, patient: Combatant, events: list[str]
) -> None:
    """Lay on Hands ends a poison for 5 HP of the pool, and from level 14 most other ailments."""
    for ail in touch_ends(_character_level(session, paladin)):
        sheet = _resources_of(paladin)
        pool = int(sheet.get("class_uses", {}).get("lay_on_hands", 0))
        if ail not in _conditions(patient) or pool < TOUCH_COST:
            continue
        sheet["class_uses"]["lay_on_hands"] = pool - TOUCH_COST
        paladin.resources_json = json.dumps(sheet)
        _remove_condition(patient, ail)
        events.append(f"{patient.name} is no longer {ail} ({TOUCH_COST} HP of the pool).")


def quick(action_id: str, character: Character | None) -> bool:
    """Whether this takes only a bonus action. A Thief's Fast Hands make more things so."""
    if action_id in BONUS_ACTIONS:
        return True
    zap = wand_action(action_id)
    if zap and is_bonus(zap):
        return True
    if zap and character is not None and (found := castings(character).get(zap)) and found.quick:
        return True
    if action_id == "study" and character is not None and has_feat(character, "keen_mind"):
        return True
    if character is None or subclass_of(character.resources_json) != "thief":
        return False
    return action_id in FLASKS or wand_action(action_id) is not None


def _fleet(character: Character, hero: Combatant) -> bool:
    """Fleet Step: Step of the Wind on top of another bonus action, once a turn."""
    return (
        subclass_of(character.resources_json) == "open_hand"
        and character.level >= 11
        and not (_resources_of(hero).get("path_turn") or {}).get("fleet")
    )


def reaches_back(actor: Combatant, character: Character, action_id: str) -> bool:
    """A blow that gets past the front line: a thrown blade of thought, a fist of the elements, a
    beast with wings."""
    if form := form_of(actor):
        return form.flies and action_id in {"weapon_attack", "shape_strike"}
    if "attuned" in _conditions(actor):
        return action_id == "flurry_of_blows" or (
            action_id == "weapon_attack" and not weapon_of(character)[0]
        )
    return holds_blade(character) and (action_id in WEAPON_BLOWS or action_id in SNEAK_ATTACKS)


def _defies_death(session: Session, actor: Combatant) -> bool:
    """A Champion's Survivor: an 18 or 19 on a death save is as good as a 20."""
    character = session.get(Character, actor.character_id) if actor.character_id else None
    return (
        character is not None
        and subclass_of(character.resources_json) == "champion"
        and character.level >= 18
    )


def _second_turn(encounter: Encounter, actor: Combatant, character: Character | None) -> bool:
    """Thief's Reflexes: two turns in the first round. True once, with the turn made fresh."""
    held = _resources_of(actor)
    if (
        character is None
        or character.level < 17
        or subclass_of(character.resources_json) != "thief"
        or encounter.round_number > 1
        or held.get("reflexes_used")
        or actor.current_hp <= 0
    ):
        return False
    held["reflexes_used"] = True
    for flag in ("bonus_used", "surge_ready", SLOT_SPENT, "path_turn"):
        held.pop(flag, None)
    actor.resources_json = json.dumps(held)
    return True


def _war_magic(
    session: Session, encounter: Encounter, actor: Combatant, target: Combatant | None, key: str,
    events: list[str],
) -> None:  # fmt: skip
    """An Eldritch Knight's cantrip takes the place of one attack, not of all of them. From level
    18 a spell of level 1 or 2 takes the place of two. A bard of Valor does the same with cantrips,
    and from level 14 strikes as a bonus action after any spell."""
    character = session.get(Character, actor.character_id) if actor.character_id else None
    if character is None or key not in SPELLS or is_bonus(key):
        return
    path, level = subclass_of(actor.resources_json), SPELLS[key].level
    swings, how = 0, "follows the spell with steel (War Magic)"
    if path == "eldritch_knight" and character.level >= 7:
        swings = _more_swings(session, actor)
        if level:
            swings = swings - 1 if character.level >= 18 and level <= 2 else 0
    elif path == "valor" and character.level >= 6:
        swings = 0 if level else 1  # a cantrip takes the place of one attack
        how = "follows the cantrip with steel (Extra Attack)"
        if character.level >= 14 and not _resources_of(actor).get("bonus_used"):
            swings += 1
            note(actor, bonus_used=True)
            how = "follows the spell with steel (Battle Magic)"
    foes = [item for item in _combatants(session, encounter.id) if item.side == "enemy"]
    for _swing in range(swings):
        standing = [foe for foe in foes if not foe.defeated and not away(foe)]
        if not standing or encounter.status != "active":
            break
        extra_attack(
            session, encounter, actor, target if target in standing else standing[0], events,
            how=how,
        )  # fmt: skip


def _pairs(action_id: str, character: Character) -> dict[str, object]:
    pairs = cunning_pairs(action_id, character, subclass_of(character.resources_json))
    if not pairs:
        return {}
    return {
        "also": [
            {"id": key, "label": f"{CUNNING[key][0]} ({CUNNING[key][1]}d6 less)"} for key in pairs
        ]
    }


def _move_button(
    key: str, character: Character, hero: Combatant, combatants: Sequence[Combatant]
) -> dict[str, object]:
    """A path's move as a button for the fight panel."""
    move, entry = MOVES[key], COMBAT_ACTIONS[key]
    bonus = key in BONUS_MOVES
    text = shape_blurb(key, hero) or move.blurb
    dice = move_dice(key, character, hero)
    if key in SNEAK_ATTACKS:
        text = f"{attack_damage_formula(key, _weapon_formula(hero), character.level)} · {text}"
    elif key in STRIKES:
        text = f"{_weapon_formula(hero)} damage · {text}"
    elif dice and key not in {"warrior_of_the_gods", "shape_strike"}:
        text += f" ({dice})"
    only = _openings(hero, combatants) if key in SNEAK_ATTACKS else fitting(key, hero, combatants)
    only = _within_reach(key, entry, character, hero, combatants, only)
    return {
        "id": key,
        "label": move.label,
        "target_type": move.target,
        "requires_target": move.target in {"enemy", "ally"},
        "description": text
        + (" · Bonus action: you still get your action" if bonus else "")
        + (" · Costs no action" if key in FREE_MOVES else ""),
        "resource": resource_line(key, character, hero),
        **({} if move.path in CLASS_NAMES or move.path in FOLK else {"group": "path"}),
        **({"slot_levels": levels} if (levels := levels_for(key, character, hero)) else {}),
        **_pairs(key, character),
        **({"bonus": True} if bonus else {}),
        **({"only_targets": only} if only else {}),
        **_edges_for(key, entry, character, hero, combatants),
    }


def _dark_and_unlit(session: Session, campaign_id: int, party: Sequence[Character]) -> bool:
    """Whether the fight is in the dark with nobody carrying a light."""
    from dndllm26.game.clock import current_time
    from dndllm26.game.darkness import is_dark, party_has_light

    state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first()
    _day, time_of_day = current_time(session, campaign_id)
    below = delves.dark_in_there(session, campaign_id)
    return (
        (is_dark(state.current_location if state else "", time_of_day) if below is None else below)
        and not party_has_light(
            (json.loads(character.inventory_json or "[]") for character in party),
            about_us(session, campaign_id),
        )
        and not has_light(session, campaign_id)
    )


def smite_of(action_id: str) -> str:
    """The smite (or arrow spell) this action strikes with, or ''."""
    return action_id if action_id in SPELLS and SPELLS[action_id].does == "smite" else ""


def _cast_by_hero(
    session: Session,
    encounter: Encounter,
    actor: Combatant,
    target: Combatant | None,
    action_id: str,
    context: dict,
    roll: DiceRoll,
    events: list[str],
    *,
    defense: int = 10,
) -> None:
    """The hero's spell, with the dice the player rolled."""
    standing = again_action(action_id)
    key = standing or action_id
    everyone = _combatants(session, encounter.id)
    target = next((item for item in everyone if target is not None and item.id == target.id), None)
    actor = next(item for item in everyone if item.id == actor.id)
    character = session.get(Character, actor.character_id) if actor.character_id else None
    if standing:
        c = standing_casting(session, encounter, actor, key, everyone, events, roll_formula)
    else:
        c = casting_by(
            session, encounter, actor, character, everyone, key, events,
            extra=int(context.get("upcast") or 0), dc=context.get("item_dc"),
            attack=context.get("item_attack"), roll=roll_formula,
        )  # fmt: skip
        c.item, c.own_dice = str(context.get("item") or ""), str(context.get("item_dice") or "")
        c.shape = str(context.get("shape") or "")
    spell = SPELLS[key]
    if spell.dice and "d20" not in roll.formula:
        c.faces = [int(value) for value in json.loads(roll.rolls_json)]
    slotless = any(context.get(way) for way in ("scroll", "wand", "free"))
    if spell.level and not standing and not slotless and character is not None:
        c.slot = 0 if parent_spell(key) in arcana(character) else spell.level + c.extra
    landed: bool | None = None
    if spell.does == "attack":
        landed = roll.outcome == "success"
        if not landed and turns_miss_to_hit(actor):
            landed = True
            events.append(f"{actor.name}'s spell lands after all (Boon of Combat Prowess).")
    natural = natural_d20(roll.formula, json.loads(roll.rolls_json))
    if landed is False:
        c.shot = roll.total
    total = roll.total if spell.does in {"save", "bolt", "heal", "word"} and spell.dice else None
    if key == "call_lightning" and total is not None and _resources_of(actor).get("storm"):
        total += roll_formula("1d10").total
        events.append("The storm overhead feeds the lightning.")
    act = strike_again if standing else cast
    act(c, target, landed=landed, natural=natural, total=total)


def _smite_casting(
    session: Session, encounter: Encounter, actor: Combatant, smite: str, context: dict,
    events: list[str],
) -> Casting:  # fmt: skip
    character = session.get(Character, actor.character_id) if actor.character_id else None
    c = casting_by(
        session, encounter, actor, character, _combatants(session, encounter.id), smite, events,
        extra=int(context.get("upcast") or 0), dc=context.get("item_dc"), roll=roll_formula,
    )  # fmt: skip
    c.item = str(context.get("item") or "")
    return c


def _smite_missed(
    session: Session, encounter: Encounter, actor: Combatant, target: Combatant, smite: str,
    context: dict, events: list[str],
) -> None:  # fmt: skip
    """Smites are cast as the blow lands, so a miss costs no slot. Lightning Arrow goes off
    anyway, for half."""
    if smite == "lightning_arrow":
        c = _smite_casting(session, encounter, actor, smite, context, events)
        hurt = smite_lands(c, target, critical=False) // 2
        strike(target, hurt)
        events.append(f"The lightning still finds {target.name} for {hurt}.")
        smite_after(c, target)
        return
    held = _resources_of(actor)
    if context.get("refund"):
        name, pool, cost = context["refund"]
        store = dict(held.get("wand_charges") or {})
        store[pool or name] = int(store.get(pool or name, 0)) + int(cost)
        held["wand_charges"] = store
    elif context.get("free"):
        held["path_used"] = {**held.get("path_used", {}), "smite": 0}
    else:
        refund(held, smite, int(context.get("upcast") or 0))
        held.pop(SLOT_SPENT, None)
    actor.resources_json = json.dumps(held)
    events.append(f"{SPELLS[smite].name} is saved for a blow that lands.")


def _quaff(session: Session, actor: Combatant, name: str, events: list[str]) -> None:
    """A potion or oil that changes the fight: drunk, and working at once."""
    item = identify(name)
    if item is None:
        return
    held = _resources_of(actor)
    take_effect(held, item)
    actor.resources_json = json.dumps(held)
    if condition := FIGHT_CONDITIONS.get(item.name):
        _add_condition(actor, condition)
    events.append(f"{actor.name} {taken(name)}: {item.note}.")
    character = session.get(Character, actor.character_id) if actor.character_id else None
    if character is None:
        return
    character.resources_json = actor.resources_json
    party = session.exec(
        select(Character).where(Character.campaign_id == character.campaign_id)
    ).all()
    held["dex_save"] = dex_save_profile(character, aura=aura_bonus(party))
    actor.resources_json = character.resources_json = json.dumps(held)
    session.add_all([actor, character])


def _run_automatic_turns(
    session: Session,
    encounter: Encounter,
    events: list[str],
    *,
    opening: bool = False,
    _again: int = 0,
) -> None:
    """Everyone else's turns, from the hero's to the hero's. `opening` runs only those who beat
    the hero's initiative at the start of a fight; they get their whole turn, as in the book."""
    combatants = list(
        session.exec(
            select(Combatant)
            .where(Combatant.encounter_id == encounter.id)
            .order_by(Combatant.initiative.desc(), Combatant.id)
        ).all()
    )
    protagonist = next(
        (
            item
            for item in combatants
            if item.character_id and session.get(Character, item.character_id).role == "protagonist"
        ),
        None,
    )
    if not protagonist:
        if style.is_true():
            _resolve_without_hero(session, encounter, events)
        else:
            _recover_party(session, encounter, events, "The party was overwhelmed.")
        return
    protagonist_index = combatants.index(protagonist)
    turn_order: list[Combatant | None] = (
        [*combatants[:protagonist_index]]
        if opening
        else [
            *combatants[protagonist_index + 1 :],
            *combatants[:protagonist_index],
            None,  # marks the end of the round: a legendary foe may strike again here
        ]
    )
    hands = by_hand.hands(session, encounter, combatants)
    hero = by_hand.hero_in(session, encounter, combatants) or protagonist
    begun = not opening and by_hand.started(session, encounter)
    if hands and not opening:
        # The round ends at the hero's own place in the order, whoever is being played.
        turn_order = [*combatants[protagonist_index + 1 :], *combatants[: protagonist_index + 1]]
        if begun:
            turn_order.insert(turn_order.index(hero), None)
    # Who has used their reaction, some of them on the hero's own turn.
    dodged: set[int] = {item.id or 0 for item in combatants if marked(item, "reacted")}
    scene = Scene(session, encounter, combatants, events, roll_formula, dodged)
    acted: set[int] = set()  # foes who have had their turn this round
    if not opening and (not hands or protagonist is hero):
        next_turn(combatants)
    blurred = {item.id for item in combatants if item.side == "party" and _gear(item, "blur")}
    legendary_turns: set[int] = set()
    for turn_number, actor in enumerate(turn_order):
        if encounter.status != "active":
            return  # a reaction ended it
        if check_morale(session, encounter, events):
            return
        if actor is None:
            standing_foes = [
                item for item in combatants if item.side == "enemy" and not item.defeated
            ]
            strikes = legendary_strikes(
                standing_foes, [item for item in combatants if item.side == "party"]
            )
            for more in range(1, strikes + 1):
                legendary_turns.add(turn_number + more)
                turn_order.insert(turn_number + more, legendary_actor(standing_foes))
            continue
        legendary = turn_number in legendary_turns
        if hands and not legendary and (actor is hero or actor.id in hands):
            if actor is hero and begun:
                _round_ends(session, encounter, combatants, hands, events)
                if _settle_if_decided(session, encounter, events):
                    return
            begun = begun or actor is hero
            if _takes_the_turn(actor, hero):
                _shaken_off(session, combatants, acted, events)
                for item in combatants:
                    if item.id in dodged and not marked(item, "reacted"):
                        note_turn(item, "reacted")
                by_hand.give(session, encounter, actor, begun=begun)
                _turn_begins(session, scene, actor, events)
                encounter.turn_index = combatants.index(actor)
                encounter.updated_at = now_utc()
                session.add(encounter)
                return
            if actor is hero:
                lose_turn(session, hero, events)
                session.add(hero)
                next_turn(combatants)
                continue
        if actor.side == "enemy" and not legendary:
            sickness_passes(actor, [item for item in combatants if item.side == "party"])
        if actor.defeated or actor.current_hp <= 0:
            continue
        if (
            _resources_of(actor).get("beast") is True
        ):  # (a hero in a story's shape has a dict there)
            continue  # it acts on its master's turn
        if legendary:
            if BOSS_DISABLED.intersection(_conditions(actor)):
                continue
            events.append(f"{actor.name} lashes out again (legendary action).")
        if style.is_true() and actor.side == "party" and _is_dying(protagonist):
            _try_stabilize(session, actor, protagonist, events)
            continue
        if not legendary:
            regenerate(actor, events)
        if actor.side == "party" and not legendary:
            _remove_condition(actor, "reckless")
            hero_turn(scene, actor)
        if actor.side == "enemy" and not legendary and "ablaze" in _conditions(actor):
            burned, _verdict = temper(enemy_key(actor), roll_formula(BURN).total, ("fire",))
            actor.current_hp = max(0, actor.current_hp - burned)
            actor.defeated = actor.current_hp == 0
            events.append(
                f"{actor.name} is still burning ({burned} fire damage)"
                + (" and falls." if actor.defeated else ".")
            )
            session.add(actor)
            if actor.defeated:
                if _settle_if_decided(session, encounter, events):
                    return
                continue
        if actor.side == "enemy" and not legendary:
            acted.add(actor.id or 0)
            if choked(actor, events):
                session.add(actor)
                if _settle_if_decided(session, encounter, events):
                    return
                continue
            if foe_turn(scene, actor):
                session.add_all(combatants)
                if _settle_if_decided(session, encounter, events):
                    return
                continue
            if not away(actor) and (
                ongoing_harm(actor, events, roll_formula)
                or light_burns(actor, combatants, events, roll_formula)
                or field_harm(
                    lambda caster, key, _facts: standing_casting(
                        session, encounter, caster, key, combatants, events, roll_formula
                    ),
                    actor,
                    combatants,
                )
            ):
                session.add(actor)
                if _settle_if_decided(session, encounter, events):
                    return
                continue
            heroes = [item for item in combatants if item.side == "party"]
            if _party_courage(session, heroes):
                pass  # Aura of Courage: nobody can be frightened
            else:
                dread(
                    actor,
                    heroes,
                    {item.name: _hero_save(session, item, "wisdom", "fear") for item in heroes},
                    events,
                    scene=scene,
                )
            session.add_all([actor, *heroes])
        if "sleeping" in _conditions(actor):
            events.append(f"{actor.name} sleeps on and loses the turn.")
            continue
        if "entranced" in _conditions(actor):
            events.append(f"{actor.name} stares at the colors and loses the turn.")
            continue
        if actor.side == "party" and lose_turn(session, actor, events):
            session.add(actor)
            continue
        if actor.side == "enemy" and "surprised" in _conditions(actor):
            _remove_condition(actor, "surprised")  # 2024: surprise only cost it initiative
            session.add(actor)
        if actor.side == "enemy" and idle_turn(actor, events):
            session.add(actor)
            continue
        if actor.side == "enemy" and "prone" in _conditions(actor):
            _remove_condition(actor, "prone")
            events.append(f"{actor.name} gets back up.")
            session.add(actor)
        holder = (
            grapple_turn(actor, [item for item in combatants if item.side == "party"], events)
            if actor.side == "enemy"
            else None
        )
        if actor.side == "enemy":
            session.add(actor)
        if actor.side == "enemy" and "stunned" in _conditions(actor):
            _remove_condition(actor, "stunned")
            events.append(f"{actor.name} is stunned and loses the turn.")
            session.add(actor)
            continue
        if actor.side == "enemy" and not legendary:
            lost = (
                maddened_turn(actor, combatants, events, roll_formula)
                or confused_turn(actor, combatants, events)
                or webbed_turn(actor, events)
                or wakes_a_friend(actor, combatants, events)
            )
            session.add_all(combatants)
            if lost:
                if _no_foes_standing(session, encounter):
                    _finish_victory(session, encounter, events)
                    return
                continue
        enemies = [
            item
            for item in combatants
            if item.side == "enemy" and not item.defeated and not away(item)
        ]
        if not enemies:
            _finish_victory(session, encounter, events)
            return
        party = [item for item in combatants if item.side == "party" and not item.defeated]
        if actor.side == "party":
            target = min(enemies, key=_easy_prey, default=None)
        else:
            target = holder or enemy_target(actor, party)
        if not target:
            continue
        if actor.side == "party" and not legendary and lent(actor):
            takes_turn(scene, actor, target)
            session.add_all(combatants)
            if _settle_if_decided(session, encounter, events):
                return
            continue
        if actor.side == "party" and not legendary:
            companion_potion(session, actor, events)  # a bonus action: the turn goes on
            companion_oath(scene, actor, target)
        if actor.side == "party" and (
            companion_heals(session, actor, party, events)
            or companion_tactics(session, encounter, actor, combatants, events, acted)
        ):
            _remove_condition(actor, "hidden")  # casting gives you away
            session.add(actor)
            continue
        if (
            actor.side == "enemy"
            and enemy_key(actor) in CASTERS
            and "silenced" not in _conditions(actor)
            and not _resources_of(actor).get("breath_used")
            and (
                swallows(session, party, events, actor, dodged)
                or (
                    enemy_key(actor) == "mage"
                    and counterspell(session, party, events, actor, dodged)
                )
            )
        ):
            fizzled = _resources_of(actor)
            fizzled["breath_used"] = True
            actor.resources_json = json.dumps(fizzled)
            session.add(actor)
            session.add_all(party)
            continue
        hp_before = {item.id: item.current_hp for item in party}
        if actor.side == "enemy" and enemy_heals(
            actor, [item for item in combatants if item.side == "enemy"], events
        ):
            session.add_all([item for item in combatants if item.side == "enemy"])
            continue
        if (
            actor.side == "enemy"
            and not legendary
            and not ("silenced" in _conditions(actor) and enemy_key(actor) in CASTERS)
            and dragon_breath(actor, party, events, bodily=_bodily_saves(session, actor, party))
        ):
            for item in party:
                lost = hp_before.get(item.id, item.current_hp) - item.current_hp
                if lost:
                    concentration_check(item, lost, _con_save(session, item), combatants, events)
            for item in party:
                _stays_up(session, item, events, scene)
            for item in combatants:
                session.add(item)
            for item in party:
                session.add(item)
                if item.character_id and (character := session.get(Character, item.character_id)):
                    character.current_hp = item.current_hp
                    session.add(character)
            session.add(actor)
            continue
        strikes = (
            1
            if legendary or {"sluggish", "abjured", "dazed"} & set(_conditions(actor))
            else attacks_for(actor)
            if actor.side == "enemy"
            else 1 + _more_swings(session, actor)
        )
        if actor.side == "party" and is_creature(actor):
            strikes = max(1, int(_resources_of(actor).get("swings", 1)))
        stung = pricked = False
        target = draws_fire(actor, target, party, melee=strikes_up_close(actor))
        for swing in range(strikes):
            if swing:
                _remove_condition(actor, "hidden")  # the first swing gives you away
            if swing and (target.defeated or target.current_hp <= 0):
                standing = [
                    item
                    for item in combatants
                    if item.side != actor.side and not item.defeated and item.current_hp > 0
                ]
                if not standing:
                    break
                target = (
                    enemy_target(actor, standing)
                    if actor.side == "enemy"
                    else min(standing, key=lambda item: item.current_hp)
                )
                if target is None:
                    break
            melee = strikes_up_close(actor)
            good, bad = swing_edges(
                actor,
                target,
                combatants,
                melee=melee,
                ranged=not melee,
                shot=not melee,
                blurred=target.id in blurred,
            )
            if actor.side == "enemy" and (
                shield := protector(target, combatants, _sheet_of(session), "protection", dodged)
            ):
                bad.append("Protected")
                events.append(f"{shield.name}'s shield covers {target.name} (Protection).")
            if actor.side == "party" and "reckless" in _conditions(actor):
                good.append("Reckless")
            if actor.side == "enemy":
                slippery(target, good)
            if actor.side == "enemy" and not bad:
                evens_out(scene, target, good)
                if dodge := spoils(scene, actor, target):
                    bad.append(dodge)
            if actor.side == "enemy" and out_of_reach(actor, target, melee, events):
                continue
            if actor.side == "enemy" and slips_the_eye(session, actor, target, events):
                continue
            if actor.side == "enemy":
                meets_the_charge(scene, actor, target, melee=melee)
                if encounter.status != "active":
                    return
                if actor.defeated:
                    break
            bonus = _swing_bonus(actor) + hold_on(actor, target) + lingering_penalty(actor)
            bonus += attack_shift(actor, target, roll_formula) + keen(actor)[0]
            attack = roll_swing(bonus, good, bad, roll=roll_formula)
            _remove_condition(actor, "sapped")
            if actor.side == "party":
                _remove_condition(target, "lit")
                drop_ward(actor, None)
            if actor.side == "party" and "distracted" in _conditions(target):
                _remove_condition(target, "distracted")
                events.append(
                    f"{actor.name} takes the opening and attacks {target.name} with advantage."
                )
                session.add(target)
            defense = _effective_defense(target) + cover(target, melee=melee)
            if "inspired" in _conditions(actor) and attack.rolls[0] != 1 and attack.total < defense:
                spark = roll_formula(str(_resources_of(actor).get("inspiration_die", "1d6"))).total
                attack = replace(attack, total=attack.total + spark)
                _remove_condition(actor, "inspired")
                events.append(f"Bardic Inspiration gives {actor.name} {spark} more to hit.")
            natural = attack.rolls[0] if attack.rolls else 10
            lands = natural == 20 or (natural != 1 and attack.total >= defense)
            struck = session.get(Character, target.character_id) if target.character_id else None
            if (
                lands
                and actor.side == "enemy"
                and struck
                and parries(
                    struck,
                    target,
                    attack_total=attack.total,
                    defense=defense,
                    natural=natural,
                    melee=melee,
                    used=dodged,
                )
            ):
                lands = False
                events.append(f"{target.name} turns the blow aside (Defensive Duelist).")
            if lands and actor.side == "enemy" and natural != 20:
                lands = not shield_reaction(session, target, attack.total, defense, dodged, events)
            if lands and actor.side == "enemy" and image_takes_it(target, events, roll_formula):
                lands = False
            if lands and actor.side == "enemy" and turned_aside(
                scene, actor, target, total=attack.total, defense=defense, natural=natural
            ):  # fmt: skip
                lands = False
                if encounter.status != "active":
                    return
            friend = session.get(Character, actor.character_id) if actor.character_id else None
            if not lands and actor.side == "party":
                lands = rescues(
                    scene, actor, friend, target, total=attack.total, defense=defense,
                    natural=natural,
                )  # fmt: skip
            if lands and actor.side == "party" and natural >= _crits_on(session, actor):
                natural = 20
            if lands:
                if helpless_hit(target, melee=melee):
                    natural = 20  # struck up close, someone helpless takes a critical hit
                rolled = sapped = 0
                turned = natural == 20 and bool(
                    (_resources_of(target).get("dex_save") or {}).get("crit_proof")
                )
                if turned:
                    events.append(f"{target.name}'s adamantine armor turns a killing blow aside.")
                elif natural == 20:
                    events.append(f"{actor.name} lands a critical hit!")
                rolled = _weapon_damage(
                    session,
                    actor,
                    actor.damage_formula,
                    critical=natural == 20 and not turned,
                    first=swing == 0,
                )
                rolled = blow_weakened(actor, swarm_damage(actor, rolled), roll_formula)
                damage = _after_resistance(target, rolled + minotaur_charge(actor, events))
                if actor.side == "enemy" and target.side == "party" and not stung:
                    stung = True  # one sting a turn
                    damage += toxin_damage(
                        actor,
                        target,
                        *_hero_save(session, target, "constitution", "poison"),
                        events,
                    )
                if actor.side == "enemy" and target.side == "party":
                    more, sapped = rider_damage(
                        session, actor, target, events,
                        critical=natural == 20 and not turned, stung=pricked,
                    )  # fmt: skip
                    damage += more
                    pricked = True
                sneaked = "weapon_attack"
                if actor.side == "party" and target.side == "enemy":
                    damage += marked_bonus(actor, target, roll_formula)
                    if "raging" in _conditions(actor):
                        damage += rage_damage(_character_level(session, actor))
                    damage += (
                        0
                        if _holding_magic(session, actor)
                        else paladin_smite(_character_class(session, actor), actor, target, events)
                    )
                    if _character_class(session, actor) == "Rogue" and sneak_attack_ready(
                        actor, target, combatants
                    ):
                        sneak = roll_formula(
                            f"{1 + (_character_level(session, actor) - 1) // 2}d6"
                        ).total
                        damage += sneak
                        sneaked = "sneak_attack"
                        events.append(f"{actor.name} finds an opening: +{sneak} (Sneak Attack).")
                    damage = _typed(session, actor, target, damage, "weapon_attack", events)
                    damage += blow(
                        scene, actor, friend, target, action=sneaked, critical=natural == 20,
                        so_far=damage,
                    )  # fmt: skip
                if target.side == "party" and actor.side == "enemy":
                    damage = lessened(session, target, damage, dodged, events, melee=melee)
                    damage = softened(scene, actor, target, damage, melee=melee)
                    damage = spared(target, damage, combatants, events)
                    if damage > 0 and (
                        guard := protector(
                            target, combatants, _sheet_of(session), "interception", dodged
                        )
                    ):
                        level = _character_level(session, guard)
                        taken_off = min(
                            damage, roll_formula("1d10").total + proficiency_bonus(level)
                        )
                        damage -= taken_off
                        events.append(
                            f"{guard.name} steps in and takes {taken_off} off the blow "
                            "(Interception)."
                        )
                    if struck and (soaked := armor_soak(struck, damage)):
                        damage -= soaked
                        events.append(
                            f"{target.name}'s plates take {soaked} off it (Heavy Armor Master)."
                        )
                    damage = ward_absorb(target, damage, events)
                before = damage
                if target.side == "party":
                    damage = uncanny_dodge(
                        _character_class(session, target),
                        _character_level(session, target),
                        target,
                        damage,
                        dodged,
                    )
                dodged_to = damage
                if actor.side == "party" and target.side == "enemy":
                    damage += _enchanted(session, actor, target, natural, natural == 20, events)
                    if friend:
                        damage += extra_damage(actor, friend, natural=natural, roll=roll_formula)[0]
                        damage += after_hit(
                            actor,
                            friend,
                            target,
                            key=enemy_key(target),
                            critical=natural == 20,
                            events=events,
                        )
                if damage > 0:
                    blurred.discard(target.id)  # a wound spoils the illusion until next round
                killed = actor.side == "enemy" and massive_damage_kills(target, damage)
                stood_at = target.current_hp
                if target.side == "enemy":
                    strike(target, damage)
                else:
                    target.current_hp = max(0, target.current_hp - damage)
                    _woken(target)
                if killed:
                    _killed_outright(session, encounter, target, actor.name, events)
                events.append(hit_line(actor.name, target.name, damage))
                stayed(session, encounter.campaign_id, target, events, melee=melee)
                if target.side == "party" and dodged_to < before:
                    events.append(
                        f"{target.name} twists aside and takes only half (Uncanny Dodge)."
                    )
                if target.side == "party":
                    if damage > 0:
                        laughs(session, target, events)
                    _stays_up(session, target, events, scene)
                    concentration_check(
                        target, damage, _con_save(session, target), combatants, events
                    )
                    for item in combatants:
                        session.add(item)
                if actor.side == "enemy":
                    loses_temper(session, target, damage, events)
                    _monster_hit(session, actor, target, damage, events, sapped=sapped)
                    if melee:
                        retort(target, actor, events, roll_formula)
                    slips_away(scene, target, stood_at)
                    rebuke(session, encounter, target, actor, combatants, dodged, events)
                    session.add_all([actor, target])
                    answered(scene, actor, target, hit=True, melee=melee)
                    guardian(scene, actor, target)
                if actor.side == "party" and target.side == "enemy":
                    landed(scene, actor, friend, target, action=sneaked, total=attack.total)
                    vow_passes(scene, target)
                    _weapon_mastery(
                        session, encounter, actor, target, "weapon_attack", events, hit=True
                    )
                session.add(target)
                if target.character_id:
                    character = session.get(Character, target.character_id)
                    if character:
                        character.current_hp = target.current_hp
                        session.add(character)
            else:
                events.append(f"{actor.name} misses {target.name}.")
                if actor.side == "enemy":
                    answered(scene, actor, target, hit=False, melee=melee)
                else:
                    missed(scene, actor, target)
            if encounter.status != "active":
                return
            if actor.defeated or actor.current_hp <= 0:
                break  # burned by what it struck
        if actor.side == "enemy":
            avenged(scene, actor)
            if encounter.status != "active":
                return
        elif not is_creature(actor) and beast_of(actor, combatants) is not None:
            master = session.get(Character, actor.character_id)
            foes = [item for item in combatants if item.side == "enemy" and not item.defeated]
            prey = next((item for item in foes if item.lane == "front"), None) or (
                foes[0] if foes else None
            )
            if master is not None and prey is not None:
                beast_strikes(scene, actor, master, prey)
        _remove_condition(actor, "hidden")
        if not legendary:
            if "restrained" not in holds(actor):
                _remove_condition(actor, "restrained")
            if actor.side == "enemy":
                _remove_condition(actor, "hindered")  # only until the end of its next turn
                _remove_condition(actor, "opened")
                _remove_condition(actor, "dazed")
            if actor.side == "party":
                _remove_condition(actor, "prone")  # up again: standing costs only movement
        session.add(actor)
    _shaken_off(session, combatants, acted, events)
    if _settle_if_decided(session, encounter, events) and encounter.status != "active":
        return
    if hands and not opening:  # a whole round, and none of the player's people could do a thing
        up = any(item.current_hp > 0 for item in combatants if item is hero or item.id in hands)
        if up and _again < FROZEN_ROUNDS:
            _run_automatic_turns(session, encounter, events, _again=_again + 1)
        else:
            _resolve_without_hero(session, encounter, events)
        return
    if opening:
        _remove_condition(protagonist, "prone")  # up on their feet as their own turn begins
        session.add(protagonist)
        encounter.turn_index = protagonist_index
        encounter.updated_at = now_utc()
        session.add(encounter)
        if style.is_true():
            _settle_if_decided(session, encounter, events)
        _frozen_hero(session, encounter, protagonist, events)
        return
    for item in combatants:
        if item.side == "party" and "terrified" in _conditions(item):
            shake_off_dread(item, _hero_save(session, item, "wisdom", "fear"), events)
            session.add(item)
    protagonist.conditions_json = json.dumps(
        [
            condition
            for condition in _conditions(protagonist)
            if condition
            not in {
                "dodging",
                "shielded",
                "hindered",
                "reckless",
                "steady",
                "prone",  # the hero stands up as their turn begins
            }
        ]
    )
    wipe_turn(combatants)
    new_round(combatants, events)
    lashes_out(combatants, events, roll_formula)
    hero_turn(scene, protagonist)
    for item in combatants:
        new_turn(item)
        another_round(item)
        if "heroic" in _conditions(item):
            give_vigor(item, int((holds(item).get("heroic") or {}).get("amount", 1)))
    fresh = _resources_of(protagonist)
    if any(
        [fresh.pop(flag, None) is not None for flag in ("bonus_used", "surge_ready", SLOT_SPENT)]
    ):
        protagonist.resources_json = json.dumps(fresh)
    for item in combatants:
        if "distracted" in _conditions(item):
            _remove_condition(item, "distracted")  # Help lasts until the hero's next turn
            session.add(item)
    encounter.round_number += 1
    encounter.turn_index = next(
        (index for index, item in enumerate(combatants) if item.id == protagonist.id), 0
    )
    encounter.updated_at = now_utc()
    session.add(protagonist)
    if style.is_true() and not _settle_if_decided(session, encounter, events):
        if protagonist.current_hp == 0 and not _is_dying(protagonist):
            # Stable but unconscious: the hero has no turn, so the rest of the fight plays out.
            _resolve_without_hero(session, encounter, events)
            return
    _frozen_hero(session, encounter, protagonist, events)


def _shaken_off(
    session: Session, combatants: Sequence[Combatant], acted: set[int], events: list[str]
) -> None:
    """At the end of their turns, foes try to shake off what holds them."""
    for item in combatants:
        if item.side == "enemy" and (item.id or 0) in acted:
            shake_off(item, events, roll_formula)
            session.add(item)


def _takes_the_turn(actor: Combatant, hero: Combatant) -> bool:
    """Whether there's anything for the player to do in this one's turn."""
    if actor.defeated:
        return False
    if actor.current_hp <= 0:
        return actor is hero and style.is_true() and _is_dying(actor)
    return not by_hand.HELPLESS & set(_conditions(actor))


def _round_ends(
    session: Session,
    encounter: Encounter,
    combatants: list[Combatant],
    hands: set[int],
    events: list[str],
) -> None:
    """The hero's place in the order has come round again, and the player plays more than the hero. What's ready
    again at the start of somebody's own turn waits for that turn."""
    rest = [item for item in combatants if item.id not in hands]
    for item in rest:
        if item.side == "party" and "terrified" in _conditions(item):
            shake_off_dread(item, _hero_save(session, item, "wisdom", "fear"), events)
        new_turn(item)
    wipe_turn(rest)
    new_round(combatants, events)
    lashes_out(combatants, events, roll_formula)
    for item in combatants:
        another_round(item)
        if "heroic" in _conditions(item):
            give_vigor(item, int((holds(item).get("heroic") or {}).get("amount", 1)))
        _remove_condition(item, "distracted")
        session.add(item)
    encounter.round_number += 1


def _turn_begins(session: Session, scene: Scene, actor: Combatant, events: list[str]) -> None:
    if "terrified" in _conditions(actor):
        shake_off_dread(actor, _hero_save(session, actor, "wisdom", "fear"), events)
    for state in ("dodging", "shielded", "hindered", "reckless", "steady", "prone"):
        _remove_condition(actor, state)
    wipe_turn([actor])
    hero_turn(scene, actor)
    new_turn(actor)
    fresh = _resources_of(actor)
    for flag in ("bonus_used", "surge_ready", SLOT_SPENT):
        fresh.pop(flag, None)
    actor.resources_json = json.dumps(fresh)
    session.add(actor)


FROZEN_ROUNDS = 10  # a minute, by the book


def lose_turn(
    session: Session, item: Combatant, events: list[str], *, dice: RandomSource | None = None
) -> bool:
    """A paralyzed hero loses their turn, then makes a Constitution save to shake it off. So does one whom
    Cackle Fever has set laughing."""
    if item.current_hp <= 0 or not {"paralyzed", "laughing"} & set(_conditions(item)):
        return False
    if "paralyzed" not in _conditions(item):
        save = _save_total(*_hero_save(session, item, "constitution", ""), dice)
        events.append(f"{item.name} is helpless with laughter, and the turn is lost.")
        if save >= LAUGH_DC:
            _remove_condition(item, "laughing")
            events.append(f"{item.name} gets their breath back.")
        return True
    held = _resources_of(item)
    rounds = int(held.get("paralyzed_rounds", 0)) + 1
    events.append(f"{item.name} can't move, and the turn is lost.")
    dc = int(held.get("paralyzed_dc", GHOUL_DC))
    if (
        rounds >= FROZEN_ROUNDS
        or _save_total(*(save := _hero_save(session, item, "constitution", "")), dice) >= dc
        or second_try(item, save[0], dc, events, dice=dice)
    ):
        _remove_condition(item, "paralyzed")
        held.pop("paralyzed_rounds", None)
        events.append(f"Feeling floods back into {item.name}'s limbs.")
    else:
        held["paralyzed_rounds"] = rounds
    item.resources_json = json.dumps(held)
    return True


def _frozen_hero(
    session: Session, encounter: Encounter, hero: Combatant, events: list[str]
) -> None:
    """If the hero can't move when their turn comes, the fight goes on around them."""
    if encounter.status != "active" or not lose_turn(session, hero, events):
        return
    session.add(hero)
    session.flush()
    _run_automatic_turns(session, encounter, events)


def confused_turn(
    foe: Combatant,
    everyone: Sequence[Combatant],
    events: list[str],
    *,
    dice: RandomSource | None = None,
) -> bool:
    """Confusion, by the book's d10: 1 to 6 it does nothing useful, 7 or 8 it swings at whoever
    is nearest, friend or foe, 9 or 10 it acts as it likes. True if its turn is lost."""
    if "confused" not in _conditions(foe):
        return False
    roll = roll_formula("1d10", random_source=dice).total
    lost = roll <= 8
    if roll <= 6:
        events.append(f"{foe.name} wanders in confusion and loses the turn.")
    elif roll <= 8:
        near = [
            item
            for item in everyone
            if item is not foe
            and not item.defeated
            and item.current_hp > 0
            and item.side == "enemy"
        ]
        if near:
            victim = near[
                roll_formula(f"1d{max(2, len(near))}", random_source=dice).total % len(near)
            ]
            hurt = roll_formula(foe.damage_formula, random_source=dice).total
            victim.current_hp = max(0, victim.current_hp - hurt)
            victim.defeated = victim.current_hp == 0
            _woken(victim)
            events.append(
                f"{foe.name} lashes out in confusion at {victim.name} for {hurt} damage"
                + (", and drops it." if victim.defeated else ".")
            )
        else:
            events.append(f"{foe.name} swings wildly at the air and loses the turn.")
    return lost


def webbed_turn(foe: Combatant, events: list[str], *, dice: RandomSource | None = None) -> bool:
    """A foe stuck in a web or in vines either tears at them, which takes its turn, or fights on
    where it is with disadvantage. True if its turn is lost."""
    facts = holds(foe).get("restrained") or {}
    if "restrained" not in _conditions(foe) or facts.get("lasts") != "tear":
        return False
    if roll_formula("1d2", random_source=dice).total == 2:
        return False
    spell = str(facts.get("label") or "the web")
    pull = roll_formula("1d20", random_source=dice).total + foe_save_bonus(foe, "strength")
    if pull >= int(facts.get("dc", 13)):
        _remove_condition(foe, "restrained")
        events.append(f"{foe.name} spends its turn tearing free of {spell}.")
    else:
        events.append(f"{foe.name} strains against {spell} and stays stuck.")
    return True


def _woken(item: Combatant) -> None:
    """A wound or a good shake ends a sleep, and ends Hypnotic Pattern's staring."""
    for state in ("sleeping", "entranced"):
        _remove_condition(item, state)


# Kinds with the wits to shake a sleeping friend awake.
WAKERS = frozenset({"humanoid", "giant", "fiend", "fey", "celestial", "dragon", "monstrosity"})


def wakes_a_friend(
    foe: Combatant,
    everyone: Sequence[Combatant],
    events: list[str],
    *,
    dice: RandomSource | None = None,
) -> bool:
    """Half the time, a foe with its wits about it spends its turn shaking a sleeper awake."""
    sleeper = next(
        (
            item
            for item in everyone
            if item is not foe
            and item.side == "enemy"
            and not item.defeated
            and {"sleeping", "entranced"} & set(_conditions(item))
        ),
        None,
    )
    if sleeper is None or kind_of(enemy_key(foe)) not in WAKERS:
        return False
    if roll_formula("1d2", random_source=dice).total == 2:
        return False
    dreaming = "sleeping" in _conditions(sleeper)
    _woken(sleeper)
    events.append(
        f"{foe.name} spends its turn shaking {sleeper.name} "
        + ("awake." if dreaming else "out of it.")
    )
    return True


def hit_die_of(character: Character) -> str:
    return f"1d{int(CLASSES[character.character_class]['hit_die'])}"


def pole_formula(character: Character) -> str:
    """Polearm Master's butt end: 1d4 and the ability the weapon uses."""
    lift = score_modifier(character, weapon_ability(character))
    return f"1d4{lift:+d}" if lift else "1d4"


def poison_doses(character: Character) -> int:
    used = int(json.loads(character.resources_json or "{}").get(POISON_USES, 0))
    return max(0, proficiency_bonus(character.level) - used)


def feat_actions(character: Character) -> list[str]:
    """Fight actions that come from feats."""
    feats = feats_of(character.resources_json)
    found = []
    if "polearm_master" in feats and weapon_of(character)[0] in POLES:
        found.append("pole_strike")
    if "poisoner" in feats and carries_poisoners_kit(character) and poison_doses(character):
        found.append("poison_blade")
    dice_left = int(
        json.loads(character.resources_json or "{}").get("hit_dice", character.level) or 0
    )
    if "durable" in feats and dice_left > 0:
        found.append("speedy_recovery")
    return found


def bardic_die(level: int) -> str:
    return "1d12" if level >= 15 else "1d10" if level >= 10 else "1d8" if level >= 5 else "1d6"


def _action_roll_formula(actor: Combatant, definition: dict[str, object]) -> str:
    kind = definition["kind"]
    if kind in {"heal"}:
        return str(definition["effect"])
    if kind in {"auto_damage", "area_damage"}:
        return str(definition["damage"])
    if kind == "attack":
        edge = int(str(definition.get("edge") or 0))
        return f"1d20{_swing_bonus(actor) + lingering_penalty(actor) + keen(actor)[0] + edge:+d}"
    return "1d20"


# What anyone can do in a fight: listed last, after what this hero does best.
TACTICS = frozenset(
    {"move_lane", "dodge", "shove", "grapple", "help", "study", "disengage", "hide", "flee",
     "demand_surrender", "surrender"}
)  # fmt: skip
# How the log tells an action that only lays a state on somebody ('' when more is told later).
STATE_LINES = {
    "action_surge": "",
    "bardic_inspiration": "{who} finds the words {whom} needs: a die to add when a roll falls short.",
    "dodge": "{who} keeps moving, hard to pin down (Dodge).",
    "innate_sorcery": "Magic wakes in {who}: spell attacks have advantage (Innate Sorcery).",
    "patient_defense": "{who} keeps moving, hard to pin down (Patient Defense).",
    "poison_blade": "{who} coats the blade with poison.",
    "coat_with_poison": "{who} coats the blade with a vial of poison.",
    "throw_oil": "Oil runs down {whom}: the next fire will burn it for 5 more.",
    "throw_net": "The net comes down over {whom}.",
    "spill_ball_bearings": "Steel balls roll under {whom}'s feet.",
    "rage": "{who} flies into a rage.",
    "steady_aim": "{who} takes careful aim: advantage on the next attack (Steady Aim).",
}
WEAPON_ATTACKS = frozenset(
    {"weapon_attack", "reckless_attack", "sneak_attack", "cunning_trip", "cunning_withdraw",
     "cunning_poison", "divine_smite", *STRIKES}
)  # fmt: skip
WEAPON_BLOWS = frozenset(
    {
        "weapon_attack",
        "sneak_attack",
        "flurry_of_blows",
        "divine_smite",
        "offhand_attack",
        "pole_strike",
    }
)


EMPOWERED_STRIKES_LEVEL = 6


def _group_name(keys: list[str]) -> str:
    """'a Mage and Orcs', 'Wolves', 'an Ogre': each kind once, in the order they appear."""
    kinds = list(dict.fromkeys(keys))
    parts = [_plural_name(kind) if keys.count(kind) > 1 else _a_name(kind) for kind in kinds]
    if len(parts) > 3:
        return f"{parts[0]} and allies"
    return parts[0] if len(parts) == 1 else f"{', '.join(parts[:-1])} and {parts[-1]}"


def _a_name(key: str) -> str:
    name = str(ENEMIES[key]["name"])
    return f"{'an' if name[0] in 'AEIOU' else 'a'} {name}"


def _plural_name(key: str) -> str:
    from dndllm26.game.fate import PLURAL

    return PLURAL.get(key, f"{ENEMIES[key]['name']}s").title()


# Cantrips a foe saves against: a success means no damage at all (and no condition).
SAVE_NEGATES = frozenset(FLASKS)
SAVE_NEGATE_LINES = {
    "throw_acid": "{foe} jumps clear of the acid.",
    "throw_alchemists_fire": "{foe} jumps clear as the flask bursts into flame.",
    "throw_holy_water": "{foe} jumps clear of the holy water.",
}
# Damage spells a foe saves against for half damage, as in the book (Magic Missile always hits).
HALF_ON_SAVE = frozenset({"breath_weapon"})
SNEAK_ATTACKS = frozenset({"sneak_attack", *CUNNING})
VEX_ATTACKS = frozenset({"weapon_attack", "reckless_attack", *SNEAK_ATTACKS, *STRIKES})

# Bonus actions (as in the 2024 rules): using one leaves the hero their action this turn.
BONUS_ACTIONS = frozenset(
    {
        *(action for action in COMBAT_ACTIONS if is_bonus(action)),
        *BONUS_MOVES,
        "rage",
        "innate_sorcery",
        "second_wind",
        "cunning_action",
        "cunning_hide",
        "bardic_inspiration",
        "lay_on_hands",
        "drink_potion",
        "drink_greater_potion",
        "drink_superior_potion",
        "drink_supreme_potion",
        "quaff",
        "venom_blade",
        "pole_strike",
        "poison_blade",
        "coat_with_poison",
        "speedy_recovery",
        "flurry_of_blows",
        "offhand_attack",
        "steady_aim",
        "patient_defense",
        "step_of_the_wind",
    }
)

FIGHT_FLAGS = (
    "holds",
    "con_mod",
    "interposes",
    "mounted",
    "reached",
    "standing",
    "keen",
    "images",
    "slot_spent",
    "control_used",
    "surge_ready",
    "bonus_used",
    "indomitable_used",
    "concentrating",
    "bastion",
    "sick_of",
    "deals",
    "inspired_by_valor",
    "folk",
    "luck_most",
    "path_resist",
    "shelter",
    "ward_most",
    "wild_ac",
    "wild_form",
    "run_up",
    "lent_shape",
    "storm",
    "windy",
    "venom",
    "area_spell_used",
    "strike_spell_used",
    "dex_save",
    "gear",
    "paralyzed_dc",
    "paralyzed_rounds",
    "inspiration_die",
    "charging",
    "slammed",
    "sworn_hit",
    "cleave_ready",
    "path_turn",
    "hero_level",
    "dark",
    "warding",
    "reflexes_used",
    "hero_class",
    "traits",
    "second_try",
)
CARRIED_IN_FIGHT = frozenset({*FIGHT_FLAGS, "arcane_ward", "portents"})


def weather_effects(weather: str, location: str) -> set[str]:
    """What the sky does to a fight. It only matters in the open air."""
    from dndllm26.game.open_air import effects

    return effects(weather, location)


def _int_mod(session: Session, combatant: Combatant) -> int:
    character = session.get(Character, combatant.character_id) if combatant.character_id else None
    return score_modifier(character, "intelligence") if character else 0


def _weapon_damage(
    session: Session,
    actor: Combatant,
    formula: str,
    *,
    critical: bool,
    first: bool = True,
    offhand: bool = False,
    dice: RandomSource | None = None,
) -> int:
    """Weapon dice as this fighter's feats and style have them fall."""
    character = session.get(Character, actor.character_id) if actor.character_id else None
    if character is None or actor.side != "party":
        total = roll_formula(formula, random_source=dice).total
        return total + (
            roll_formula(dice_only(formula), random_source=dice).total if critical else 0
        )
    beast = "wild_shape" in _conditions(actor)
    grip = grip_of(character, beast=beast)
    if offhand and (second := offhand_weapon(character)):
        grip = Grip(weapon_type(second[0]))
    return blow_bonus(actor, partial(roll_formula, random_source=dice)) + weapon_roll(
        formula,
        feats=() if beast else feats_of(actor.resources_json),
        steady=knows_style(actor.resources_json, "great_weapon_fighting"),
        grip=grip,
        critical=critical,
        first=first,
        roll=roll_formula,
        dice=dice,
    )


def counterspell(
    session: Session,
    party: list[Combatant],
    events: list[str],
    caster: Combatant,
    used: set[int],
) -> bool:
    """A hero with Counterspell ready spends a 3rd-level slot; the foe's spell comes to nothing
    unless it makes a Constitution save. An Arcane Trickster of level 17 can steal it outright."""
    for item in party:
        thief = session.get(Character, item.character_id) if item.character_id else None
        if (
            thief is None or thief.level < 17 or (item.id or 0) in used or item.current_hp <= 0
            or subclass_of(item.resources_json) != "arcane_trickster"
            or not pay_pool(item, thief, (("spell_thief", 1),))
        ):  # fmt: skip
            continue
        used.add(item.id or 0)
        scene = Scene(session, None, party, events, roll_formula)  # type: ignore[arg-type]
        if foe_saves(scene, caster, "intelligence", spell_numbers(thief)[1]):
            events.append(f"{item.name} reaches for {caster.name}'s spell, but can't hold it.")
            continue
        events.append(f"{item.name} steals the spell off {caster.name}'s lips (Spell Thief).")
        return True
    for item in party:
        ready = _reaction_slot(session, item, "counterspell", used)
        if ready is None:
            continue
        character, sheet, slot = ready
        _spend_reaction(item, sheet, slot, used)
        mend_ward(item, int(slot), events)
        dc = spell_numbers(character)[1]
        if roll_formula("1d20").total + foe_save_bonus(caster, "constitution") >= dc:
            events.append(f"{item.name} tries a Counterspell, but {caster.name} casts through it.")
            return False
        events.append(f"{item.name} snuffs out {caster.name}'s spell with Counterspell.")
        return True
    return False


def _mark_darkness(session: Session, campaign_id: int, encounter: Encounter) -> None:
    """Underground, or outdoors at night, with no light: heroes without darkvision fight blind."""
    from dndllm26.game.clock import current_time
    from dndllm26.game.darkness import is_dark, party_has_light, sees_in_dark

    state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first()
    _day, time_of_day = current_time(session, campaign_id)
    below = delves.dark_in_there(session, campaign_id)
    if not (
        is_dark(state.current_location if state else "", time_of_day) if below is None else below
    ):
        return
    session.flush()
    party = [item for item in _combatants(session, encounter.id) if item.side == "party"]
    characters = [session.get(Character, item.character_id) for item in party if item.character_id]
    sky = about_us(session, campaign_id)
    if party_has_light((json.loads(c.inventory_json or "[]") for c in characters if c), sky):
        return
    if has_light(session, campaign_id):
        return
    gifted = sees_by_magic(session, campaign_id)
    blind = []
    for item in party:
        character = session.get(Character, item.character_id) if item.character_id else None
        from dndllm26.game.wondrous import sees_in_dark_with

        if (
            character
            and character.id not in gifted
            and not sees_in_dark(character.ancestry)
            and not sees_in_dark_with(character)
            and not sees_by_path(character)
            and not fights_in_the_dark(character)
        ):
            _add_condition(item, "in_darkness")
            session.add(item)
            blind.append(item.name)
    if blind:
        _record_combat_events(
            session,
            campaign_id,
            encounter.id,
            [
                f"It's dark and no one carries a light: {', '.join(blind)} fight blind: disadvantage on their attacks, and foes who see in the dark have advantage on them."
            ],
        )


def _party_snuck_up(session: Session, campaign_id: int) -> bool:
    """True if the last roll in the campaign was a successful Stealth check: the foes are surprised."""
    last = session.exec(
        select(DiceRoll).where(DiceRoll.campaign_id == campaign_id).order_by(DiceRoll.id.desc())
    ).first()
    if last is None or last.outcome != "success" or last.pending_roll_id is None:
        return False
    pending = session.get(PendingRoll, last.pending_roll_id)
    if not (pending and (pending.skill or "").casefold() == "stealth"):
        return False
    moves_since = session.exec(
        select(Turn.id).where(
            Turn.campaign_id == campaign_id,
            Turn.speaker == "Player",
            Turn.created_at > last.created_at,
        )
    ).all()
    return len(moves_since) <= 1  # the sneak, then at most the move that starts the fight


def companion_tactics(
    session: Session,
    encounter: Encounter,
    actor: Combatant,
    combatants: list[Combatant],
    events: list[str],
    acted: set[int] | None = None,
) -> bool:
    """A companion's class moves. True if it spent its turn on one (no attack follows)."""
    character = session.get(Character, actor.character_id) if actor.character_id else None
    if character is None or character.role == "protagonist" or actor.current_hp <= 0:
        return False
    klass = character.character_class
    resources = normalise_resources(klass, character.level, _resources_of(actor))
    uses = resources.setdefault("class_uses", {})

    def save() -> None:
        actor.resources_json = character.resources_json = json.dumps(resources)
        session.add(actor)
        session.add(character)

    # Bonus actions first: they don't use up the attack.
    if klass == "Barbarian" and "raging" not in _conditions(actor) and int(uses.get("rage", 0)) > 0:
        uses["rage"] = int(uses["rage"]) - 1
        _add_condition(actor, "raging")
        save()
        events.append(f"{actor.name} flies into a rage.")
        on_rage(Scene(session, encounter, combatants, events, roll_formula), actor, character)
    if (
        klass == "Barbarian"
        and character.level >= 3
        and "raging" in _conditions(actor)
        and subclass_of(actor.resources_json) == "berserker"
        and actor.current_hp * 2 > actor.max_hp
    ):
        _add_condition(actor, "reckless")  # what a Frenzy asks for
    if (
        klass == "Fighter"
        and actor.current_hp * 2 < actor.max_hp
        and int(uses.get("second_wind", 0)) > 0
    ):
        uses["second_wind"] = int(uses["second_wind"]) - 1
        healed = min(actor.max_hp - actor.current_hp, roll_formula(f"1d10+{character.level}").total)
        actor.current_hp += healed
        save()
        events.append(f"{actor.name} catches a Second Wind and recovers {healed} HP.")
    if companion_casts(
        session, encounter, actor, character, combatants, events, roll=roll_formula, acted=acted
    ) or companion_cantrip(
        session, encounter, actor, character, combatants, events, roll=roll_formula, acted=acted
    ):
        copy_back(actor, character)
        _settle_if_decided(session, encounter, events)
        return True
    return False


def companion_oath(scene: Scene, actor: Combatant, target: Combatant) -> None:
    """A paladin companion calls on their oath against a big foe: it costs no action."""
    character = scene.sheet(actor)
    if character is None or character.role == "protagonist" or target.max_hp < BIG_FOE_HP:
        return
    path = subclass_of(actor.resources_json)
    key = {"devotion": "sacred_weapon", "vengeance": "vow_of_enmity"}.get(path or "")
    if key and character.level >= 3 and offered(key, character, actor, scene.everyone):
        path_act(scene, actor, character, key, target, 0)


def _holding_magic(session: Session, actor: Combatant) -> bool:
    from dndllm26.game.companion_orders import holding_magic

    return holding_magic(session.get(Character, actor.character_id) if actor.character_id else None)


def paladin_smite(
    character_class: str,
    actor: Combatant,
    target: Combatant,
    events: list[str],
    *,
    dice: RandomSource | None = None,
) -> int:
    """A paladin companion spends a slot on Divine Smite, but only against a big foe."""
    if character_class != "Paladin" or target.max_hp < BIG_FOE_HP:
        return 0
    resources = _resources_of(actor)
    slot = slot_for(resources.get("spell_slots", {}), "1")
    if not slot:
        return 0
    resources["spell_slots"][slot] -= 1
    actor.resources_json = json.dumps(resources)
    extra = roll_formula(
        smite_dice("divine_smite", target, int(slot) - 1), random_source=dice
    ).total
    events.append(f"{actor.name} smites with holy light for {extra} more.")
    return extra


def ward_absorb(target: Combatant, damage: int, events: list[str]) -> int:
    """Wards soak damage first, an abjurer's own and a Bastion of Law, then temporary hit points.
    A potted plant takes it twice over."""
    states = _conditions(target)
    if "plant" in states:
        damage *= 2
    if "proof" in states:
        damage //= 2
    resources = _resources_of(target)
    resources.setdefault("arcane_ward", int(resources.get("ward_most", 0)))
    for key, label in (("arcane_ward", "Arcane Ward"), ("bastion", "Bastion of Law")):
        ward = int(resources.get(key, 0))
        if ward <= 0 or damage <= 0:
            continue
        soaked = min(ward, damage)
        resources[key] = ward - soaked
        damage -= soaked
        events.append(
            f"{target.name}'s {label} absorbs {soaked}"
            + (" and breaks." if resources[key] == 0 else ".")
        )
        target.resources_json = json.dumps(resources)
    damage, cushioned = soak(resources, damage)
    if cushioned:
        target.resources_json = json.dumps(resources)
        events.append(f"{target.name}'s temporary hit points soak up {cushioned}.")
        worn_through(target, events)
    return damage


def hero_fight_damage(character: Character) -> str:
    """The hero's weapon damage in a fight: dice, ability, magic and fighting style."""
    magic = worn_bonuses(character)
    return hero_damage(character, magic["damage"] + style_damage_bonus(character))


def hero_fight_attack(character: Character) -> int:
    """The hero's to-hit with a weapon: Dexterity for a bow, Strength for an axe. Spells have a
    bonus of their own (casting.spell_numbers)."""
    magic = worn_bonuses(character)
    from dndllm26.game.weapons import proficient

    return (
        score_modifier(character, weapon_ability(character))
        + (proficiency_bonus(character.level) + mastery(character) if proficient(character) else 0)
        + magic["attack"]
        + style_attack_bonus(character)
    )


def _stays_up(
    session: Session, target: Combatant, events: list[str], scene: Scene | None = None
) -> None:
    """A half-orc's Relentless Endurance, then the Boon of Recovery, then what paths do about it.
    A creature without a sheet is simply gone."""
    if is_creature(target):
        if target.current_hp <= 0 and not target.defeated:
            target.defeated = True
            events.append(f"{target.name} falls.")
        return
    relentless_endurance(session, target, events)
    character = session.get(Character, target.character_id) if target.character_id else None
    if target.current_hp <= 0 and (_resources_of(target).get("fated") or {}).get("fates"):
        held = _resources_of(target)
        held["fated"] = {**held["fated"], "fates": int(held["fated"]["fates"]) - 1}
        target.resources_json = json.dumps(held)
        target.current_hp, target.defeated = target.max_hp, False
        target.death_successes = target.death_failures = 0
        events.append(f"The Fates pull a thread: that never happened. {target.name} stands unhurt.")
    if character is not None and target.side == "party":
        second_life(target, character, events)
        if scene is not None:
            keeps_up(scene, target)
    if target.current_hp <= 0:
        leave_shape(target, events)


def _sheet_of(session: Session) -> Callable[[Combatant], Character | None]:
    """How to look up a fighter's sheet."""
    return lambda item: session.get(Character, item.character_id) if item.character_id else None


def gear_flags(character: Character) -> dict[str, bool]:
    """What worn magic does by itself in a fight, looked up once as it begins."""
    flags = {
        trait: True
        for trait in ("blur", "free_action", "steadies", "double_speed")
        if wears(character, trait)
    }
    flags |= gear_notes(character)
    if "speedy" in feats_of(character.resources_json) or picked(character, "escape_the_horde"):
        flags["double_speed"] = True  # parting swings miss more
    if "charger" in feats_of(character.resources_json):
        flags["charges"] = True
    if is_ranged(character) or (
        character.role != "protagonist" and character.character_class in CANTRIPS_KNOWN
    ):
        flags["shoots"] = True
    return flags


def _gear(combatant: Combatant, trait: str) -> bool:
    return bool((_resources_of(combatant).get("gear") or {}).get(trait))


def _enchanted(
    session: Session,
    actor: Combatant,
    target: Combatant,
    natural: int,
    critical: bool,
    events: list[str],
) -> int:
    """The magic in the hero's weapon, as it lands. Returns the extra damage."""
    if actor.side != "party" or "wild_shape" in _conditions(actor) or not actor.character_id:
        return 0
    character = session.get(Character, actor.character_id)
    if character is None:
        return 0
    held = character.resources_json
    character.resources_json = actor.resources_json
    blow = enchanted_blow(
        character,
        enemy_key(target),
        target.name,
        target.current_hp,
        natural=natural,
        critical=critical,
        con_save=foe_save_bonus(target, "constitution"),
        sworn=SWORN in _conditions(target),
    )
    actor.resources_json, character.resources_json = character.resources_json, held
    events.extend(blow.lines)
    more, said = shot_lands(
        character, kind_of(enemy_key(target)), target.name, target.max_hp,
        foe_save_bonus(target, "constitution"),
    )  # fmt: skip
    blow.damage += more
    events.extend(said)
    if blow.kinds & {"fire", "acid"}:  # a troll can't knit a burned wound
        _add_condition(target, "burned")
    if blow.healing and actor.current_hp > 0:
        gained = min(blow.healing, actor.max_hp - actor.current_hp)
        if gained:
            actor.current_hp += gained
            events.append(f"{actor.name} drinks in the stolen life (+{gained} HP).")
    return blow.damage


def refresh_hero_damage(session: Session, encounter_id: int | None) -> None:
    """Fights begun under older rules (or before a weapon change) catch up with the hero."""
    changed = False
    for item in _combatants(session, encounter_id):
        if item.character_id is None or item.side != "party":
            continue
        character = session.get(Character, item.character_id)
        if character is None:
            continue
        current = hero_fight_damage(character)
        aim = hero_fight_attack(character)
        if "shillelagh" in _conditions(item) and staff_ready(character):
            aim, current = staff_numbers(character)
        if "defending" in _conditions(item):  # the Defender's +3 has gone to the guard
            aim, current = aim - DEFENDER, merge_dice(current, str(-DEFENDER))
        if item.damage_formula != current or item.attack_bonus != aim:
            item.damage_formula, item.attack_bonus = current, aim
            session.add(item)
            changed = True
    if changed:
        session.commit()


def _weapon_formula(actor: Combatant, *, again: bool = False) -> str:
    """The hero's own weapon damage: the beast's in Wild Shape, else their weapon's, magic
    included. `again`: the claws after the bite."""
    form = form_of(actor)
    if form is None:
        return actor.damage_formula
    return form.also[0] if again and form.also else form.damage


def _swing_bonus(actor: Combatant) -> int:
    """What a fighter adds to an attack roll with their own weapon, or a beast's teeth."""
    form = form_of(actor)
    return form.attack if form else actor.attack_bonus


def _more_swings(session: Session, actor: Combatant) -> int:
    """Attacks after the first in one Attack action."""
    form = form_of(actor)
    if form:
        return form.swings - 1
    character = session.get(Character, actor.character_id) if actor.character_id else None
    if character is not None and one_shot(character):
        return 0
    if has_trait(actor, "devouring_blade"):
        return 2
    if has_trait(actor, "thirsting_blade"):
        return 1
    return extra_swings(
        _character_class(session, actor), _character_level(session, actor),
        subclass_of(actor.resources_json),
    )  # fmt: skip


def chosen_form(character: Character) -> Form:
    """The favourite: the first of the known shapes that is any good in a fight."""
    return FORMS[(fighting_shapes(character) or known_shapes(character) or ["wolf"])[0]]


def _other_shapes(character: Character, button: dict[str, object]) -> list[dict[str, object]]:
    """The rest of a druid's fighting shapes, beside the favourite."""
    return [
        {**button, "id": f"{SHAPE_PREFIX}{key}", "label": f"Wild Shape: {FORMS[key].name}",
         "description": str(button["description"]).replace(chosen_form(character).text, FORMS[key].text)}
        for key in fighting_shapes(character)[1:]
    ]  # fmt: skip


def _action_description(definition: dict[str, object]) -> str:
    if definition.get("blurb") and not definition.get("damage"):
        return str(definition["blurb"])
    pieces = [str(definition["kind"]).replace("_", " ")]
    if definition.get("damage"):
        pieces.append(f"{definition['damage']} damage")
    if definition.get("effect"):
        pieces.append(f"{str(definition['effect']).lstrip('=')} healing")
    if definition.get("condition"):
        pieces.append(str(definition["condition"]))
    return " · ".join(pieces).capitalize()


def _combatants(session: Session, encounter_id: int | None) -> list[Combatant]:
    if encounter_id is None:
        return []
    return list(session.exec(select(Combatant).where(Combatant.encounter_id == encounter_id)).all())


def _conditions(combatant: Combatant) -> list[str]:
    try:
        return [str(value) for value in json.loads(combatant.conditions_json)]
    except (json.JSONDecodeError, TypeError):
        return []


# Exhaustion costs 2 a level on top (exhaustion_penalty).
BLESS_DIE = "1d4"


def lingering_penalty(actor: Combatant) -> int:
    """What isn't a matter of two dice: a shadow's chill, and 2 for each level of exhaustion."""
    chilled = 2 if "chilled" in _conditions(actor) else 0
    if "sacred" in _conditions(actor):  # Sacred Weapon: the paladin's Charisma
        chilled -= int((holds(actor).get("sacred") or {}).get("amount", 0))
    return -chilled - (exhaustion_penalty(actor) if actor.side == "party" else 0)


def strikes_up_close(actor: Combatant) -> bool:
    """Whether this fighter's own attack is a melee one."""
    if actor.side == "enemy":
        return actor.lane == "front"
    if "wild_shape" in _conditions(actor):
        return True
    return not _gear(actor, "shoots")


FIRE_ACTIONS = frozenset(
    {"throw_alchemists_fire", "throw_acid"}  # acid: a troll's flesh can't knit after it either
)


TROLL_HEALS = 15


def regenerate(actor: Combatant, events: list[str]) -> None:
    """Trolls heal each turn, unless burned; so do some of the monster pack."""
    key = enemy_key(actor)
    knits = MONSTERS[key].regenerates if key in MONSTERS else None
    if knits and not actor.defeated and actor.current_hp > 0:
        amount, stopped_by = knits
        if stopped_by and stopped_by in _conditions(actor):
            _remove_condition(actor, stopped_by)
            events.append(f"{actor.name}'s {stopped_by} flesh will not close this turn.")
        elif actor.current_hp < actor.max_hp:
            actor.current_hp += min(amount, actor.max_hp - actor.current_hp)
            events.append(f"{actor.name}'s wounds close over.")
        return
    if key != "troll" or actor.defeated or actor.current_hp <= 0:
        return
    if "burned" in _conditions(actor):
        _remove_condition(actor, "burned")
        events.append(f"{actor.name}'s burns stop it from healing this turn: fire works on trolls.")
        return
    if actor.current_hp < actor.max_hp:
        healed = min(TROLL_HEALS, actor.max_hp - actor.current_hp)
        actor.current_hp += healed
        events.append(f"{actor.name} regenerates: its wounds knit closed.")


ARCHERS = keys_where("archer") | frozenset({"goblin", "kobold", "hill_giant", "harpy", "mage"})


FERAL_INSTINCT_LEVEL = 7


def hero_initiative(character: Character, rng, *, warned: bool = False) -> int:
    """d20 + Dex (and proficiency with Alert); a barbarian of level 7+ rolls twice and keeps the better."""
    roll = rng.randint(1, 20)
    if (
        (character.character_class == "Barbarian" and character.level >= FERAL_INSTINCT_LEVEL)
        or warned
        or wears(character, "vigilant")
        or initiative_twice(character)
    ):
        roll = max(roll, rng.randint(1, 20))
    return (
        roll
        + score_modifier(character, "dexterity")
        + initiative_lift(character)
        + (
            proficiency_bonus(character.level)
            if "alert" in feats_of(character.resources_json)
            else 0
        )
    )


def _easy_prey(foe: Combatant) -> tuple[bool, int]:
    """Who a companion goes for: the weakest, leaving alone those a spell has taken out of it."""
    return bool(OUT_OF_IT & set(_conditions(foe))), foe.current_hp


def slips_the_eye(
    session: Session, attacker: Combatant, target: Combatant, events: list[str]
) -> bool:
    """Sanctuary stays the hand of a foe that fails a Wisdom save, and a hero who blinks is
    somewhere else half the time. True if the swing is wasted."""
    states = _conditions(target)
    if "sanctuary" in states:
        character = session.get(Character, target.character_id) if target.character_id else None
        dc = spell_numbers(character)[1] if character else 13
        if roll_formula("1d20").total + foe_save_bonus(attacker, "wisdom") < dc:
            events.append(
                f"{attacker.name} can't bring itself to strike {target.name} (Sanctuary)."
            )
            return True
    if "blinking" in states and roll_formula("1d2").total == 2:
        events.append(f"{target.name} blinks out of this world as {attacker.name} strikes.")
        return True
    return False


def _reaction_slot(
    session: Session, item: Combatant, spell: str, used: set[int]
) -> tuple[Character, dict, str] | None:
    """A hero with this reaction spell ready, a slot for it, and their reaction left."""
    character = session.get(Character, item.character_id) if item.character_id else None
    if character is None or (item.id or 0) in used or item.current_hp <= 0:
        return None
    if not keeps_magic(item):
        return None
    sheet = _resources_of(item)
    if spell in reactions_off(sheet) or spell not in spells_of(character):
        return None
    if BOSS_DISABLED & set(_conditions(item)):
        return None
    slots = normalise_resources(character.character_class, character.level, sheet)["spell_slots"]
    slot = slot_for(slots, str(SPELLS[spell].level))
    if slot is None:
        return None
    sheet["spell_slots"] = slots
    return character, sheet, slot


def _spend_reaction(item: Combatant, sheet: dict, slot: str, used: set[int]) -> None:
    sheet["spell_slots"][slot] -= 1
    item.resources_json = json.dumps(sheet)
    used.add(item.id or 0)


def shield_reaction(
    session: Session,
    target: Combatant,
    total: int,
    defense: int,
    used: set[int],
    events: list[str],
) -> bool:
    """Shield goes up by itself when it turns a hit into a miss."""
    if total >= defense + 5 or "shielded" in _conditions(target):
        return False
    ready = _reaction_slot(session, target, "shield", used)
    if ready is None:
        return False
    _character, sheet, slot = ready
    _spend_reaction(target, sheet, slot, used)
    _add_condition(target, "shielded")
    session.add(target)
    events.append(
        f"{target.name} throws up a Shield, and the blow glances off (level {slot} slot)."
    )
    mend_ward(target, int(slot), events)
    return True


def _born_rebuke(
    session: Session, encounter: Encounter, target: Combatant, attacker: Combatant,
    everyone: list[Combatant], used: set[int], events: list[str],
) -> bool:  # fmt: skip
    """An infernal tiefling answers the day's first wound for nothing."""
    character = session.get(Character, target.character_id) if target.character_id else None
    if character is None or target.id in used or target.current_hp <= 0:
        return False
    if BOSS_DISABLED & set(_conditions(target)):
        return False
    pool, sheet = born_pool(character, "hellish_rebuke"), _resources_of(target)
    if not pool or not left(sheet, character, pool):
        return False
    spend(sheet, character, pool)
    target.resources_json = json.dumps(sheet)
    used.add(target.id or 0)
    events.append(f"{target.name} answers with a Hellish Rebuke (born with it, once a day).")
    cast(casting_by(session, encounter, target, character, everyone, "hellish_rebuke", events,
                    roll=roll_formula), attacker)  # fmt: skip
    return True


def rebuke(
    session: Session,
    encounter: Encounter,
    target: Combatant,
    attacker: Combatant,
    everyone: list[Combatant],
    used: set[int],
    events: list[str],
) -> None:
    """Hellish Rebuke answers a wound with fire."""
    if attacker.defeated:
        return
    if _born_rebuke(session, encounter, target, attacker, everyone, used, events):
        return
    ready = _reaction_slot(session, target, "hellish_rebuke", used)
    if ready is None:
        return
    character, sheet, slot = ready
    _spend_reaction(target, sheet, slot, used)
    c = casting_by(
        session, encounter, target, character, everyone, "hellish_rebuke", events,
        extra=int(slot) - 1, roll=roll_formula,
    )  # fmt: skip
    events.append(f"{target.name} answers with a Hellish Rebuke (level {slot} slot).")
    cast(c, attacker)


def enemy_target(actor: Combatant, party: list[Combatant]) -> Combatant | None:
    """Brutes hit whoever stands in front; archers and rock-throwers pick off the weakest."""
    standing = [item for item in party if item.current_hp > 0]
    if not standing:
        return None
    rival = (holds(actor).get("challenged") or {}).get("by")
    if rival and (foe := next((item for item in standing if item.id == rival), None)):
        return foe
    unseen = {"hidden", "invisible", "unseen", "vanished", "natures_veil"}
    seen = [item for item in standing if not unseen & set(_conditions(item))]
    standing = seen or standing
    if enemy_key(actor) in ARCHERS and not _resources_of(actor).get("fogbound"):
        return min(standing, key=lambda item: (item.current_hp, item.armor_class))
    front = [item for item in standing if item.lane == "front"] or standing[:1]
    if len(front) > 1:  # whoever is nearest: that changes from moment to moment
        return front[roll_formula(f"1d{len(front)}").total - 1]
    return front[0]


UNDEAD = frozenset(key for key in ENEMIES if kind_of(key) == "undead")
UNHOLY = UNDEAD | frozenset(key for key in ENEMIES if kind_of(key) == "fiend")  # smites burn them


def turn_undead(
    combatants: list[Combatant],
    *,
    dc: int,
    events: list[str],
    dice: RandomSource | None = None,
    sear: int = 0,
) -> int:
    """Each undead foe makes a Wisdom save; those that fail flee. From level 5 they burn as they
    go (Sear Undead: `sear` d8s of radiance), and some don't get far."""
    burn = roll_formula(f"{sear}d8", random_source=dice).total if sear else 0
    turned = 0
    for foe in combatants:
        if foe.side != "enemy" or foe.defeated or enemy_key(foe) not in UNDEAD:
            continue
        if roll_formula("1d20", random_source=dice).total + foe_save_bonus(foe, "wisdom") >= dc:
            events.append(f"{foe.name} resists the holy power.")
            continue
        turned += 1
        foe.defeated = True
        hurt = temper(enemy_key(foe), burn, ("radiant",))[0] if burn else 0
        if hurt >= foe.current_hp:
            foe.current_hp = 0
            events.append(f"{foe.name} burns to ash in the holy light.")
            continue
        resources = json.loads(foe.resources_json or "{}")
        resources["fled"] = True
        foe.resources_json = json.dumps(resources)
        events.append(f"{foe.name} flees from the holy power.")
    if not any(enemy_key(foe) in UNDEAD for foe in combatants if foe.side == "enemy"):
        events.append("There are no undead here to turn.")
    return turned


def uncanny_dodge(
    character_class: str, level: int, target: Combatant, damage: int, used: set[int]
) -> int:
    """From level 5 a rogue halves the first hit that lands on them each round."""
    key = target.id if target.id is not None else id(target)
    if character_class != "Rogue" or level < 5 or key in used:
        return damage
    used.add(key)
    return damage // 2


def shove_dc(target: Combatant) -> int | None:
    """The Athletics DC to shove or grab a foe: 10 + the better of its Strength and Dexterity
    saves (it braces or slips free, its choice); huge foes can't be shoved."""
    if enemy_key(target) in HUGE:
        return None
    return 10 + max(foe_save_bonus(target, "strength"), foe_save_bonus(target, "dexterity"))


def _by_hand(actor: Combatant, action_id: str, definition: dict, blow: str) -> bool:
    """A melee attack, with a weapon or a spell: only those can be held back."""
    if action_id in WEAPON_ATTACKS or smite_of(action_id):
        return strikes_up_close(actor)
    if blow in WEAPON_BLOWS:
        return blow != "weapon_attack" and blow != "sneak_attack" or strikes_up_close(actor)
    return definition.get("range") != "any" or (again_action(action_id) or action_id) in HAND_SPELLS


def sneak_attack_ready(actor: Combatant, target: Combatant, everyone: Sequence[Combatant]) -> bool:
    """Sneak Attack needs advantage, or another standing hero in the front line beside the foe,
    and no disadvantage."""
    melee = strikes_up_close(actor)
    good, bad = swing_edges(actor, target, everyone, melee=melee, ranged=not melee, shot=not melee)
    if {"vexing", "steady"} & set(_conditions(actor)):
        good.append("Set up")
    if bad:
        return False  # any disadvantage spoils it, or cancels the advantage it needs
    if good:
        return True
    return any(
        item.side == "party"
        and item is not actor
        and (item.id is None or item.id != actor.id)
        and not item.defeated
        and item.current_hp > 0
        and item.lane == "front"
        for item in everyone
    )


def flurry_formula(level: int, dex_mod: int) -> str:
    """Flurry of Blows: two unarmed strikes, three from level 10, each the martial arts die plus
    Dexterity."""
    blows = 3 if level >= 10 else 2
    die = martial_arts_die(level).split("d")[1]
    bonus = max(0, dex_mod) * blows
    return f"{blows}d{die}+{bonus}" if bonus else f"{blows}d{die}"


EXTRA_ATTACK_CLASSES = frozenset({"Fighter", "Ranger", "Barbarian", "Paladin", "Monk"})


SHIELD_SPELL_AC = 5


def rage_damage(level: int) -> int:
    """Rage adds +2 to weapon damage, +3 from level 9, +4 from 16."""
    return 4 if level >= 16 else 3 if level >= 9 else 2


def extra_swings(character_class: str, level: int, path: str | None = None) -> int:
    """Swings beyond the first with the Attack action: one from level 5 for the martial
    classes; fighters get a second at 11 and a third at 20."""
    if path == "valor":
        return int(level >= 6)
    if character_class not in EXTRA_ATTACK_CLASSES or level < 5:
        return 0
    if character_class == "Fighter":
        return 3 if level >= 20 else 2 if level >= 11 else 1
    return 1


def extra_attack(
    session: Session,
    encounter: Encounter,
    actor: Combatant,
    first_target: Combatant,
    events: list[str],
    *,
    advantage: bool = False,
    dice: RandomSource | None = None,
    how: str = "swings again (Extra Attack)",
    more: str = "",
    scene: Scene | None = None,
) -> None:
    """The hero's second swing (Extra Attack, level 5): its own attack roll, at the same foe
    or, if that one fell, at another. Blows that paths and maneuvers add come through here too:
    `how` tells it, `more` is a die on top."""
    foes = [
        item
        for item in _combatants(session, encounter.id)
        if item.side == "enemy" and not item.defeated and item.current_hp > 0 and not away(item)
    ]
    if not foes:
        return
    target = first_target if first_target in foes else min(foes, key=lambda item: item.current_hp)
    melee = strikes_up_close(actor)
    good, bad = swing_edges(
        actor,
        target,
        _combatants(session, encounter.id),
        melee=melee,
        ranged=not melee,
        shot=not melee,
    )
    if advantage:
        good.append("Reckless")
    bonus = _swing_bonus(actor) + lingering_penalty(actor) + keen(actor)[0]
    bonus += attack_shift(actor, target, partial(roll_formula, random_source=dice))
    attack = roll_swing(bonus, good, bad, dice=dice, roll=roll_formula)
    natural = attack.rolls[0]
    aim = _effective_defense(target)
    hits = natural != 1 and (natural == 20 or attack.total >= aim)
    swordarm = session.get(Character, actor.character_id) if actor.character_id else None
    scene = scene or Scene(
        session, encounter, _combatants(session, encounter.id), events, roll_formula
    )
    if not hits:
        hits = rescues(
            scene, actor, swordarm, target, total=attack.total, defense=aim, natural=natural
        )
    if hits and (helpless_hit(target, melee=melee) or natural >= _crits_on(session, actor)):
        natural = 20
    if not hits:
        events.append(f"{actor.name} {how} and misses {target.name}.")
        missed(scene, actor, target)
        _weapon_mastery(session, encounter, actor, target, "weapon_attack", events, hit=False)
        return
    formula = _weapon_formula(actor, again=how.startswith("swings again"))
    damage = _weapon_damage(session, actor, formula, critical=natural == 20, first=False, dice=dice)
    if more:
        damage += roll_formula(more, random_source=dice).total * (2 if natural == 20 else 1)
    if swordarm:
        damage += extra_damage(actor, swordarm, natural=natural, dice=dice, roll=roll_formula)[0]
    if "raging" in _conditions(actor):
        damage += rage_damage(_character_level(session, actor))
    damage += marked_bonus(actor, target, partial(roll_formula, random_source=dice))
    damage = _typed(session, actor, target, damage, "weapon_attack", events)
    damage += blow(
        scene, actor, swordarm, target, action="weapon_attack", critical=natural == 20,
        so_far=damage,
    )  # fmt: skip
    damage += _enchanted(session, actor, target, natural, natural == 20, events)
    if swordarm:
        damage += after_hit(
            actor,
            swordarm,
            target,
            key=enemy_key(target),
            critical=natural == 20,
            events=events,
            dice=dice,
        )
    strike(target, damage)
    events.append(
        f"{actor.name} {how} and hits {target.name} for {damage} damage"
        + (" (critical)." if natural == 20 else ".")
    )
    stayed(session, encounter.campaign_id, target, events, melee=melee)
    landed(scene, actor, swordarm, target, action="weapon_attack", total=attack.total)
    vow_passes(scene, target)
    session.add(target)
    _weapon_mastery(session, encounter, actor, target, "weapon_attack", events, hit=True)
    _settle_if_decided(session, encounter, events)


def _crits_on(session: Session, actor: Combatant) -> int:
    """What this fighter's d20 has to show for a critical hit with a weapon."""
    return crit_threshold(subclass_of(actor.resources_json), _character_level(session, actor))


def companion_potion(session: Session, actor: Combatant, events: list[str]) -> bool:
    """A companion at a quarter of their HP or less drinks a healing potion from their pack."""
    if actor.current_hp <= 0 or actor.current_hp * 4 > actor.max_hp or not actor.character_id:
        return False
    character = session.get(Character, actor.character_id)
    if character is None or character.role == "protagonist":
        return False
    for brew in reversed(HEALING):
        name, count = potions_in_pack(character, kind=brew)
        if count:
            break
    else:
        return False
    character.inventory_json = json.dumps(
        apply_inventory_changes(json.loads(character.inventory_json or "[]"), [], [name])
    )
    healed = min(actor.max_hp - actor.current_hp, roll_formula(HEALING[brew]).total)
    actor.current_hp += healed
    character.current_hp = actor.current_hp
    session.add_all([actor, character])
    events.append(f"{actor.name} drinks a {brew} (+{healed} HP).")
    return True


def _edges_for(
    action_id: str,
    definition: dict,
    character: Character,
    hero: Combatant,
    everyone: Sequence[Combatant],
) -> dict[str, object]:
    """The edge shown on an attack's button: one line if every foe gives the same, and one line
    for each foe that differs."""
    if definition.get("kind") != "attack":
        return {}
    lines = {
        item.id: edge_line(*attack_edges(action_id, definition, character, hero, item, everyone))
        for item in everyone
        if item.side == "enemy" and not item.defeated
    }
    told = {str(key): line for key, line in lines.items() if line}
    if not told:
        return {}
    same = len(set(lines.values())) == 1
    return {"edges": told, **({"edge": next(iter(told.values()))} if same else {})}


def attack_edges(
    action_id: str,
    definition: dict,
    character: Character,
    hero: Combatant,
    target: Combatant,
    everyone: Sequence[Combatant],
) -> tuple[list[str], list[str]]:
    """What tilts the hero's attack on this foe, for and against."""
    if definition.get("kind") != "attack":
        return [], []
    beast = "wild_shape" in _conditions(hero)
    if action_id in WEAPON_ATTACKS or smite_of(action_id):
        melee = beast or not is_ranged(character)
    elif action_id in WEAPON_BLOWS:
        melee = True
    else:
        spell = again_action(action_id) or action_id
        melee = definition.get("range") != "any" or spell in HAND_SPELLS
    steady = aims_true(character, spell=action_id not in WEAPON_BLOWS and not smite_of(action_id))
    shot = not melee and bool(action_id in WEAPON_ATTACKS or smite_of(action_id))
    good, bad = swing_edges(
        hero, target, everyone, melee=melee, ranged=not melee and not steady, shot=shot
    )
    if _innate(action_id, definition, hero):
        good.append("Innate Sorcery")
    if action_id in VEX_ATTACKS and "vexing" in _conditions(hero):
        good.append("Vex")
    if action_id in VEX_ATTACKS and "steady" in _conditions(hero):
        good.append("Steady Aim")
    if action_id == "reckless_attack":
        good.append("Reckless")
    if action_id in BRUTAL:
        good.clear()  # given up for a harder blow
    return good, bad


def attacks_for(actor: Combatant) -> int:
    """How many attacks a combatant makes on its turn: a monster's multiattack, else one."""
    if actor.side != "enemy":
        return 1
    if own := _resources_of(actor).get(
        "swings"
    ):  # an Avatar of Death strikes as its summoner would
        return int(own)
    return int(ENEMIES.get(enemy_key(actor), {}).get("attacks", 1))


def undead_fortitude(
    target: Combatant, damage: int, *, critical: bool, dice: RandomSource | None = None
) -> bool:
    """A zombie dropped to 0 by an ordinary blow may stay up at 1 HP (Con save 5 + damage)."""
    key = enemy_key(target)
    if key not in {"zombie", "ogre_zombie"} or critical:
        return False
    body = foe_save_bonus(target, "constitution")
    return roll_formula(f"1d20{body:+d}", random_source=dice).total >= 5 + damage


_PEOPLE = keys_where("people") | frozenset(
    {
        "bandit",
        "bandit_captain",
        "bugbear",
        "cultist",
        "gnoll",
        "goblin",
        "guard",
        "hobgoblin",
        "kobold",
        "lizardfolk",
        "mage",
        "orc",
        "priest",
        "thug",
        "veteran",
    }
)


def studied_keys(session: Session, campaign_id: int) -> set[str]:
    """Kinds of foe the party has already studied: what they learned stays learned."""
    return {
        str(json.loads(payload).get("enemy_key"))
        for payload in session.exec(
            select(GameEvent.payload_json).where(
                GameEvent.campaign_id == campaign_id, GameEvent.event_type == "foe_studied"
            )
        ).all()
    }


STUDY_SKILLS = {  # the 2024 rules' list of who knows what
    "undead": "Religion",
    "fiend": "Religion",
    "humanoid": "History",
    "giant": "History",
    "beast": "Nature",
    "dragon": "Nature",
    "ooze": "Nature",
    "plant": "Nature",
}


def study_skill(foe: Combatant) -> str:
    """The knowledge that covers a foe: Religion for the undead and fiends, History for people
    and giants, Nature for beasts, dragons, oozes and plants, Arcana for the rest."""
    return STUDY_SKILLS.get(kind_of(enemy_key(foe)), "Arcana")


def study_dc(foe: Combatant) -> int:
    from dndllm26.game.loot import GREAT_FOES

    return 15 if enemy_key(foe) in GREAT_FOES else 12


def foe_notes(foe: Combatant) -> str:
    from dndllm26.game.bestiary import TRAITS

    stats = ENEMIES.get(enemy_key(foe))
    if not stats:
        return "nothing useful."
    line = f"about {stats['hp']} HP, AC {stats['ac']}, hits for {stats['damage']}."
    return " ".join(
        part for part in (line, TRAITS.get(enemy_key(foe)), defence_line(enemy_key(foe))) if part
    )


def grapple_turn(
    foe: Combatant,
    party: Sequence[Combatant],
    events: list[str],
    *,
    dice: RandomSource | None = None,
) -> Combatant | None:
    """A grappled foe pulls against the grip at the start of its turn. If it stays held it has
    to fight whoever holds it, which it returns. The grip goes if the holder falls or steps back."""
    if "grappled" not in _conditions(foe):
        return None
    resources = _resources_of(foe)
    holder = next(
        (
            item
            for item in party
            if item.name == resources.get("grappled_by")
            and not item.defeated
            and item.current_hp > 0
            and item.lane == "front"
        ),
        None,
    )

    def release() -> None:
        _remove_condition(foe, "grappled")
        freed = _resources_of(foe)
        freed.pop("grappled_by", None)
        freed.pop("grapple_dc", None)
        foe.resources_json = json.dumps(freed)

    if holder is None:
        release()
        return None
    pull = roll_formula("1d20", random_source=dice).total + max(
        foe_save_bonus(foe, "strength"), foe_save_bonus(foe, "dexterity")
    )
    if pull >= int(resources.get("grapple_dc", 10)):
        release()
        events.append(f"{foe.name} breaks free of {holder.name}'s grip.")
        return None
    events.append(f"{foe.name} struggles in {holder.name}'s grip and turns on them.")
    return holder


def _resources_of(combatant: Combatant) -> dict:
    try:
        return dict(json.loads(combatant.resources_json or "{}"))
    except (json.JSONDecodeError, TypeError):
        return {}


def _end_concentration(
    caster: Combatant, everyone: list[Combatant], events: list[str], message: str
) -> None:
    held = _resources_of(caster).get("concentrating")
    if not held:
        return
    for item in everyone:
        if item.id in held.get("targets", []):
            for state in concentration_states(str(held["condition"])):
                by = (holds(item).get(state) or {}).get("by")
                if state and by in {None, caster.id}:
                    _remove_condition(item, state)
    if held.get("spell") in TAUGHT_BY:
        for item in everyone:
            if (lent(item) or {}).get("by") == caster.id:
                take_off(item, events)
    if held.get("spell"):
        end_standing(caster, str(held["spell"]))
        dismiss(caster, str(held["spell"]), everyone, events)
    resources = _resources_of(caster)
    resources.pop("concentrating", None)
    caster.resources_json = json.dumps(resources)
    events.append(message.format(name=caster.name, spell=held["label"]))


def _con_save(session: Session, combatant: Combatant) -> int:
    character = session.get(Character, combatant.character_id) if combatant.character_id else None
    if character is None:
        return 0
    if (borrowed := body_save(combatant)) is not None:
        return borrowed
    bonus = score_modifier(character, "constitution") + save_bonus(character)
    if "constitution" in trained_saves(character):
        bonus += proficiency_bonus(character.level)
    party = session.exec(
        select(Character).where(Character.campaign_id == character.campaign_id)
    ).all()
    if "blessed" in _conditions(combatant):
        bonus += roll_formula(BLESS_DIE).total
    if form_of(combatant) and is_moon(character) and character.level >= 6:
        bonus += max(0, score_modifier(character, "wisdom"))  # Improved Circle Forms
    return bonus + aura_bonus(party) - exhaustion_penalty(character)


def begin_concentration(
    caster: Combatant,
    label: str,
    condition: str,
    targets: list[Combatant],
    everyone: list[Combatant],
    events: list[str],
    *,
    spell: str = "",
) -> None:
    """Start holding a lasting spell, letting go of any spell held before."""
    _end_concentration(caster, everyone, events, "{spell} ends as {name} turns to a new spell.")
    resources = _resources_of(caster)
    resources["concentrating"] = {
        "label": label,
        "condition": condition,
        "targets": [item.id for item in targets],
        "spell": spell,
    }
    caster.resources_json = json.dumps(resources)


def concentration_check(
    caster: Combatant,
    damage: int,
    con_save: int,
    everyone: list[Combatant],
    events: list[str],
    *,
    dice: RandomSource | None = None,
) -> bool:
    """After a hit, a Con save (DC 10 or half the damage, at most 30) keeps a held spell. True if
    it holds."""
    if not _resources_of(caster).get("concentrating"):
        return True
    if caster.current_hp > 0 and damage > 0:
        held = _resources_of(caster)["concentrating"]
        if held.get("spell") == "hunters_mark" and has_trait(caster, "relentless_hunter"):
            return True
        save = roll_formula(f"1d20{con_save:+d}", random_source=dice).total
        if "war_caster" in feats_of(caster.resources_json) or has_trait(caster, "eldritch_mind"):
            save = max(save, roll_formula(f"1d20{con_save:+d}", random_source=dice).total)
        if {"dragonstar", "trance"} & set(_conditions(caster)):
            save = max(save, 10 + con_save)  # a roll under 10 counts as one
        if save >= min(30, max(10, damage // 2)):
            return True
    elif caster.current_hp > 0:
        return True
    _end_concentration(caster, everyone, events, "{name} loses concentration and {spell} ends.")
    return False


GHOUL_DC = 10
PARALYSIS_IMMUNE = frozenset({"Elf", "Half-Elf"})


def ghoul_paralysis(
    actor: Combatant,
    target: Combatant,
    ancestry: str,
    con_save: int,
    events: list[str],
    *,
    dice: RandomSource | None = None,
) -> bool:
    """A ghoul's claws paralyse (Con save DC 10) until the round ends; elves are immune to those,
    but not to a ghast's or a lich's touch."""
    key = enemy_key(actor)
    dc = GHOUL_DC if key == "ghoul" else MONSTERS[key].paralyses if key in MONSTERS else 0
    if not dc or target.current_hp <= 0 or (key == "ghoul" and ancestry in PARALYSIS_IMMUNE):
        return False
    if _gear(target, "free_action"):
        return False
    if roll_formula(f"1d20{con_save:+d}", random_source=dice).total >= dc:
        return False
    _add_condition(target, "paralyzed")
    held = _resources_of(target)
    held["paralyzed_dc"] = dc
    target.resources_json = json.dumps(held)
    touch = "the ghoul's claws" if key == "ghoul" else f"{actor.name}'s touch"
    events.append(f"{target.name} is paralyzed by {touch}.")
    return True


def minotaur_charge(
    actor: Combatant, events: list[str], *, dice: RandomSource | None = None
) -> int:
    """A minotaur's first hit of the fight is a gore at the charge (2d6 more damage); a boar's
    is a tusk charge (1d6 more)."""
    key = enemy_key(actor)
    charge = {"minotaur": "2d6", "boar": "1d6"}.get(key)
    line = "charges and gores"
    if key in MONSTERS and MONSTERS[key].charge:
        charge, line = MONSTERS[key].charge
    if charge is None:
        return 0
    resources = _resources_of(actor)
    if resources.get("charged"):
        return 0
    resources["charged"] = resources["bowls"] = True
    actor.resources_json = json.dumps(resources)
    extra = roll_formula(charge, random_source=dice).total
    events.append(f"{actor.name} {line} for {extra} extra damage.")
    return extra


STICKY = {
    "mimic": "is stuck fast to the mimic",
    "gelatinous_cube": "is engulfed by the cube",
    **{key: monster.grabs for key, monster in MONSTERS.items() if monster.grabs},
}
# Venom: extra dice, the Constitution DC, and whether a save still leaves half (SRD).
TOXINS: dict[str, tuple[str, int, bool]] = {
    **{key: monster.toxin for key, monster in MONSTERS.items() if monster.toxin},
}
TRIPS = {
    **{key: monster.trips for key, monster in MONSTERS.items() if monster.trips},
}
GAZES: dict[str, tuple[int, str]] = {
    "basilisk": (12, "meets the basilisk's gaze and begins to stiffen into stone"),
    **{key: monster.gaze for key, monster in MONSTERS.items() if monster.gaze},
}
HOLD_ON = 10


def mimic_adhesive(actor: Combatant, target: Combatant, events: list[str]) -> None:
    """Whatever a mimic hits sticks to it, and a gelatinous cube engulfs it: restrained."""
    line = STICKY.get(enemy_key(actor))
    if line is None or "restrained" in _conditions(target) or _gear(target, "free_action"):
        return
    _add_condition(target, "restrained")
    events.append(f"{target.name} {line}.")


def chilling_touch(actor: Combatant, target: Combatant, events: list[str]) -> None:
    """A shadow's touch saps strength: -2 to attacks until the fight ends."""
    if enemy_key(actor) != "shadow" or "chilled" in _conditions(target) or target.current_hp <= 0:
        return
    _add_condition(target, "chilled")
    events.append(f"{target.name} is chilled to the bone by the shadow's touch.")


def _hero_save(session: Session, item: Combatant, ability: str, cause: str) -> tuple[int, bool]:
    """A hero's saving throw in a fight: the bonus, and whether an ancestry trait rolls it twice."""
    character = session.get(Character, item.character_id) if item.character_id else None
    if character is None:
        return 0, False
    if ability == "constitution":
        bonus = _con_save(session, item)
    else:
        bonus = score_modifier(character, ability) + save_bonus(character)
        if ability in trained_saves(character):
            bonus += proficiency_bonus(character.level) + mastery(character)
        party = session.exec(
            select(Character).where(Character.campaign_id == character.campaign_id)
        ).all()
        bonus += aura_bonus(party) - exhaustion_penalty(character)
        if "blessed" in _conditions(item):
            bonus += roll_formula(BLESS_DIE).total
    bonus += "rodlight" in _conditions(item)
    from dndllm26.game.bastions.house import steeled

    twice = steeled(character, ability)
    twice = (
        twice
        or save_advantage(character.ancestry, ability, cause) is not None
        or bool({"foresight", "holy_aura", "zealous", "candlelit"} & set(_conditions(item)))
        or _gear(item, "jester")
    )
    if cause == "fear" and any(
        one.character_class == "Bard" and one.level >= 7 and one.current_hp > 0
        for one in session.exec(
            select(Character).where(Character.campaign_id == character.campaign_id)
        ).all()
    ):
        twice = True  # Countercharm
    if cause == "fear" and subclass_of(character.resources_json) == "aberrant":
        twice = twice or character.level >= 6  # Psychic Defenses
    if cause == "fear" and subclass_of(character.resources_json) == "fey_wanderer":
        twice = twice or character.level >= 7  # Beguiling Twist
    return bonus, twice or bool(cause and save_edge(character, cause))


def _save_total(bonus: int, twice: bool, dice: RandomSource | None) -> int:
    roll = roll_formula("1d20", random_source=dice).total
    if twice:
        roll = max(roll, roll_formula("1d20", random_source=dice).total)
    return roll + bonus


def _shrugs_off(target: Combatant, element: str) -> bool:
    """True when the hero's magic makes them immune to this."""
    if element == "psychic" and "mind_blank" in _conditions(target):
        return True
    return element in ((_resources_of(target).get("dex_save") or {}).get("immune") or [])


def toxin_damage(
    actor: Combatant,
    target: Combatant,
    con_save: int,
    twice: bool,
    events: list[str],
    *,
    dice: RandomSource | None = None,
) -> int:
    """The venom in a bite or sting: extra damage, less on a Constitution save."""
    found = TOXINS.get(enemy_key(actor))
    if found is None or target.current_hp <= 0:
        return 0
    formula, dc, half = found
    if _shrugs_off(target, "poison"):
        events.append(f"{target.name} is immune to poison: {actor.name}'s venom does nothing.")
        return 0
    save = _save_total(con_save, twice, dice)
    burn = roll_formula(formula, random_source=dice).total
    if save >= dc:
        burn = burn // 2 if half else 0
    if "poison" in ((_resources_of(target).get("dex_save") or {}).get("resist") or []) or shrugs(
        target, "poison"
    ):
        burn //= 2
    events.append(
        f"{actor.name}'s venom: {target.name} rolls {save} on a Constitution save (DC {dc}) and "
        + (f"takes {burn} more." if burn else "fights it off.")
    )
    return burn


def rider_damage(
    session: Session,
    actor: Combatant,
    target: Combatant,
    events: list[str],
    *,
    critical: bool = False,
    stung: bool = False,
    dice: RandomSource | None = None,
) -> tuple[int, int]:
    """What comes with a monster's hit besides the blow itself: venom, frost, grave cold. Most of it
    can't be saved against. Returns how much in all, and how much of it was life (necrotic)."""
    key = enemy_key(actor)
    parts: list[tuple[str, str]] = []
    if rider := rider_of(key):
        parts.append(rider)
    sting = None if stung else sting_of(key)
    if sting is not None:
        held_off = False
        if sting.dc:
            cause = "poison" if sting.element == "poison" else ""
            bonus, twice = _hero_save(session, target, sting.save, cause)
            save = _save_total(bonus, twice, dice)
            held_off = save >= sting.dc
            if held_off:
                events.append(
                    f"{target.name} rolls {save} on a {sting.save.title()} save (DC {sting.dc}) and "
                    f"escapes the worst of {actor.name}."
                )
        if not held_off:
            parts.append((sting.dice, sting.element))
    total = life = 0
    said = []
    for formula, element in parts:
        if _shrugs_off(target, element):
            events.append(f"{target.name} is immune to {element}: that part does nothing.")
            continue
        burn = roll_formula(formula, random_source=dice).total
        if critical and not (sting and sting.dc and (formula, element) == sting[:2]):
            burn += roll_formula(dice_only(formula), random_source=dice).total
        halved = element in (
            (_resources_of(target).get("dex_save") or {}).get("resist") or []
        ) or shrugs(target, element)
        if halved:
            burn //= 2
        total += burn
        life += burn if element == "necrotic" else 0
        said.append(f"{burn} {element}" + (" (resisted)" if halved else ""))
    if said:
        events.append(f"{actor.name}'s hit carries {' and '.join(said)} damage as well.")
    return total, life


def sicken(actor: Combatant, target: Combatant, events: list[str]) -> None:
    """Some hits leave the victim poisoned until the monster's next turn, with no save."""
    if not sickens(enemy_key(actor)) or target.current_hp <= 0 or _shrugs_off(target, "poison"):
        return
    held = _resources_of(target)
    if "poisoned" in _conditions(target) and not held.get("sick_of"):
        return  # poisoned by something worse
    if "poisoned" not in _conditions(target):
        _add_condition(target, "poisoned")
        events.append(f"{target.name} is poisoned until {actor.name}'s next turn.")
    held["sick_of"] = actor.id
    target.resources_json = json.dumps(held)


def sickness_passes(actor: Combatant, party: list[Combatant]) -> None:
    """The monster's turn has come round again (or would have): what it gave them wears off."""
    if not sickens(enemy_key(actor)):
        return
    for item in party:
        held = _resources_of(item)
        if held.get("sick_of") == actor.id and held.pop("sick_of", None) is not None:
            _remove_condition(item, "poisoned")
            item.resources_json = json.dumps(held)


def poison_bite(
    actor: Combatant,
    target: Combatant,
    con_save: int,
    twice: bool,
    events: list[str],
    *,
    dice: RandomSource | None = None,
) -> None:
    """Some hits leave the victim poisoned unless they make a Constitution save."""
    key = enemy_key(actor)
    dc = MONSTERS[key].poisons if key in MONSTERS else 0
    if not dc or "poisoned" in _conditions(target) or target.current_hp <= 0:
        return
    if _shrugs_off(target, "poison"):
        return
    total = _save_total(con_save, twice, dice)
    if total >= dc or second_try(target, con_save, dc, events, dice=dice, short=dc - total):
        return
    _add_condition(target, "poisoned")
    events.append(f"{target.name} is poisoned by {actor.name}.")


def trip(
    actor: Combatant,
    target: Combatant,
    str_save: int,
    events: list[str],
    *,
    dice: RandomSource | None = None,
) -> None:
    """Wolves and big cats drag down what they bite: a Strength save or prone."""
    resources = _resources_of(actor)
    bowled = resources.pop("bowls", False)  # a charge that has just landed
    if bowled:
        actor.resources_json = json.dumps(resources)
    flat = bowled or drops(enemy_key(actor))  # the 2024 book has no save against most of these
    dc = TRIPS.get(enemy_key(actor))
    if (dc is None and not flat) or "prone" in _conditions(target) or target.current_hp <= 0:
        return
    if not flat and _save_total(str_save, False, dice) >= (dc or 0):
        return
    _add_condition(target, "prone")
    events.append(f"{actor.name} drags {target.name} to the ground.")


def gaze(
    actor: Combatant,
    target: Combatant,
    con_save: int,
    events: list[str],
    *,
    dice: RandomSource | None = None,
) -> bool:
    """A basilisk's or medusa's eyes, a cockatrice's bite: a Con save or the flesh stiffens."""
    found = GAZES.get(enemy_key(actor))
    if found is None or "restrained" in _conditions(target) or _gear(target, "free_action"):
        return False
    dc, line = found
    if _save_total(con_save, False, dice) >= dc:
        return False
    _add_condition(target, "restrained")
    events.append(f"{target.name} {line}.")
    return True


def dread(
    actor: Combatant,
    party: Sequence[Combatant],
    saves: dict[str, tuple[int, bool]],
    events: list[str],
    *,
    dice: RandomSource | None = None,
    scene: Scene | None = None,
) -> None:
    """A mummy's glare, a ghost's face, a pit fiend's aura: once a fight, a Wisdom save or
    terrified (disadvantage on attacks) until they shake it off."""
    key = enemy_key(actor)
    dc = MONSTERS[key].dread if key in MONSTERS else 0
    held = _resources_of(actor)
    if not dc or held.get("dread_used"):
        return
    held["dread_used"] = True
    actor.resources_json = json.dumps(held)
    shaken = []
    for item in party:
        if item.defeated or item.current_hp <= 0 or "terrified" in _conditions(item):
            continue
        if fearless(item):
            continue
        bonus, twice = saves.get(item.name, (0, False))
        total = _save_total(bonus, twice, dice)
        if total >= dc or guards_mind(item):
            continue
        if second_try(item, bonus, dc, events, dice=dice, short=dc - total):
            continue
        _add_condition(item, "terrified")
        mind = _resources_of(item)
        mind["dread_dc"] = dc
        item.resources_json = json.dumps(mind)
        shaken.append(item.name)
    events.append(
        f"{actor.name} is a dreadful sight (Wisdom save, DC {dc}): "
        + (
            f"{', '.join(shaken)} {'is' if len(shaken) == 1 else 'are'} terrified."
            if shaken
            else "everyone holds their nerve."
        )
    )
    if scene is not None and len(shaken) < len([item for item in party if item.current_hp > 0]):
        twist_fear(scene, actor)


def shake_off_dread(
    item: Combatant,
    save: tuple[int, bool],
    events: list[str],
    *,
    dice: RandomSource | None = None,
) -> None:
    """At the end of each round a terrified hero tries again."""
    if "terrified" not in _conditions(item):
        return
    held = _resources_of(item)
    if _save_total(*save, dice) >= int(held.get("dread_dc", 10)):
        _remove_condition(item, "terrified")
        events.append(f"{item.name} masters their fear.")


def latch(actor: Combatant, target: Combatant, events: list[str]) -> None:
    """A stirge that bites hangs on."""
    key = enemy_key(actor)
    held = _resources_of(actor)
    if key not in MONSTERS or not MONSTERS[key].latches or held.get("latched") == target.id:
        return
    held["latched"] = target.id
    actor.resources_json = json.dumps(held)
    events.append(f"{actor.name} latches on to {target.name} and drinks.")


def hold_on(actor: Combatant, target: Combatant) -> int:
    """The bonus to hit whoever it already hangs on to."""
    held = _resources_of(actor).get("latched") if actor.side == "enemy" else None
    return HOLD_ON if held is not None and held == target.id else 0


def swarm_damage(actor: Combatant, damage: int) -> int:
    """A swarm bites half as hard once half of it is gone."""
    key = enemy_key(actor)
    thin = key in MONSTERS and MONSTERS[key].swarm and actor.current_hp * 2 <= actor.max_hp
    return damage // 2 if thin else damage


METAL_ARMOR = re.compile(r"chain|scale|plate|ring mail|splint")


def corrode(actor: Combatant, target: Combatant, armor: str, events: list[str]) -> None:
    """Rust monsters and black puddings eat metal armour: -1 AC for the rest of the fight."""
    key = enemy_key(actor)
    if key not in MONSTERS or not MONSTERS[key].corrodes or "corroded" in _conditions(target):
        return
    if not METAL_ARMOR.search(armor):
        return
    _add_condition(target, "corroded")
    events.append(f"{target.name}'s {armor} is eaten away: -1 AC for this fight.")


def _monster_hit(
    session: Session,
    actor: Combatant,
    target: Combatant,
    damage: int,
    events: list[str],
    *,
    sapped: int | None = None,
) -> None:
    """Everything a monster's hit does besides the damage. `sapped`: how much of it was life drunk."""
    from dndllm26.game.armor import worn_armor

    carries = rider_of(enemy_key(actor)) or sting_of(enemy_key(actor))
    lost = damage if carries is None or sapped is None else min(damage, sapped)
    life_drain(session, actor, target, lost, events)
    if enemy_key(actor) in {"vampire_spawn", "vampire"} and lost > 0:
        actor.current_hp = min(actor.max_hp, actor.current_hp + lost)
        events.append(f"{actor.name} feeds on the wound.")
    if target.side != "party" or not target.character_id:
        return
    hit = session.get(Character, target.character_id)
    con, twice = _hero_save(session, target, "constitution", "poison")
    ghoul_paralysis(actor, target, hit.ancestry if hit else "", con, events)
    mimic_adhesive(actor, target, events)
    if target.current_hp > 0:
        gaze(actor, target, con, events)
        trip(actor, target, _hero_save(session, target, "strength", "")[0], events)
        latch(actor, target, events)
        corrode(actor, target, worn_armor(hit) if hit else "", events)
    poison_bite(actor, target, con, twice, events)
    sicken(actor, target, events)
    chilling_touch(actor, target, events)


HIDE_DC = 15  # 2024 rules: the Hide action is a DC 15 Stealth check
BREATH_DC = 15


# Area attacks some foes open with: damage, save DC, recharge on a d6 (None: once a fight), what it
# looks like, and optionally who it reaches ("front": a line down the front rank) and what lingers.
BLASTS: dict[str, tuple[str, int, int | None, str, str | None, str | None]] = {
    "young_dragon": ("16d6", 17, 5, "breathes fire over the party", None, None),
    "adult_dragon": ("17d6", 21, 5, "breathes a roaring torrent of fire", None, None),
    "young_white_dragon": ("9d8", 15, 5, "breathes a blast of freezing cold", None, None),
    "young_blue_dragon": ("10d10", 16, 5, "breathes a line of lightning", "front", None),
    "young_green_dragon": ("12d6", 14, 5, "breathes a cloud of poison", None, None),
    "young_black_dragon": ("14d6", 14, 5, "breathes a line of acid", "front", None),
    "mage": ("8d6", 14, None, "hurls a fireball into the party", None, None),
    "hell_hound": ("5d6", 12, 5, "breathes a gout of fire", None, None),
    **{
        key: (dice, dc, recharge, verb, reach, None)
        for key, monster in MONSTERS.items()
        if monster.blast
        for dice, dc, recharge, verb, _element, reach in (monster.blast,)
    },
}


BLAST_ELEMENT = {
    "young_dragon": "fire",
    "adult_dragon": "fire",
    "young_white_dragon": "cold",
    "young_blue_dragon": "lightning",
    "young_green_dragon": "poison",
    "young_black_dragon": "acid",
    "mage": "fire",
    "hell_hound": "fire",
    **{key: monster.blast[4] for key, monster in MONSTERS.items() if monster.blast},
}


def _bodily_saves(
    session: Session, actor: Combatant, party: list[Combatant]
) -> dict[int, tuple[int, bool]] | None:
    """The party's Constitution (or Wisdom) saves, for frost, gas and roars: a bonus each, and whether it's rolled
    twice. None for a blast that is dodged."""
    key = enemy_key(actor)
    ability = blast_save(key)
    if ability == "dexterity":
        return None
    cause = "poison" if BLAST_ELEMENT.get(key) == "poison" else ""
    return {item.id or 0: _hero_save(session, item, ability, cause) for item in party}


def dragon_breath(
    actor: Combatant,
    party: list[Combatant],
    events: list[str],
    *,
    bodily: dict[int, tuple[int, bool]] | None = None,
    dice: RandomSource | None = None,
) -> bool:
    """A dragon's fire breath (recharges on a 5-6) or a mage's fireball (once a fight).

    Everyone standing in the party makes a Dex save, or the Constitution save in `bodily`; a
    success halves the damage.
    """
    blast = BLASTS.get(enemy_key(actor))
    if blast is None:
        return False
    damage_dice, dc, recharge, verb, reach, lingers = blast
    resources = json.loads(actor.resources_json or "{}")
    if resources.get("breath_used"):
        if recharge is None or roll_formula("1d6", random_source=dice).total < recharge:
            return False
    targets = [item for item in party if not item.defeated and item.current_hp > 0]
    if reach == "front":
        targets = [item for item in targets if item.lane == "front"] or targets
    if not targets:
        return False
    profiles = {
        item.id or index: _resources_of(item).get("dex_save")
        or {"bonus": item.dexterity_modifier, "evasion": False, "advantage": False}
        for index, item in enumerate(targets)
    }
    if bodily is not None:  # quick feet are no help against cold and gas
        profiles = {
            key: {
                **profile,
                "bonus": bodily.get(key, (0, False))[0],
                "advantage": bodily.get(key, (0, False))[1],
                "evasion": False,
                "evade": 0,
            }
            for key, profile in profiles.items()
        }
    saves = {}
    for index, item in enumerate(targets):
        profile = profiles[item.id or index]
        states = _conditions(item)
        lifts = {"foresight", "holy_aura", "zealous", "candlelit"}
        if bodily is None:
            lifts |= {"dodging", "hasted"}
        better = bool(profile.get("advantage")) or bool(lifts & set(states))
        better = better or (enemy_key(actor) in CASTERS and spell_proof(item))
        worse = "restrained" in states and bodily is None
        natural = roll_formula("1d20", random_source=dice).total
        if better != worse:
            second = roll_formula("1d20", random_source=dice).total
            natural = max(natural, second) if better else min(natural, second)
        if "trance" in states:
            natural = max(natural, 10)
        lift = int("rodlight" in states and bodily is None)
        if "blessed" in states and bodily is None:
            lift += roll_formula(BLESS_DIE, random_source=dice).total
        short = dc - natural - int(profile.get("bonus", 0)) - lift
        if short > 0 and (luck := lucky_save(item, short, dice=dice)):
            short -= luck
            events.append(
                f"{item.name}'s patron lends a hand: +{luck} on the save (Dark One's Own Luck)."
            )
        if short > 0:
            short -= fate_lifts(item, short, events, partial(roll_formula, random_source=dice))
        frozen = "paralyzed" in states and bodily is None
        made = short <= 0 and not frozen
        held = _resources_of(item)
        if not made and profile.get("reroll") and not held.get("indomitable_used"):
            held["indomitable_used"] = True
            item.resources_json = json.dumps(held)
            made = (
                roll_formula("1d20", random_source=dice).total + int(profile.get("bonus", 0)) >= dc
            )
            events.append(
                f"{item.name} refuses to fall and tries again (Fanatical Focus): "
                + ("it works." if made else "no luck.")
            )
        if not made and not frozen:
            made = second_try(item, int(profile.get("bonus", 0)), dc, events, dice=dice)
        spare = int(profile.get("evade") or 0)
        if not made and spare:
            made = True
            held = _resources_of(item)
            held["dex_save"] = {**profile, "evade": spare - 1}
            held["wand_charges"] = {
                **(held.get("wand_charges") or {}),
                "ring of evasion": spare - 1,
            }
            item.resources_json = json.dumps(held)
            events.append(f"{item.name}'s ring of evasion whisks them out of the way.")
        saves[item.id or index] = made
    damage = roll_formula(damage_dice, random_source=dice).total
    parts = []
    for index, item in enumerate(targets):
        saved = saves[item.id or index]
        evasion = bodily is None and (
            bool(profiles[item.id or index].get("evasion")) or evades(item, party)
        )
        if evasion:
            taken = 0 if saved else damage // 2
            note = " (dodged it all, Evasion)" if saved else " (half, Evasion)"
        else:
            taken = damage // 2 if saved else damage
            note = "" if not saved else " (half)" if bodily is not None else " (dodged half)"
            if saved and bodily is None and interposes(item, events):
                taken, note = 0, " (behind the shield)"
        element = BLAST_ELEMENT.get(enemy_key(actor))
        tough = element in (profiles[item.id or index].get("resist") or []) or (
            element is not None and shrugs(item, element)
        )
        if element and tough and taken:
            taken //= 2
            note += f" (resists {element})"
        elif taken and enemy_key(actor) in CASTERS and spell_proof(item):
            taken //= 2
            note += " (Spell Resistance)"
        if element and (
            element in (profiles[item.id or index].get("immune") or [])
            or _shrugs_off(item, element)
        ):
            taken = 0
            note = f" (immune to {element})"
        if globed(actor, item):
            taken = 0
            note = " (the globe keeps it out)"
        taken = spared(item, taken, party, events)
        through = ward_absorb(item, taken, [])
        if through < taken:
            note += f" ({taken - through} soaked up)"
        taken = through
        item.current_hp = max(0, item.current_hp - taken)
        parts.append(f"{item.name} {taken}{note}")
        if element and tough and taken:
            answers_foul_shot(
                item, [actor], element, events, partial(roll_formula, random_source=dice)
            )
        if (
            lingers
            and not saved
            and item.current_hp > 0
            and not (lingers == "poisoned" and _shrugs_off(item, "poison"))
        ):
            _add_condition(item, lingers)
    resources["breath_used"] = True
    actor.resources_json = json.dumps(resources)
    events.append(f"{actor.name} {verb}: {', '.join(parts)}.")
    return True


PRIEST_HEALS = 2


def enemy_heals(
    actor: Combatant,
    enemies: list[Combatant],
    events: list[str],
    *,
    dice: RandomSource | None = None,
) -> bool:
    """An enemy priest spends its turn healing the most hurt ally below half health (twice a fight)."""
    if enemy_key(actor) != "priest":
        return False
    resources = _resources_of(actor)
    used = int(resources.get("heals_used", 0))
    if used >= PRIEST_HEALS:
        return False
    hurt = [
        item
        for item in enemies
        if not item.defeated and 0 < item.current_hp and item.current_hp * 2 < item.max_hp
    ]
    if not hurt:
        return False
    patient = min(hurt, key=lambda item: item.current_hp / item.max_hp)
    healed = min(
        patient.max_hp - patient.current_hp, roll_formula("2d8+2", random_source=dice).total
    )
    patient.current_hp += healed
    resources["heals_used"] = used + 1
    actor.resources_json = json.dumps(resources)
    who = "itself" if patient is actor else patient.name
    events.append(f"{actor.name} heals {who} for {healed} HP.")
    return True


HEALING_SPELLS = ("cure_wounds", "healing_word")
DEEP_WOUND = 50  # missing this many HP, a companion who knows Heal casts it


def companion_heals(
    session: Session, actor: Combatant, party: list[Combatant], events: list[str]
) -> bool:
    """A companion with healing magic spends a slot on a friend below half health."""
    if actor.side != "party" or not actor.character_id:
        return False
    character = session.get(Character, actor.character_id)
    if character is None or character.role == "protagonist":
        return False
    from dndllm26.game.companion_orders import holding_magic

    hurt = [
        item
        for item in party
        if not item.defeated
        and item.max_hp > 0
        and item.current_hp * 2 < item.max_hp
        and (item.current_hp == 0 or not holding_magic(character))
    ]
    if not hurt:
        return False
    if _divine_spark(session, character, actor, hurt, events):
        return True
    resources = normalise_resources(
        character.character_class, character.level, json.loads(character.resources_json or "{}")
    )
    worst = min(hurt, key=lambda item: item.current_hp / item.max_hp)
    known = spells_of(character)
    spell = (
        "heal"
        if "heal" in known
        and worst.max_hp - worst.current_hp >= DEEP_WOUND
        and slot_for(resources.get("spell_slots", {}), "6")
        else next((name for name in HEALING_SPELLS if name in known), None)
    )
    if spell is None:
        return False
    slot = slot_for(resources.get("spell_slots", {}), str(SPELLS[spell].level))
    if slot is None:
        return False
    resources["spell_slots"][slot] -= 1
    resources.update(
        {flag: value for flag, value in _resources_of(actor).items() if flag in CARRIED_IN_FIGHT}
    )
    character.resources_json = json.dumps(resources)
    actor.resources_json = character.resources_json
    target = min(hurt, key=lambda item: item.current_hp / item.max_hp)
    dice = spell_dice(
        spell, character.level, int(slot) - SPELLS[spell].level, spell_numbers(character)[2]
    )
    path = subclass_of(character.resources_json)
    supreme = path == "life" and character.level >= 17  # Supreme Healing
    healed = min(
        target.max_hp - target.current_hp,
        max(1, highest(dice) if supreme else roll_formula(dice).total)
        + heal_bonus(path, spell, int(slot)),
    )
    target.current_hp += healed
    target.death_successes = target.death_failures = 0
    if target.character_id and (patient := session.get(Character, target.character_id)):
        patient.current_hp = target.current_hp
        session.add(patient)
    session.add_all([character, actor, target])
    events.append(
        f"{actor.name} casts {COMBAT_ACTIONS[spell]['label']} and restores {healed} HP to {target.name}."
    )
    encounter = session.get(Encounter, actor.encounter_id)
    if encounter is not None:
        scene = Scene(session, encounter, party, events, roll_formula)
        after_healing(scene, actor, character, target, int(slot))
    return True


DRAINERS = keys_where("drains") | {"wight", "specter", "vampire_spawn"}


def life_drain(
    session: Session, actor: Combatant, target: Combatant, damage: int, events: list[str]
) -> None:
    """A wight's or specter's blow also lowers the victim's hit point maximum until a long rest."""
    if enemy_key(actor) not in DRAINERS or damage <= 0 or target.side != "party":
        return
    drained = min(damage, target.max_hp - 1)
    if shrugs(target, "necrotic"):
        drained //= 2
    if drained <= 0:
        return
    target.max_hp -= drained
    target.current_hp = min(target.current_hp, target.max_hp)
    # Kept on the fighter as well, because the sheet is copied back from it after the turn.
    on_fighter = _resources_of(target)
    on_fighter["drained"] = int(on_fighter.get("drained", 0)) + drained
    target.resources_json = json.dumps(on_fighter)
    if target.character_id and (character := session.get(Character, target.character_id)):
        resources = json.loads(character.resources_json or "{}")
        resources["drained"] = int(resources.get("drained", 0)) + drained
        character.resources_json = json.dumps(resources)
        character.max_hp = max(1, character.max_hp - drained)
        character.current_hp = min(character.current_hp, character.max_hp)
        session.add(character)
    events.append(
        f"{actor.name} drains {target.name}'s life: their maximum HP drops by {drained} "
        "until a long rest."
    )


def _typed(
    session: Session,
    actor: Combatant,
    target: Combatant,
    damage: int,
    action_id: str,
    events: list[str],
) -> int:
    """A hero's damage after the foe's immunities, resistances and weaknesses."""
    if target.side != "enemy" or actor.side != "party":
        return damage
    character = session.get(Character, actor.character_id) if actor.character_id else None
    types = (
        beast_types(actor, target)
        if form_of(actor) and action_id == "weapon_attack"
        else tuple(filter(None, (_resources_of(actor).get("deals"),)))
        if is_creature(actor)
        else blow_types(action_id, character)
    )
    if types == ("bludgeoning",) and "attuned" in _conditions(actor):
        types = best_element(target, ELEMENTS)  # fists of fire, frost and stone
    elif len(types) == 1 and character is not None and not form_of(actor):
        types = _finest_edge(character, action_id, types, target)
    if damage and "fire" in types and "oiled" in _conditions(target):
        _remove_condition(target, "oiled")
        damage += OIL_BURNS
        events.append(f"The oil on {target.name} goes up in flames ({OIL_BURNS} more).")
    through, verdict = temper(enemy_key(target), damage, types)
    if verdict == "resists" and ignores_resistance(actor, action_id, types):
        return damage
    if verdict:
        events.append(temper_line(target.name, types, verdict, enemy_key(target)))
    return through


def _finest_edge(
    character: Character, action_id: str, types: tuple[str, ...], target: Combatant
) -> tuple[str, ...]:
    """The blows whose kind of harm the fighter picks: a monk's fists from level 6 (Empowered
    Strikes) and a warlock's pact blade. They take whatever bites deepest."""
    bare = action_id == "flurry_of_blows" or not weapon_of(character)[0]
    if bare and character.character_class == "Monk" and character.level >= EMPOWERED_STRIKES_LEVEL:
        return best_element(target, (*types, "force"))
    if action_id in WEAPON_BLOWS - {"flurry_of_blows", "offhand_attack"} and pact_blade(character):
        return best_element(target, (*types, "necrotic", "psychic", "radiant"))
    return types


def ignores_resistance(actor: Combatant, action_id: str, types: tuple[str, ...]) -> bool:
    """Elemental Adept for spells; the Boon of Irresistible Offense for weapon blows."""
    feats = feats_of(actor.resources_json)
    if action_id in WEAPON_BLOWS or action_id == "weapon_attack":
        return "boon_irresistible_offense" in feats
    return bool(types) and all(f"elemental_adept_{kind}" in feats for kind in types)


def _party_courage(session: Session, heroes: Sequence[Combatant]) -> bool:
    from dndllm26.game.harm import _courage

    found = [session.get(Character, item.character_id) for item in heroes if item.character_id]
    return _courage([character for character in found if character])


def _after_resistance(target: Combatant, damage: int) -> int:
    """A raging barbarian shrugs off half of every weapon blow, as some high-level casters do."""
    halved = "raging" in _conditions(target) or halves_weapons(target) or shadowy(target)
    return damage // 2 if halved else damage


DEFENDER = 3  # what the Defender can give to the guard instead of the blow


def _effective_defense(combatant: Combatant) -> int:
    defense = spell_defense(combatant, combatant.armor_class)
    if "corroded" in _conditions(combatant):
        defense -= 1
    return max(1, defense)


def _clear_encounter_conditions(session: Session, encounter: Encounter) -> None:
    keep_beasts(session, _combatants(session, encounter.id))
    count_servants(session, _combatants(session, encounter.id))
    after_the_fight(session, _combatants(session, encounter.id))
    for combatant in _combatants(session, encounter.id):
        take_off(combatant, [])
        held = _resources_of(combatant)
        passing = {"poisoned"} if held.get("sick_of") else set()
        remaining = [
            value
            for value in _conditions(combatant)
            if value not in _ENCOUNTER_CONDITIONS and value not in passing
        ]
        combatant.conditions_json = json.dumps(remaining)
        if any(
            [spend_fight_elixirs(held), *(held.pop(flag, None) is not None for flag in FIGHT_FLAGS)]
        ):
            combatant.resources_json = json.dumps(held)
        session.add(combatant)
        if combatant.character_id:
            character = session.get(Character, combatant.character_id)
            if character:
                character.conditions_json = combatant.conditions_json
                stored = json.loads(character.resources_json or "{}")
                if stored.get("lent_shape") or (stored.get("beast") or {}).get("by"):
                    for flag in (
                        "temp_hp",
                        "beast",
                    ):  # a shape by a spell doesn't outlive the fight
                        stored.pop(flag, None)
                if any(
                    [
                        spend_fight_elixirs(stored),
                        *(stored.pop(flag, None) is not None for flag in FIGHT_FLAGS),
                    ]
                ):
                    character.resources_json = json.dumps(stored)
                session.add(character)


def _character_level(session: Session, combatant: Combatant) -> int:
    character = session.get(Character, combatant.character_id) if combatant.character_id else None
    return character.level if character else 1


def _character_class(session: Session, combatant: Combatant) -> str:
    character = session.get(Character, combatant.character_id) if combatant.character_id else None
    return character.character_class if character else ""


def _is_dying(combatant: Combatant) -> bool:
    return combatant.current_hp == 0 and not combatant.defeated and combatant.death_successes < 3


def _try_stabilize(
    session: Session, actor: Combatant, patient: Combatant, events: list[str]
) -> None:
    """A companion spends their turn on a Medicine check (WIS, DC 10) for the dying hero."""
    character = session.get(Character, actor.character_id) if actor.character_id else None
    modifier = 0
    if character:
        modifier = score_modifier(character, "wisdom")
        if "Medicine" in json.loads(character.skills_json):
            modifier += proficiency_bonus(character.level)
    check = roll_formula(f"1d20{modifier:+d}" if modifier else "1d20")
    if check.total >= 10:
        patient.death_successes = 3
        patient.death_failures = 0
        events.append(f"{actor.name} stabilizes {patient.name}.")
    else:
        events.append(f"{actor.name} tries to stabilize {patient.name} but fails.")
    session.add_all([actor, patient])


def _kill(session: Session, encounter: Encounter, combatant: Combatant, events: list[str]) -> None:
    from dndllm26.game.history import record_fallen

    if pit.carried_out(session, encounter, combatant, events):
        return
    foes = sorted(
        {item.name for item in _combatants(session, encounter.id) if item.side == "enemy"}
    )
    combatant.defeated = True
    combatant.current_hp = 0
    session.add(combatant)
    character = session.get(Character, combatant.character_id) if combatant.character_id else None
    if character:
        record_fallen(
            session, character, f"Died of wounds fighting {', '.join(foes) or 'their foes'}."
        )
    events.append(f"{combatant.name} dies.")


def _wake_downed_party(session: Session, encounter: Encounter, events: list[str]) -> None:
    for combatant in _combatants(session, encounter.id):
        if combatant.side != "party" or combatant.defeated or combatant.current_hp > 0:
            continue
        if is_creature(combatant):
            continue
        combatant.current_hp = 1
        combatant.death_successes = combatant.death_failures = 0
        session.add(combatant)
        character = (
            session.get(Character, combatant.character_id) if combatant.character_id else None
        )
        if character:
            character.current_hp = 1
            session.add(character)
        events.append(f"{combatant.name} comes to with 1 HP.")


def _finish_victory(
    session: Session, encounter: Encounter, events: list[str], *, talked: bool = False
) -> None:
    from dndllm26.game import loot

    encounter.status = "victory"
    heroes = [
        item for item in _combatants(session, encounter.id)
        if item.side == "party" and not is_creature(item)
    ]  # fmt: skip
    events.append(
        "The fight is over, and nobody else gets hurt."
        if talked
        else f"{heroes[0].name} wins the fight."
        if len(heroes) == 1
        else "The party wins the encounter."
    )
    fallen = [
        enemy_key(item)
        for item in _combatants(session, encounter.id)
        if item.side == "enemy"
        and item.defeated
        and not json.loads(item.resources_json or "{}").get("fled")
    ]
    foes = [item for item in _combatants(session, encounter.id) if item.side == "enemy"]
    if pit.won(session, encounter, foes, events):
        _award_fight_deeds(session, encounter, events)
        _clear_encounter_conditions(session, encounter)
        _wake_downed_party(session, encounter, events)
        session.add(encounter)
        return
    loot.collect_loot(session, encounter.campaign_id, fallen, events)
    note_the_sleepers(session, encounter.campaign_id, _combatants(session, encounter.id))
    delves.crown(session, encounter.campaign_id)
    from dndllm26.game.lairs import fell
    from dndllm26.game.plagues import after_the_fight

    fell(session, encounter.campaign_id, fallen, events)
    after_the_fight(session, encounter.campaign_id, fallen, heroes)
    _award_fight_deeds(session, encounter, events)
    _clear_encounter_conditions(session, encounter)
    if style.is_true():
        _wake_downed_party(session, encounter, events)
    session.add(encounter)
    _aftermath(session, encounter, events)


def _weapon_mastery(
    session: Session,
    encounter: Encounter,
    actor: Combatant,
    target: Combatant,
    weapon_id: str,
    events: list[str],
    *,
    hit: bool,
) -> None:
    """The hero's weapon mastery after a Weapon Attack (not in beast form)."""
    if weapon_id not in {
        "weapon_attack",
        "sneak_attack",
        "divine_smite",
    } or "wild_shape" in _conditions(actor):
        return
    character = session.get(Character, actor.character_id) if actor.character_id else None
    found = weapon_mastery(character) if character else None
    if character is None or found is None:
        return
    _weapon, mastery = found
    modifier = score_modifier(character, attack_ability(character.character_class))
    foes = [item for item in _combatants(session, encounter.id) if item.side == "enemy"]
    if hit:
        mastery_on_hit(
            mastery,
            actor,
            target,
            foes,
            events,
            save_dc=8 + proficiency_bonus(character.level) + modifier,
            attack_bonus=actor.attack_bonus,
            weapon_dice=weapon_dice(_weapon_formula(actor)),
        )
    else:
        mastery_on_miss(mastery, target, modifier, events)
    session.add(actor)
    session.add_all(foes)


OPPORTUNITY_BLOCKERS = BOSS_DISABLED | {"restrained", "prone", "jolted", "blinded"}


def opportunity_attack(
    mover: Combatant,
    everyone: Sequence[Combatant],
    events: list[str],
    *,
    dice: RandomSource | None = None,
) -> Combatant | None:
    """A hero stepping back out of the front line gives one front-line foe a parting swing.

    Cunning Action and Misty Step slip away without it. Returns the foe that swung, if any.
    """
    if "attuned" in _conditions(mover) and int(_resources_of(mover).get("hero_level", 1)) >= 11:
        return None  # Stride of the Elements: gone through the air
    if "flying" in _conditions(mover) or ((form := form_of(mover)) and form.flies):
        return None
    foe = next(
        (
            item
            for item in everyone
            if item.side == "enemy"
            and not item.defeated
            and item.current_hp > 0
            and item.lane == "front"
            and not OPPORTUNITY_BLOCKERS.intersection(_conditions(item))
        ),
        None,
    )
    if foe is None:
        return None
    attack = roll_formula(f"1d20{foe.attack_bonus:+d}", random_source=dice).total
    if _gear(mover, "double_speed"):  # boots of speed
        attack = min(attack, roll_formula(f"1d20{foe.attack_bonus:+d}", random_source=dice).total)
    if attack < _effective_defense(mover):
        events.append(f"{foe.name} takes a parting swing at {mover.name} and misses.")
        return foe
    damage = _after_resistance(mover, roll_formula(foe.damage_formula, random_source=dice).total)
    damage = ward_absorb(mover, damage, events)
    mover.current_hp = max(0, mover.current_hp - damage)
    if mover.current_hp == 0:
        mover.death_successes = mover.death_failures = 0
    events.append(f"{foe.name} takes a parting swing at {mover.name} for {damage} damage.")
    return foe


def _award_fight_deeds(session: Session, encounter: Encounter, events: list[str]) -> None:
    from dndllm26.game.deeds import award_deeds, deed_line

    foes = [enemy_key(item) for item in _combatants(session, encounter.id) if item.side == "enemy"]
    levels = [
        character.level
        for character in session.exec(
            select(Character).where(Character.campaign_id == encounter.campaign_id)
        ).all()
    ]
    deadly = fight_danger(foes, levels) == "Deadly"
    for deed in award_deeds(session, encounter.campaign_id, deadly_win=deadly, announce=False):
        events.append(deed_line(deed))


def _aftermath(session: Session, encounter: Encounter, events: list[str]) -> None:
    """It's over, one way or another: what do those make of it who were there?"""
    from dndllm26.game import bonds, chase, spirits
    from dndllm26.game.crime import trade

    nemesis.after_the_fight(session, encounter, events)
    session.flush()
    if encounter.status == "fled":
        down = [
            one.name for one in _combatants(session, encounter.id)
            if one.side == "party" and one.current_hp <= 0
        ]  # fmt: skip
        bonds.left_behind(session, encounter.campaign_id, down)
    spirits.reckon(session, encounter.campaign_id)
    trade.after_the_fight(session, encounter)
    chase.after_the_fight(session, encounter)


def lose_fight(session: Session, encounter: Encounter, events: list[str]) -> list[int]:
    """The whole party is down. Returns ids of characters who died."""
    if pit.lost(session, encounter, events):
        _clear_encounter_conditions(session, encounter)
        return []
    if not style.is_true():
        _recover_party(session, encounter, events, "The party was overwhelmed.")
        _aftermath(session, encounter, events)
        return []
    from dndllm26.game.fate import apply_defeat

    dead = apply_defeat(session, encounter, events)
    _aftermath(session, encounter, events)
    return dead


# Each healing potion's action.
POTION_ACTIONS = {
    "drink_potion": "healing potion",
    "drink_greater_potion": "potion of greater healing",
    "drink_superior_potion": "potion of superior healing",
    "drink_supreme_potion": "potion of supreme healing",
}
# What a beast has no hands for.
SHAPE_PREFIX = "become:"
NEEDS_HANDS = frozenset(
    {"offhand_attack", "drink_potion", *POTION_ACTIONS, *FLASKS, "wild_shape"}
)  # fmt: skip


def potions_in_pack(
    character: Character, *, greater: bool = False, kind: str = ""
) -> tuple[str, int]:
    """The pack's healing-potion entry name and how many there are (both spellings count)."""
    wanted = kind or ("potion of greater healing" if greater else "healing potion")
    for entry in json.loads(character.inventory_json or "[]"):
        parsed = parse_entry(entry)
        if parsed and (item := identify(parsed[0])) and item.name == wanted:
            return parsed[0], parsed[1]
    return wanted, 0


FEARLESS = keys_where("fearless") | frozenset(
    {
        "skeleton",
        "zombie",
        "wight",
        "ghoul",
        "gargoyle",
        "vampire_spawn",
        "gelatinous_cube",
        "specter",
        "shadow",
    }
)
MORALE_DC = 10


def check_morale(
    session: Session,
    encounter: Encounter,
    events: list[str],
    *,
    dice: RandomSource | None = None,
) -> bool:
    """Once half the enemy side has fallen, the rest test their nerve once. True if they fled."""
    if encounter.status != "active":
        return False
    if hunts.breaks_away(session, encounter, events):
        return True
    enemies = [item for item in _combatants(session, encounter.id) if item.side == "enemy"]
    standing = [item for item in enemies if not item.defeated]
    if len(enemies) < 2 or not standing or (len(enemies) - len(standing)) * 2 < len(enemies):
        return False
    if any(json.loads(item.resources_json or "{}").get("morale_checked") for item in standing):
        return False
    if all(enemy_key(item) in FEARLESS for item in standing):
        return False
    nerve = roll_formula("1d20", random_source=dice).total
    for item in standing:
        resources = json.loads(item.resources_json or "{}")
        resources["morale_checked"] = True
        item.resources_json = json.dumps(resources)
        session.add(item)
    if nerve >= MORALE_DC:
        events.append(f"Morale check: {nerve} vs DC {MORALE_DC}. The enemy holds its ground.")
        return False
    from dndllm26.game.loot import PEOPLE

    names = sorted({item.name for item in standing})
    surrender = (
        all(enemy_key(item) in PEOPLE for item in standing)
        and roll_formula("1d6", random_source=dice).total <= 3
    )
    pinned = (
        [] if surrender else [item.name for item in standing if "grappled" in _conditions(item)]
    )
    caught = (
        []
        if surrender
        else [
            item.name
            for item in standing
            if "slowed" in _conditions(item) and item.name not in pinned
        ]
    )
    if not surrender:
        everyone = _combatants(session, encounter.id)
        scene = Scene(session, encounter, everyone, events, roll_formula)
        held = {*pinned, *caught}
        stopped = parting_shots(scene, [item for item in standing if item.name not in held])
        caught += stopped
        session.add_all(everyone)
        if encounter.status != "active":
            return True  # the last of them fell as it turned
        standing = [item for item in standing if not item.defeated]
        names = sorted({item.name for item in standing})
    else:
        stopped = []
    for item in standing:
        resources = json.loads(item.resources_json)
        if item.name in pinned:
            resources["surrendered"] = True
        elif item.name not in caught:
            resources["surrendered" if surrender else "fled"] = True
        item.resources_json = json.dumps(resources)
        item.defeated = True
        session.add(item)
    events.append(
        f"Morale check: {nerve} vs DC {MORALE_DC}. With half their side down, "
        + morale_line(names, surrender=surrender)
    )
    for name in caught:
        events.append(
            f"{name} gets no further: the blow stops it where it stands."
            if name in stopped
            else f"{name} is too hobbled to get away and is cut down."
        )
    for name in pinned:
        events.append(f"{name} is pinned and can't run: taken captive.")
    _note_captives(session, encounter, names if surrender else pinned)
    _finish_victory(session, encounter, events)
    return True


def _note_captives(session: Session, encounter: Encounter, names: list[str]) -> None:
    """Prisoners are a fact the GM must keep: they can be questioned, freed or handed over."""
    if not names:
        return
    from dndllm26.game.campaigns import get_or_create_world_state
    from dndllm26.game.gm_memory import rule_fact

    who = names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"
    where = get_or_create_world_state(session, encounter.campaign_id).current_location
    rule_fact(
        session,
        encounter.campaign_id,
        f"{who} surrendered to the party{f' at {where}' if where else ''} and "
        f"{'is its captive' if len(names) == 1 else 'are its captives'}.",
    )


def morale_line(names: list[str], *, surrender: bool) -> str:
    """'Priest throws down its weapon and surrenders.' / 'Orc 1 and Orc 2 break and flee.'"""
    who = names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"
    if len(names) == 1:
        return (
            f"{who} throws down its weapon and surrenders."
            if surrender
            else f"{who} breaks and flees."
        )
    return (
        f"{who} throw down their weapons and surrender." if surrender else f"{who} break and flee."
    )


def _no_foes_standing(session: Session, encounter: Encounter) -> bool:
    """Nobody left to fight. Foes banished from this world don't count: by the time they could
    return, the party is long gone."""
    return not any(
        item.side == "enemy" and not item.defeated and not away(item)
        for item in _combatants(session, encounter.id)
    )


def _settle_if_decided(session: Session, encounter: Encounter, events: list[str]) -> bool:
    """End the fight if one side has nobody left standing. True if it ended."""
    if encounter.status != "active":
        return True
    combatants = _combatants(session, encounter.id)
    if not any(item.side == "enemy" and not item.defeated for item in combatants):
        _finish_victory(session, encounter, events)
        return True
    if not any(
        item.side == "party" and not item.defeated and item.current_hp > 0 for item in combatants
    ) or pit.hero_is_down(session, encounter, combatants):
        lose_fight(session, encounter, events)
        return True
    return False


AUTO_RESOLVE_ROUNDS = 20


def _resolve_without_hero(session: Session, encounter: Encounter, events: list[str]) -> None:
    """The hero can't act (dead or unconscious): companions and foes fight it out."""
    for _round in range(AUTO_RESOLVE_ROUNDS):
        for actor in _combatants(session, encounter.id):
            if _settle_if_decided(session, encounter, events) or check_morale(
                session, encounter, events
            ):
                return
            if actor.defeated or actor.current_hp <= 0:
                continue
            combatants = _combatants(session, encounter.id)
            if actor.side == "party":
                foes = [item for item in combatants if item.side == "enemy" and not item.defeated]
                target = min(foes, key=lambda item: item.current_hp, default=None)
            else:
                standing = [
                    item
                    for item in combatants
                    if item.side == "party" and not item.defeated and item.current_hp > 0
                ]
                target = next((item for item in standing if item.lane == "front"), None) or (
                    standing[0] if standing else None
                )
            if target is None:
                continue
            attack = roll_formula(f"1d20{actor.attack_bonus:+d}")
            if attack.total >= _effective_defense(target):
                damage = _after_resistance(target, roll_formula(actor.damage_formula).total)
                killed = actor.side == "enemy" and massive_damage_kills(target, damage)
                target.current_hp = max(0, target.current_hp - damage)
                if killed:
                    _killed_outright(session, encounter, target, actor.name, events)
                if target.side == "enemy":
                    target.defeated = target.current_hp == 0
                elif target.current_hp == 0 and not target.defeated:
                    target.death_successes = target.death_failures = 0
                events.append(hit_line(actor.name, target.name, damage))
                _stays_up(session, target, events)
                character = (
                    session.get(Character, target.character_id) if target.character_id else None
                )
                if character:
                    character.current_hp = target.current_hp
                    session.add(character)
                session.add(target)
            else:
                events.append(f"{actor.name} misses {target.name}.")
        encounter.round_number += 1
    if not _settle_if_decided(session, encounter, events):
        encounter.status = "fled"
        if not pit.lost(session, encounter, events, how="left"):
            events.append("The fighting breaks off.")
            _aftermath(session, encounter, events)
        _clear_encounter_conditions(session, encounter)
        _wake_downed_party(session, encounter, events)
        session.add(encounter)


def surrender_dc(*, standing: int, total: int) -> int:
    """15, easier (12) once half their side is down, harder with every extra foe still up."""
    dc = 15 + 2 * max(0, standing - 1)
    if (total - standing) * 2 >= total:
        dc -= 3
    return dc


def _can_demand(combatants: Sequence[Combatant]) -> bool:
    """People only, once at least one of them has fallen, and only once a fight."""
    enemies = [item for item in combatants if item.side == "enemy"]
    standing = [item for item in enemies if not item.defeated]
    return (
        _all_people(combatants)
        and len(standing) < len(enemies)
        and not any(enemy_key(item) in FEARLESS for item in standing)
        and not any(_resources_of(item).get("demanded") for item in standing)
    )


def _demand_dc(session: Session, encounter_id: int | None) -> int:
    enemies = [item for item in _combatants(session, encounter_id) if item.side == "enemy"]
    standing = sum(not item.defeated for item in enemies)
    return surrender_dc(standing=max(1, standing), total=max(1, len(enemies)))


def _demand_surrender(
    session: Session, encounter: Encounter, actor: Combatant, events: list[str], cowed: bool
) -> None:
    standing = [
        item
        for item in _combatants(session, encounter.id)
        if item.side == "enemy" and not item.defeated
    ]
    names = sorted({item.name for item in standing})
    for item in standing:
        resources = _resources_of(item)
        resources["demanded"] = True
        if cowed:
            resources["surrendered"] = True
            item.defeated = True
        item.resources_json = json.dumps(resources)
        session.add(item)
    if not cowed:
        who = names[0] if len(names) == 1 else "They"
        events.append(f"{actor.name} demands their surrender. {who} refuse and fight on.")
        return
    events.append(f"{actor.name} demands their surrender. " + morale_line(names, surrender=True))
    _note_captives(session, encounter, names)
    _finish_victory(session, encounter, events)


def _all_people(combatants: Sequence[Combatant]) -> bool:
    """Only people take prisoners: every foe still standing must be one."""
    from dndllm26.game.loot import PEOPLE

    standing = [item for item in combatants if item.side == "enemy" and not item.defeated]
    return bool(standing) and all(enemy_key(item) in PEOPLE for item in standing)


def _yield(session: Session, encounter: Encounter, actor: Combatant, events: list[str]) -> None:
    """The party throws down its weapons: the fight ends and they are taken captive, unhurt."""
    if pit.lost(session, encounter, events, how="tap"):
        _clear_encounter_conditions(session, encounter)
        return
    foes = [
        item.name
        for item in _combatants(session, encounter.id)
        if item.side == "enemy" and not item.defeated
    ]
    captors = foes[0] if len(foes) == 1 else f"{', '.join(foes[:-1])} and {foes[-1]}"
    encounter.status = "defeat"
    session.add(encounter)
    _clear_encounter_conditions(session, encounter)
    events.append(f"{actor.name} lays down all weapons and surrenders to {captors}.")
    state = session.exec(
        select(WorldState).where(WorldState.campaign_id == encounter.campaign_id)
    ).first()
    if state:
        fact = f"The party surrendered to {captors} and was taken captive."
        from dndllm26.game.gm_memory import rule_fact

        rule_fact(session, encounter.campaign_id, fact)
        state.current_location = f"Held captive by {captors}"
        state.active_objective = "Find a way out of captivity: talk, bargain, wait or escape."
        facts = [item for item in json.loads(state.facts_json or "[]") if item != fact]
        state.facts_json = json.dumps([*facts, fact][-20:])
        session.add(state)
    _aftermath(session, encounter, events)


def _recover_party(session: Session, encounter: Encounter, events: list[str], reason: str) -> None:
    encounter.status = "defeat"
    _clear_encounter_conditions(session, encounter)
    for combatant in _combatants(session, encounter.id):
        if not combatant.character_id:
            continue
        character = session.get(Character, combatant.character_id)
        if not character:
            continue
        recovered = max(1, (character.max_hp + 3) // 4)
        character.current_hp = recovered
        conditions = set(json.loads(character.conditions_json))
        conditions.add("wounded")
        character.conditions_json = json.dumps(sorted(conditions))
        combatant.current_hp = recovered
        combatant.conditions_json = character.conditions_json
        combatant.death_successes = combatant.death_failures = 0
        session.add(character)
        session.add(combatant)
    state = session.exec(
        select(WorldState).where(WorldState.campaign_id == encounter.campaign_id)
    ).first()
    if state:
        state.current_location = "A place of recovery"
        state.active_objective = "Recover and reassess the setback."
        facts = list(json.loads(state.facts_json))
        if reason not in facts:
            facts.append(reason)
        state.facts_json = json.dumps(facts[-20:])
        session.add(state)
        from dndllm26.game.gm_memory import rule_fact

        rule_fact(session, encounter.campaign_id, reason)
    events.append(reason)


# How much of the party's level budget each foe takes, by challenge rating: 1/4 and under 1,
# 1/2 and 1 cost 2, CR 2 4, CR 3 5, CR 4 7, CR 5 9, CR 6 10, CR 10 15, CR 17 20. One foe whose
# cost equals the party's levels is a hard fight, as the encounter tables have it.
ENEMY_COSTS = {
    "ogre": 4,
    "boar": 1,
    "dire_wolf": 2,
    "giant_spider": 2,
    "specter": 2,
    "shadow": 2,
    "brown_bear": 2,
    "lizardfolk": 2,
    "hell_hound": 5,
    "manticore": 5,
    "wyvern": 10,
    "gelatinous_cube": 4,
    "basilisk": 5,
    "giant_scorpion": 5,
    "bugbear": 2,
    "thug": 2,
    "orc": 2,
    "hobgoblin": 2,
    "gnoll": 2,
    "ghoul": 2,
    "harpy": 2,
    "owlbear": 5,
    "minotaur": 5,
    "wight": 5,
    "veteran": 5,
    "werewolf": 5,
    "gargoyle": 4,
    "mimic": 4,
    "bandit_captain": 4,
    "priest": 4,
    "ettin": 7,
    "troll": 9,
    "hill_giant": 9,
    "vampire_spawn": 9,
    "mage": 10,
    "young_white_dragon": 10,
    "young_black_dragon": 11,
    "young_green_dragon": 12,
    "young_blue_dragon": 14,
    "fire_giant": 14,
    "young_dragon": 15,
    "adult_dragon": 20,
    **{key: monster.cost for key, monster in MONSTERS.items()},
}


def fight_danger(enemy_keys: Sequence[str], party_levels: Sequence[int]) -> str:
    """How the foes measure up against the party: Easy, Fair, Hard or Deadly."""
    ratio = sum(ENEMY_COSTS.get(key, 1) for key in enemy_keys) / max(1, sum(party_levels))
    if ratio < 0.5:
        return "Easy"
    if ratio < 0.8:
        return "Fair"
    if ratio < 1.2:
        return "Hard"
    return "Deadly"


# For a party too green even for the least of its kind.
LESSER_KIN = {
    "dragon": "kobold",
    "ooze": "giant_rat",
    "plant": "giant_centipede",
    "monstrosity": "stirge",
    "elemental": "flying_sword",
}


def stand_in(key: str, budget: int) -> str:
    """The strongest monster of the same kind that the party can afford to meet."""
    color = set(key.split("_")) - {"young", "adult", "ancient", "giant", "dragon", "swarm", "of"}
    kin = [
        (len(color & set(other.split("_"))), ENEMY_COSTS.get(other, 1), other)
        for other in ENEMIES
        if kind_of(other) == kind_of(key)
        and ENEMY_COSTS.get(other, 1) <= budget
        and (other in ENEMY_GUIDE or color & set(other.split("_")))
    ]
    if not kin:
        return LESSER_KIN.get(kind_of(key), "bandit")
    most = max(kin)[:2]  # a blue dragon for a blue dragon, and of those the strongest
    return next(other for alike, cost, other in kin if (alike, cost) == most)


def balanced_enemy_keys(
    session: Session, campaign_id: int, enemy_keys: Sequence[str], *, picked: bool = False
) -> list[str]:
    """The foes that take the field: as many as the party's level budget allows. A foe the
    player chose to fight is always there as itself (true style); one the GM springs on them
    is, at worst, a lesser one of its kind."""
    characters = session.exec(select(Character).where(Character.campaign_id == campaign_id)).all()
    budget = max(1, sum(character.level for character in characters))
    limit = 2 if len(characters) == 1 else 4
    known = [key for key in enemy_keys if key in ENEMIES]
    chosen: list[str] = []
    spent = 0
    for key in known:
        cost = ENEMY_COSTS.get(key, 1)
        itself = picked and style.is_true() and not chosen
        if len(chosen) < limit and (itself or spent + cost <= budget):
            chosen.append(key)
            spent += cost
    if chosen:
        return chosen
    return [stand_in(known[0], budget)] if known else ["bandit"]


def hit_line(actor: str, target: str, damage: int) -> str:
    """The plain hit line; a blow that Cutting Words or a ward takes to nothing does no harm."""
    if damage <= 0:
        return f"{actor} hits {target}, but the blow does no harm."
    return f"{actor} hits {target} for {damage} damage."


def _fitting_targets(action_id: str, combatants: Sequence[Combatant]) -> list[int] | None:
    """For actions that only work on some foes: the ids they can target, or None when any
    standing foe will do. An empty list means none can be targeted."""
    tests: dict[str, Callable[[Combatant], bool]] = {
        "throw_holy_water": lambda foe: kind_of(enemy_key(foe)) in HOLY,
        "shove": lambda foe: shove_dc(foe) is not None,
        "grapple": lambda foe: shove_dc(foe) is not None and "grappled" not in _conditions(foe),
    }
    test = tests.get(action_id)
    if test is None and action_id in SPELLS and SPELLS[action_id].only:
        test = partial(fits, action_id)
    if test is None:
        return None
    standing = [
        item for item in combatants if item.side == "enemy" and not item.defeated and not away(item)
    ]
    good = [item.id or 0 for item in standing if test(item)]
    return None if len(good) == len(standing) and good else good


def _within_reach(
    action_id: str, definition: dict, character: Character, hero: Combatant,
    combatants: Sequence[Combatant], only: list[int] | None,
) -> list[int] | None:  # fmt: skip
    """Leaves out foes in the back lane that a front line stands in the way of."""
    foes = [item for item in combatants if item.side == "enemy" and not item.defeated]
    front = [foe.id or 0 for foe in foes if foe.lane == "front"]
    if (
        definition.get("target") != "enemy" or hero.lane != "front" or not front
        or len(front) == len(foes) or definition.get("range") == "any"
        or reaches_back(hero, character, action_id)
    ):  # fmt: skip
        return only
    return front if only is None else [one for one in only if one in front]


def _openings(hero: Combatant, combatants: Sequence[Combatant]) -> list[int] | None:
    """The foes a rogue has an opening on, or None when that's all of them."""
    foes = [item for item in combatants if item.side == "enemy" and not item.defeated]
    open_to = [foe.id or 0 for foe in foes if sneak_attack_ready(hero, foe, combatants)]
    return None if len(open_to) == len(foes) else open_to


BREATH_FLAG = "breath_weapon_used"


def breath_dice(level: int) -> str:
    """A dragonborn's Breath Weapon: 1d10, 2d10 from level 5, 3d10 from 11, 4d10 from 17."""
    return f"{1 + (level >= 5) + (level >= 11) + (level >= 17)}d10"


def breath_types(character: Character) -> tuple[str, ...]:
    """The element of the dragon in their blood."""
    kind = lineage(character)
    return kind.resists if kind else ("fire",)


def can_hide(character: Character, hero: Combatant, everyone: Sequence[Combatant]) -> bool:
    """The back lane has places to hide. A halfling can also slip behind a friend in front."""
    if hero.lane == "back":
        return True
    return (character.ancestry or "").casefold() == "halfling" and any(
        item.side == "party" and item is not hero and item.lane == "front"
        and not item.defeated and item.current_hp > 0
        for item in everyone
    )  # fmt: skip


def breath_uses_left(character: Character) -> int:
    """Dragonborn breathe as many times as their proficiency bonus between long rests."""
    if (character.ancestry or "").casefold() != "dragonborn":
        return 0
    used = int(json.loads(character.resources_json or "{}").get(BREATH_FLAG, 0))
    return max(0, proficiency_bonus(character.level) - used)


def _innate(action_id: str, definition: dict, hero: Combatant) -> bool:
    """A sorcerer's Innate Sorcery gives their spell attacks advantage."""
    return "innate_sorcery" in _conditions(hero) and bool(definition.get("spell"))


def spark_dice(character: Character) -> str:
    """Divine Spark: 1d8 + the Wisdom bonus, 2d8 from level 7, 3d8 from 13, 4d8 from 18."""
    wisdom, level = score_modifier(character, "wisdom"), character.level
    count = 4 if level >= 18 else 3 if level >= 13 else 2 if level >= 7 else 1
    return f"{count}d8{wisdom:+d}" if wisdom else f"{count}d8"


def _divine_spark(
    session: Session,
    character: Character,
    actor: Combatant,
    hurt: list[Combatant],
    events: list[str],
) -> bool:
    """A cleric companion spends Channel Divinity on Divine Spark before a spell slot."""
    if character.character_class != "Cleric" or character.level < 2:
        return False
    resources = normalise_resources(
        character.character_class, character.level, json.loads(character.resources_json or "{}")
    )
    uses = resources.setdefault("class_uses", {})
    if int(uses.get("turn_undead", 0)) <= 0:
        return False
    uses["turn_undead"] = int(uses["turn_undead"]) - 1
    resources.update(
        {flag: value for flag, value in _resources_of(actor).items() if flag in CARRIED_IN_FIGHT}
    )
    character.resources_json = actor.resources_json = json.dumps(resources)
    target = min(hurt, key=lambda item: item.current_hp / item.max_hp)
    healed = min(
        target.max_hp - target.current_hp, max(1, roll_formula(spark_dice(character)).total)
    )
    target.current_hp += healed
    target.death_successes = target.death_failures = 0
    if target.character_id and (patient := session.get(Character, target.character_id)):
        patient.current_hp = target.current_hp
        session.add(patient)
    session.add_all([character, actor, target])
    events.append(
        f"{actor.name} channels a Divine Spark and restores {healed} HP to {target.name}."
    )
    return True


def carries_poisoners_kit(character: Character | None) -> bool:
    if character is None:
        return False
    pack = json.loads(character.inventory_json or "[]")
    return any("poisoner" in str(item).casefold() for item in pack)


def _cunning_save(
    session: Session, actor: Combatant, target: Combatant, ability: str = "dexterity"
) -> bool:
    """The foe's save against the rogue's Cunning Strike (DC 8 + Dex + proficiency)."""
    from dndllm26.game.bosses import foe_save_bonus

    level = _character_level(session, actor)
    dc = 8 + actor.dexterity_modifier + proficiency_bonus(level)
    return roll_formula("1d20").total + foe_save_bonus(target, ability) >= dc


def cunning_strike(
    session: Session, action_id: str, actor: Combatant, target: Combatant, events: list[str]
) -> None:
    """What the rogue bought with the 1d6 of Sneak Attack they gave up."""
    if action_id == "cunning_trip" and not target.defeated:
        if shove_dc(target) is None:
            events.append(f"{target.name} is far too big to trip.")
        elif _cunning_save(session, actor, target):
            events.append(f"{target.name} keeps its feet.")
        else:
            _add_condition(target, "prone")
            events.append(f"{actor.name} trips {target.name}: it falls prone.")
        rogue = session.get(Character, actor.character_id) if actor.character_id else None
        if (
            rogue is not None
            and rogue.level >= 13
            and subclass_of(rogue.resources_json) == "arcane_trickster"
        ):
            other = next(
                (
                    foe
                    for foe in _combatants(session, actor.encounter_id)
                    if foe.side == "enemy" and foe.id != target.id and not foe.defeated
                    and "prone" not in _conditions(foe) and shove_dc(foe) is not None
                ),
                None,
            )  # fmt: skip
            if other is not None and not _cunning_save(session, actor, other):
                _add_condition(other, "prone")
                session.add(other)
                events.append(f"An unseen hand trips {other.name} too.")
    if action_id == "cunning_poison" and not target.defeated:
        if "poisoned" in _conditions(target):
            pass
        elif _cunning_save(session, actor, target, "constitution"):
            events.append(f"{target.name} shrugs off the poison.")
        else:
            _add_condition(target, "poisoned")
            events.append(f"{target.name} is poisoned by the blade.")
            killer = session.get(Character, actor.character_id) if actor.character_id else None
            if (
                killer is not None
                and killer.level >= 13
                and subclass_of(killer.resources_json) == "assassin"
            ):
                burn = roll_formula("2d6").total  # Envenom Weapons: nothing resists it
                strike(target, burn)
                events.append(
                    f"The venom burns for {burn} more"
                    + (f", and {target.name} falls." if target.defeated else ".")
                )
    if action_id in {"cunning_daze", "cunning_obscure", "cunning_knock_out"}:
        _devious(session, action_id, actor, target, events)
    if action_id == "cunning_withdraw" and actor.lane == "front":
        actor.lane = "back"
        session.add(actor)
        events.append(f"{actor.name} slips back out of reach, to the back lane.")


def _devious(
    session: Session, action_id: str, actor: Combatant, target: Combatant, events: list[str]
) -> None:
    """Devious Strikes, from level 14: daze, blind or knock out."""
    if target.defeated:
        return
    ability = "dexterity" if action_id == "cunning_obscure" else "constitution"
    state = {"cunning_daze": "dazed", "cunning_obscure": "blinded"}.get(action_id, "sleeping")
    if (
        immune_to_state(target, state)
        or _cunning_save(session, actor, target, ability)
        or legendary_resistance(target, events)
    ):
        events.append(f"{target.name} shakes off the {CUNNING[action_id][0].lower()} strike.")
        return
    label = MOVES[action_id].label
    if state == "sleeping":
        dc = 8 + actor.dexterity_modifier + proficiency_bonus(_character_level(session, actor))
        hold(target, state, lasts="save", dc=dc, ability=ability, label=label)
        events.append(f"{target.name} goes down like a sack: out cold until it's hurt or wakes.")
    elif state == "blinded":
        hold(target, state, lasts="turn", label=label)
        events.append(f"{target.name} can't see.")
    else:
        hold(target, state, label=label)
        events.append(f"{target.name} is dazed: a single attack on its next turn.")
    session.add(target)


def flee_line(name: str, *, alone: bool) -> str:
    return f"{name} gets away safely." if alone else f"{name} leads the party to safety."


def massive_damage_kills(target: Combatant, damage: int) -> bool:
    """Real rules: a blow that takes a hero to 0 HP with damage left over equal to their hit
    point maximum kills them outright."""
    return target.side == "party" and damage - target.current_hp >= target.max_hp > 0


def _killed_outright(
    session: Session, encounter: Encounter, target: Combatant, killer: str, events: list[str]
) -> None:
    from dndllm26.game.history import record_fallen

    if not style.is_true() or target.defeated:
        return  # the easy style keeps its knock-outs
    if pit.carried_out(session, encounter, target, events):
        return
    target.defeated = True
    target.current_hp = 0
    session.add(target)
    events.append(f"The blow is too much: {target.name} is killed outright.")
    character = session.get(Character, target.character_id) if target.character_id else None
    if character:
        record_fallen(session, character, f"Killed outright by {killer}.")
