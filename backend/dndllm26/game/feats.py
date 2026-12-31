"""Feats, by the 2024 rules (the wording is our own).

- Origin feats come at level 1: every background brings one, and humans choose another (Versatile).
- General feats come instead of an ability increase, from level 4. Each also adds 1 to an ability.
- Epic boons wait for level 19.

This module says what there is, who may take what, and writes a choice on the sheet. What a feat
does lives where it matters: combat.py, weapon_damage.py, saves.py, armor.py, skills.py.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from sqlmodel import Session

from dndllm26.core.errors import ConflictError, ValidationError
from dndllm26.db.models import Character, Turn

ALL = ("strength", "dexterity", "constitution", "intelligence", "wisdom", "charisma")
MIND = ("intelligence", "wisdom", "charisma")
BODY = ("strength", "dexterity")


@dataclass(frozen=True)
class Feat:
    name: str
    kind: str  # origin, general or boon
    summary: str
    raises: tuple[str, ...] = ()  # the abilities it can add 1 to
    needs: str = ""  # caster, two_handed, armor:<kind>, no_armor:<kind>, shield
    skills: int = 0  # skill proficiencies to pick
    expertise: int = 0  # skills to pick for double proficiency
    able: bool = False  # it takes a 13 in one of the abilities it raises


FEATS: dict[str, Feat] = {
    # --- Origin -------------------------------------------------------------------------------
    "alert": Feat(
        "Alert", "origin", "Add your proficiency bonus to initiative: you act sooner. You can also "
        "swap places in the order with a friend as a fight begins.",
    ),
    "crafter": Feat("Crafter", "origin", "A fifth off the price of ordinary gear at the Market."),
    "healer": Feat(
        "Healer", "origin",
        "With a healer's kit you can patch someone up, in a fight or between them: they spend a hit "
        "die and recover it plus your proficiency bonus. A 1 on your healing dice is rolled again.",
    ),
    "lucky": Feat(
        "Lucky", "origin",
        "Luck points equal to your proficiency bonus each day: spend one for advantage on a roll, "
        "or for disadvantage on a foe's attack on you.",
    ),
    "magic_initiate_cleric": Feat(
        "Magic Initiate (Cleric)", "origin",
        "Two cleric cantrips of your choice, and a level 1 spell that's always ready and free "
        "once a day.",
    ),
    "magic_initiate_druid": Feat(
        "Magic Initiate (Druid)", "origin",
        "Two druid cantrips of your choice, and a level 1 spell that's always ready and free "
        "once a day.",
    ),
    "magic_initiate_wizard": Feat(
        "Magic Initiate (Wizard)", "origin",
        "Two wizard cantrips of your choice, and a level 1 spell that's always ready and free "
        "once a day.",
    ),
    "musician": Feat(
        "Musician", "origin", "You play as the party rests, and wake them to something: Heroic "
        "Inspiration after a short or long rest, if you have none.",
    ),
    "tavern_brawler": Feat(
        "Tavern Brawler", "origin", "Once a turn, a hit with bare hands drives the foe to the "
        "back lane, unless you'd rather keep it close.",
    ),
    "savage_attacker": Feat(
        "Savage Attacker", "origin",
        "Your weapon damage is rolled twice and the higher roll is kept.",
    ),
    "skilled": Feat("Skilled", "origin", "Training in any three skills you choose.", skills=3),
    "tough": Feat("Tough", "origin", "+2 maximum HP for every level you have, now and later."),
    # --- General ------------------------------------------------------------------------------
    "actor": Feat(
        "Actor", "general", "Advantage on Deception and Performance checks while you pretend to be "
        "someone else.", ("charisma",), able=True,
    ),
    "athlete": Feat(
        "Athlete", "general", "Advantage on Athletics checks to climb, swim or jump.", BODY, able=True,
    ),
    "charger": Feat(
        "Charger", "general", "Your first weapon hit of a fight, and the first after you move to "
        "the front lane, deals 1d8 more.", BODY, able=True,
    ),
    "chef": Feat(
        "Chef", "general", "Everyone who spends hit dice at a short rest recovers 1d8 more, and "
        "your breakfast gives the party temporary HP equal to your proficiency bonus.",
        ("constitution", "wisdom"),
    ),
    "crossbow_expert": Feat(
        "Crossbow Expert", "general", "Foes in your face don't spoil your aim with a crossbow, and "
        "you load one fast enough to shoot with every attack you have.",
        ("dexterity",), able=True,
    ),
    "crusher": Feat(
        "Crusher", "general", "A critical hit with a blunt weapon leaves the foe open: attacks "
        "against it have advantage until its next turn ends. Once a turn a hit can drive the foe to "
        "the back lane.", ("strength", "constitution"),
    ),
    "defensive_duelist": Feat(
        "Defensive Duelist", "general", "Once a round, with a finesse weapon in hand, add your "
        "proficiency bonus to your AC when that turns a melee hit aside. It lasts until your next "
        "turn.", ("dexterity",), able=True,
    ),
    "dual_wielder": Feat(
        "Dual Wielder", "general", "With a light weapon in your main hand, the other can be any "
        "one-handed melee weapon, and it swings even beside a dagger or scimitar.", BODY, able=True,
    ),
    "durable": Feat(
        "Durable", "general", "Advantage on death saves, and in a fight you can spend a hit die to "
        "recover HP as a bonus action.", ("constitution",),
    ),
    **{
        f"elemental_adept_{element}": Feat(
            f"Elemental Adept ({element.title()})", "general",
            f"Foes get no use out of resistance to {element} against your spells, and a 1 on their "
            "dice counts as 2.", MIND, "caster",
        )
        for element in ("acid", "cold", "fire", "lightning", "thunder")
    },
    "fey_touched": Feat(
        "Fey-Touched", "general", "Misty Step and a level 1 spell of enchantment or divination, "
        "always ready and free once a day each.", MIND,
    ),
    "grappler": Feat(
        "Grappler", "general", "Advantage on attacks against a foe you're holding, and once a turn a "
        "hit with bare hands grabs hold as well.", BODY, able=True,
    ),
    "great_weapon_master": Feat(
        "Great Weapon Master", "general", "Heavy weapons deal your proficiency bonus in extra "
        "damage, and a critical hit or a kill gives you one more swing.", ("strength",), able=True,
    ),
    "heavily_armored": Feat(
        "Heavily Armored", "general", "You're trained in heavy armour.",
        ("strength", "constitution"), "armor:medium",
    ),
    "heavy_armor_master": Feat(
        "Heavy Armor Master", "general", "In heavy armour, every blow from a weapon, claw or fang "
        "hurts less by your proficiency bonus.", ("strength", "constitution"), "armor:heavy",
    ),
    "inspiring_leader": Feat(
        "Inspiring Leader", "general", "After every rest your words give the party temporary HP: "
        "your level plus the ability you raise.", ("charisma", "wisdom"), able=True,
    ),
    "keen_mind": Feat(
        "Keen Mind", "general", "Training in Arcana, History, Investigation, Nature or Religion, "
        "or double proficiency if you have it, and you size a foe up as a bonus action.",
        ("intelligence",), able=True,
    ),
    "lightly_armored": Feat(
        "Lightly Armored", "general", "You're trained in light armour and shields.", BODY,
        "no_armor:shield",
    ),
    "mage_slayer": Feat(
        "Mage Slayer", "general", "Once between rests a failed save against fear or a spell on your "
        "mind succeeds after all.", BODY,
    ),
    "martial_weapon_training": Feat(
        "Martial Weapon Training", "general", "You're trained with every weapon.", BODY,
    ),
    "medium_armor_master": Feat(
        "Medium Armor Master", "general", "Medium armour adds up to 3 of your Dexterity bonus "
        "instead of 2.", BODY, "armor:medium",
    ),
    "moderately_armored": Feat(
        "Moderately Armored", "general", "You're trained in medium armour.", BODY, "armor:light",
    ),
    "observant": Feat(
        "Observant", "general", "Training in Insight, Investigation or Perception, or double "
        "proficiency if you have it.", ("intelligence", "wisdom"), able=True,
    ),
    "piercer": Feat(
        "Piercer", "general", "With a piercing weapon, your lowest damage die is rolled again if "
        "that's better, and a critical hit adds another die.", BODY,
    ),
    "mounted_combatant": Feat(
        "Mounted Combatant", "general", "On horseback in the open, your melee attacks have advantage "
        "against foes smaller than your horse.", ("strength", "dexterity", "wisdom"),
    ),
    "poisoner": Feat(
        "Poisoner", "general", "With a poisoner's kit you can coat your weapon as a bonus action "
        "(as often a day as your proficiency bonus): the next hit deals 2d8 poison and poisons "
        "unless the foe makes a Constitution save. Your poison ignores resistance.",
        ("dexterity", "intelligence"),
    ),
    "polearm_master": Feat(
        "Polearm Master", "general", "With a quarterstaff, spear or polearm, a bonus action "
        "strikes with the other end for 1d4, and a foe that comes at you runs onto the point first.", BODY, able=True,
    ),
    "resilient": Feat(
        "Resilient", "general", "Your proficiency bonus counts on saving throws with the ability "
        "you raise.", ALL,
    ),
    "ritual_caster": Feat(
        "Ritual Caster", "general", "As many level 1 rituals as your proficiency bonus, always "
        "ready. Once a day you cast one at once, without a slot.", MIND, able=True,
    ),
    "sentinel": Feat(
        "Sentinel", "general", "Once a round, a foe in the front line that hits someone else takes a "
        "swing from you. Foes you've hit can't run.", BODY, able=True,
    ),
    "shadow_touched": Feat(
        "Shadow-Touched", "general", "Invisibility and a level 1 spell of illusion or necromancy, "
        "always ready and free once a day each.", MIND,
    ),
    "sharpshooter": Feat(
        "Sharpshooter", "general", "Foes in your face don't spoil your aim with any ranged weapon.",
        ("dexterity",), able=True,
    ),
    "shield_master": Feat(
        "Shield Master", "general", "With a shield, your first melee hit each turn also slams: the "
        "foe makes a Strength save or falls prone. When you make a Dexterity save for half damage, "
        "the shield can take the rest.", ("strength",), "armor:shield",
    ),
    "skill_expert": Feat(
        "Skill Expert", "general", "Training in one skill, and double proficiency in one you know.",
        ALL, skills=1, expertise=1,
    ),
    "skulker": Feat(
        "Skulker", "general", "Advantage on hiding in a fight, a miss from hiding doesn't give you "
        "away, and the dark is no trouble up close.", ("dexterity",), able=True,
    ),
    "slasher": Feat(
        "Slasher", "general", "Hits with a slashing weapon hobble the foe, so it can't run, and a "
        "critical hit spoils its next attack.", BODY,
    ),
    "speedy": Feat(
        "Speedy", "general", "+10 feet of speed, and parting swings at you are at disadvantage.",
        ("dexterity", "constitution"), able=True,
    ),
    "spell_sniper": Feat(
        "Spell Sniper", "general", "Foes in your face don't spoil the aim of your spells.", MIND,
        "caster",
    ),
    "telekinetic": Feat(
        "Telekinetic", "general", "You know Mage Hand, and as a bonus action you shove a foe with "
        "your mind: a Strength save, or it's in the other lane.", MIND,
    ),
    "telepathic": Feat(
        "Telepathic", "general", "You speak into minds within 60 feet, and cast Detect Thoughts once "
        "a day without a slot.", MIND,
    ),
    "war_caster": Feat(
        "War Caster", "general", "Roll twice and keep the better die when a hit tests your "
        "concentration, and send a cantrip after a foe that turns to run.", MIND, "caster",
    ),
    "weapon_master": Feat(
        "Weapon Master", "general", "You use the mastery of one kind of weapon you're trained with.",
        BODY, "no_mastery",
    ),
    # --- Epic boons ---------------------------------------------------------------------------
    "boon_combat_prowess": Feat(
        "Boon of Combat Prowess", "boon", "Once a turn, one of your missed attacks hits instead.",
        ALL,
    ),
    "boon_dimensional_travel": Feat(
        "Boon of Dimensional Travel", "boon", "Right after your attack or spell you can be in the "
        "other lane, with no parting swing.", ALL,
    ),
    "boon_energy_resistance": Feat(
        "Boon of Energy Resistance", "boon", "Two kinds of damage do you half, and once a round you "
        "turn one of them on a foe: 2d12 and your Constitution bonus.", ALL,
    ),
    "boon_fate": Feat(
        "Boon of Fate", "boon", "Once a fight, and again after a rest, 2d4 come to the rescue of a "
        "roll that just falls short.", ALL,
    ),
    "boon_fortitude": Feat(
        "Boon of Fortitude", "boon", "+40 maximum HP, and once a turn when you recover HP you "
        "recover your Constitution bonus more.", ALL,
    ),
    "boon_irresistible_offense": Feat(
        "Boon of Irresistible Offense", "boon", "Your weapon blows ignore resistance, and a "
        "natural 20 adds your Strength or Dexterity score to the damage.", BODY,
    ),
    "boon_recovery": Feat(
        "Boon of Recovery", "boon", "Once a day, a blow that would drop you leaves you with half "
        "your HP instead. You also have ten d10s a day to heal yourself with as a bonus action.",
        ALL,
    ),
    "boon_skill": Feat(
        "Boon of Skill", "boon", "Training in every skill, and double proficiency in one.", ALL,
        expertise=1,
    ),
    "boon_speed": Feat(
        "Boon of Speed", "boon", "+30 feet of speed, and as a bonus action you slip any grip and "
        "back out of the front line.", ALL,
    ),
    "boon_spell_recall": Feat(
        "Boon of Spell Recall", "boon", "Cast with a slot of level 1 to 4 and roll a d4: on the "
        "slot's own level it isn't spent.", MIND, "caster",
    ),
    "boon_night_spirit": Feat(
        "Boon of the Night Spirit", "boon", "In the dark you can turn invisible as a bonus action, "
        "and everything but psychic and radiant damage does you half.", ALL,
    ),
    "boon_truesight": Feat(
        "Boon of Truesight", "boon", "You see things as they are out to 60 feet: in the dark, "
        "invisible, or behind an illusion.", ALL,
    ),
}  # fmt: skip
# Feats the storyteller should know in the hero's own words: they change what happens in the story.
TOLD = frozenset({"actor", "athlete", "telepathic", "telekinetic", "boon_truesight",
                  "boon_dimensional_travel", "boon_night_spirit", "skulker", "speedy",
                  "mounted_combatant", "boon_speed"})  # fmt: skip
REPEATABLE = frozenset({"skilled"})
ABLE = 13
TOUGH_PER_LEVEL = 2
FORTITUDE_HP = 40
BOON_LEVEL = 19
SKILL_POOLS = {
    "keen_mind": ("Arcana", "History", "Investigation", "Nature", "Religion"),
    "observant": ("Insight", "Investigation", "Perception"),
}
BACKGROUND_FEATS = {
    "acolyte": "magic_initiate_cleric",
    "criminal": "alert",
    "folk_hero": "tough",
    "noble": "skilled",
    "sage": "magic_initiate_wizard",
    "soldier": "savage_attacker",
    "outlander": "healer",
    "charlatan": "skilled",
    "entertainer": "musician",
    "guild_artisan": "crafter",
    "farmer": "tough",
    "guard": "alert",
    "guide": "magic_initiate_druid",
    "hermit": "healer",
    "merchant": "lucky",
    "sailor": "tavern_brawler",
    "scribe": "skilled",
    "wayfarer": "lucky",
}
COMPANION_ORIGIN = {
    "Fighter": "savage_attacker", "Barbarian": "tough", "Paladin": "tough", "Ranger": "alert",
    "Rogue": "alert", "Monk": "tough", "Cleric": "tough", "Druid": "tough", "Bard": "alert",
    "Sorcerer": "tough", "Warlock": "tough", "Wizard": "alert",
}  # fmt: skip
ORIGIN_PICKS = "origin_picks"
SKILL_PICKS = "skill_picks"
EXPERTISE_PICKS = "expertise_picks"
POOL = "skill_pool"
EXTRA_EXPERTISE = "extra_expertise"


def _sheet(character: Character) -> dict[str, Any]:
    return json.loads(character.resources_json or "{}")


def feats_of(resources: dict[str, Any] | str | None) -> list[str]:
    if isinstance(resources, str):
        try:
            resources = json.loads(resources or "{}")
        except json.JSONDecodeError:
            return []
    return [str(feat) for feat in (resources or {}).get("feats", [])]


def has_feat(character: Character, key: str) -> bool:
    return key in feats_of(character.resources_json)


def feat_names(resources: dict[str, Any] | str | None) -> list[str]:
    return [FEATS[key].name for key in dict.fromkeys(feats_of(resources)) if key in FEATS]


def _casts(character: Character) -> bool:
    from dndllm26.game.treasury import CASTERS

    return character.character_class in CASTERS


def _meets(character: Character, feat: Feat) -> bool:
    from dndllm26.game.armor import training_of

    if feat.able and max(int(getattr(character, name)) for name in feat.raises) < ABLE:
        return False
    if not feat.needs:
        return True
    if feat.needs == "no_mastery":
        from dndllm26.game.masteries import MASTERY_CLASSES

        return character.character_class not in MASTERY_CLASSES
    if feat.needs == "caster":
        return _casts(character)
    rule, _colon, kind = feat.needs.partition(":")
    trained = kind in training_of(character)
    return trained if rule == "armor" else not trained


def _raisable(character: Character, feat: Feat) -> list[str]:
    ceiling = 30 if feat.kind == "boon" else 20
    trained = set(json.loads(character.saves_json or "[]"))
    names = [name for name in feat.raises if int(getattr(character, name)) < ceiling]
    if feat.name == "Resilient":
        names = [name for name in names if name not in trained]
    return names


def _open_kinds(character: Character) -> set[str]:
    """Which kinds of feat this hero can take right now."""
    sheet = _sheet(character)
    kinds = set()
    if int(sheet.get(ORIGIN_PICKS, 0)) > 0:
        kinds.add("origin")
    if int(sheet.get("ability_increase_pending", 0)) >= 2:
        kinds |= {"origin", "general"}
        if character.level >= BOON_LEVEL:
            kinds.add("boon")
    return kinds


def feat_choices(character: Character) -> dict[str, Any]:
    """What the Party sheet offers: the feats open to this hero now, and skills left to pick."""
    from dndllm26.game.catalog import SKILL_ABILITIES
    from dndllm26.game.skills import expertise_skills

    sheet = _sheet(character)
    taken = set(feats_of(sheet)) - REPEATABLE
    kinds = _open_kinds(character)
    origin_only = kinds == {"origin"}
    feats = [
        {
            "key": key,
            "name": feat.name,
            "summary": feat.summary,
            "kind": feat.kind,
            "abilities": _raisable(character, feat),
        }
        for key, feat in FEATS.items()
        if feat.kind in kinds and key not in taken and _meets(character, feat)
        and (not feat.raises or _raisable(character, feat) or feat.name != "Resilient")
    ]  # fmt: skip
    known = [str(name) for name in json.loads(character.skills_json or "[]")]
    double = expertise_skills(character)
    pool = [str(name) for name in sheet.get(POOL, [])]
    return {
        "feats": feats,
        "origin": int(sheet.get(ORIGIN_PICKS, 0)),
        "origin_only": origin_only,
        "skill_picks": int(sheet.get(SKILL_PICKS, 0)),
        "skills": [
            name
            for name in SKILL_ABILITIES
            if name not in known or (name in pool and name not in double)
            if not pool or name in pool
        ],
        "expertise_picks": int(sheet.get(EXPERTISE_PICKS, 0)),
        "expertise": [
            name
            for name in known
            if name not in double and name in (sheet.get("expertise_pool") or known)
        ],
    }


def waiting_choices(character: Character) -> dict[str, Any] | None:
    """The choices to show on the Party sheet, or None when nothing waits to be chosen."""
    sheet = _sheet(character)
    waiting = (ORIGIN_PICKS, SKILL_PICKS, EXPERTISE_PICKS, "ability_increase_pending")
    if not any(int(sheet.get(key, 0) or 0) for key in waiting):
        return None
    return feat_choices(character)


def _apply(character: Character, key: str, ability: str = "") -> None:
    """Write a feat on the sheet, with everything it changes at once."""
    feat = FEATS[key]
    sheet = _sheet(character)
    sheet["feats"] = [*feats_of(sheet), key]
    if key == "tough":
        character.max_hp += TOUGH_PER_LEVEL * character.level
        character.current_hp += TOUGH_PER_LEVEL * character.level
    if key == "boon_fortitude":
        character.max_hp += FORTITUDE_HP
        character.current_hp += FORTITUDE_HP
    if key == "boon_skill":
        from dndllm26.game.catalog import SKILL_ABILITIES

        character.skills_json = json.dumps(list(SKILL_ABILITIES))
    if key in SKILL_POOLS:
        sheet[SKILL_PICKS] = int(sheet.get(SKILL_PICKS, 0)) + 1
        sheet[POOL] = list(SKILL_POOLS[key])
    if feat.skills:
        sheet[SKILL_PICKS] = int(sheet.get(SKILL_PICKS, 0)) + feat.skills
    if feat.expertise:
        sheet[EXPERTISE_PICKS] = int(sheet.get(EXPERTISE_PICKS, 0)) + feat.expertise
    character.resources_json = json.dumps(sheet)
    if ability:
        from dndllm26.game.catalog import ability_modifier

        before = int(getattr(character, ability))
        after = before + 1
        setattr(character, ability, after)
        if ability == "constitution":
            extra = (ability_modifier(after) - ability_modifier(before)) * character.level
            character.max_hp += extra
            character.current_hp += extra
        if key == "resilient":
            saves = [str(name) for name in json.loads(character.saves_json or "[]")]
            character.saves_json = json.dumps(list(dict.fromkeys([*saves, ability])))


def best_ability(character: Character, options: list[str]) -> str:
    """The raise that helps this hero most: their main ability, else an odd score to make even."""
    from dndllm26.game.catalog import attack_ability

    main = attack_ability(character.character_class)
    if main in options:
        return main
    odd = [name for name in options if int(getattr(character, name)) % 2]
    return (odd or options or [""])[0]


def take_feat(
    session: Session, campaign_id: int, character_id: int, key: str, ability: str = ""
) -> Character:
    character = session.get(Character, character_id)
    if character is None or character.campaign_id != campaign_id:
        raise ConflictError("That hero is not in this campaign.")
    if key not in FEATS:
        raise ValidationError("That is not a feat this game knows.")
    feat = FEATS[key]
    sheet = _sheet(character)
    kinds = _open_kinds(character)
    if not kinds:
        raise ConflictError("No ability increase or feat is waiting to be chosen.")
    if key in feats_of(sheet) and key not in REPEATABLE:
        raise ConflictError(f"{character.name} already has {feat.name}.")
    if feat.kind not in kinds:
        raise ConflictError(f"{character.name} can't take {feat.name} yet.")
    if feat.able and max(int(getattr(character, name)) for name in feat.raises) < ABLE:
        raise ConflictError(
            f"{feat.name} takes a score of {ABLE} in {' or '.join(feat.raises).title()}."
            .replace(" Or ", " or ")
        )  # fmt: skip
    if not _meets(character, feat):
        raise ConflictError(f"{character.name} doesn't have the training {feat.name} needs.")
    options = _raisable(character, feat)
    if ability and ability not in options:
        raise ValidationError("This feat can't raise that ability.")
    if options and not ability:
        ability = best_ability(character, options)
    if feat.kind == "origin" and int(sheet.get(ORIGIN_PICKS, 0)) > 0:
        sheet[ORIGIN_PICKS] = int(sheet[ORIGIN_PICKS]) - 1
    else:
        sheet["ability_increase_pending"] = int(sheet["ability_increase_pending"]) - 2
    character.resources_json = json.dumps(sheet)
    _apply(character, key, ability)
    session.add(character)
    raised = f" {ability.title()} is now {getattr(character, ability)}." if ability else ""
    session.add(
        Turn(
            campaign_id=campaign_id,
            speaker="System",
            content=f"{character.name} takes the {feat.name} feat. {feat.summary}{raised}",
        )
    )
    session.commit()
    session.refresh(character)
    return character


def pick_skill(
    session: Session, campaign_id: int, character_id: int, skill: str, *, expertise: bool = False
) -> Character:
    """Use a skill pick (training) or an expertise pick (double proficiency)."""
    character = session.get(Character, character_id)
    if character is None or character.campaign_id != campaign_id:
        raise ConflictError("That hero is not in this campaign.")
    choices = feat_choices(character)
    left, open_skills = (
        (choices["expertise_picks"], choices["expertise"])
        if expertise
        else (choices["skill_picks"], choices["skills"])
    )
    if left <= 0:
        raise ConflictError("There is no skill waiting to be chosen.")
    chosen = next((name for name in open_skills if name.casefold() == skill.casefold()), None)
    if chosen is None:
        raise ValidationError("That skill can't be chosen.")
    sheet = _sheet(character)
    known = [str(name) for name in json.loads(character.skills_json or "[]")]
    doubled = expertise or chosen in known
    if doubled:
        sheet[EXTRA_EXPERTISE] = [*sheet.get(EXTRA_EXPERTISE, []), chosen]
    else:
        character.skills_json = json.dumps([*known, chosen])
    which = EXPERTISE_PICKS if expertise else SKILL_PICKS
    sheet[which] = left - 1
    if not sheet[which]:
        sheet.pop("expertise_pool" if expertise else POOL, None)
    character.resources_json = json.dumps(sheet)
    session.add(character)
    session.add(
        Turn(
            campaign_id=campaign_id,
            speaker="System",
            content=f"{character.name} "
            + (f"now has double proficiency in {chosen}." if doubled else f"trains in {chosen}."),
        )
    )
    session.commit()
    session.refresh(character)
    return character


def settle_origins(character: Character) -> bool:
    """Give a hero the feats their origin brings, once: the background's own, and for humans one
    to choose (Versatile) and a skill (Skillful). Companions choose for themselves. True if
    anything changed."""
    from dndllm26.game.backgrounds import background_of, own_feat

    sheet = _sheet(character)
    if ORIGIN_PICKS in sheet:
        return False
    if "resilient" in feats_of(sheet):  # older versions knew only Resilient (Constitution)
        saves = [str(name) for name in json.loads(character.saves_json or "[]")]
        character.saves_json = json.dumps(list(dict.fromkeys([*saves, "constitution"])))
    human = (character.ancestry or "").casefold() == "human"
    hero = character.role == "protagonist"
    sheet[ORIGIN_PICKS] = 1 if human and hero else 0
    if human and hero:
        sheet[SKILL_PICKS] = int(sheet.get(SKILL_PICKS, 0)) + 1
    character.resources_json = json.dumps(sheet)
    given = BACKGROUND_FEATS.get(background_of(sheet) or "") or own_feat(sheet)
    if given and given not in feats_of(sheet) and hero:
        _apply(character, given)
    if human and not hero:
        own = COMPANION_ORIGIN.get(character.character_class, "tough")
        if own not in feats_of(sheet):
            _apply(character, own)
    return True


def origin_news(character: Character) -> str:
    """What the player should know after settle_origins: there's something to choose."""
    if character.role != "protagonist":
        return ""
    sheet = _sheet(character)
    if int(sheet.get(ORIGIN_PICKS, 0)):
        return (
            f"{character.name} is human, and by the 2024 rules that brings an origin feat and one "
            "more skill. Choose both on the Party sheet."
        )
    if skills := int(sheet.get(SKILL_PICKS, 0)):
        return f"{character.name}'s background leaves {skills} skills to choose on the Party sheet."
    return ""


def feat_card(character: Character) -> dict[str, Any] | None:
    """The hero's feats for the Party sheet, in the same shape as the class's card: what each does,
    what's left of it today, and what it leaves to choose."""
    from dndllm26.game.path_choices import cards_for
    from dndllm26.game.path_pools import pools_owned

    sheet = _sheet(character)
    taken = [key for key in dict.fromkeys(feats_of(sheet)) if key in FEATS]
    if not taken:
        return None
    return {
        "name": "Feats", "summary": "",
        "features": [
            {"level": 1, "name": FEATS[key].name, "text": FEATS[key].summary, "reached": True}
            for key in taken
        ],
        "pools": [pool for key in taken for pool in pools_owned(character, sheet, key)],
        "notes": [], "acts": [],
        "choices": [card for key in taken for card in cards_for(character, key)],
    }  # fmt: skip


def feat_lines(character: Character) -> list[str]:
    """What the storyteller should know of a hero's feats: those that matter in the story."""
    return [
        f"{FEATS[key].name} ({FEATS[key].summary.rstrip('.')})"
        for key in dict.fromkeys(feats_of(character.resources_json))
        if key in TOLD
    ]
