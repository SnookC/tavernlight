"""What each class gives, level by level, by the 2024 rules (the wording is our own, and only what
the game really does is listed). The Party sheet shows it as a card like the path's.

What a class leaves to choose is in path_choices.py with the paths' choices, what it runs on in
path_pools.py, its moves in path_moves.py, and what it does by itself in class_fights.py.
"""

from __future__ import annotations

import json
from typing import Any

from dndllm26.db.models import Character

Feature = tuple[int, str, str]
EXPERTISE_POOL = "expertise_pool"
ABILITY = "Raise abilities by 2 points, or take a feat."
BOON = "An epic boon, or another feat."


def _with_raises(levels: tuple[int, ...], *features: Feature) -> tuple[Feature, ...]:
    raises = [(level, "Ability increase or feat", ABILITY) for level in levels]
    found = [*features, *raises, (19, "Epic boon", BOON)]
    return tuple(sorted(found, key=lambda feature: feature[0]))


USUAL = (4, 8, 12, 16)
_CASTS = "Choose your spells in the Spells list on this sheet."
_MASTERY = "The first weapon in your pack does something extra on each hit."
_SECOND = "Two attacks when you attack."

FEATURES: dict[str, tuple[Feature, ...]] = {
    "Barbarian": _with_raises(
        USUAL,
        (1, "Rage", "As a bonus action: half damage from weapons, claws and fangs, advantage when "
         "you shove or grab, and 2 more damage with your weapon (3 from level 9, 4 from 16). A "
         "short rest brings one use back."),
        (1, "Unarmored Defense", "Without armour your AC is 10 + your Dexterity and Constitution "
         "bonuses."),
        (1, "Weapon Mastery", _MASTERY),
        (2, "Danger Sense", "Advantage on Dexterity saves."),
        (2, "Reckless Attack", "Attack with advantage. Foes then have advantage against you until "
         "your next turn."),
        (3, "Primal Knowledge", "One more skill from your class."),
        (5, "Extra Attack", _SECOND),
        (5, "Fast Movement", "You cover 10 feet more, in the story."),
        (7, "Feral Instinct", "You roll initiative twice and keep the better."),
        (7, "Instinctive Pounce", "As you start to rage you can change lanes, with no parting "
         "swing."),
        (9, "Brutal Strike", "Attack recklessly but give up the advantage: 1d10 more damage, and "
         "you drive the foe to the back lane or hobble it."),
        (11, "Relentless Rage", "Dropped to 0 HP while raging, make a Constitution save (DC 10, 5 "
         "more each time until a rest) to stay up with twice your level in HP."),
        (13, "Improved Brutal Strike", "Two more effects: Staggering (disadvantage on its next "
         "save) and Sundering (+5 to a friend's next attack on it)."),
        (15, "Persistent Rage", "Once a day, if no rages are left as a fight begins, they all come "
         "back."),
        (17, "Devastating Brutal Strike", "2d10 more damage instead of 1d10, and the foe is "
         "hobbled whatever else you choose."),
        (18, "Indomitable Might", "A Strength check never comes to less than your Strength "
         "score."),
        (20, "Primal Champion", "Strength and Constitution 4 higher, up to 25."),
    ),
    "Bard": _with_raises(
        USUAL,
        (1, "Bardic Inspiration", "As a bonus action, a friend gets a die to add when a roll falls "
         "short: d6, d8 from level 5, d10 from 10, d12 from 15. As many times a day as your "
         "Charisma bonus."),
        (1, "Spellcasting", _CASTS),
        (2, "Expertise", "Double proficiency in two skills."),
        (2, "Jack of All Trades", "Half your proficiency bonus on checks you aren't trained in."),
        (5, "Font of Inspiration", "A short rest brings all your Inspiration back, and you can "
         "turn a spell slot into one more use at any time."),
        (7, "Countercharm", "You and your friends have advantage on saves against fear."),
        (9, "More Expertise", "Two more skills."),
        (10, "Magical Secrets", "Your spells can come from the cleric, druid and wizard lists too."),
        (18, "Superior Inspiration", "You begin every fight with at least two uses of "
         "Inspiration."),
        (20, "Words of Creation", "Power Word Heal and Power Word Kill are always ready, and reach "
         "a second target."),
    ),
    "Cleric": _with_raises(
        USUAL,
        (1, "Spellcasting", _CASTS),
        (1, "Divine Order", "Protector: trained with martial weapons and heavy armour. "
         "Thaumaturge: one more cantrip, and your Wisdom bonus on Arcana and Religion."),
        (2, "Channel Divinity", "Twice, three times from level 6, four from 18; a short rest "
         "brings one back. Turn Undead makes the undead save or flee. Divine Spark heals a friend "
         "or burns a foe for 1d8 + your Wisdom bonus (2d8 from level 7, 3d8 from 13, 4d8 from "
         "18)."),
        (5, "Sear Undead", "The undead you turn also take as many d8s of radiant damage as your "
         "Wisdom bonus."),
        (7, "Blessed Strikes", "Potent Spellcasting: your Wisdom bonus on cantrip damage. Or "
         "Divine Strike: once a turn a weapon hit deals 1d8 more, radiant or necrotic."),
        (10, "Divine Intervention", "Once a day, cast any cleric spell of level 5 or lower, ready "
         "or not, without a slot."),
        (14, "Improved Blessed Strikes", "Divine Strike deals 2d8. With Potent Spellcasting a "
         "cantrip that hurts also gives a friend twice your Wisdom bonus in temporary HP."),
        (20, "Greater Divine Intervention", "It reaches any cleric spell at all."),
    ),
    "Druid": _with_raises(
        USUAL,
        (1, "Spellcasting", _CASTS),
        (1, "Druidic", "The secret language of druids: you leave and read hidden signs in it, in the "
         "story. You always have Speak with Animals ready."),
        (1, "Primal Order", "Warden: trained with martial weapons and medium armour. Magician: one "
         "more cantrip, and your Wisdom bonus on Arcana and Nature."),
        (2, "Wild Shape", "As a bonus action become a beast: its armour and attacks, your own HP "
         "and your level in temporary HP. Twice, three times from level 6, four from 17; a short "
         "rest brings one back."),
        (2, "Wild Companion", "A use of Wild Shape, or a spell slot, calls a familiar in an animal's "
         "shape, without any incense. It stays until a long rest."),
        (4, "Fiercer beasts", "Beasts of challenge 1/2, and 1 from level 8."),
        (5, "Wild Resurgence", "Out of Wild Shapes, turn a spell slot into one. Once a day, turn a "
         "Wild Shape into a level 1 slot."),
        (7, "Elemental Fury", "Potent Spellcasting: your Wisdom bonus on cantrip damage. Or Primal "
         "Strike: once a turn a hit with a weapon or in beast form deals 1d8 more, of an "
         "element."),
        (15, "Improved Elemental Fury", "Primal Strike deals 2d8. With Potent Spellcasting your "
         "cantrips reach much further, in the story."),
        (18, "Beast Spells", "Cast your spells in beast form."),
        (20, "Archdruid", "You begin every fight with at least one Wild Shape."),
    ),
    "Fighter": _with_raises(
        (4, 6, 8, 12, 14, 16),
        (1, "Fighting Style", "Chosen on this sheet."),
        (1, "Second Wind", "As a bonus action, heal 1d10 + your level. Twice, three times from "
         "level 4, four from 10; a short rest brings one back."),
        (1, "Weapon Mastery", _MASTERY),
        (2, "Action Surge", "One more action this turn, once between rests, twice from level 17."),
        (2, "Tactical Mind", "When you fail a check, a use of Second Wind adds 1d10. It's only "
         "spent if that's enough."),
        (5, "Extra Attack", _SECOND),
        (5, "Tactical Shift", "After a Second Wind you can change lanes, with no parting swing."),
        (9, "Indomitable", "When you fail a save, roll again and add your level. Once a day, twice "
         "from level 13, three times from 17."),
        (9, "Tactical Master", "Swap your weapon's mastery for Push, Sap or Slow."),
        (11, "Two Extra Attacks", "Three attacks when you attack."),
        (20, "Three Extra Attacks", "Four attacks when you attack."),
        (13, "Studied Attacks", "When you miss a foe, your next attack on it has advantage."),
    ),
    "Monk": _with_raises(
        USUAL,
        (1, "Martial Arts", "Bare hands and simple weapons strike with a d6, d8 from level 5, d10 "
         "from 11, d12 from 17, and use Dexterity."),
        (1, "Unarmored Defense", "Without armour or shield your AC is 10 + your Dexterity and "
         "Wisdom bonuses."),
        (2, "Focus", "As many points as your level, all back on a short rest. Flurry of Blows, "
         "Patient Defense and Step of the Wind run on them."),
        (2, "Uncanny Metabolism", "Once a day, when half your Focus or more is gone as a fight "
         "begins, it all comes back, and you heal your level + a martial arts die."),
        (3, "Deflect Attacks", "Once a round, 1d10 + your Dexterity bonus + your level comes off a "
         "blow. If nothing is left of it, a Focus point turns it on a foe."),
        (4, "Slow Fall", "A fall hurts you less, by five times your level."),
        (5, "Extra Attack", _SECOND),
        (5, "Stunning Strike", "Once a turn, a Focus point on a hit: a Constitution save or the "
         "foe is stunned. Even if it saves, the next attack on it has advantage."),
        (6, "Empowered Strikes", "Your blows count as magical."),
        (7, "Evasion", "Nothing from a blast you dodge, half from one you don't."),
        (9, "Acrobatic Movement", "Without armour or shield you run up walls and across water, in "
         "the story, with advantage where a check is asked for it."),
        (10, "Heightened Focus", "Flurry of Blows is three strikes. Patient Defense also gives "
         "temporary HP: two martial arts dice."),
        (10, "Self-Restoration", "As your turn begins you throw off fear or poison."),
        (13, "Deflect Energy", "Deflect Attacks works on breath and spells you take half from "
         "too."),
        (14, "Disciplined Survivor", "Trained in every save, and a Focus point lets you roll a "
         "failed one again."),
        (15, "Perfect Focus", "You begin every fight with at least 4 Focus."),
        (18, "Superior Defense", "For 3 Focus, half damage from everything for the fight."),
        (20, "Body and Mind", "Dexterity and Wisdom 4 higher, up to 25."),
    ),
    "Paladin": _with_raises(
        USUAL,
        (1, "Lay on Hands", "A pool of five times your level in HP to heal with. For 5 of them it "
         "also ends a poison."),
        (1, "Spellcasting", _CASTS),
        (1, "Weapon Mastery", _MASTERY),
        (2, "Fighting Style", "Chosen on this sheet."),
        (2, "Paladin's Smite", "Divine Smite is always ready, and once a day it costs no slot."),
        (3, "Channel Divinity", "Twice, three times from level 11; a short rest brings one back. "
         "Your oath says what it does."),
        (5, "Extra Attack", _SECOND),
        (5, "Faithful Steed", "Find Steed is always ready, and once a day it costs no slot."),
        (6, "Aura of Protection", "You and your friends add your Charisma bonus to saves."),
        (9, "Abjure Foes", "Channel Divinity: as many foes as your Charisma bonus make a Wisdom "
         "save or cower, with disadvantage and a single attack, until they're hurt."),
        (10, "Aura of Courage", "Nobody in the party can be frightened while you stand."),
        (11, "Radiant Strikes", "Every hit with a melee weapon deals 1d8 radiant more."),
        (14, "Restoring Touch", "Lay on Hands also ends blindness, fear, paralysis and stunning, "
         "for 5 HP each."),
    ),
    "Ranger": _with_raises(
        USUAL,
        (1, "Spellcasting", _CASTS),
        (1, "Favored Enemy", "Hunter's Mark is always ready, and free twice a day (3 times from "
         "level 5, 4 from 9, 5 from 13, 6 from 17)."),
        (1, "Weapon Mastery", _MASTERY),
        (2, "Deft Explorer", "Double proficiency in one skill."),
        (2, "Fighting Style", "Chosen on this sheet."),
        (5, "Extra Attack", _SECOND),
        (6, "Roving", "You climb and swim as fast as you walk, and cover 10 feet more, in the "
         "story."),
        (9, "More Expertise", "Two more skills."),
        (10, "Tireless", "As an action, 1d8 + your Wisdom bonus in temporary HP, as many times a "
         "day as that bonus. A short rest takes away a level of exhaustion."),
        (13, "Relentless Hunter", "Damage never breaks your hold on Hunter's Mark."),
        (14, "Nature's Veil", "As a bonus action, invisible until your next turn ends, as many "
         "times a day as your Wisdom bonus."),
        (17, "Precise Hunter", "Advantage against the foe under your mark."),
        (18, "Feral Senses", "Nothing hides from you, in the dark or out of sight."),
        (20, "Foe Slayer", "Hunter's Mark deals 1d10 instead of 1d6."),
    ),
    "Rogue": _with_raises(
        (4, 8, 10, 12, 16),
        (1, "Expertise", "Double proficiency in two skills."),
        (1, "Sneak Attack", "Once a turn, with advantage or a friend beside the foe: 1d6 more "
         "damage, and another d6 every second level."),
        (1, "Thieves' Cant", "You speak the secret language of thieves and read the signs they leave "
         "on walls and doors, in the story."),
        (1, "Weapon Mastery", _MASTERY),
        (2, "Cunning Action", "Change lanes or hide as a bonus action."),
        (3, "Steady Aim", "As a bonus action, advantage on your next attack."),
        (5, "Cunning Strike", "Give up 1d6 of a Sneak Attack to trip, poison or slip away."),
        (5, "Uncanny Dodge", "Once a round, half damage from a blow."),
        (6, "More Expertise", "Two more skills."),
        (7, "Evasion", "Nothing from a blast you dodge, half from one you don't."),
        (7, "Reliable Talent", "A d20 below 10 counts as 10 on checks you're trained in."),
        (11, "Improved Cunning Strike", "Two effects with one Sneak Attack."),
        (14, "Devious Strikes", "Three more: Daze (2d6: it can do little on its next turn), "
         "Obscure (3d6: blinded) and Knock Out (6d6: asleep)."),
        (15, "Slippery Mind", "Trained in Wisdom and Charisma saves."),
        (18, "Elusive", "No attack on you ever has advantage."),
        (20, "Stroke of Luck", "Once between rests, a miss or a failed check becomes a 20."),
    ),
    "Sorcerer": _with_raises(
        USUAL,
        (1, "Spellcasting", _CASTS),
        (1, "Innate Sorcery", "As a bonus action, twice a day: for the fight your spell attacks "
         "have advantage and your save DC is 1 higher."),
        (2, "Font of Magic", "Sorcery points, as many as your level. Turn slots into points and "
         "points into slots, in a fight or between them."),
        (2, "Metamagic", "Two ways to bend a spell, four from level 10, six from 17."),
        (5, "Sorcerous Restoration", "Once a day a short rest brings back sorcery points, up to "
         "half your level."),
        (7, "Sorcery Incarnate", "With no Innate Sorcery left, 2 sorcery points buy it. While it "
         "lasts, bend one spell in two ways."),
        (20, "Arcane Apotheosis", "During Innate Sorcery, one Metamagic each turn is free."),
    ),
    "Warlock": _with_raises(
        USUAL,
        (1, "Eldritch Invocations", "Gifts from your patron, chosen below: one, three from level "
         "2, five from 5, six from 7, seven from 9, eight from 12, nine from 15, ten from 18."),
        (1, "Pact Magic", "Few slots, always of your highest level, back on a short rest. "
         + _CASTS),
        (2, "Magical Cunning", "Once a day, a minute's rite between fights brings back half your "
         "pact slots."),
        (9, "Contact Patron", "Contact Other Plane is always ready, free once a day."),
        (11, "Mystic Arcanum", "One spell of level 6 a day; of level 7 from 13, 8 from 15 and 9 "
         "from 17."),
        (20, "Eldritch Master", "Magical Cunning brings back every slot."),
    ),
    "Wizard": _with_raises(
        USUAL,
        (1, "Spellcasting", "Your spellbook grows by two spells a level. " + _CASTS),
        (1, "Ritual Adept", "You can cast any ritual in your spellbook, ready or not."),
        (1, "Arcane Recovery", "Once a day a short rest brings back spell slots, up to half your "
         "level."),
        (2, "Scholar", "Double proficiency in one field of study."),
        (5, "Memorize Spell", "After a short rest you can change one of the spells you have "
         "ready."),
        (18, "Spell Mastery", "Cast one spell of level 1 and one of level 2 without a slot, as "
         "often as you like."),
        (20, "Signature Spells", "Two spells of level 3 are always ready, each free once between "
         "rests."),
    ),
}  # fmt: skip


