"""The rules in plain words: what a word at the table means, for somebody who has never sat at one. By the
2024 book, and with how this game does it where that's another matter. The player can look a word up, and
the GM has the right entry in front of it when it's asked: a small model is very sure about Wild Shape."""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Word:
    title: str
    group: str
    text: str
    also: str = ""  # a pattern for what else people call it


DICE, FIGHT, HURT, MAGIC, STATE, ARMS, HERO, WORLD = (
    "The dice", "A turn in a fight", "Hurt and healed", "Magic", "Conditions", "Weapons and armor", "Your hero", "Out in the world",
)  # fmt: skip

WORDS = (
    # --- The dice -----------------------------------------------------------------------------------------
    Word("Ability check", DICE, "You try something that could go wrong. Roll a d20 and add the ability's modifier, and your proficiency bonus if "
         "you're trained in the skill. Meet the DC and it works.", r"skill checks?|ability checks?|checks?|what do i roll"),
    Word("DC", DICE, "The number to reach: 5 is very easy, 10 easy, 15 medium, 20 hard, 25 very hard, 30 nearly impossible. Your total has to be "
         "that or more.", r"dcs?|difficulty(?: class)?"),
    Word("Abilities", DICE, "Strength, Dexterity, Constitution, Intelligence, Wisdom and Charisma. 10 is ordinary. The modifier is what you add: take "
         "10 off the score and halve it, rounding down. So 16 gives +3, and 8 gives −1.", r"abilit(?:y|ies) (?:scores?|modifiers?)|modifiers?|strength|dexterity|constitution|intelligence|wisdom|charisma"),
    Word("Proficiency bonus", DICE, "What training adds: +2 at level 1, +3 from level 5, +4 from 9, +5 from 13 and +6 from 17. It goes on the skills, saves "
         "and weapons that you're trained in, and on your spells.", r"proficien(?:cy|t)(?: bonus)?"),
    Word("Expertise", DICE, "Twice your proficiency bonus on a skill. Rogues and bards have it early, and a few others get some later.", r"expertise"),
    Word("Advantage and disadvantage", DICE, "Advantage: roll two d20s and keep the higher. Disadvantage: keep the lower. They don't add up, however many you "
         "have, and one of each means neither.", r"(?:dis)?advantage"),
    Word("Saving throw", DICE, "Something's done to you, and you try to get out of it: jump clear (Dexterity), hold out (Constitution), keep your head (Wisdom). A "
         "d20 and the modifier, and your proficiency bonus for the two saves that your class is trained in.", r"saving throws?|saves?"),
    Word("Natural 20 and natural 1", DICE, "On an attack a 20 on the die always hits, and is a critical hit; a 1 always misses. On checks and saving throws they're only a "
         "20 and a 1.", r"nat(?:ural)?[ -]?(?:20|1|twenty|one)s?"),
    Word("Passive Perception", DICE, "What you notice without looking: 10 and your Perception bonus. It's compared with the Stealth of whoever is creeping up on you.",
         r"passive(?: perception)?"),
    Word("Heroic Inspiration", DICE, "A reward for playing your hero well. Spend it on a roll that matters. You have it or you don't: it can't be saved up twice. Here you "
         "press Roll with Inspiration, and roll two dice.", r"(?:heroic )?inspiration"),
    Word("Group check", DICE, "Everybody rolls, and it works when at least half of you make it. That's how a whole party sneaks.", r"group checks?"),
    # --- A turn in a fight -----------------------------------------------------------------------------------
    Word("Initiative", FIGHT, "Who goes first. Everybody rolls a d20 and adds Dexterity, once, when a fight begins. Whoever was caught by surprise rolls with disadvantage.",
         r"initiative|who goes first|surprised?"),
    Word("Your turn", FIGHT, "One action, one bonus action if something gives you one, and your move, in any order. A round's about six seconds.", r"turns?|rounds?|what can i do in a fight|combat"),
    Word("Action", FIGHT, "The main thing that you do on your turn: attack, cast a spell, Dash, Disengage, Dodge, Help, Hide, Influence, Ready, Search, Study or use something.",
         r"actions?"),
    Word("Bonus action", FIGHT, "A quick extra, one a turn, and only when something says that you have one: a second light weapon, Healing Word, a rogue's Cunning Action, "
         "drinking a potion.", r"bonus actions?"),
    Word("Reaction", FIGHT, "An answer to what somebody else does, one a round: a parting swing, Shield, Counterspell. Here they go off by themselves when they help.", r"reactions?"),
    Word("Attack roll", FIGHT, "A d20, your Strength or Dexterity (your spellcasting ability for spells), and your proficiency bonus. Reach the target's AC and you hit, and roll the "
         "weapon's damage.", r"attack rolls?|to hit|attacks?"),
    Word("Critical hit", FIGHT, "A 20 on the die. Roll all the damage dice twice, and add the modifier once.", r"crit(?:ical)?s?(?: hits?)?"),
    Word("Front and back", FIGHT, "How this game does distance. Blows by hand reach those in the front lane. The back lane is for bows, spells and whoever's hurt.", r"lanes?|front(?: line| lane)?|back(?: line| lane)|range|distance"),
    Word("Opportunity attack", FIGHT, "Leave the reach of somebody who's fighting you, and they get a swing at your back. Disengage and they don't.", r"opportunity attacks?|attacks? of opportunity|parting swings?"),
    Word("Dash", FIGHT, "Your action goes into running: you can move your speed again.", r"dash"),
    Word("Disengage", FIGHT, "Your action goes into getting away clean: nobody gets a swing at you as you leave.", r"disengag\w*"),
    Word("Dodge", FIGHT, "Until your next turn, attacks against you have disadvantage and you have advantage on Dexterity saves, as long as you can see and move.", r"dodg\w*"),
    Word("Help", FIGHT, "You lend a hand with something that you're trained in, or keep a foe busy. A friend's next check, or next attack on that foe, has advantage.", r"help(?: action)?"),
    Word("Hide", FIGHT, "A Stealth check against 15, out of everybody's sight. While you're hidden, your next attack has advantage. It's over when you attack, make a noise or are found.",
         r"hid(?:e|ing|den)|stealth|sneak(?:ing)?"),
    Word("Influence", FIGHT, "You try to get somebody to do something: Persuasion, Deception, Intimidation, Performance or Animal Handling. The DC's 15, or their Intelligence score if that's "
         "higher. Somebody who'd gladly do it just does, and somebody who never would won't.", r"influence|persua\w+|intimidat\w+|deception|negotiat\w*"),
    Word("Ready", FIGHT, "You wait for something (\"when the door opens\") and act then, with your reaction.", r"ready(?:ing)?(?: an? action)?"),
    Word("Search and Study", FIGHT, "Search finds what's there: Perception, Insight, Medicine or Survival. Study works out what it means: Arcana, History, Investigation, Nature or Religion.",
         r"study|search(?:ing)?|investigat\w+"),
    Word("Grapple", FIGHT, "You grab hold. The target makes a Strength or Dexterity save (8, your Strength and your proficiency bonus), or its speed is 0 and it has disadvantage against everybody "
         "but you. Here you roll Athletics for it. You need a free hand.", r"grappl\w*"),
    Word("Shove", FIGHT, "Like a grapple, but you push somebody away, or off their feet.", r"shov\w*"),
    Word("Cover", FIGHT, "Half cover, a low wall or another creature, gives +2 to AC and Dexterity saves. Three-quarters gives +5. Behind total cover you can't be aimed at.", r"cover"),
    Word("Two weapons", FIGHT, "With a light weapon in each hand, you can attack once more with the other as a bonus action. Your modifier isn't added to that damage, unless a fighting style says so.",
         r"two[- ]weapons?(?: fighting)?|dual[- ]wield\w*|off[- ]?hand"),
    Word("Knocking somebody out", FIGHT, "When you bring somebody to 0 with a blow by hand, you can leave them on 1 HP and unconscious. Here you tick \"Take them alive\".", r"knock\w* (?:\w+ )?out|non-?lethal|take (?:them|him|her) alive|spare"),
    # --- Hurt and healed ----------------------------------------------------------------------------------------
    Word("Hit points", HURT, "How much you can take. Being low doesn't slow you down. At half or less you're bloodied; at 0 you fall.", r"hp|hit ?points?|health|bloodied"),
    Word("Temporary hit points", HURT, "A cushion that goes first. They don't heal, they don't add up (keep the larger lot), and they're gone after a long rest.", r"temp(?:orary)? (?:hp|hit ?points?)"),
    Word("AC", HURT, "Armor Class: what an attack has to reach to hit you. Without armor it's 10 and your Dexterity modifier. Armor sets it anew, and a shield adds 2.", r"ac|armou?r class"),
    Word("Death saves", HURT, "At 0 HP you're down. Each turn roll a d20: 10 or more is a success. Three successes and you're stable, three failures and you're dead. A 20 gets you up with 1 HP, a 1 counts "
         "as two failures. Any healing wakes you.", r"death (?:saves?|saving throws?)|dying|what happens (?:if|when) i die|0 (?:hp|hit ?points?)|unconscious"),
    Word("Stabilizing", HURT, "A DC 10 Medicine check, or a healer's kit without one, stops somebody at 0 HP from dying. They stay down until they're healed, or for a few hours.", r"stabili[sz]\w*|healer'?s kit|first aid"),
    Word("Short rest", HURT, "An hour's quiet. Spend Hit Dice to heal, and some of your powers come back: a warlock's slots, a fighter's Action Surge.", r"short rests?"),
    Word("Long rest", HURT, "Eight hours, and once a day. You get back all your HP, all your Hit Dice and your spell slots, and lose a level of exhaustion. In the wild it takes a ration each.",
         r"long rests?|rest(?:ing)?|sleep(?:ing)?|how do i heal|heal(?:ing)?"),
    Word("Hit Dice", HURT, "One for each level, for healing on a short rest: roll it, add your Constitution modifier. A wizard's is a d6, a barbarian's a d12. They come back with a long rest.", r"hit dic?e"),
    Word("Resistance, vulnerability, immunity", HURT, "Half damage of that type, double, or none.", r"resist(?:ance|ant|s)?|vulnerab\w*|immun\w*"),
    Word("Damage types", HURT, "Bludgeoning, piercing and slashing, and then acid, cold, fire, force, lightning, necrotic, poison, psychic, radiant and thunder. What's nasty to one thing is nothing to another.",
         r"damage types?|radiant|necrotic|force damage|bludgeoning|piercing|slashing"),
    Word("Potions", HURT, "Drinking one, or giving one to somebody, is a bonus action. A plain Potion of Healing gives back 2d4 + 2.", r"potions?(?: of healing)?|healing potions?"),
    Word("Coming back from the dead", HURT, "Revivify within a minute (300 gp of diamonds), Raise Dead within ten days (500 gp), Resurrection within a century (1,000 gp). A temple does the last two, for a price.",
         r"reviv\w*|raise dead|resurrect\w*|come? back (?:from the dead|to life)"),
    # --- Magic ------------------------------------------------------------------------------------------------------
    Word("Cantrip", MAGIC, "A small spell that you can cast as often as you like. Those that hurt get stronger at levels 5, 11 and 17.", r"cantrips?"),
    Word("Spell slots", MAGIC, "What a spell costs. A level 1 spell takes a slot of level 1 or higher, and many do more from a higher one. They come back after a long rest (a warlock's after a short one).",
         r"(?:spell )?slots?|upcast\w*"),
    Word("Preparing spells", MAGIC, "You only cast what you have ready. Clerics, druids and wizards can change it all after a long rest, paladins and rangers one spell. Bards, sorcerers and warlocks change one "
         "when they gain a level.", r"prepar\w+(?: spells?)?|(?:change|choose|pick|learn|switch) (?:my |new |other )?spells?|what spells"),
    Word("Spell save DC", MAGIC, "8, your proficiency bonus and your spellcasting modifier: what others have to reach to shrug off your spell.", r"(?:spell )?save dc|spell dc"),
    Word("Spellcasting ability", MAGIC, "Intelligence for wizards, Wisdom for clerics, druids and rangers, Charisma for bards, paladins, sorcerers and warlocks.", r"spell ?casting(?: abilit\w+| modifier)?"),
    Word("Concentration", MAGIC, "Some spells last only while you hold them, and you can hold one. When you're hurt, make a Constitution save: DC 10, or half the damage if that's more (30 at most). Another "
         "concentration spell, or being knocked out, ends the first.", r"concentrat\w*"),
    Word("Ritual", MAGIC, "A spell with that word on it can be cast without a slot, when you take ten minutes longer over it.", r"rituals?"),
    Word("Components", MAGIC, "Words, gestures and materials. A pouch or a focus stands in for cheap materials. Those with a price you have to have, and some are used up. Gagged or silenced, you can't say the words.",
         r"(?:spell |material )?components?|focus|materials?"),
    Word("Counterspell", MAGIC, "A reaction. Whoever's casting makes a Constitution save, or the spell comes to nothing, and the slot isn't spent.", r"counterspell\w*"),
    Word("Scrolls", MAGIC, "Anybody who has the spell on their class's list can read one, and then it's dust. If it's too high for you, there's a check: DC 10 and the spell's level. Wizards can copy them.", r"scrolls?"),
    Word("Attunement", MAGIC, "Some magic items want to know you first. That takes a short rest with the thing, and you can be attuned to three at a time.", r"attun\w*"),
    Word("Identifying things", MAGIC, "A short rest spent with a magic item tells you what it does (not that it's cursed). So does the Identify spell, at once.", r"identify\w*|what does (?:this|my) (?:item|ring|amulet|sword|wand|staff)"),
    # --- Conditions ----------------------------------------------------------------------------------------------------
    Word("Blinded", STATE, "You can't see. Your attacks have disadvantage, and those against you have advantage.", r"blind(?:ed|ness)?"),
    Word("Charmed", STATE, "You can't harm whoever charmed you, and they have advantage when they talk you into things.", r"charm(?:ed|s)?"),
    Word("Deafened", STATE, "You can't hear, and fail any check that needs it.", r"deaf(?:ened)?"),
    Word("Exhaustion", STATE, "It comes in levels. Each takes 2 off every d20 you roll and 5 feet off your speed. At six you die. A long rest takes one away.", r"exhaust(?:ed|ion)"),
    Word("Frightened", STATE, "Disadvantage on checks and attacks while you can see what frightens you, and you can't go nearer to it of your own will.", r"frighten(?:ed)?|fear|scared"),
    Word("Incapacitated", STATE, "No actions, no bonus actions, no reactions, and your concentration's gone. It doesn't by itself make you easier to hit.", r"incapacitated"),
    Word("Invisible", STATE, "You can't be seen: advantage on your attacks, disadvantage on those against you, and on initiative too you have advantage. It ends, for most spells, when you attack or cast.", r"invisib\w*"),
    Word("Paralyzed", STATE, "You can't move or act, you fail Strength and Dexterity saves, attacks against you have advantage, and a hit from close by is a critical one.", r"paraly[sz]\w*"),
    Word("Petrified", STATE, "You're stone. You know nothing, and take half of all damage. Greater Restoration helps.", r"petrif\w*|turned to stone"),
    Word("Poisoned", STATE, "Disadvantage on attacks and ability checks.", r"poison(?:ed)?"),
    Word("Prone", STATE, "On the ground. Your attacks have disadvantage. Those against you have advantage from close by, and disadvantage from afar. Getting up costs half your speed.", r"prone|knocked down"),
    Word("Restrained", STATE, "Held fast. Your speed is 0, your attacks have disadvantage and those against you advantage, and you've disadvantage on Dexterity saves.", r"restrained|stuck|webbed"),
    Word("Stunned", STATE, "You can't act, you fail Strength and Dexterity saves, and attacks against you have advantage.", r"stun(?:ned)?"),
    Word("Asleep and unconscious", STATE, "You're down and know nothing. Attacks have advantage, and a hit from close by is a critical one. From a Sleep spell, a blow or a good shake wakes you.", r"asleep|knocked out"),
    # --- Weapons and armor ------------------------------------------------------------------------------------------------
    Word("Finesse", ARMS, "Use your Strength or your Dexterity, whichever's better. Daggers, rapiers, shortswords, scimitars and whips have it.", r"finesse"),
    Word("Light, heavy, versatile, two-handed", ARMS, "Light: good for two at once. Heavy: disadvantage with less than 13 in Strength (Dexterity for bows). Versatile: more damage in two hands. Two-handed: no shield.",
         r"versatile|two[- ]handed|heavy weapons?|light weapons?"),
    Word("Weapon mastery", ARMS, "Barbarians, fighters, paladins, rangers and rogues get something extra from the weapons that they've mastered, on every hit. Your attack button says what yours does.", r"(?:weapon )?master(?:y|ies)"),
    Word("Cleave", ARMS, "Hit one foe, and you may swing at a second beside it, once a turn. Greataxes and halberds.", r"cleav\w*"),
    Word("Graze", ARMS, "A miss still does damage: your ability modifier. Greatswords and glaives.", r"graz\w*"),
    Word("Nick", ARMS, "The extra attack with your second light weapon comes with your action, and leaves your bonus action free. Daggers, light hammers, scimitars, sickles.", r"nick"),
    Word("Push", ARMS, "A hit drives a foe that isn't huge ten feet back. Greatclubs, pikes, warhammers, heavy crossbows.", r"push(?: mastery)?"),
    Word("Sap", ARMS, "A hit spoils the foe's next attack: disadvantage. Longswords, maces, spears, flails, morningstars, war picks.", r"sap"),
    Word("Slow", ARMS, "A hit that hurts takes ten feet off the foe's speed. Clubs, javelins, light crossbows, longbows, slings, whips.", r"slow(?: mastery)?"),
    Word("Topple", ARMS, "A hit, and the foe makes a Constitution save or falls over. Battleaxes, lances, mauls, quarterstaffs, tridents.", r"toppl\w*"),
    Word("Vex", ARMS, "A hit gives you advantage on your next attack against the same foe. Rapiers, shortswords, shortbows, handaxes, blowguns, darts.", r"vex"),
    Word("Armor", ARMS, "Light armor adds your whole Dexterity modifier, medium at most 2, heavy none. Armor that you aren't trained in gives disadvantage on everything Strength and Dexterity do, and stops you casting.",
         r"armou?r|shields?|what armou?r"),
    # --- Your hero ------------------------------------------------------------------------------------------------------------
    Word("Levels", HERO, "You go up when the story says so: quests and chapters bring milestones. Every level brings HP, and most bring something new. The Party sheet shows what's coming.", r"level(?:s|ling)?(?: up)?|xp|experience|milestones?"),
    Word("Feats", HERO, "Your background gives you one. At level 4, and a few times later, you choose another, or raise your abilities by two points. At 19 there's an epic boon.", r"feats?|epic boons?|ability (?:score )?(?:increase|improvement)"),
    Word("Subclass", HERO, "At level 3 your class parts ways: what sort of fighter, cleric or druid you are. The Party sheet asks you.", r"sub ?class(?:es)?|archetypes?|paths?"),
    Word("Backgrounds", HERO, "What you were before. It raises three abilities, trains two skills and a tool, and gives you a feat.", r"backgrounds?"),
    Word("Rage", HERO, "A barbarian's bonus action: half damage from blows, more damage with Strength, and advantage on Strength. No casting, and it ends when you stop fighting.", r"rag(?:e|ing)"),
    Word("Bardic Inspiration", HERO, "A bard's bonus action: a friend gets a die (a d6 at first) to add to a d20 roll that would have failed.", r"bardic(?: inspiration)?"),
    Word("Channel Divinity", HERO, "A cleric's or paladin's power straight from the god: Divine Spark heals or hurts, Turn Undead sends the dead running. From level 2 for clerics, 3 for paladins. Some of it's back after a short rest.",
         r"channel(?:ing)? divinity|turn undead|divine spark"),
    Word("Wild Shape", HERO, "A druid's bonus action, from level 2 and not before: become a beast that you know, for hours. It can be of CR 1/4 at most, CR 1/2 from level 4 and CR 1 from level 8, and only from level 8 may it fly. You keep "
         "your own HP and your mind, get a few temporary HP, and can't cast. Twice at first; one comes back with a short rest, all with a long one.",
         r"wild ?shap\w*|(?:turn|change|transform|shift) (?:\w+ )?into an? [\w ]*(?:animal|beast|bird|wolf|bear|cat|rat|owl|eagle|hawk|snake|fish|spider|horse|raven|crow|mouse)|become an? (?:animal|beast|bird|wolf|bear)"),
    Word("Second Wind and Action Surge", HERO, "A fighter's own: Second Wind heals 1d10 and your level as a bonus action, or saves a failed check from level 2. Action Surge, from level 2, is one more action, once until you rest.", r"second wind|action surge|tactical mind"),
    Word("Focus Points", HERO, "A monk's, from level 2: one for each level, and all back after a short rest. Flurry of Blows, Patient Defense, Step of the Wind, and from level 5 Stunning Strike.", r"focus points?|ki(?: points?)?|flurry(?: of blows)?|stunning strike"),
    Word("Lay on Hands", HERO, "A paladin's pool of healing: five points for each level, as a bonus action, to whoever you touch. Five of them end poison. Full again after a long rest.", r"lay(?:ing)? on hands"),
    Word("Divine Smite", HERO, "A paladin's spell, cast as a bonus action right after a hit: 2d8 radiant damage more, and another d8 against fiends and the undead, and for each level of the slot above the first.", r"(?:divine )?smit\w*"),
    Word("Hunter's Mark", HERO, "A ranger's spell, always ready, and free a few times a day: 1d6 force damage more to the one you've marked, with every hit. It takes concentration.", r"hunter'?s mark|favou?red enemy"),
    Word("Sneak Attack", HERO, "A rogue's extra dice, once a turn, with a finesse or ranged weapon: when you have advantage, or when a friend's fighting the same foe and you don't have disadvantage. 1d6 at first, and a d6 more every second level.",
         r"sneak attacks?"),
    Word("Cunning Action", HERO, "From level 2 a rogue can Dash, Disengage or Hide as a bonus action.", r"cunning action"),
    Word("Sorcery Points and Metamagic", HERO, "From level 2 a sorcerer has points, one for each level, to bend spells with (quicken, twin, heighten and so on) or to make into slots. They come back after a long rest.", r"sorcery points?|metamagic"),
    Word("Pact Magic and invocations", HERO, "A warlock has few slots, but always of the highest level, and back after a short rest. Invocations are gifts that are always on: more force in Eldritch Blast, armor of shadows.", r"pact magic|invocations?|eldritch blast"),
    Word("Spellbook", HERO, "A wizard's. Six spells in it to begin with, two more with each level, and whatever you copy: two hours and 50 gp for each level of the spell.", r"spell ?books?"),
    Word("Darkvision", HERO, "You see in the dark for 60 feet or more as if it were dim, in shades of gray. Elves, dwarves, gnomes, orcs, tieflings and others have it. Humans and halflings want a torch.", r"dark ?vision|see in the dark"),
    Word("Carrying things", HERO, "Fifteen pounds for each point of Strength. This game doesn't count pounds.", r"carry(?:ing)?(?: capacity)?|encumb\w*|how much can i carry"),
    Word("Multiclassing", HERO, "Taking levels in a second class. This game doesn't do that.", r"multi-?class\w*|two classes|(?:change|switch) (?:my )?class"),
    Word("Companions", HERO, "Others who travel with you. Here they fight by themselves, as their class would. Ask them for help by name, and talk to them. They can be hired in town, or turn up in the story.", r"companions?|party members?|hirelings?|allies"),
    # --- Out in the world ---------------------------------------------------------------------------------------------------
    Word("Light and dark", WORLD, "In dim light, you've disadvantage on Perception by sight. In the dark you're as good as blind. A torch burns for an hour, a lantern for six on a flask of oil.", r"torch(?:es)?|lanterns?|dim light|dark(?:ness)?"),
    Word("Falling", WORLD, "1d6 damage for every ten feet, 20d6 at most, and you land prone.", r"fall(?:ing|s)?(?: damage)?"),
    Word("Holding your breath", WORLD, "A minute, and one more for each point of your Constitution modifier. After that you gain a level of exhaustion each turn.", r"(?:hold(?:ing)? )?(?:my |your )?breath|drown\w*|suffocat\w*|under ?water"),
    Word("Jumping", WORLD, "With a run-up, as many feet as your Strength score. Up, three feet and your Strength modifier. From a standstill, half.", r"jump\w*|leap\w*"),
    Word("Difficult terrain", WORLD, "Rubble, snow, brambles, stairs: every foot costs two.", r"difficult terrain|speed|movement"),
    Word("Travel pace", WORLD, "Fast is 30 miles a day, with disadvantage on Perception, Survival and Stealth. Normal is 24, with disadvantage on Stealth. Slow is 18, and you've advantage on Perception and Survival.", r"(?:travel )?pace|how far (?:can|is)|miles?"),
    Word("Food and water", WORLD, "A pound of food and a gallon of water a day. Without them, exhaustion comes. Out in the wild a night's rest takes a ration.", r"rations?|food|hungry|starv\w*|thirst\w*"),
    Word("Money", WORLD, "10 copper make a silver, 10 silver a gold, 10 gold a platinum. A day's simple work is worth 2 silver, a good inn costs 5 silver here, and a longsword 15 gold.", r"money|gold|silver|copper|coins?|gp|sp|cp|how much (?:is|does)"),
    Word("Selling things", WORLD, "Gear sells for half of what it costs new. Gems, art and trade goods fetch what they're worth.", r"sell\w*"),
    Word("Traps", WORLD, "Look for them: Perception sees a wire, Investigation works out what it does. Thieves' tools take most of them apart (Sleight of Hand).", r"traps?|disarm\w*"),
    Word("Locks", WORLD, "Thieves' tools and a Dexterity check, mostly against 15. Or Athletics, if the noise doesn't matter.", r"locks?|lock ?pick\w*|thieves'? tools"),
    Word("Downtime", WORLD, "Days between adventures: work, crafting, research, carousing, or waiting. In a safe place, the World panel in the Journal has it.", r"downtime|craft\w*"),
)  # fmt: skip

