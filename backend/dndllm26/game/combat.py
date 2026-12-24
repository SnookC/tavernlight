from __future__ import annotations

import json
import re
from dataclasses import dataclass, replace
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
    slot_for,
    ability_modifier,
    attack_ability,
    normalise_resources,
    proficiency_bonus,
)
from dndllm26.game import style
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
from dndllm26.game.feats import feats_of
from dndllm26.game.weapon_damage import Grip, weapon_roll
from dndllm26.game.fighting_styles import (
    armor_bonus as style_armor_bonus,
    assign_companion_styles,
    attack_bonus as style_attack_bonus,
    damage_bonus as style_damage_bonus,
    style_of,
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
)
from dndllm26.game.enchantments import dice_only, enchanted_blow
from dndllm26.game.flasks import BURN, FLASKS, HOLY, flask_in_pack, throw_dc
from dndllm26.game.gifts import (
    GIFT_PREFIX,
    gift_action,
    gift_attack,
    gift_dc,
    gifts,
    spend_gift,
)
from dndllm26.game.magic_items import save_bonus, save_edge, spell_bonuses, wears, worn_bonuses
from dndllm26.game.scores import modifier as score_modifier
from dndllm26.game.scores import score
from dndllm26.game.treasury import identify, weapon_in_hand
from dndllm26.game.subclasses import (
    SUBCLASS_ACTIONS,
    assign_companion_subclasses,
    crit_threshold,
    fight_armor_bonus,
    fight_attack_bonus,
    heal_bonus,
    hit_bonus,
    subclass_of,
    ward_hp,
    wild_shape_hp,
)
from dndllm26.game.ancestry import relentless_endurance, save_advantage
from dndllm26.game.dice import RandomSource, roll_formula
from dndllm26.game.exhaustion import exhaustion_penalty
from dndllm26.game.damage_types import blow_types, temper, temper_line, weapon_type
from dndllm26.game.monsters import MONSTERS, defence_line, keys_where, kind_of
from dndllm26.game.weapons import main_weapon as weapon_of
from dndllm26.game.weapons import (
    hero_damage,
    weapon_ability,
    is_ranged,
    martial_arts_die,
    offhand_formula,
    offhand_weapon,
)
from dndllm26.game.skills import skill_bonus
from dndllm26.game.upcast import UPCAST, merge_dice, upcast_formula
from dndllm26.game.saves import aura_bonus, dex_save_profile, trained_saves
from dndllm26.game.masteries import (
    mastery_note,
    mastery_on_hit,
    mastery_on_miss,
    weapon_dice,
    weapon_mastery,
)
from dndllm26.game.scrolls import PREFIX as SCROLL_PREFIX
from dndllm26.game.scrolls import can_read, scroll_action, scrolls_in_pack
from dndllm26.game.wondrous import (
    WAND_PREFIX,
    castings,
    spend_charge,
    wand_action,
    wands_in_pack,
)
from dndllm26.game.bosses import (
    SPELL_SAVE_ABILITY,
    foes_saving_for_half,
    DISABLED as BOSS_DISABLED,
    foe_save_bonus,
    legendary_actor,
    legendary_resistance,
    legendary_strikes,
    sleep_takes,
    spell_save_targets,
)
from dndllm26.game.inventory import apply_inventory_changes, parse_entry

_ENCOUNTER_CONDITIONS = {
    "envenomed",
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
    "mage_armor",
    "marked",
    "raging",
    "restrained",
    "shielded",
    "sleeping",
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
    r"(?!\s+with\b)|strike|stab|slash|shoot|fire\s+(?:at|on)|kill|ambush|"
    r"grapple|tackle|punch|kick|charge|lunge|"
    r"fight(?:s|ing)?(?!\s+(?:for|alongside|beside|through|on|to|back\s+tears|off\s+(?:sleep|fatigue|exhaustion|the\s+cold)|"
    r"(?:the\s+|an?\s+)?(?:urge|temptation|tears|sleep|fatigue|exhaustion|feeling)))|"
    r"accept(?:ing|ed)?\b[^.]{0,40}\b"
    r"(?:duel|challenge|fight)|cast\s+(?:fire|bolt|missile|blast|ray))\b",
    re.IGNORECASE,
)
_PREPARATORY_ACTION_RE = re.compile(
    r"\b(?:look|wait|watch|search)\s+for\s+(?:an?\s+)?opening\b|"
    r"\b(?:prepare|ready|plan|consider|threaten|warn|challenge)\b|"
    r"\b(?:draw|unsheathe|raise|aim)\b(?![^.]{0,45}\b(?:attack|shoot|fire|strike)\b)",
    re.IGNORECASE,
)
_DUEL_RE = re.compile(
    r"\b(?:duel|one[ -]on[ -]one|1\s*on\s*1|single combat|"
    r"accept(?:ing|ed)?\s+(?:the\s+)?(?:challenge|fight))\b",
    re.IGNORECASE,
)
_NPC_ATTACK_RE = re.compile(
    r"\b(?:attacks?|strikes?|stabs?|slashes?|shoots?|grapples?|tackles?|"
    r"(?:charges?|lunges?)\s+(?:at|toward|forward|in|with)\b|"
    r"swings?\s+(?:at|a\s+weapon|his\s+weapon|her\s+weapon|their\s+weapon)\b|"
    r"fires?\s+(?:at|upon)\b|casts?\s+(?:fire|bolt|missile|blast|ray))\b",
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
    *((key, monster.words) for key, monster in reversed(MONSTERS.items())),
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


def attack_damage_formula(action_id: str, base: str, level: int) -> str:
    """Damage dice as the 5e rules scale them: cantrips double at level 5, sneak attack grows."""
    from dndllm26.game.spellcasting import CANTRIPS

    if action_id in SNEAK_ATTACKS:
        dice = 1 + (level - 1) // 2 - (action_id != "sneak_attack")  # Cunning Strike costs 1d6
        return merge_dice(base, f"{dice}d6")
    if action_id in CANTRIPS and level >= 5:
        count, _d, rest = base.partition("d")
        times = 4 if level >= 17 else 3 if level >= 11 else 2
        return f"{int(count or 1) * times}d{rest}"
    return base


def agonizing_blast(
    action_id: str, character_class: str, level: int, charisma: int, formula: str
) -> str:
    """From level 2 a warlock's Eldritch Blast adds their Charisma modifier to the damage."""
    if action_id != "eldritch_blast" or character_class != "Warlock" or level < 2:
        return formula
    bonus = ability_modifier(charisma)
    return f"{formula}{bonus:+d}" if bonus else formula


def natural_d20(formula: str, rolls: list[int]) -> int:
    """The d20 that decides a hit: the single die, or the kept die of an inspired roll."""
    if not rolls:
        return 0
    if formula.startswith("2d20kh1"):
        return max(int(value) for value in rolls)
    if formula.startswith("2d20kl1"):
        return min(int(value) for value in rolls)
    return int(rolls[0]) if formula.startswith("1d20") else 0


def _enemy_template(value: str) -> str:
    lower = value.casefold()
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


def _monster_target(text: str) -> tuple[str, bool]:
    """A monster the action names ("I attack the troll"): its name, and whether there are many."""
    lower = text.casefold()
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
    from dndllm26.game.text import harmless_strike

    committed = (
        bool(_COMMITTED_ACTION_RE.search(action))
        and not bool(_PREPARATORY_ACTION_RE.search(action))
        and not harmless_strike(action)
    )
    npc_attack = bool(narration and _NPC_ATTACK_RE.search(narration))
    if not committed and not npc_attack:
        return CombatAssessment(starts=False)

    duel = bool(_DUEL_RE.search(action))
    combined_text = f"{action}\n{narration}\n{context_text}"
    trigger_text = action if committed else narration
    role_target, plural_target = _explicit_target(trigger_text)
    # Resolve an explicit target before considering names from the surrounding scene.
    target = _mentioned_npc(trigger_text, known_npcs) or role_target
    if target and target.casefold() in role_target.casefold():
        target = role_target  # "the winter wolf" is not the plain Wolf from an earlier fight
    if not target:
        target = _mentioned_npc(combined_text, known_npcs)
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
                    "demand_surrender",
                    "surrender",
                    *(["offhand_attack"] if offhand_weapon(character) else []),
                    *(["breath_weapon"] if breath_uses_left(character) > 0 else []),
                    "flee",
                    *CLASSES[character.character_class]["actions"],
                    *SUBCLASS_ACTIONS.get(subclass_of(character.resources_json) or "", ()),
                    *(["drink_potion"] if potions_in_pack(character)[1] else []),
                    *(
                        action
                        for action, name in POTION_ACTIONS.items()
                        if action != "drink_potion" and potions_in_pack(character, kind=name)[1]
                    ),
                    *(action for action in FLASKS if flask_in_pack(character, action)[1]),
                ]
            )
            if protagonist.current_hp > 0:
                action_ids += [
                    f"{SCROLL_PREFIX}{spell}"
                    for spell in scrolls_in_pack(character)
                    if can_read(character, spell)
                ]
                action_ids += [f"{WAND_PREFIX}{spell}" for spell in wands_in_pack(character)]
                action_ids += [f"{QUAFF_PREFIX}{slug(name)}" for name in elixirs_in_pack(character)]
                action_ids += [f"{GIFT_PREFIX}{spell}" for spell in gifts(character)]
                action_ids += feat_actions(character)
            bonus_spent = bool(_resources_of(protagonist).get("bonus_used"))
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
                if action_id == "surrender" and not _all_people(combatants):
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
                    protagonist.lane != "back" or "hidden" in _conditions(protagonist)
                ):
                    continue
                if bonus_spent and action_id in BONUS_ACTIONS:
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
                if zap:
                    cast = castings(character)[zap]
                    magic = identify(cast.item)
                    many = magic is not None and len(magic.spells) > 1
                    spell_def = COMBAT_ACTIONS[zap]
                    target_type = str(spell_def.get("target", "none"))
                    legal_actions.append(
                        {
                            "id": action_id,
                            "label": cast.item.title()
                            .replace(" Of ", " of ")
                            .replace(" The ", " the ")
                            + (f": {spell_def['label']}" if many else ""),
                            "target_type": target_type,
                            "requires_target": target_type in {"enemy", "ally"},
                            "description": f"Casts {spell_def['label']} without a spell slot, for "
                            f"{cast.cost} charge{'s' if cast.cost != 1 else ''}"
                            + (f", save DC {cast.dc}" if cast.dc else "")
                            + ". "
                            + _action_description(spell_def),
                            "resource": f"{cast.left} charge{'s' if cast.left != 1 else ''}",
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
                if given := gift_action(action_id):
                    spell_def = COMBAT_ACTIONS[given]
                    if _fitting_targets(given, combatants) == [] or (
                        bonus_spent and given in BONUS_ACTIONS
                    ):
                        continue
                    if spell_def.get("damage"):
                        spell_def = {
                            **spell_def,
                            "damage": attack_damage_formula(
                                given, str(spell_def["damage"]), character.level
                            ),
                        }
                    target_type = str(spell_def.get("target", "none"))
                    legal_actions.append(
                        {
                            "id": action_id,
                            "label": spell_def["label"],
                            "target_type": target_type,
                            "requires_target": target_type in {"enemy", "ally"},
                            "description": _action_description(spell_def)
                            + (
                                " · Bonus action: you still get your action"
                                if given in BONUS_ACTIONS
                                else ""
                            ),
                            "resource": "As often as you like"
                            if gifts(character)[given]
                            else "Once a day",
                            **({"bonus": True} if given in BONUS_ACTIONS else {}),
                            **_edges_for(given, spell_def, character, protagonist, combatants),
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
                            "crumbles. " + _action_description(spell_def),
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
                if only_targets == []:
                    continue  # nobody here it can work on (Hold Person against a troll)
                spell_level = str(definition.get("spell_level", ""))
                slot = (
                    slot_for(resources.get("spell_slots", {}), spell_level) if spell_level else None
                )
                if spell_level and slot is None:
                    continue
                pool = str(definition.get("uses_pool") or action_id)
                if definition.get("uses") and resources.get("class_uses", {}).get(pool, 0) <= 0:
                    continue
                target_type = str(definition.get("target", "none"))
                resource_label = None
                slot_levels: list[int] = []
                if spell_level and slot is not None:
                    resource_label = (
                        f"Level {slot} slot · "
                        f"{resources.get('spell_slots', {}).get(slot, 0)} remaining"
                    )
                    if int(slot) > int(spell_level) and action_id in UPCAST:
                        resource_label += f" · stronger at level {slot}"
                    if action_id in UPCAST or action_id == "sleep":
                        slot_levels = sorted(
                            int(key)
                            for key, left in resources.get("spell_slots", {}).items()
                            if int(key) >= int(spell_level) and int(left) > 0
                        )
                elif action_id == "divine_spark" and definition.get("uses"):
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
                    definition = {
                        **definition,
                        "blurb": f"{definition['blurb']} (Dexterity save, DC {throw_dc(character)})",
                    }
                legal_actions.append(
                    {
                        "id": action_id,
                        "label": definition["label"],
                        "target_type": target_type,
                        "requires_target": target_type in {"enemy", "ally"},
                        "description": _action_description(
                            {**definition, "damage": _weapon_formula(protagonist)}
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
                            else {
                                **definition,
                                "damage": f"{_weapon_formula(protagonist)} + 2d8 radiant",
                            }
                            if action_id == "divine_smite"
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
                            " · Bonus action: you still get your action"
                            if action_id in BONUS_ACTIONS
                            else ""
                        ),
                        "resource": resource_label,
                        **({"slot_levels": slot_levels} if len(slot_levels) > 1 else {}),
                        **({"bonus": True} if action_id in BONUS_ACTIONS else {}),
                        **({"only_targets": only_targets} if only_targets else {}),
                        **_edges_for(action_id, definition, character, protagonist, combatants),
                    }
                )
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
                "concentrating": (_resources_of(item).get("concentrating") or {}).get("label"),
                "kind": enemy_key(item) if item.side == "enemy" else None,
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

    for character in characters:
        character.armor_class = armor_class_for(character)
        session.add(character)
        primary = attack_ability(character.character_class)
        magic = worn_bonuses(character)
        path = subclass_of(character.resources_json)
        fight_resources = json.loads(character.resources_json or "{}")
        ward = ward_hp(path, character.level, score_modifier(character, "intelligence"))
        if ward:
            fight_resources["ward_hp"] = ward
        fight_resources["dex_save"] = dex_save_profile(character, aura=aura)
        fight_resources["gear"] = gear_flags(character)
        if fight_resources["gear"].pop("charges", False):
            fight_resources[CHARGING] = True
        if primary not in {"strength", "dexterity"}:
            magic["attack"] = magic["damage"] = 0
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
                initiative=hero_initiative(character, rng),
                max_hp=character.max_hp,
                current_hp=character.current_hp,
                armor_class=character.armor_class
                + magic["armor"]
                + fight_armor_bonus(path)
                + style_armor_bonus(character),
                dexterity_modifier=score_modifier(character, "dexterity"),
                attack_bonus=hero_fight_attack(character),
                damage_formula=hero_fight_damage(character),
                save_dc=8
                + proficiency_bonus(character.level)
                + score_modifier(character, primary)
                + spell_bonuses(character)[1],
                conditions_json=json.dumps(
                    list(
                        dict.fromkeys(
                            [
                                *json.loads(character.conditions_json or "[]"),
                                *fight_conditions(character),
                            ]
                        )
                    )
                ),
                resources_json=json.dumps(fight_resources),
            )
        )
    off_guard = _party_snuck_up(session, campaign_id)
    if off_guard:
        session.flush()
        for item in _combatants(session, encounter.id):
            # 2024 rules: whoever sneaked up starts the fight unseen.
            if item.side == "party" and "hidden" not in _conditions(item):
                item.conditions_json = json.dumps([*_conditions(item), "hidden"])
                session.add(item)
    _mark_darkness(session, campaign_id, encounter)
    place = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first()
    sky = weather_effects(
        _weather_today(session, campaign_id), place.current_location if place else ""
    )
    if "storm" in sky:
        for item in _combatants(session, encounter.id):
            if item.side == "party":
                charged = _resources_of(item)
                charged["storm"] = True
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
                    {"enemy_key": key, **({"fogbound": True} if "fog" in sky else {})}
                ),
                conditions_json=json.dumps(["surprised"] if off_guard and key != "ettin" else []),
            )
        )
    session.flush()
    word = _measure(session, campaign_id, keys, stand_in_for, named, picked=picked)
    if word:
        session.add(Turn(campaign_id=campaign_id, speaker="System", content=word))
        if opening_events is not None:
            opening_events.append(word)
    if not off_guard:
        ambush = _ambush(session, campaign_id, encounter, rng)
        if ambush:
            session.add(Turn(campaign_id=campaign_id, speaker="System", content=ambush))
        if ambush and opening_events is not None:
            opening_events.append(ambush)
    encounter.turn_index = 0
    session.add(encounter)
    resolved_opening = run_opening_turns(session, encounter)
    if opening_events is not None:
        opening_events.extend(resolved_opening)
    return encounter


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