def gained_at(character_class: str, old_level: int, new_level: int) -> list[str]:
    """The names of the features these levels bring, ability increases left out."""
    return [
        name for level, name, _text in FEATURES.get(character_class, ())
        if old_level < level <= new_level and name not in {"Ability increase or feat", "Epic boon"}
    ]  # fmt: skip


STUDIES = ["Arcana", "History", "Investigation", "Medicine", "Nature", "Religion"]
# One-time picks a level brings: (class, level): (what it's kept as, skills, expertise, from).
GRANTS: dict[tuple[str, int], tuple[str, int, int, list[str]]] = {
    ("Barbarian", 3): ("primal_knowledge", 1, 0, [
        "Animal Handling", "Athletics", "Intimidation", "Nature", "Perception", "Survival"]),
    ("Ranger", 2): ("deft_explorer", 0, 1, []),
    ("Ranger", 9): ("more_expertise", 0, 2, []),
    ("Wizard", 2): ("scholar", 0, 1, STUDIES),
}  # fmt: skip


def settle_grants(character: Character) -> bool:
    """Give a hero the picks their levels have brought, once each. Companions pick for themselves.
    True if anything changed."""
    from dndllm26.game.feats import EXPERTISE_PICKS, EXTRA_EXPERTISE, POOL, SKILL_PICKS

    sheet = json.loads(character.resources_json or "{}")
    given = list(sheet.get("granted", []))
    due = [
        (key, skills, double, pool) for (klass, level), (key, skills, double, pool) in GRANTS.items()
        if klass == character.character_class and character.level >= level and key not in given
    ]  # fmt: skip
    if not due:
        return False
    known = [str(name) for name in json.loads(character.skills_json or "[]")]
    for key, skills, double, pool in due:
        given.append(key)
        if character.role != "protagonist":
            more = [name for name in pool if name not in known][:skills]
            known += more
            best = [name for name in known if (not pool or name in pool)
                    and name not in sheet.get(EXTRA_EXPERTISE, [])][:double]  # fmt: skip
            sheet[EXTRA_EXPERTISE] = [*sheet.get(EXTRA_EXPERTISE, []), *best]
            continue
        if skills:
            waiting = int(sheet.get(SKILL_PICKS, 0) or 0)
            sheet[SKILL_PICKS] = waiting + skills
            if not waiting:  # a free choice still open stays a free choice
                sheet[POOL] = [name for name in pool if name not in known]
        if double and (not pool or set(pool) & set(known)):
            sheet[EXPERTISE_PICKS] = int(sheet.get(EXPERTISE_PICKS, 0) or 0) + double
            if pool:
                sheet[EXPERTISE_POOL] = list(pool)
    sheet["granted"] = given
    character.skills_json = json.dumps(known)
    character.resources_json = json.dumps(sheet)
    return True