_FINDS = [(one, re.compile(rf"\b(?:{one.also or re.escape(one.title)})\b", re.I)) for one in WORDS]
# Words that are in every second question without being what it's about.
_COMMON = frozenset({"Action", "Your turn", "Abilities", "Attack roll", "Money", "Ability check", "Levels", "Long rest", "Companions"})  # fmt: skip


def about(question: str, most: int = 3) -> list[Word]:
    """The entries that a question is about, the plainest first: a word that is the whole question before one
    that's only in it, and "bonus action" before "action"."""
    said = question.replace("’", "'")
    found: list[tuple[int, int, int, Word]] = []
    for at, (one, finds) in enumerate(_FINDS):
        hits = list(finds.finditer(said))
        if hits:
            longest = max(hits, key=lambda hit: len(hit.group(0)))
            found.append((one.title in _COMMON, -len(longest.group(0)), at, one))
            continue
    kept: list[Word] = []
    spans: list[tuple[int, int]] = []
    for _common, _length, at, one in sorted(found, key=lambda each: each[:3]):
        hits = [hit.span() for hit in _FINDS[at][1].finditer(said)]
        # "action" inside "bonus action" isn't about actions.
        if all(any(a <= start and end <= b for a, b in spans) for start, end in hits):
            continue
        spans += hits
        kept.append(one)
    return kept[:most]


def for_the_gm(question: str) -> str:
    """The rules that the answer has to agree with."""
    words = about(question)
    if not words:
        return ""
    told = "\n".join(f"- {one.title}: {one.text}" for one in words)
    return f"The rule, exactly. Your answer agrees with every number in it:\n{told}"


def all_of_them() -> list[dict[str, str]]:
    return [{"title": one.title, "group": one.group, "text": one.text} for one in WORDS]