_HIT_LINE = re.compile(r"^(?P<who>.+?) (?:hits .+? |uses .+? |casts .+? )for (?P<n>\d+) damage")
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
            dealt[match.group("who")] = dealt.get(match.group("who"), 0) + int(match.group("n"))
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
) -> tuple[PendingRoll, bool]:
    playable_campaign(session, campaign_id)
    canonical_payload = json.dumps(
        {
            "action_id": action_id,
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
    if action_id not in legal:
        raise ValidationError("That action is not currently available.")
    actor = session.get(Combatant, protagonist_id)
    if not actor or not actor.character_id:
        raise ConflictError("The protagonist combatant is unavailable.")
    character = session.get(Character, actor.character_id)
    if not character:
        raise ConflictError("The protagonist character is unavailable.")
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
    if wand_spell:
        cast = castings(character).get(wand_spell)
        if not cast:
            raise ValidationError("There aren't enough charges left for that.")
        magic = identify(cast.item)
        from_item = {"item": cast.item}
        if cast.dc:
            from_item["item_dc"] = cast.dc
        if magic and magic.fixed_attack:
            from_item["item_attack"] = magic.fixed_attack
        if spent_line := spend_charge(character, cast.item, cast.cost):
            from_item["item_line"] = spent_line
        session.add(character)
        action_id = wand_spell
        scroll_spell = wand_spell  # fired from an item: no slot, no bonus-action rules
    elixir = elixir_action(action_id)
    if elixir:
        from_item = {"elixir": elixir}
        character.inventory_json = json.dumps(
            apply_inventory_changes(json.loads(character.inventory_json or "[]"), [], [elixir])
        )
        session.add(character)
        action_id = "quaff"
    gift = gift_action(action_id)
    if gift:
        from_item = {
            "gift": True,
            "item_attack": gift_attack(character),
            "item_dc": gift_dc(character),
        }
        spend_gift(character, gift)
        session.add(character)
        action_id = gift
        scroll_spell = gift  # no slot either
    if action_id in FLASKS:
        flask, count = flask_in_pack(character, action_id)
        if not count:
            raise ValidationError("There are none of those left in your pack.")
        from_item = {"item_dc": throw_dc(character)}
        character.inventory_json = json.dumps(
            apply_inventory_changes(json.loads(character.inventory_json or "[]"), [], [flask])
        )
        session.add(character)
    definition = COMBAT_ACTIONS[action_id]
    if action_id == "divine_spark":
        definition = {**definition, "effect": spark_dice(character)}
    if action_id == "breath_weapon":
        if breath_uses_left(character) <= 0:
            raise ValidationError("Your breath is spent until a long rest.")
        definition = {**definition, "damage": breath_dice(character.level)}
        spent = json.loads(character.resources_json or "{}")
        spent[BREATH_FLAG] = int(spent.get(BREATH_FLAG, 0)) + 1
        character.resources_json = json.dumps(spent)
    target = session.get(Combatant, target_id) if target_id else None
    if action_id in {"shove", "grapple"} and actor.lane != "front":
        raise ConflictError("You need to be in the front line to lay hands on a foe.")
    if action_id == "hide" and actor.lane != "back":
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
        if action_id == "hold_person" and enemy_key(target) not in _PEOPLE:
            raise ValidationError(f"Hold Person only works on people, not on {target.name}.")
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
        if actor.lane == "front" and target.lane == "back":
            enemy_front = any(
                item["side"] == "enemy" and item["lane"] == "front" and not item["defeated"]
                for item in detail["combatants"]
            )
            if enemy_front and definition.get("range") != "any":
                raise ValidationError("A front-lane enemy blocks that melee target.")
    resources = normalise_resources(
        character.character_class, character.level, json.loads(character.resources_json)
    )
    spell_level = str(definition.get("spell_level", ""))
    upcast = 0
    if spell_level and not scroll_spell:
        slot = slot_for(resources.get("spell_slots", {}), spell_level)
        if slot_level:
            chosen = str(slot_level)
            if (
                slot_level < int(spell_level)
                or int(resources.get("spell_slots", {}).get(chosen, 0)) <= 0
            ):
                raise ValidationError("You have no free slot of that level for this spell.")
            slot = chosen
        if slot is None:
            raise ValidationError("No spell slot remains for that action.")
        resources["spell_slots"][slot] -= 1
        upcast = int(slot) - int(spell_level)
    if action_id == "speedy_recovery":
        definition = {**definition, "effect": hit_die_of(character)}
        resources["hit_dice"] = int(resources.get("hit_dice", character.level)) - 1
    if action_id == "poison_blade":
        resources[POISON_USES] = int(resources.get(POISON_USES, 0)) + 1
    if definition.get("uses") and not gift:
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
    if scroll_spell:
        context["wand" if wand_spell else "gift" if gift else "scroll"] = True
    if upcast > 0:
        context["upcast"] = upcast
    if definition.get("kind") == "attack" and target:
        good, bad = attack_edges(
            action_id, definition, character, actor, target, _combatants(session, encounter_id)
        )
        if (
            not good
            and subclass_of(actor.resources_json) == "wild_magic"
            and not _resources_of(actor).get("tides_used")
        ):
            good.append("Tides of Chaos")
            flagged = _resources_of(actor)
            flagged["tides_used"] = True
            actor.resources_json = character.resources_json = json.dumps(flagged)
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
    if action_id in VEX_ATTACKS and "vexing" in _conditions(actor):
        _remove_condition(actor, "vexing")
        session.add(actor)
    elif action_id in VEX_ATTACKS and "steady" in _conditions(actor):
        _remove_condition(actor, "steady")
        session.add(actor)
    if action_id == "death_save" and "durable" in feats_of(character.resources_json):
        context["helped_by"] = "Durable"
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
        action_text=action_id.replace("_", " "),
        formula=f"1d20{skill_bonus(character, 'Stealth'):+d}"
        if definition.get("kind") == "hide"
        else f"1d20{skill_bonus(character, 'Athletics'):+d}"
        if definition.get("kind") in {"shove", "grapple"}
        else f"1d20{skill_bonus(character, study_skill(target)):+d}"
        if definition.get("kind") == "study" and target
        else f"1d20{skill_bonus(character, 'Intimidation'):+d}"
        if definition.get("kind") == "intimidate"
        else upcast_formula(
            attack_damage_formula(
                action_id, _action_roll_formula(actor, definition), character.level
            ),
            action_id,
            upcast,
        )
        if definition.get("kind") in {"heal", "auto_damage", "area_damage"}
        else f"1d20{from_item['item_attack']:+d}"
        if "item_attack" in from_item and definition.get("kind") == "attack"
        else _action_roll_formula(actor, definition),
        ability="Combat",
        skill=action_id.replace("_", " ").title(),
        dc=(
            _effective_defense(target)
            if target and definition.get("kind") == "attack"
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
        reason=f"Resolve {action_id.replace('_', ' ')}.",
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
    encounter = session.get(Encounter, context["encounter_id"])
    actor = session.get(Combatant, context["actor_id"])
    target = session.get(Combatant, context.get("target_id")) if context.get("target_id") else None
    if not encounter or not actor:
        raise ConflictError("The encounter state is unavailable.")
    events: list[str] = []
    action_id = context["action_id"]
    definition = COMBAT_ACTIONS[action_id]
    kind = str(definition["kind"])
    spell_dc = int(context.get("item_dc") or actor.save_dc)  # a wand's or flask's own DC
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
    if kind == "death_save":
        natural = int(json.loads(roll.rolls_json)[0])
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
    elif kind == "elixir":
        _quaff(session, actor, str(context.get("elixir") or ""), events)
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
        events.append(flee_line(actor.name, alone=not allies))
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
            destroy=level >= 5,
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
        if action_id == "drink_potion" and subclass_of(actor.resources_json) == "thief":
            healing_total = 10  # Fast Hands: the most a potion can give
        if action_id in THIEF_POTIONS and subclass_of(actor.resources_json) == "thief":
            healing_total = THIEF_POTIONS[action_id]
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
        for recipient in recipients:
            if recipient is None:
                continue
            healed = min(recipient.max_hp - recipient.current_hp, max(1, healing_total))
            if action_id == "lay_on_hands":
                healed = min(recipient.max_hp - recipient.current_hp, healing_total)
            recipient.current_hp += healed
            recipient.death_successes = recipient.death_failures = 0
            events.append(f"{actor.name} restores {healed} HP to {recipient.name}.")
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
        if definition.get("condition") == "wild_shape":
            start_wild_shape(
                actor,
                events,
                level=_character_level(session, actor),
                subclass=subclass_of(actor.resources_json),
            )
            session.add(actor)
        else:
            if action_id == "sleep":
                awake = [
                    item
                    for item in targets
                    if item is not None
                    and item.side == "enemy"
                    and not sleep_takes(item, extra_levels=int(context.get("upcast") or 0))
                ]
                targets = [item for item in targets if item not in awake]
                for item in awake:
                    events.append(f"{item.name} is too strong to be lulled to sleep.")
            if definition.get("save"):
                # Each foe may shake it off: d20+1 against the caster's spell save DC.
                targets = spell_save_targets(
                    targets,
                    spell_dc,
                    str(definition["label"]),
                    events,
                    ability=SPELL_SAVE_ABILITY.get(action_id),
                )
                if action_id == "hypnotic_pattern" and targets:
                    events.append(
                        f"{', '.join(item.name for item in targets if item)} "
                        f"{'is' if len(targets) == 1 else 'are'} dazed by the swirling colours."
                    )
            for recipient in targets:
                _add_condition(recipient, str(definition["condition"]))
                if recipient is not None and recipient.side == "enemy" and definition.get("save"):
                    held = _resources_of(recipient)
                    held["held_dc" if action_id == "hold_person" else f"{action_id}_dc"] = spell_dc
                    recipient.resources_json = json.dumps(held)
                if action_id == "bardic_inspiration" and recipient is not None:
                    held = _resources_of(recipient)
                    held["inspiration_die"] = bardic_die(_character_level(session, actor))
                    recipient.resources_json = json.dumps(held)
                session.add(recipient)
            events.append(f"{definition['label']} takes effect.")
            if action_id in CONCENTRATION:
                everyone = _combatants(session, encounter.id)
                begin_concentration(
                    actor,
                    str(definition["label"]),
                    str(definition["condition"]),
                    [item for item in everyone if item.id in {r.id for r in targets if r}],
                    everyone,
                    events,
                )
                for item in everyone:
                    session.add(item)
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
        spell_bonus, _note = hit_bonus(
            subclass_of(actor.resources_json),
            weapon=False,
            raging=False,
            round_number=encounter.round_number,
            target_hurt=False,
            spell_id=action_id,
            int_mod=_int_mod(session, actor),
            resources={},
        )
        blast_total = max(1, roll.total + spell_bonus)
        if action_id == "call_lightning" and _resources_of(actor).get("storm"):
            blast_total += roll_formula("1d10").total
            events.append("The storm overhead feeds the lightning.")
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
        missed: set[int] = set()
        if action_id in SAVE_NEGATES:
            from dndllm26.game.bosses import _foe_save_roll

            for item in targets:
                if (
                    item is not None
                    and item.side == "enemy"
                    and _foe_save_roll(item, ability=SPELL_SAVE_ABILITY.get(action_id)) >= spell_dc
                ):
                    missed.add(item.id)
                    events.append(SAVE_NEGATE_LINES[action_id].format(foe=item.name))
            targets = [item for item in targets if item is not None and item.id not in missed]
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
            _remove_condition(recipient, "sleeping")
            recipient.defeated = recipient.current_hp == 0
            if action_id in FIRE_ACTIONS and not recipient.defeated:
                _add_condition(recipient, "burned")
            if sears(action_id) and not recipient.defeated:
                _add_condition(recipient, "seared")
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
        weapon_id = (
            "weapon_attack"
            if action_id == "reckless_attack"
            else "sneak_attack"
            if action_id in SNEAK_ATTACKS
            else action_id
        )
        if action_id == "reckless_attack":
            _add_condition(actor, "reckless")
        landed = roll.outcome == "success"
        if not landed and turns_miss_to_hit(actor):
            landed = True
            events.append(f"{actor.name}'s blow lands after all (Boon of Combat Prowess).")
        if landed:
            damage_formula = upcast_formula(
                attack_damage_formula(
                    action_id,
                    _weapon_formula(actor)
                    if weapon_id in {"weapon_attack", "sneak_attack"}
                    else flurry_formula(_character_level(session, actor), actor.dexterity_modifier)
                    if weapon_id == "flurry_of_blows"
                    else smite_formula(_weapon_formula(actor), undead=enemy_key(target) in UNHOLY)
                    if weapon_id == "divine_smite"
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
                ),
                action_id,
                int(context.get("upcast") or 0),
            )
            if action_id == "eldritch_blast" and actor.character_id:
                caster = session.get(Character, actor.character_id)
                if caster:
                    damage_formula = agonizing_blast(
                        action_id,
                        caster.character_class,
                        caster.level,
                        score(caster, "charisma"),
                        damage_formula,
                    )
            natural = natural_d20(roll.formula, json.loads(roll.rolls_json))
            path = subclass_of(actor.resources_json)
            up_close = (
                strikes_up_close(actor)
                if weapon_id in WEAPON_BLOWS
                else definition.get("range") != "any" or action_id in MELEE_SPELLS
            )
            critical = (
                natural >= crit_threshold(path)
                or (path == "assassin" and encounter.round_number <= 1)
                or helpless_hit(target, melee=up_close)
            )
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
            if critical:
                brutal = (
                    brutal_critical_dice(
                        _character_class(session, actor),
                        _character_level(session, actor),
                        damage_formula,
                    )
                    if weapon_id == "weapon_attack"
                    else ""
                )
                if brutal:
                    damage_total += roll_formula(brutal).total
                events.append("Critical hit!" + (" (Brutal Critical)" if brutal else ""))
            if "surging" in _conditions(actor):
                damage_total += roll_formula(actor.damage_formula).total
                _remove_condition(actor, "surging")
            if "marked" in _conditions(target):
                damage_total += roll_formula("1d6").total
            if "raging" in _conditions(actor) and weapon_id in {"weapon_attack", "sneak_attack"}:
                damage_total += rage_damage(_character_level(session, actor))
            swordarm = session.get(Character, actor.character_id) if actor.character_id else None
            if swordarm and weapon_id in WEAPON_BLOWS - {"flurry_of_blows", "offhand_attack"}:
                more, _names = extra_damage(actor, swordarm, natural=natural, roll=roll_formula)
                damage_total += more
            path_resources = _resources_of(actor)
            extra, path_note = hit_bonus(
                path,
                weapon=weapon_id in WEAPON_BLOWS,
                raging="raging" in _conditions(actor),
                round_number=encounter.round_number,
                target_hurt=target.current_hp < target.max_hp,
                spell_id=action_id,
                int_mod=_int_mod(session, actor),
                resources=path_resources,
            )
            if extra:
                damage_total += extra
                actor.resources_json = json.dumps(path_resources)
            if weapon_id in WEAPON_BLOWS:
                bite = weapon_id == "weapon_attack" and "wild_shape" in _conditions(actor)
                damage_total = stone_skin(
                    target,
                    damage_total,
                    magical=not bite and _has_magic_weapon(session, actor, target),
                )
            damage_total = _typed(session, actor, target, damage_total, action_id, events)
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
            target.current_hp = max(0, target.current_hp - damage_total)
            _remove_condition(target, "sleeping")
            events.append(
                f"{actor.name} hits {target.name} for {damage_total} damage"
                + (f" ({path_note})." if extra else ".")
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
            if sears(action_id) and not target.defeated:
                _add_condition(target, "seared")
            if action_id == "flurry_of_blows" and actor.character_id:
                monk = session.get(Character, actor.character_id)
                if monk:
                    stunning_strike(monk.level, score(monk, "wisdom"), target, events)
                if path == "open_hand" and not target.defeated:
                    _add_condition(target, "prone")
                    events.append(f"{target.name} is knocked prone.")
            if path == "fiend" and target.defeated and actor.character_id:
                warlock = session.get(Character, actor.character_id)
                if warlock:
                    regained = min(
                        actor.max_hp - actor.current_hp,
                        max(1, score_modifier(warlock, "charisma") + warlock.level),
                    )
                    if regained > 0:
                        actor.current_hp += regained
                        events.append(f"Dark One's Blessing: {actor.name} regains {regained} HP.")
            if definition.get("condition") and not target.defeated:
                _add_condition(target, str(definition["condition"]))
            if (
                swordarm
                and weapon_id == "weapon_attack"
                and (critical or target.defeated)
                and "great_weapon_master" in feats_of(actor.resources_json)
                and grip_of(swordarm).two_handed
                and not _resources_of(actor).get("bonus_used")
            ):
                note(actor, cleave_ready=True)
            cunning_strike(session, action_id, actor, target, events)
            _weapon_mastery(session, encounter, actor, target, weapon_id, events, hit=True)
        else:
            events.append(f"{actor.name} misses {target.name}.")
            _weapon_mastery(session, encounter, actor, target, weapon_id, events, hit=False)
        session.add(target)
        if weapon_id == "weapon_attack":
            for _swing in range(
                extra_swings(_character_class(session, actor), _character_level(session, actor))
                + ("hasted" in _conditions(actor))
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
                    advantage=action_id == "reckless_attack",
                )
                if _no_foes_standing(session, encounter):
                    break
    _remove_condition(actor, "restrained")
    unseen_miss = (
        kind == "attack"
        and roll.outcome != "success"
        and "skulker" in feats_of(actor.resources_json)
    )
    if kind not in {"hide", "move", "elixir"} and action_id != "dodge" and not unseen_miss:
        _remove_condition(actor, "hidden")  # attacking or casting gives you away
    session.add(actor)
    bonus = (
        action_id in BONUS_ACTIONS
        and not context.get("scroll")
        and not context.get("wand")
        and not _resources_of(actor).get("bonus_used")
        and actor.current_hp > 0
    )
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
        session.add(actor)
        events.append(
            f"{actor.name} pushes beyond their limits (Action Surge): two actions this turn."
        )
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
    events.append(
        f"{actor.name} rubs the {name} into their weapon: {item.note}."
        if name.startswith("oil")
        else f"{actor.name} drinks the {name}: {item.note}."
    )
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
    session: Session, encounter: Encounter, events: list[str], *, opening: bool = False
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
    dodged: set[int] = set()
    blurred = {item.id for item in combatants if item.side == "party" and _gear(item, "blur")}
    cut_this_round: set[str] = set()
    legendary_turns: set[int] = set()
    for turn_number, actor in enumerate(turn_order):
        if check_morale(session, encounter, events):
            return
        if actor is None:
            standing_foes = [
                item for item in combatants if item.side == "enemy" and not item.defeated
            ]
            strikes = legendary_strikes(
                standing_foes, [item for item in combatants if item.side == "party"]
            )
            for _ in range(strikes):
                legendary_turns.add(len(turn_order))
                turn_order.append(legendary_actor(standing_foes))
            continue
        legendary = turn_number in legendary_turns
        if actor.defeated or actor.current_hp <= 0:
            continue
        if legendary:
            if BOSS_DISABLED.intersection(_conditions(actor)):
                continue
            events.append(f"{actor.name} lashes out again (legendary action).")
        if style.is_true() and actor.side == "party" and _is_dying(protagonist):
            _try_stabilize(session, actor, protagonist, events)
            continue
        if not legendary:
            regenerate(actor, events)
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
            heroes = [item for item in combatants if item.side == "party"]
            if _party_courage(session, heroes):
                pass  # Aura of Courage: nobody can be frightened
            else:
                dread(
                    actor,
                    heroes,
                    {item.name: _hero_save(session, item, "wisdom", "fear") for item in heroes},
                    events,
                )
            session.add_all([actor, *heroes])
        if "sleeping" in _conditions(actor):
            events.append(f"{actor.name} sleeps on and loses the turn.")
            continue
        if actor.side == "party" and lose_turn(session, actor, events):
            session.add(actor)
            continue
        if actor.side == "enemy" and "surprised" in _conditions(actor):
            _remove_condition(actor, "surprised")  # 2024: surprise only cost it initiative
            session.add(actor)
        if actor.side == "enemy" and "prone" in _conditions(actor):
            _remove_condition(actor, "prone")
            events.append(f"{actor.name} gets back up.")
            session.add(actor)
        if actor.side == "enemy" and held_turn(actor, events):
            session.add(actor)
            continue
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
                confused_turn(actor, combatants, events)
                or webbed_turn(actor, events)
                or wakes_a_friend(actor, combatants, events)
            )
            session.add_all(combatants)
            if lost:
                if _no_foes_standing(session, encounter):
                    _finish_victory(session, encounter, events)
                    return
                continue
        enemies = [item for item in combatants if item.side == "enemy" and not item.defeated]
        if not enemies:
            _finish_victory(session, encounter, events)
            return
        party = [item for item in combatants if item.side == "party" and not item.defeated]
        if actor.side == "party":
            target = min(enemies, key=lambda item: item.current_hp, default=None)
        else:
            target = holder or enemy_target(actor, party)
        if not target:
            continue
        if actor.side == "party" and not legendary:
            companion_potion(session, actor, events)  # a bonus action: the turn goes on
        if actor.side == "party" and (
            companion_heals(session, actor, party, events)
            or companion_tactics(session, encounter, actor, combatants, events)
        ):
            _remove_condition(actor, "hidden")  # casting gives you away
            session.add(actor)
            continue
        if (
            actor.side == "enemy"
            and enemy_key(actor) == "mage"
            and not _resources_of(actor).get("breath_used")
            and counterspell(session, party, events)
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
        if actor.side == "enemy" and not legendary and dragon_breath(actor, party, events):
            for item in party:
                lost = hp_before.get(item.id, item.current_hp) - item.current_hp
                refund = bear_totem_refund(item, lost)
                if refund:
                    item.current_hp += refund
                    lost -= refund
                    events.append(f"{item.name}'s bear spirit takes half of it.")
                if lost:
                    concentration_check(item, lost, _con_save(session, item), combatants, events)
            for item in party:
                _stays_up(session, item, events)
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
            if legendary
            else attacks_for(actor)
            if actor.side == "enemy"
            else 1
            + extra_swings(_character_class(session, actor), _character_level(session, actor))
            if "wild_shape" not in _conditions(actor)
            else 1
        )
        stung = False
        for strike in range(strikes):
            if strike:
                _remove_condition(actor, "hidden")  # the first swing gives you away
            if strike and (target.defeated or target.current_hp <= 0):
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
                blurred=target.id in blurred,
            )
            if actor.side == "enemy" and (
                shield := protector(target, combatants, _sheet_of(session), "protection", dodged)
            ):
                bad.append("Protected")
                events.append(f"{shield.name}'s shield covers {target.name} (Protection).")
            bonus = actor.attack_bonus + hold_on(actor, target) + lingering_penalty(actor)
            if "blessed" in _conditions(actor):
                bonus += roll_formula(BLESS_DIE).total
            attack = roll_swing(bonus, good, bad, roll=roll_formula)
            _remove_condition(actor, "sapped")
            if actor.side == "party" and "distracted" in _conditions(target):
                _remove_condition(target, "distracted")
                events.append(
                    f"{actor.name} takes the opening and attacks {target.name} with advantage."
                )
                session.add(target)
            defense = _effective_defense(target)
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
            if lands:
                if helpless_hit(target, melee=melee):
                    natural = 20  # struck up close, someone helpless takes a critical hit
                rolled = 0
                turned = natural == 20 and bool(
                    (_resources_of(target).get("dex_save") or {}).get("crit_proof")
                )
                if turned:
                    events.append(f"{target.name}'s adamantine armour turns a killing blow aside.")
                elif natural == 20:
                    events.append(f"{actor.name} lands a critical hit!")
                rolled = _weapon_damage(
                    session,
                    actor,
                    actor.damage_formula,
                    critical=natural == 20 and not turned,
                    first=strike == 0,
                )
                rolled = swarm_damage(actor, rolled)
                damage = _after_resistance(target, rolled + minotaur_charge(actor, events))
                if (
                    actor.side == "enemy"
                    and target.side == "party"
                    and (not stung or enemy_key(actor) == "assassin")
                ):
                    stung = True  # one sting a turn, but both an assassin's blades are poisoned
                    damage += toxin_damage(
                        actor,
                        target,
                        *_hero_save(session, target, "constitution", "poison"),
                        events,
                    )
                if actor.side == "party" and target.side == "enemy":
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
                        events.append(f"{actor.name} finds an opening: +{sneak} (Sneak Attack).")
                    damage += companion_path_bonus(
                        actor,
                        _character_class(session, actor),
                        target,
                        round_number=encounter.round_number,
                        int_mod=_int_mod(session, actor),
                    )
                    damage = stone_skin(
                        target,
                        damage,
                        magical=_character_class(session, actor) in COMPANION_CANTRIPS
                        or _has_magic_weapon(session, actor, target),
                    )
                    cantrip = COMPANION_CANTRIPS.get(_character_class(session, actor), "")
                    damage = _typed(
                        session,
                        actor,
                        target,
                        damage,
                        cantrip.casefold().replace(" ", "_") or "weapon_attack",
                        events,
                    )
                if target.side == "party" and actor.side == "enemy":
                    damage = cutting_words(
                        [item for item in combatants if item.side == "party"],
                        damage,
                        cut_this_round,
                        events,
                    )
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
                raw = damage
                absorbed_events: list[str] = []
                if target.side == "party":
                    damage = wild_shape_absorb(target, damage, absorbed_events)
                before = damage
                deflected = 0
                if target.side == "party":
                    damage = uncanny_dodge(
                        _character_class(session, target),
                        _character_level(session, target),
                        target,
                        damage,
                        dodged,
                    )
                dodged_to = damage
                if target.side == "party" and actor.side == "enemy":
                    deflected = deflect_missiles(
                        _character_class(session, target),
                        _character_level(session, target),
                        target.dexterity_modifier,
                        actor,
                        damage,
                    )
                    damage -= deflected
                if actor.side == "party" and target.side == "enemy":
                    damage += _enchanted(session, actor, target, natural, natural == 20, events)
                    friend = (
                        session.get(Character, actor.character_id) if actor.character_id else None
                    )
                    if friend and friend.character_class not in COMPANION_CANTRIPS:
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
                target.current_hp = max(0, target.current_hp - damage)
                if killed:
                    _killed_outright(session, encounter, target, actor.name, events)
                _remove_condition(target, "sleeping")
                if target.side == "enemy":
                    target.defeated = target.current_hp == 0
                if raw != before:
                    events.append(
                        f"{actor.name} hits {target.name} for {raw} damage; the {_resources_of(target).get('wild_beast', 'wolf')} form takes "
                        f"{raw - before} and {damage} gets through."
                    )
                    events.extend(absorbed_events)
                elif not (
                    actor.side == "party"
                    and companion_cantrip_hit(
                        _character_class(session, actor), actor.name, target, damage, events
                    )
                ):
                    events.append(hit_line(actor.name, target.name, damage))
                if target.side == "party" and dodged_to < before:
                    events.append(
                        f"{target.name} twists aside and takes only half (Uncanny Dodge)."
                    )
                if deflected:
                    events.append(
                        f"{target.name} knocks the missile aside, taking {deflected} less (Deflect Missiles)."
                    )
                if target.side == "party":
                    _stays_up(session, target, events)
                    concentration_check(
                        target, damage, _con_save(session, target), combatants, events
                    )
                    for item in combatants:
                        session.add(item)
                if actor.side == "enemy":
                    _monster_hit(session, actor, target, damage, events)
                if actor.side == "party" and target.side == "enemy":
                    _weapon_mastery(
                        session, encounter, actor, target, "weapon_attack", events, hit=True
                    )
                session.add(target)
                if target.character_id:
                    character = session.get(Character, target.character_id)
                    if character:
                        character.current_hp = target.current_hp
                        session.add(character)
            elif not (
                actor.side == "party"
                and companion_cantrip_miss(
                    _character_class(session, actor), actor.name, target, events
                )
            ):
                events.append(f"{actor.name} misses {target.name}.")
        _remove_condition(actor, "hidden")
        if not legendary:
            if "web_dc" not in _resources_of(actor):
                _remove_condition(actor, "restrained")
            if actor.side == "enemy":
                _remove_condition(actor, "hindered")  # only until the end of its next turn
                _remove_condition(actor, "opened")
            if actor.side == "party":
                _remove_condition(actor, "prone")  # up again: standing costs only movement
        session.add(actor)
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
    for item in combatants:
        new_turn(item)
    fresh = _resources_of(protagonist)
    if any([fresh.pop(flag, None) is not None for flag in ("bonus_used", "surge_ready")]):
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


FROZEN_ROUNDS = 10  # a minute, by the book


def lose_turn(
    session: Session, item: Combatant, events: list[str], *, dice: RandomSource | None = None
) -> bool:
    """A paralyzed hero loses their turn, then makes a Constitution save to shake it off."""
    if "paralyzed" not in _conditions(item) or item.current_hp <= 0:
        return False
    held = _resources_of(item)
    rounds = int(held.get("paralyzed_rounds", 0)) + 1
    events.append(f"{item.name} can't move, and the turn is lost.")
    dc = int(held.get("paralyzed_dc", GHOUL_DC))
    if (
        rounds >= FROZEN_ROUNDS
        or _save_total(*_hero_save(session, item, "constitution", ""), dice) >= dc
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
    is nearest, friend or foe, 9 or 10 it acts as it likes. Then a Wisdom save to shake it off.
    True if its turn is lost."""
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
            _remove_condition(victim, "sleeping")
            events.append(
                f"{foe.name} lashes out in confusion at {victim.name} for {hurt} damage"
                + (", and drops it." if victim.defeated else ".")
            )
        else:
            events.append(f"{foe.name} swings wildly at the air and loses the turn.")
    dc = int(_resources_of(foe).get("confusion_dc", HOLD_DC))
    if roll_formula("1d20", random_source=dice).total + foe_save_bonus(foe, "wisdom") >= dc:
        _remove_condition(foe, "confused")
        events.append(f"{foe.name}'s head clears.")
    return lost


def webbed_turn(foe: Combatant, events: list[str], *, dice: RandomSource | None = None) -> bool:
    """A foe stuck in a web either tears at it, which takes its turn, or fights on where it is
    with disadvantage. True if its turn is lost."""
    held = _resources_of(foe)
    if "restrained" not in _conditions(foe) or "web_dc" not in held:
        return False
    if roll_formula("1d2", random_source=dice).total == 2:
        return False
    pull = roll_formula("1d20", random_source=dice).total + foe_save_bonus(foe, "strength")
    if pull >= int(held["web_dc"]):
        _remove_condition(foe, "restrained")
        held.pop("web_dc")
        foe.resources_json = json.dumps(held)
        events.append(f"{foe.name} spends its turn tearing free of the web.")
    else:
        events.append(f"{foe.name} strains against the web and stays stuck.")
    return True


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
            and "sleeping" in _conditions(item)
        ),
        None,
    )
    if sleeper is None or kind_of(enemy_key(foe)) not in WAKERS:
        return False
    if roll_formula("1d2", random_source=dice).total == 2:
        return False
    _remove_condition(sleeper, "sleeping")
    events.append(f"{foe.name} spends its turn shaking {sleeper.name} awake.")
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
        return f"1d20{actor.attack_bonus + lingering_penalty(actor):+d}"
    return "1d20"


WEAPON_ATTACKS = frozenset(
    {"weapon_attack", "reckless_attack", "sneak_attack", "cunning_trip", "cunning_withdraw",
     "cunning_poison", "divine_smite"}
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


def has_silver_weapon(entries: list[str]) -> bool:
    """A silvered blade bites a werewolf as deep as a magic one."""
    from dndllm26.game.magic_items import WEAPONS

    for entry in entries:
        parsed = parse_entry(str(entry))
        if not parsed:
            continue
        words = parsed[0].replace("silvered", "silver").split()
        if "silver" in words and any(" ".join(words[i:]) in WEAPONS for i in range(len(words))):
            return True
    return False


EMPOWERED_STRIKES_LEVEL = 6


def _has_magic_weapon(
    session: Session, combatant: Combatant, target: Combatant | None = None
) -> bool:
    character = session.get(Character, combatant.character_id) if combatant.character_id else None
    if character is None:
        return False
    if character.character_class == "Monk" and character.level >= EMPOWERED_STRIKES_LEVEL:
        return True  # Empowered Strikes
    pack = json.loads(character.inventory_json or "[]")
    if target is not None and enemy_key(target) == "werewolf" and has_silver_weapon(pack):
        return True
    return weapon_in_hand(character) is not None or worn_bonuses(character)["attack"] > 0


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
SAVE_NEGATES = frozenset({"sacred_flame", "vicious_mockery", *FLASKS})
SAVE_NEGATE_LINES = {
    "sacred_flame": "{foe} dodges the radiant flame.",
    "vicious_mockery": "{foe} shrugs off the insult.",
    "throw_acid": "{foe} jumps clear of the acid.",
    "throw_alchemists_fire": "{foe} jumps clear as the flask bursts into flame.",
    "throw_holy_water": "{foe} jumps clear of the holy water.",
}
# Damage spells a foe saves against for half damage, as in the book (Magic Missile always hits).
HALF_ON_SAVE = frozenset(
    {
        "breath_weapon", "thunderwave", "burning_hands", "spirit_guardians", "lightning_bolt",
        "fireball", "shatter", "ice_storm", "cone_of_cold", "chain_lightning", "sunbeam",
        "fire_storm", "meteor_swarm", "circle_of_death", "moonbeam", "call_lightning",
        "guardian_of_faith", "finger_of_death",
    }
)  # fmt: skip
SNEAK_ATTACKS = frozenset({"sneak_attack", "cunning_trip", "cunning_withdraw", "cunning_poison"})
VEX_ATTACKS = frozenset({"weapon_attack", "reckless_attack", *SNEAK_ATTACKS})

# Bonus actions (as in the 2024 rules): using one leaves the hero their action this turn.
BONUS_ACTIONS = frozenset(
    {
        "rage",
        "innate_sorcery",
        "second_wind",
        "hex",
        "hunters_mark",
        "cunning_action",
        "cunning_hide",
        "healing_word",
        "misty_step",
        "spiritual_weapon",
        "bardic_inspiration",
        "drink_potion",
        "drink_greater_potion",
        "drink_superior_potion",
        "drink_supreme_potion",
        "quaff",
        "pole_strike",
        "poison_blade",
        "speedy_recovery",
        "flurry_of_blows",
        "offhand_attack",
        "steady_aim",
        "patient_defense",
        "step_of_the_wind",
    }
)

FIGHT_FLAGS = (
    "surge_ready",
    "bonus_used",
    "indomitable_used",
    "concentrating",
    "tides_used",
    "ward_hp",
    "storm",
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
)
CARRIED_IN_FIGHT = frozenset({*FIGHT_FLAGS, "wild_hp", "wild_beast", "wild_bite"})


def _weather_today(session: Session, campaign_id: int) -> str:
    from dndllm26.game.clock import current_time, weather_for

    day, _time = current_time(session, campaign_id)
    return weather_for(campaign_id, day)


def weather_effects(weather: str, location: str) -> set[str]:
    """Fog and storms only matter in the open air."""
    from dndllm26.game.darkness import INDOORS, UNDERGROUND

    if INDOORS.search(location or "") or UNDERGROUND.search(location or ""):
        return set()
    sky = (weather or "").casefold()
    effects = set()
    if "fog" in sky:
        effects.add("fog")
    if "storm" in sky or "thunder" in sky:
        effects.add("storm")
    return effects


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
    return weapon_roll(
        formula,
        feats=() if beast else feats_of(actor.resources_json),
        style=style_of(actor.resources_json),
        grip=grip,
        critical=critical,
        first=first,
        roll=roll_formula,
        dice=dice,
    )


COUNTER_CASTERS = frozenset({"Wizard", "Sorcerer", "Warlock"})


def counterspell(session: Session, party: list[Combatant], events: list[str]) -> bool:
    """A party caster of level 5 or more spends a 3rd-level slot to stop a mage's fireball."""
    for item in party:
        if item.current_hp <= 0 or not item.character_id:
            continue
        character = session.get(Character, item.character_id)
        if character is None or character.character_class not in COUNTER_CASTERS:
            continue
        if character.level < 5:
            continue
        resources = normalise_resources(
            character.character_class, character.level, _resources_of(item)
        )
        slot = slot_for(resources.get("spell_slots", {}), "3")
        if slot is None:
            continue
        resources["spell_slots"][slot] -= 1
        item.resources_json = json.dumps(resources)
        events.append(f"{item.name} snuffs out the fireball with Counterspell.")
        return True
    return False


def _mark_darkness(session: Session, campaign_id: int, encounter: Encounter) -> None:
    """Underground, or outdoors at night, with no light: heroes without darkvision fight blind."""
    from dndllm26.game.clock import current_time
    from dndllm26.game.darkness import is_dark, party_has_light, sees_in_dark

    state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first()
    _day, time_of_day = current_time(session, campaign_id)
    if not is_dark(state.current_location if state else "", time_of_day):
        return
    session.flush()
    party = [item for item in _combatants(session, encounter.id) if item.side == "party"]
    characters = [session.get(Character, item.character_id) for item in party if item.character_id]
    if party_has_light(json.loads(c.inventory_json or "[]") for c in characters if c):
        return
    blind = []
    for item in party:
        character = session.get(Character, item.character_id) if item.character_id else None
        from dndllm26.game.wondrous import sees_in_dark_with

        if (
            character
            and not sees_in_dark(character.ancestry)
            and not sees_in_dark_with(character)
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


AREA_PRIORITY = (
    "meteor_swarm",
    "fire_storm",
    "chain_lightning",
    "sunbeam",
    "cone_of_cold",
    "ice_storm",
    "fireball",
    "lightning_bolt",
    "spirit_guardians",
    "call_lightning",
    "shatter",
    "spike_growth",
    "burning_hands",
    "thunderwave",
)
SMITE_WORTHY_HP = 40


def companion_tactics(
    session: Session,
    encounter: Encounter,
    actor: Combatant,
    combatants: list[Combatant],
    events: list[str],
) -> bool:
    """A companion's class moves. True if it spent its turn on one (no attack follows)."""
    character = session.get(Character, actor.character_id) if actor.character_id else None
    if character is None or character.role == "protagonist" or actor.current_hp <= 0:
        return False
    klass = character.character_class
    resources = normalise_resources(klass, character.level, _resources_of(actor))
    uses = resources.setdefault("class_uses", {})
    party = [item for item in combatants if item.side == "party" and not item.defeated]
    foes = [item for item in combatants if item.side == "enemy" and not item.defeated]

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
    # Actions: bless the party at the start, or blast a crowd once (unless told to hold
    # their magic).
    from dndllm26.game.companion_orders import holding_magic

    if holding_magic(character):
        return False
    if (
        klass in {"Cleric", "Paladin"}
        and encounter.round_number <= 1
        and len(party) >= 2
        and "bless" in CLASSES[klass]["actions"]
        and not resources.get("concentrating")
    ):
        slot = slot_for(resources.get("spell_slots", {}), "1")
        if slot:
            resources["spell_slots"][slot] -= 1
            for member in party:
                _add_condition(member, "blessed")
                session.add(member)
            save()
            begin_concentration(actor, "Bless", "blessed", party, combatants, events)
            resources = _resources_of(actor)
            character.resources_json = actor.resources_json
            events.append(f"{actor.name} casts Bless over the party.")
            return True
    if len(foes) >= 3 and not resources.get("area_spell_used"):
        for spell in AREA_PRIORITY:
            definition = COMBAT_ACTIONS.get(spell, {})
            if spell not in CLASSES[klass]["actions"]:
                continue
            if int(definition.get("min_level") or 1) > character.level:
                continue
            slot = slot_for(resources.get("spell_slots", {}), str(definition.get("spell_level", 1)))
            if not slot:
                continue
            resources["spell_slots"][slot] -= 1
            resources["area_spell_used"] = True
            damage = max(1, roll_formula(str(definition["damage"])).total)
            caught = foes if definition.get("kind") == "area_damage" else foes[:1]
            events.append(f"{actor.name} casts {definition['label']} for {damage} damage.")
            halved = (
                foes_saving_for_half(
                    caught,
                    actor.save_dc,
                    str(definition["label"]),
                    events,
                    ability=SPELL_SAVE_ABILITY.get(spell),
                )
                if spell in HALF_ON_SAVE
                else set()
            )
            for foe in caught:
                dealt = damage // 2 if foe.id in halved else damage
                dealt = _typed(session, actor, foe, dealt, spell, events)
                foe.current_hp = max(0, foe.current_hp - dealt)
                foe.defeated = foe.current_hp == 0
                _remove_condition(foe, "sleeping")
                if spell in FIRE_ACTIONS and not foe.defeated:
                    _add_condition(foe, "burned")
                session.add(foe)
            save()
            _settle_if_decided(session, encounter, events)
            return True
    big = [foe for foe in foes if foe.max_hp >= SMITE_WORTHY_HP]
    if big and not resources.get("strike_spell_used"):
        target = max(big, key=lambda foe: foe.current_hp)
        for spell in STRIKE_PRIORITY:
            definition = COMBAT_ACTIONS.get(spell, {})
            if spell not in CLASSES[klass]["actions"]:
                continue
            if int(definition.get("min_level") or 1) > character.level:
                continue
            slot = slot_for(resources.get("spell_slots", {}), str(definition.get("spell_level", 1)))
            if not slot:
                continue
            resources["spell_slots"][slot] -= 1
            resources["strike_spell_used"] = True
            save()
            label = definition["label"]
            if definition.get("kind") == "attack":
                aim = actor.attack_bonus + lingering_penalty(actor)
                if "blessed" in _conditions(actor):
                    aim += roll_formula(BLESS_DIE).total
                shot = roll_swing(
                    aim,
                    *swing_edges(actor, target, combatants, melee=False, ranged=True),
                    roll=roll_formula,
                )
                if shot.rolls[0] != 20 and (
                    shot.rolls[0] == 1 or shot.total < _effective_defense(target)
                ):
                    events.append(f"{actor.name} casts {label} at {target.name}, but it misses.")
                    return True
            damage = _typed(
                session,
                actor,
                target,
                max(1, roll_formula(str(definition["damage"])).total),
                spell,
                events,
            )
            target.current_hp = max(0, target.current_hp - damage)
            target.defeated = target.current_hp == 0
            _remove_condition(target, "sleeping")
            session.add(target)
            events.append(f"{actor.name} casts {label} at {target.name} for {damage} damage.")
            _settle_if_decided(session, encounter, events)
            return True
    return False


# A companion's best single-target spell, spent once a fight on a foe worth it.
STRIKE_PRIORITY = (
    "scorching_ray",
    "call_lightning",
    "guiding_bolt",
    "moonbeam",
    "dissonant_whispers",
    "hail_of_thorns",
    "magic_missile",
)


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
    if character_class != "Paladin" or target.max_hp < SMITE_WORTHY_HP:
        return 0
    resources = _resources_of(actor)
    slot = slot_for(resources.get("spell_slots", {}), "1")
    if not slot:
        return 0
    resources["spell_slots"][slot] -= 1
    actor.resources_json = json.dumps(resources)
    extra = roll_formula("2d8", random_source=dice).total
    events.append(f"{actor.name} smites with holy light for {extra} more.")
    return extra


def companion_path_bonus(
    actor: Combatant, character_class: str, target: Combatant, *, round_number: int, int_mod: int
) -> int:
    """A companion's path adds to its own hits too: casters strike with their cantrip."""
    cantrip = COMPANION_CANTRIPS.get(character_class)
    resources = _resources_of(actor)
    extra, _note = hit_bonus(
        subclass_of(resources),
        weapon=cantrip is None,
        raging="raging" in _conditions(actor),
        round_number=round_number,
        target_hurt=target.current_hp < target.max_hp,
        spell_id=cantrip.casefold().replace(" ", "_") if cantrip else "",
        int_mod=int_mod,
        resources=resources,
    )
    if extra:
        actor.resources_json = json.dumps(resources)
    return extra


def bear_totem_refund(target: Combatant, lost: int) -> int:
    """A raging Bear Totem barbarian takes half of a breath or fireball: the half to give back."""
    if (
        lost > 0
        and subclass_of(target.resources_json) == "bear"
        and "raging" in _conditions(target)
    ):
        return lost // 2
    return 0


def cutting_words(
    party: list[Combatant],
    damage: int,
    used: set[str],
    events: list[str],
    *,
    dice: RandomSource | None = None,
) -> int:
    """Once a round, a College of Lore bard spends a Bardic Inspiration to cut an enemy hit by 1d8."""
    if damage <= 0 or "cut" in used:
        return damage
    for bard in party:
        if bard.current_hp <= 0 or subclass_of(bard.resources_json) != "lore":
            continue
        resources = _resources_of(bard)
        uses = resources.setdefault("class_uses", {})
        if int(uses.get("bardic_inspiration", 0)) <= 0:
            continue
        uses["bardic_inspiration"] = int(uses["bardic_inspiration"]) - 1
        bard.resources_json = json.dumps(resources)
        cut = roll_formula("1d8", random_source=dice).total
        used.add("cut")
        events.append(f"{bard.name}'s Cutting Words take {min(cut, damage)} off the blow.")
        return max(0, damage - cut)
    return damage


def ward_absorb(target: Combatant, damage: int, events: list[str]) -> int:
    """Temporary hit points and an abjurer's Arcane Ward soak damage first."""
    resources = _resources_of(target)
    damage, cushioned = soak(resources, damage)
    if cushioned:
        target.resources_json = json.dumps(resources)
        events.append(f"{target.name}'s temporary hit points soak up {cushioned}.")
    ward = int(resources.get("ward_hp", 0))
    if ward <= 0 or damage <= 0:
        return damage
    soaked = min(ward, damage)
    resources["ward_hp"] = ward - soaked
    target.resources_json = json.dumps(resources)
    events.append(
        f"{target.name}'s Arcane Ward absorbs {soaked}"
        + (" and breaks." if resources["ward_hp"] == 0 else ".")
    )
    return damage - soaked


def hero_fight_damage(character: Character) -> str:
    """The hero's weapon damage in a fight: dice, ability, magic and fighting style."""
    magic = worn_bonuses(character)
    if attack_ability(character.character_class) not in {"strength", "dexterity"}:
        magic["damage"] = 0
    return hero_damage(character, magic["damage"] + style_damage_bonus(character))


def hero_fight_attack(character: Character) -> int:
    """The hero's to-hit in a fight. Martial heroes aim with what their weapon uses (Dexterity
    for a bow, Strength for an axe); casters with their spellcasting ability, as before."""
    primary = attack_ability(character.character_class)
    magic = worn_bonuses(character)
    if primary in {"strength", "dexterity"}:
        primary = weapon_ability(character)
    else:
        magic["attack"] = spell_bonuses(character)[0]
    from dndllm26.game.weapons import proficient

    return (
        score_modifier(character, primary)
        + (proficiency_bonus(character.level) if proficient(character) else 0)
        + magic["attack"]
        + fight_attack_bonus(subclass_of(character.resources_json))
        + style_attack_bonus(character)
    )


def _stays_up(session: Session, target: Combatant, events: list[str]) -> None:
    """A half-orc's Relentless Endurance, then the Boon of Recovery."""
    relentless_endurance(session, target, events)
    character = session.get(Character, target.character_id) if target.character_id else None
    if character is not None and target.side == "party":
        second_life(target, character, events)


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
    if "speedy" in feats_of(character.resources_json):
        flags["double_speed"] = True  # parting swings miss more
    if "charger" in feats_of(character.resources_json):
        flags["charges"] = True
    if is_ranged(character) or (
        character.role != "protagonist" and character.character_class in COMPANION_CANTRIPS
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
    )
    actor.resources_json, character.resources_json = character.resources_json, held
    events.extend(blow.lines)
    if blow.kinds & {"fire", "acid"}:  # a troll can't knit a burned wound
        _add_condition(target, "burned")
    if "radiant" in blow.kinds:
        _add_condition(target, "seared")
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
        if item.damage_formula != current or item.attack_bonus != aim:
            item.damage_formula, item.attack_bonus = current, aim
            session.add(item)
            changed = True
    if changed:
        session.commit()


def _weapon_formula(actor: Combatant) -> str:
    """The hero's own weapon damage: a wolf's bite in Wild Shape, else their weapon (magic included)."""
    if "wild_shape" in _conditions(actor):
        return str(_resources_of(actor).get("wild_bite", WILD_SHAPE_BITE))
    return actor.damage_formula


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


def _add_condition(combatant: Combatant, condition: str) -> None:
    values = _conditions(combatant)
    if condition not in values:
        values.append(condition)
    combatant.conditions_json = json.dumps(values)


def _remove_condition(combatant: Combatant, condition: str) -> None:
    combatant.conditions_json = json.dumps(
        [value for value in _conditions(combatant) if value != condition]
    )


# Exhaustion costs 2 a level on top (exhaustion_penalty).
BLESS_DIE = "1d4"
# Spells struck by hand (or by a floating blade) rather than aimed from afar.
MELEE_SPELLS = frozenset({"spiritual_weapon"})


def lingering_penalty(actor: Combatant) -> int:
    """What isn't a matter of two dice: a shadow's chill, and 2 for each level of exhaustion."""
    chilled = 2 if "chilled" in _conditions(actor) else 0
    return -chilled - (exhaustion_penalty(actor) if actor.side == "party" else 0)


def strikes_up_close(actor: Combatant) -> bool:
    """Whether this fighter's own attack is a melee one."""
    if actor.side == "enemy":
        return actor.lane == "front"
    if "wild_shape" in _conditions(actor):
        return True
    return not _gear(actor, "shoots")


FIRE_ACTIONS = frozenset(
    {
        "throw_alchemists_fire",
        "throw_acid",  # not fire, but a troll's flesh can't knit after it either
        "fire_bolt",
        "fireball",
        "burning_hands",
        "produce_flame",
        "scorching_ray",
        "fire_storm",
        "meteor_swarm",
    }
)


RADIANT_ACTIONS = frozenset(
    {"sacred_flame", "guiding_bolt", "divine_smite", "spirit_guardians", "turn_undead"}
)


def sears(action_id: str) -> bool:
    """Radiant magic: it stops a vampire spawn knitting its wounds."""
    return action_id in RADIANT_ACTIONS


def regenerate(actor: Combatant, events: list[str]) -> None:
    """Trolls (unless burned) and vampire spawn (unless seared by radiance) heal 10 each turn;
    so do some of the monster pack."""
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
    if key not in {"troll", "vampire_spawn"} or actor.defeated or actor.current_hp <= 0:
        return
    if key == "vampire_spawn":
        if "seared" in _conditions(actor):
            _remove_condition(actor, "seared")
            events.append(f"{actor.name}'s seared flesh will not close this turn.")
            return
        if actor.current_hp < actor.max_hp:
            actor.current_hp += min(10, actor.max_hp - actor.current_hp)
            events.append(f"{actor.name}'s wounds close over.")
        return
    if "burned" in _conditions(actor):
        _remove_condition(actor, "burned")
        events.append(f"{actor.name}'s burns stop it from healing this turn: fire works on trolls.")
        return
    if actor.current_hp < actor.max_hp:
        healed = min(10, actor.max_hp - actor.current_hp)
        actor.current_hp += healed
        events.append(f"{actor.name} regenerates: its wounds knit closed.")


ARCHERS = keys_where("archer") | frozenset({"goblin", "kobold", "hill_giant", "harpy", "mage"})


FERAL_INSTINCT_LEVEL = 7


def hero_initiative(character: Character, rng) -> int:
    """d20 + Dex (and proficiency with Alert); a barbarian of level 7+ rolls twice and keeps the better."""
    roll = rng.randint(1, 20)
    if (
        character.character_class == "Barbarian" and character.level >= FERAL_INSTINCT_LEVEL
    ) or wears(character, "vigilant"):
        roll = max(roll, rng.randint(1, 20))
    return (
        roll
        + score_modifier(character, "dexterity")
        + (
            proficiency_bonus(character.level)
            if "alert" in feats_of(character.resources_json)
            else 0
        )
    )


def enemy_target(actor: Combatant, party: list[Combatant]) -> Combatant | None:
    """Brutes hit whoever stands in front; archers and rock-throwers pick off the weakest."""
    standing = [item for item in party if item.current_hp > 0]
    if not standing:
        return None
    seen = [item for item in standing if "hidden" not in _conditions(item)]
    standing = seen or standing
    if enemy_key(actor) in ARCHERS and not _resources_of(actor).get("fogbound"):
        return min(standing, key=lambda item: (item.current_hp, item.armor_class))
    return next((item for item in standing if item.lane == "front"), standing[0])


UNDEAD = frozenset(key for key in ENEMIES if kind_of(key) == "undead")
UNHOLY = UNDEAD | frozenset(key for key in ENEMIES if kind_of(key) == "fiend")  # smites burn them


def turn_undead(
    combatants: list[Combatant],
    *,
    dc: int,
    events: list[str],
    dice: RandomSource | None = None,
    destroy: bool = False,
) -> int:
    """Each undead foe makes a Wisdom save; those that fail flee (or, from level 5, the weakest
    are destroyed outright)."""
    turned = 0
    for foe in combatants:
        if foe.side != "enemy" or foe.defeated or enemy_key(foe) not in UNDEAD:
            continue
        if roll_formula("1d20", random_source=dice).total + foe_save_bonus(foe, "wisdom") >= dc:
            events.append(f"{foe.name} resists the holy power.")
            continue
        turned += 1
        foe.defeated = True
        if destroy and enemy_key(foe) in {"skeleton", "zombie"}:
            foe.current_hp = 0
            events.append(f"{foe.name} crumbles to dust before the holy power.")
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
    saves (it braces or slips free, its choice); great foes can't be shoved."""
    from dndllm26.game.loot import GREAT_FOES

    if enemy_key(target) in GREAT_FOES | keys_where("huge") or enemy_key(target) in {
        "owlbear",
        "ogre",
        "gelatinous_cube",
        "brown_bear",
        "hill_giant",
        "ettin",
    }:
        return None
    return 10 + max(foe_save_bonus(target, "strength"), foe_save_bonus(target, "dexterity"))


def sneak_attack_ready(actor: Combatant, target: Combatant, everyone: Sequence[Combatant]) -> bool:
    """Sneak Attack needs advantage, or another standing hero in the front line beside the foe,
    and no disadvantage."""
    melee = strikes_up_close(actor)
    good, bad = swing_edges(actor, target, everyone, melee=melee, ranged=not melee)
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


def smite_formula(weapon: str, *, undead: bool) -> str:
    """Divine Smite: the weapon's damage plus 2d8 radiant (3d8 against undead)."""
    return merge_dice(weapon, "3d8" if undead else "2d8")


def flurry_formula(level: int, dex_mod: int) -> str:
    """Flurry of Blows: two unarmed strikes, each the martial arts die plus Dexterity."""
    die = martial_arts_die(level).split("d")[1]
    bonus = max(0, dex_mod) * 2
    return f"2d{die}+{bonus}" if bonus else f"2d{die}"


EXTRA_ATTACK_CLASSES = frozenset({"Fighter", "Ranger", "Barbarian", "Paladin", "Monk"})


SHIELD_SPELL_AC = 5


def rage_damage(level: int) -> int:
    """Rage adds +2 to weapon damage, +3 from level 9, +4 from 16."""
    return 4 if level >= 16 else 3 if level >= 9 else 2


def extra_swings(character_class: str, level: int) -> int:
    """Swings beyond the first with the Attack action: one from level 5 for the martial
    classes; fighters get a second at 11 and a third at 20."""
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
) -> None:
    """The hero's second swing (Extra Attack, level 5): its own attack roll, at the same foe
    or, if that one fell, at another."""
    foes = [
        item
        for item in _combatants(session, encounter.id)
        if item.side == "enemy" and not item.defeated and item.current_hp > 0
    ]
    if not foes:
        return
    target = first_target if first_target in foes else min(foes, key=lambda item: item.current_hp)
    melee = strikes_up_close(actor)
    good, bad = swing_edges(
        actor, target, _combatants(session, encounter.id), melee=melee, ranged=not melee
    )
    if advantage:
        good.append("Reckless")
    bonus = actor.attack_bonus + lingering_penalty(actor)
    if "blessed" in _conditions(actor):
        bonus += roll_formula(BLESS_DIE, random_source=dice).total
    attack = roll_swing(bonus, good, bad, dice=dice, roll=roll_formula)
    natural = attack.rolls[0]
    hits = natural != 1 and (natural == 20 or attack.total >= _effective_defense(target))
    if hits and helpless_hit(target, melee=melee):
        natural = 20
    if not hits:
        events.append(f"{actor.name} swings again (Extra Attack) and misses {target.name}.")
        _weapon_mastery(session, encounter, actor, target, "weapon_attack", events, hit=False)
        return
    formula = _weapon_formula(actor)
    damage = _weapon_damage(session, actor, formula, critical=natural == 20, first=False, dice=dice)
    swordarm = session.get(Character, actor.character_id) if actor.character_id else None
    if swordarm:
        damage += extra_damage(actor, swordarm, natural=natural, dice=dice, roll=roll_formula)[0]
    if "raging" in _conditions(actor):
        damage += rage_damage(_character_level(session, actor))
    if "marked" in _conditions(target):
        damage += roll_formula("1d6", random_source=dice).total
    damage = stone_skin(target, damage, magical=_has_magic_weapon(session, actor, target))
    damage = _typed(session, actor, target, damage, "weapon_attack", events)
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
    target.current_hp = max(0, target.current_hp - damage)
    _remove_condition(target, "sleeping")
    target.defeated = target.current_hp == 0
    events.append(
        f"{actor.name} swings again (Extra Attack) and hits {target.name} for {damage} damage"
        + (" (critical)." if natural == 20 else ".")
    )
    session.add(target)
    _weapon_mastery(session, encounter, actor, target, "weapon_attack", events, hit=True)
    _settle_if_decided(session, encounter, events)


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
    if action_id in WEAPON_ATTACKS:
        melee = beast or not is_ranged(character)
    elif action_id in WEAPON_BLOWS:
        melee = True
    else:
        melee = definition.get("range") != "any" or action_id in MELEE_SPELLS
    steady = aims_true(character, spell=action_id not in WEAPON_BLOWS)
    good, bad = swing_edges(hero, target, everyone, melee=melee, ranged=not melee and not steady)
    if _innate(action_id, definition, hero):
        good.append("Innate Sorcery")
    if action_id in VEX_ATTACKS and "vexing" in _conditions(hero):
        good.append("Vex")
    if action_id in VEX_ATTACKS and "steady" in _conditions(hero):
        good.append("Steady Aim")
    if action_id == "reckless_attack":
        good.append("Reckless")
    if subclass_of(hero.resources_json) == "vengeance" and target.current_hp * 2 < target.max_hp:
        good.append("Vow of Enmity")
    return good, bad


def attacks_for(actor: Combatant) -> int:
    """How many attacks a combatant makes on its turn: a monster's multiattack, else one."""
    if actor.side != "enemy":
        return 1
    return int(ENEMIES.get(enemy_key(actor), {}).get("attacks", 1))


def brutal_critical_dice(character_class: str, level: int, damage_formula: str) -> str:
    """A barbarian's critical hit rolls one more weapon die from level 9, two from 13 and
    three from 17."""
    if character_class != "Barbarian" or level < 9:
        return ""
    extra = 3 if level >= 17 else 2 if level >= 13 else 1
    single = weapon_dice(damage_formula)
    count, _d, sides = single.partition("d")
    return f"{int(count or 1) * extra}d{sides}"


def deflect_missiles(
    character_class: str,
    level: int,
    dex_mod: int,
    attacker: Combatant,
    damage: int,
    *,
    dice: RandomSource | None = None,
) -> int:
    """From level 3 a monk knocks aside missiles: a ranged hit (from the back lane) loses
    1d10 + Dex + monk level. Returns how much was stopped."""
    if character_class != "Monk" or level < 3 or attacker.lane != "back" or damage <= 0:
        return 0
    stopped = roll_formula("1d10", random_source=dice).total + dex_mod + level
    return max(0, min(damage, stopped))


def stunning_strike(
    level: int,
    wisdom: int,
    target: Combatant,
    events: list[str],
    *,
    dice: RandomSource | None = None,
) -> bool:
    """From level 5 a monk's flurry can stun: the foe saves (d20+2) or loses its next turn."""
    if level < 5 or target.defeated:
        return False
    dc = 8 + proficiency_bonus(level) + ability_modifier(wisdom)
    if (
        roll_formula("1d20", random_source=dice).total + foe_save_bonus(target, "constitution")
        >= dc
    ):
        return False
    if legendary_resistance(target, events):
        return False
    _add_condition(target, "stunned")
    events.append(f"{target.name} is stunned and will lose its next turn.")
    return True


WILD_SHAPE_HP = 11  # a wolf
WILD_SHAPE_BITE = "2d4+2"


WILD_SHAPE_BEASTS = (  # (from druid level, beast, HP, bite)
    (8, "brown bear", 34, "2d6+4"),
    (4, "black bear", 19, "2d6+2"),
    (2, "wolf", WILD_SHAPE_HP, WILD_SHAPE_BITE),
)


def wild_shape_beast(level: int) -> tuple[str, int, str]:
    """The beast a druid becomes: a wolf, a black bear from level 4, a brown bear from level 8."""
    for minimum, beast, hp, bite in WILD_SHAPE_BEASTS:
        if level >= minimum:
            return beast, hp, bite
    return "wolf", WILD_SHAPE_HP, WILD_SHAPE_BITE


def start_wild_shape(
    actor: Combatant, events: list[str], *, level: int = 2, subclass: str | None = None
) -> None:
    beast, hp, bite = wild_shape_beast(level)
    hp = wild_shape_hp(subclass, hp)
    resources = json.loads(actor.resources_json or "{}")
    resources["wild_hp"] = hp
    resources["wild_beast"] = beast
    resources["wild_bite"] = bite
    actor.resources_json = json.dumps(resources)
    _add_condition(actor, "wild_shape")
    events.append(f"{actor.name} becomes a {beast} ({hp} HP of {beast} to lose first).")


def wild_shape_absorb(target: Combatant, damage: int, events: list[str]) -> int:
    """Damage comes off the beast form first; what's left over hits the druid."""
    if "wild_shape" not in _conditions(target) or damage <= 0:
        return damage
    resources = json.loads(target.resources_json or "{}")
    wild = int(resources.get("wild_hp", 0))
    taken = min(wild, damage)
    resources["wild_hp"] = wild - taken
    target.resources_json = json.dumps(resources)
    if resources["wild_hp"] <= 0:
        _remove_condition(target, "wild_shape")
        events.append(f"{target.name} drops out of {resources.get('wild_beast', 'wolf')} form.")
    return damage - taken


def undead_fortitude(
    target: Combatant, damage: int, *, critical: bool, dice: RandomSource | None = None
) -> bool:
    """A zombie dropped to 0 by an ordinary blow may stay up at 1 HP (Con save 5 + damage)."""
    if enemy_key(target) != "zombie" or critical:
        return False
    return roll_formula("1d20+3", random_source=dice).total >= 5 + damage


CONCENTRATION = frozenset(
    {
        "bless",
        "hex",
        "hunters_mark",
        "web",
        "faerie_fire",
        "confusion",
        "hypnotic_pattern",
        "hold_person",
    }
)
HOLD_DC = 13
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


def held_turn(foe: Combatant, events: list[str], *, dice: RandomSource | None = None) -> bool:
    """A foe caught by Hold Person loses its turn, then makes a Wisdom save to break free.
    True if the foe was held (its turn is lost)."""
    if "paralyzed" not in _conditions(foe):
        return False
    events.append(f"{foe.name} is held fast and can't act.")
    dc = int(_resources_of(foe).get("held_dc", HOLD_DC))
    if roll_formula("1d20", random_source=dice).total + foe_save_bonus(foe, "wisdom") >= dc:
        _remove_condition(foe, "paralyzed")
        events.append(f"{foe.name} breaks free of the spell.")
    return True


def _resources_of(combatant: Combatant) -> dict:
    try:
        return dict(json.loads(combatant.resources_json or "{}"))
    except (json.JSONDecodeError, TypeError):
        return {}


def _end_concentration(
    caster: Combatant, everyone: list[Combatant], events: list[str], message: str
) -> None:
    resources = _resources_of(caster)
    held = resources.pop("concentrating", None)
    if not held:
        return
    for item in everyone:
        if item.id in held.get("targets", []):
            _remove_condition(item, str(held["condition"]))
    caster.resources_json = json.dumps(resources)
    events.append(message.format(name=caster.name, spell=held["label"]))


def _con_save(session: Session, combatant: Combatant) -> int:
    character = session.get(Character, combatant.character_id) if combatant.character_id else None
    if character is None:
        return 0
    bonus = score_modifier(character, "constitution") + save_bonus(character)
    if "constitution" in trained_saves(character):
        bonus += proficiency_bonus(character.level)
    party = session.exec(
        select(Character).where(Character.campaign_id == character.campaign_id)
    ).all()
    if "blessed" in _conditions(combatant):
        bonus += roll_formula(BLESS_DIE).total
    return bonus + aura_bonus(party) - exhaustion_penalty(character)


def begin_concentration(
    caster: Combatant,
    label: str,
    condition: str,
    targets: list[Combatant],
    everyone: list[Combatant],
    events: list[str],
) -> None:
    """Start holding a lasting spell, letting go of any spell held before."""
    _end_concentration(caster, everyone, events, "{spell} ends as {name} turns to a new spell.")
    resources = _resources_of(caster)
    resources["concentrating"] = {
        "label": label,
        "condition": condition,
        "targets": [item.id for item in targets],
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
        save = roll_formula(f"1d20{con_save:+d}", random_source=dice).total
        if "war_caster" in feats_of(caster.resources_json):
            save = max(save, roll_formula(f"1d20{con_save:+d}", random_source=dice).total)
        if save >= min(30, max(10, damage // 2)):
            return True
    elif caster.current_hp > 0:
        return True
    _end_concentration(caster, everyone, events, "{name} loses concentration and {spell} ends.")
    return False


COMPANION_CANTRIPS = {
    "Cleric": "Sacred Flame",
    "Wizard": "Fire Bolt",
    "Sorcerer": "Fire Bolt",
    "Warlock": "Eldritch Blast",
    "Druid": "Produce Flame",
    "Bard": "Vicious Mockery",
}
FIRE_CANTRIPS = frozenset({"Fire Bolt", "Produce Flame"})


def companion_cantrip_hit(
    character_class: str, name: str, target: Combatant, damage: int, events: list[str]
) -> bool:
    """A companion spellcaster's hit, told as their cantrip. Fire burns (trolls stop healing)."""
    spell = COMPANION_CANTRIPS.get(character_class)
    if spell is None:
        return False
    events.append(f"{name} hits {target.name} with {spell} for {damage} damage.")
    if spell in FIRE_CANTRIPS and target.current_hp > 0:
        _add_condition(target, "burned")
    return True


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


def stone_skin(target: Combatant, damage: int, *, magical: bool) -> int:
    """Gargoyles take half damage from ordinary weapons; magic and spells hit them in full."""
    tough = {"gargoyle", "werewolf", "specter", "shadow"} | keys_where("tough")
    return damage // 2 if enemy_key(target) in tough and not magical else damage


def minotaur_charge(
    actor: Combatant, events: list[str], *, dice: RandomSource | None = None
) -> int:
    """A minotaur's first hit of the fight is a gore at the charge (2d8 more damage); a boar's
    is a tusk charge (1d6 more)."""
    key = enemy_key(actor)
    charge = {"minotaur": "2d8", "boar": "1d6"}.get(key)
    line = "charges and gores"
    if key in MONSTERS and MONSTERS[key].charge:
        charge, line = MONSTERS[key].charge
    if charge is None:
        return 0
    resources = _resources_of(actor)
    if resources.get("charged"):
        return 0
    resources["charged"] = True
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
    "giant_spider": ("2d8", 11, True),
    "wyvern": ("7d6", 15, True),
    "giant_scorpion": ("4d10", 12, True),
    **{key: monster.toxin for key, monster in MONSTERS.items() if monster.toxin},
}
TRIPS = {
    "wolf": 11,
    "dire_wolf": 13,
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
            bonus += proficiency_bonus(character.level)
        party = session.exec(
            select(Character).where(Character.campaign_id == character.campaign_id)
        ).all()
        bonus += aura_bonus(party) - exhaustion_penalty(character)
        if "blessed" in _conditions(item):
            bonus += roll_formula(BLESS_DIE).total
    twice = save_advantage(character.ancestry, ability, cause) is not None
    return bonus, twice or bool(cause and save_edge(character, cause))


def _save_total(bonus: int, twice: bool, dice: RandomSource | None) -> int:
    roll = roll_formula("1d20", random_source=dice).total
    if twice:
        roll = max(roll, roll_formula("1d20", random_source=dice).total)
    return roll + bonus


def _shrugs_off(target: Combatant, element: str) -> bool:
    """True when the hero's magic makes them immune to this."""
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
    if "poison" in ((_resources_of(target).get("dex_save") or {}).get("resist") or []):
        burn //= 2
    events.append(
        f"{actor.name}'s venom: {target.name} rolls {save} on a Constitution save (DC {dc}) and "
        + (f"takes {burn} more." if burn else "fights it off.")
    )
    return burn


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
    if _save_total(con_save, twice, dice) >= dc:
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
    dc = TRIPS.get(enemy_key(actor))
    if dc is None or "prone" in _conditions(target) or target.current_hp <= 0:
        return
    if _save_total(str_save, False, dice) >= dc:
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
        bonus, twice = saves.get(item.name, (0, False))
        if _save_total(bonus, twice, dice) >= dc or guards_mind(item):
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
    session: Session, actor: Combatant, target: Combatant, damage: int, events: list[str]
) -> None:
    """Everything a monster's hit does besides the damage."""
    from dndllm26.game.armor import worn_armor

    life_drain(session, actor, target, damage, events)
    if enemy_key(actor) in {"vampire_spawn", "vampire"} and damage > 0:
        actor.current_hp = min(actor.max_hp, actor.current_hp + damage // 2)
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
    chilling_touch(actor, target, events)


HIDE_DC = 15  # 2024 rules: the Hide action is a DC 15 Stealth check
BREATH_DC = 15


# Area attacks some foes open with: damage, save DC, recharge on a d6 (None: once a fight), what it
# looks like, and optionally who it reaches ("front": a line down the front rank) and what lingers.
BLASTS: dict[str, tuple[str, int, int | None, str, str | None, str | None]] = {
    "young_dragon": ("16d6", 17, 5, "breathes fire over the party", None, None),
    "adult_dragon": ("18d6", 21, 5, "breathes a roaring torrent of fire", None, None),
    "young_white_dragon": ("10d8", 15, 5, "breathes a blast of freezing cold", None, None),
    "young_blue_dragon": ("10d10", 16, 5, "breathes a line of lightning", "front", None),
    "young_green_dragon": ("12d6", 14, 5, "breathes a cloud of poison", None, "poisoned"),
    "young_black_dragon": ("11d8", 14, 5, "breathes a line of acid", "front", None),
    "mage": ("8d6", 14, None, "hurls a fireball into the party", None, None),
    "hell_hound": ("6d6", 12, 5, "breathes a gout of fire", None, None),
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


def dragon_breath(
    actor: Combatant,
    party: list[Combatant],
    events: list[str],
    *,
    dice: RandomSource | None = None,
) -> bool:
    """A dragon's fire breath (recharges on a 5-6) or a mage's fireball (once a fight).

    Everyone standing in the party makes a Dex save; a success halves the damage.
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
    saves = {}
    for index, item in enumerate(targets):
        profile = profiles[item.id or index]
        states = _conditions(item)
        better = bool(profile.get("advantage")) or "dodging" in states
        worse = "restrained" in states
        natural = roll_formula("1d20", random_source=dice).total
        if better != worse:
            second = roll_formula("1d20", random_source=dice).total
            natural = max(natural, second) if better else min(natural, second)
        lift = roll_formula(BLESS_DIE, random_source=dice).total if "blessed" in states else 0
        made = natural + int(profile.get("bonus", 0)) + lift >= dc and "paralyzed" not in states
        held = _resources_of(item)
        if not made and profile.get("reroll") and not held.get("indomitable_used"):
            held["indomitable_used"] = True
            item.resources_json = json.dumps(held)
            made = (
                roll_formula("1d20", random_source=dice).total + int(profile.get("bonus", 0)) >= dc
            )
            events.append(
                f"{item.name} refuses to fall and tries again (Indomitable): "
                + ("it works." if made else "no luck.")
            )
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
        evasion = bool(profiles[item.id or index].get("evasion"))
        if evasion:
            taken = 0 if saved else damage // 2
            note = " (dodged it all, Evasion)" if saved else " (half, Evasion)"
        else:
            taken = damage // 2 if saved else damage
            note = " (dodged half)" if saved else ""
        element = BLAST_ELEMENT.get(enemy_key(actor))
        if element and element in (profiles[item.id or index].get("resist") or []) and taken:
            taken //= 2
            note += f" (resists {element})"
        if element and element in (profiles[item.id or index].get("immune") or []):
            taken = 0
            note = f" (immune to {element})"
        cushion = _resources_of(item)
        taken, soaked = soak(cushion, taken)
        if soaked:
            item.resources_json = json.dumps(cushion)
            note += f" ({soaked} soaked up by temporary hit points)"
        item.current_hp = max(0, item.current_hp - taken)
        parts.append(f"{item.name} {taken}{note}")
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
    known = CLASSES[character.character_class]["actions"]
    spell = (
        "heal"
        if "heal" in known
        and character.level >= int(COMBAT_ACTIONS["heal"]["min_level"])
        and worst.max_hp - worst.current_hp >= DEEP_WOUND
        and slot_for(resources.get("spell_slots", {}), "6")
        else next((name for name in HEALING_SPELLS if name in known), None)
    )
    if spell is None:
        return False
    slot = slot_for(resources.get("spell_slots", {}), str(COMBAT_ACTIONS[spell]["spell_level"]))
    if slot is None:
        return False
    resources["spell_slots"][slot] -= 1
    resources.update(
        {flag: value for flag, value in _resources_of(actor).items() if flag in CARRIED_IN_FIGHT}
    )
    character.resources_json = json.dumps(resources)
    actor.resources_json = character.resources_json
    target = min(hurt, key=lambda item: item.current_hp / item.max_hp)
    healed = min(
        target.max_hp - target.current_hp,
        max(1, roll_formula(str(COMBAT_ACTIONS[spell]["effect"])).total)
        + heal_bonus(subclass_of(character.resources_json), spell),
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
    return True


DRAINERS = keys_where("drains") | {"wight", "specter"}


def life_drain(
    session: Session, actor: Combatant, target: Combatant, damage: int, events: list[str]
) -> None:
    """A wight's or specter's blow also lowers the victim's hit point maximum until a long rest."""
    if enemy_key(actor) not in DRAINERS or damage <= 0 or target.side != "party":
        return
    drained = min(damage, target.max_hp - 1)
    if subclass_of(target.resources_json) == "bear" and "raging" in _conditions(target):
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
    types = blow_types(action_id, character, beast="wild_shape" in _conditions(actor))
    through, verdict = temper(enemy_key(target), damage, types)
    if verdict == "resists" and ignores_resistance(actor, action_id, types):
        return damage
    if verdict:
        events.append(temper_line(target.name, types, verdict))
    return through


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
    """A raging barbarian shrugs off half of every weapon blow."""
    return damage // 2 if "raging" in _conditions(target) else damage


def _effective_defense(combatant: Combatant) -> int:
    defense = combatant.armor_class
    conditions = _conditions(combatant)
    if "mage_armor" in conditions:
        defense = max(defense, 13 + combatant.dexterity_modifier)
    if "hasted" in conditions:
        defense += 2
    if "shielded" in conditions:
        defense += SHIELD_SPELL_AC
    if "corroded" in conditions:
        defense -= 1
    return max(1, defense)


def _clear_encounter_conditions(session: Session, encounter: Encounter) -> None:
    for combatant in _combatants(session, encounter.id):
        remaining = [
            value for value in _conditions(combatant) if value not in _ENCOUNTER_CONDITIONS
        ]
        combatant.conditions_json = json.dumps(remaining)
        held = _resources_of(combatant)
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


def _finish_victory(session: Session, encounter: Encounter, events: list[str]) -> None:
    from dndllm26.game import loot

    encounter.status = "victory"
    heroes = [item for item in _combatants(session, encounter.id) if item.side == "party"]
    events.append(
        f"{heroes[0].name} wins the fight." if len(heroes) == 1 else "The party wins the encounter."
    )
    fallen = [
        enemy_key(item)
        for item in _combatants(session, encounter.id)
        if item.side == "enemy"
        and item.defeated
        and not json.loads(item.resources_json or "{}").get("fled")
    ]
    loot.collect_loot(session, encounter.campaign_id, fallen, events)
    _award_fight_deeds(session, encounter, events)
    _clear_encounter_conditions(session, encounter)
    if style.is_true():
        _wake_downed_party(session, encounter, events)
    session.add(encounter)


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


OPPORTUNITY_BLOCKERS = frozenset({"sleeping", "stunned", "paralyzed", "restrained", "prone"})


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


def lose_fight(session: Session, encounter: Encounter, events: list[str]) -> list[int]:
    """The whole party is down. Returns ids of characters who died."""
    if not style.is_true():
        _recover_party(session, encounter, events, "The party was overwhelmed.")
        return []
    from dndllm26.game.fate import apply_defeat

    return apply_defeat(session, encounter, events)


# Each healing potion's action, and the most a Thief's Fast Hands can get out of it.
POTION_ACTIONS = {
    "drink_potion": "healing potion",
    "drink_greater_potion": "potion of greater healing",
    "drink_superior_potion": "potion of superior healing",
    "drink_supreme_potion": "potion of supreme healing",
}
THIEF_POTIONS = {
    "drink_greater_potion": 20,
    "drink_superior_potion": 40,
    "drink_supreme_potion": 60,
}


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
        events.append(f"{name} is too hobbled to get away and is cut down.")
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
    return not any(
        item.side == "enemy" and not item.defeated for item in _combatants(session, encounter.id)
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
    ):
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
        events.append("The fighting breaks off.")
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
    foes = [
        item.name
        for item in _combatants(session, encounter.id)
        if item.side == "enemy" and not item.defeated
    ]
    captors = foes[0] if len(foes) == 1 else f"{', '.join(foes[:-1])} and {foes[-1]}"
    encounter.status = "defeat"
    session.add(encounter)
    _clear_encounter_conditions(session, encounter)
    events.append(f"{actor.name} throws down their weapons and surrenders to {captors}.")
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
    kin = [
        other
        for other in ENEMIES
        if kind_of(other) == kind_of(key) and ENEMY_COSTS.get(other, 1) <= budget
    ]
    if not kin:
        return LESSER_KIN.get(kind_of(key), "bandit")
    return max(kin, key=lambda other: ENEMY_COSTS.get(other, 1))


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
    fits: dict[str, Callable[[Combatant], bool]] = {
        "hold_person": lambda foe: enemy_key(foe) in _PEOPLE,
        "throw_holy_water": lambda foe: kind_of(enemy_key(foe)) in HOLY,
        "shove": lambda foe: shove_dc(foe) is not None,
        "grapple": lambda foe: shove_dc(foe) is not None and "grappled" not in _conditions(foe),
    }
    test = fits.get(action_id)
    if test is None:
        return None
    standing = [item for item in combatants if item.side == "enemy" and not item.defeated]
    good = [item.id or 0 for item in standing if test(item)]
    return None if len(good) == len(standing) and good else good


BREATH_FLAG = "breath_weapon_used"


def breath_dice(level: int) -> str:
    """A dragonborn's Breath Weapon: 1d10, 2d10 from level 5, 3d10 from 11."""
    return f"{1 + (level >= 5) + (level >= 11)}d10"


def breath_uses_left(character: Character) -> int:
    """Dragonborn breathe as many times as their proficiency bonus between long rests."""
    if (character.ancestry or "").casefold() != "dragonborn":
        return 0
    used = int(json.loads(character.resources_json or "{}").get(BREATH_FLAG, 0))
    return max(0, proficiency_bonus(character.level) - used)


def _innate(action_id: str, definition: dict, hero: Combatant) -> bool:
    """A sorcerer's Innate Sorcery gives their spell attacks advantage."""
    from dndllm26.game.spellcasting import CANTRIPS

    return (
        "innate_sorcery" in _conditions(hero)
        and definition.get("kind") == "attack"
        and (action_id in CANTRIPS or bool(definition.get("spell_level")))
    )


def spark_dice(character: Character) -> str:
    """Divine Spark heals 1d8 + Wisdom modifier, 2d8 from level 7."""
    wisdom = score_modifier(character, "wisdom")
    return (
        f"{2 if character.level >= 7 else 1}d8{wisdom:+d}"
        if wisdom
        else f"{2 if character.level >= 7 else 1}d8"
    )


def companion_cantrip_miss(
    character_class: str, name: str, target: Combatant, events: list[str]
) -> bool:
    """A caster companion's missed cantrip, named for what it was."""
    spell = COMPANION_CANTRIPS.get(character_class)
    if not spell:
        return False
    if spell == "Sacred Flame":
        events.append(f"{target.name} dodges the Sacred Flame {name} calls down.")
    elif spell == "Vicious Mockery":
        events.append(f"{target.name} shrugs off {name}'s Vicious Mockery.")
    else:
        events.append(f"{name}'s {spell} misses {target.name}.")
    return True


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
    if action_id == "cunning_poison" and not target.defeated:
        if "poisoned" in _conditions(target):
            pass
        elif _cunning_save(session, actor, target, "constitution"):
            events.append(f"{target.name} shrugs off the poison.")
        else:
            _add_condition(target, "poisoned")
            events.append(f"{target.name} is poisoned by the blade.")
    if action_id == "cunning_withdraw" and actor.lane == "front":
        actor.lane = "back"
        session.add(actor)
        events.append(f"{actor.name} slips back out of reach, to the back lane.")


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
    target.defeated = True
    target.current_hp = 0
    session.add(target)
    events.append(f"The blow is too much: {target.name} is killed outright.")
    character = session.get(Character, target.character_id) if target.character_id else None
    if character:
        record_fallen(session, character, f"Killed outright by {killer}.")