def class_notes(character: Character) -> list[str]:
    """What the storyteller should know of a class beyond its fight moves: what it can do in the
    story, and what the hero has chosen."""
    from dndllm26.game.path_choices import cards_for

    def told(name: str, text: str) -> str:
        return f"{name} ({text.rstrip('.')})" if "in the story" in text else name

    found = [
        told(name, text) for level, name, text in FEATURES.get(character.character_class, ())
        if level <= character.level and "in the story" in text
    ]  # fmt: skip
    for group in cards_for(character, character.character_class):
        chosen = [told(one["name"], one["text"]) for one in group["options"]
                  if one["key"] in group["chosen"]]  # fmt: skip
        if chosen:
            found.append(f"{group['label']}: {', '.join(chosen)}")
    return found


def class_card(character: Character) -> dict[str, Any] | None:
    """The hero's class for the Party sheet, in the same shape as the path's card."""
    from dndllm26.game.between import acts_for
    from dndllm26.game.path_choices import cards_for
    from dndllm26.game.path_pools import pools_of

    klass = character.character_class
    if klass not in FEATURES:
        return None
    sheet = json.loads(character.resources_json or "{}")
    return {
        "name": f"{klass} features",
        "summary": "",
        "features": [
            {"level": level, "name": name, "text": text, "reached": level <= character.level}
            for level, name, text in FEATURES[klass]
            if level > character.level or text != ABILITY  # raises already taken say nothing more
        ],
        "pools": pools_of(character, sheet, of_class=True),
        "notes": [],
        "choices": [
            *cards_for(character, klass),
            *cards_for(character, str(sheet.get("fighting_style"))),
        ],
        "acts": acts_for(character),
    }
