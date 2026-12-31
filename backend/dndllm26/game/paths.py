"""The paths heroes take at level 3 (subclasses), by the 2024 rules, in our own words.

This module only says what each path is: its name, one line that sums it up, and what it gives at
which level. What the features do in a fight is in path_fights.py, the moves a path adds are in
path_moves.py, and subclasses.py handles choosing one. It imports nothing from the game.

The first path listed for a class is the one companions take. Keys never change: they are written
in players' saves.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Path:
    name: str
    summary: str
    features: tuple[tuple[int, str, str], ...] = ()  # (level, name, what it does)


PATHS: dict[str, dict[str, Path]] = {
    "Barbarian": {
        "berserker": Path(
            "Path of the Berserker",
            "Pure fury: reckless blows that hit far harder.",
            (
                (3, "Frenzy", "When you attack recklessly in a rage, your first hit each turn "
                 "deals 2d6 more (3d6 from level 9, 4d6 from 16)."),
                (6, "Mindless Rage", "You can't be frightened while you rage."),
                (10, "Retaliation", "Once a round, when a foe up close wounds you, you strike "
                 "back at once."),
                (14, "Intimidating Presence", "As a bonus action, foes make a Wisdom save or are "
                 "frightened. Once a day; after that each use costs a Rage."),
            ),
        ),
        "bear": Path(
            "Path of the Wild Heart",
            "Rage in the shape of an animal: tough as a bear, or leading the pack like a wolf.",
            (
                (3, "Rage of the Wilds", "Each rage takes a shape. Bear: you resist every kind "
                 "of damage but force, necrotic, psychic and radiant. Wolf: your friends have "
                 "advantage on attacks against foes in the front line."),
                (6, "Aspect of the Wilds", "An owl's eyes: you see in the dark."),
                (14, "Power of the Wilds", "The ram: your melee hits knock foes down while you "
                 "rage, unless they're too big."),
            ),
        ),
        "world_tree": Path(
            "Path of the World Tree",
            "The strength of a cosmic tree: lend vigour to friends and drag foes to you.",
            (
                (3, "Vitality of the Tree", "Your rage gives you temporary HP equal to your "
                 "level, and each turn it lasts it gives a friend 2d6 (3d6 from level 9, 4d6 "
                 "from 16)."),
                (6, "Branches of the Tree", "Once a round, a foe about to act from the back lane "
                 "makes a Strength save or is dragged to the front line."),
                (10, "Battering Roots", "Your heavy and versatile weapons knock down a foe that "
                 "fails a Constitution save, on top of what they already do."),
                (14, "Travel Along the Tree", "While you rage, step to the other lane as a bonus "
                 "action with no parting swing."),
            ),
        ),
        "zealot": Path(
            "Path of the Zealot",
            "A god's fury fills you, and won't let you or your friends fall.",
            (
                (3, "Divine Fury", "While you rage, your first hit each turn deals 1d6 + half "
                 "your level more."),
                (3, "Warrior of the Gods", "Four d12s to heal yourself with as a bonus action "
                 "(five from level 6, six from 12, seven from 17). A long rest brings them back."),
                (6, "Fanatical Focus", "Once a fight you reroll a failed save against a blast."),
                (10, "Zealous Presence", "As a bonus action the whole party has advantage on "
                 "attacks and saves until your next turn. Once a day; after that it costs a Rage."),
                (14, "Rage of the Gods", "While you rage you resist necrotic, psychic and radiant "
                 "damage, and a friend about to fall stays up with HP equal to your level. That "
                 "costs a Rage."),
            ),
        ),
    },
    "Bard": {
        "lore": Path(
            "College of Lore",
            "Knowledge is a weapon: cutting words, and spells from anywhere.",
            (
                (3, "Bonus Proficiencies", "Three more skills of your choice."),
                (3, "Cutting Words", "Once a round, a Bardic Inspiration die comes off a foe's "
                 "roll. It can turn a hit into a miss, or blunt the damage."),
                (6, "Magical Discoveries", "Two spells from the cleric, druid or wizard lists, "
                 "always ready."),
                (14, "Peerless Skill", "When you fail a check or miss with a blow, an Inspiration "
                 "die is added. It's only spent if that's enough."),
            ),
        ),
        "valor": Path(
            "College of Valor",
            "A bard who sings from the front line.",
            (
                (3, "Combat Inspiration", "Whoever holds your Inspiration die can also use it to "
                 "turn aside a blow that only just lands."),
                (3, "Martial Training", "Trained with every weapon, medium armour and shields."),
                (6, "Extra Attack", "Strike twice when you attack, and a cantrip takes the place "
                 "of only one blow."),
                (14, "Battle Magic", "After you cast a spell as your action, you strike once as a "
                 "bonus action."),
            ),
        ),
        "dance": Path(
            "College of Dance",
            "Never standing still, never where the blow falls.",
            (
                (3, "Dazzling Footwork", "Without armour or a shield your AC is 10 + your "
                 "Dexterity and Charisma bonuses, and you have advantage on Performance."),
                (3, "Agile Strikes", "When you give out Bardic Inspiration you also strike a foe "
                 "up close, for your Inspiration die + your Dexterity bonus."),
                (6, "Inspiring Movement", "For an Inspiration die, dance to the other lane with "
                 "no parting swing. It costs no action."),
                (6, "Tandem Footwork", "As a fight begins, an Inspiration die is added to the "
                 "whole party's initiative."),
                (14, "Leading Evasion", "You and friends in your lane take nothing from a blast "
                 "you dodge, and half from one you don't."),
            ),
        ),
        "glamour": Path(
            "College of Glamour",
            "The Feywild's own charm: nobody can look away.",
            (
                (3, "Beguiling Magic", "Mirror Image is always ready. Once a day, after you cast "
                 "an enchantment or illusion with a slot, a foe makes a Wisdom save or is "
                 "frightened of what it sees."),
                (3, "Mantle of Inspiration", "As a bonus action, spend an Inspiration die: as "
                 "many friends as your Charisma bonus gain twice its roll in temporary HP."),
                (6, "Mantle of Majesty", "Once a day, for a whole fight, command a foe each turn "
                 "as a bonus action, without a slot."),
                (14, "Unbreakable Majesty", "As a bonus action, for the fight: the first foe to "
                 "hit you each turn makes a Charisma save or misses. It comes back on a short "
                 "rest."),
            ),
        ),
    },
    "Cleric": {
        "life": Path(
            "Life Domain",
            "Nobody falls while you stand.",
            (
                (3, "Disciple of Life", "Your healing spells restore 2 more HP, plus 1 for each "
                 "level of the slot."),
                (3, "Preserve Life", "Channel Divinity: share out five times your level in HP "
                 "among friends at half HP or less, up to half their HP."),
                (6, "Blessed Healer", "When you heal a friend with a slot, you regain 2 HP + the "
                 "slot's level."),
                (17, "Supreme Healing", "Your healing dice always show their highest."),
            ),
        ),
        "war": Path(
            "War Domain",
            "Faith with a steel edge.",
            (
                (3, "Guided Strike", "Channel Divinity: when you or a friend misses with an "
                 "attack, +10 to the roll. It happens by itself when it turns a miss into a "
                 "hit."),
                (3, "War Priest", "Strike with your weapon as a bonus action, as many times as "
                 "your Wisdom bonus. A short rest brings it back."),
                (6, "War God's Blessing", "Channel Divinity: cast Spiritual Weapon or Shield of "
                 "Faith without a slot, and without having to concentrate."),
                (17, "Avatar of Battle", "Half damage from weapons, claws and fangs."),
            ),
        ),
        "light": Path(
            "Light Domain",
            "The dawn, and everything that burns.",
            (
                (3, "Radiance of the Dawn", "Channel Divinity: every foe makes a Constitution "
                 "save or takes 2d10 + your level radiant damage; half on a success."),
                (3, "Warding Flare", "Once a round, a flash of light gives an attack against you "
                 "disadvantage. As many times a day as your Wisdom bonus."),
                (6, "Improved Warding Flare", "It protects friends too, gives them 2d6 + your "
                 "Wisdom bonus temporary HP, and comes back on a short rest."),
                (17, "Corona of Light", "Shine for the fight: foes have disadvantage on saves "
                 "against your fire and radiant magic."),
            ),
        ),
        "trickery": Path(
            "Trickery Domain",
            "Where the real you is, nobody can say.",
            (
                (3, "Blessing of the Trickster", "Advantage on Stealth."),
                (3, "Invoke Duplicity", "Channel Divinity, as a bonus action: a perfect double "
                 "fights beside you, and you have advantage against foes in the front line for "
                 "the fight."),
                (6, "Trickster's Transposition", "As a bonus action, swap places with your "
                 "double: step to the other lane with no parting swing."),
                (17, "Improved Duplicity", "Your friends have that advantage too."),
            ),
        ),
    },
    "Druid": {
        "moon": Path(
            "Circle of the Moon",
            "The fiercest beasts are the ones you become.",
            (
                (3, "Circle Forms", "Stronger beasts, up to a mammoth. They give you three times "
                 "your level in temporary HP and an AC of at least 13 + your Wisdom bonus, and "
                 "you can cast your circle's spells in beast form."),
                (6, "Improved Circle Forms", "Your blows in beast form are radiant, and you add "
                 "your Wisdom bonus to Constitution saves."),
                (10, "Moonlight Step", "As a bonus action, step to the other lane in a flash of "
                 "moonlight, with advantage on your next attack. As many times a day as your "
                 "Wisdom bonus."),
                (14, "Lunar Form", "Once a turn, a blow in beast form deals 2d10 radiant more."),
            ),
        ),
        "land": Path(
            "Circle of the Land",
            "The oldest magic, drawn from the ground you walk.",
            (
                (3, "Circle Spells", "Spells from a land you choose are always ready: arid, "
                 "polar, temperate or tropical. Change it between fights."),
                (3, "Land's Aid", "For a use of Wild Shape: two foes take 2d6 necrotic (3d6 from "
                 "level 10, 4d6 from 14), half on a Constitution save, and a friend heals as "
                 "much."),
                (6, "Natural Recovery", "Once a day a short rest gives back spell slots, up to "
                 "half your level."),
                (10, "Nature's Ward", "You can't be poisoned, and you resist what your land is "
                 "known for: fire, cold, lightning or poison."),
                (14, "Nature's Sanctuary", "For a use of Wild Shape, spectral trees shelter the "
                 "party: +2 AC for the fight."),
            ),
        ),
        "sea": Path(
            "Circle of the Sea",
            "The tide comes in wherever you stand.",
            (
                (3, "Wrath of the Sea", "For a use of Wild Shape, as a bonus action: spray and "
                 "wind surround you for the fight. Then and on each later turn, a foe in the "
                 "front line makes a Constitution save or takes a d6 of cold for each point of "
                 "your Wisdom bonus and is thrown to the back lane."),
                (6, "Aquatic Affinity", "The waves reach the back lane too."),
                (10, "Stormborn", "While they surround you, you resist cold, lightning and "
                 "thunder, and no foe gets a parting swing at you."),
                (14, "Oceanic Gift", "Each wave takes a second foe."),
            ),
        ),
        "stars": Path(
            "Circle of the Stars",
            "The constellations burn in your skin.",
            (
                (3, "Star Map", "Guiding Bolt is always ready, and free as many times a day as "
                 "your Wisdom bonus."),
                (3, "Starry Form", "For a use of Wild Shape, for the fight. Archer: a bolt of 1d8 "
                 "+ your Wisdom bonus radiant now and as a bonus action each turn. Chalice: "
                 "healing with a slot heals someone else for as much. Dragon: your hold on "
                 "spells hardly ever breaks."),
                (6, "Cosmic Omen", "Each day the stars say weal or woe. As many times a day as "
                 "your Wisdom bonus, a d6 lifts a friend's near miss, or drags down a foe's hit."),
                (10, "Twinkling Constellations", "Archer and Chalice use 2d8, and you can change "
                 "form each turn."),
                (14, "Full of Stars", "In starry form, half damage from weapons, claws and "
                 "fangs."),
            ),
        ),
    },
    "Fighter": {
        "champion": Path(
            "Champion",
            "Simple and deadly: more critical hits, and a body that won't quit.",
            (
                (3, "Improved Critical", "Your weapon attacks crit on a 19 or 20."),
                (3, "Remarkable Athlete", "Advantage on initiative and on Athletics checks."),
                (7, "Additional Fighting Style", "Choose a second fighting style."),
                (10, "Heroic Warrior", "You have Heroic Inspiration at the start of each of your "
                 "turns in a fight."),
                (15, "Superior Critical", "You crit on an 18, 19 or 20."),
                (18, "Survivor", "Advantage on death saves, and an 18 or 19 counts as a 20. While "
                 "you're below half HP you regain 5 + your Constitution bonus each turn."),
            ),
        ),
        "battle_master": Path(
            "Battle Master",
            "A thinking fighter: superiority dice spent on trips, feints, parries and ripostes.",
            (
                (3, "Combat Superiority", "Four superiority dice (d8) that come back on a short "
                 "rest, and three maneuvers of your choice to spend them on."),
                (3, "Student of War", "One more skill from the fighter's list."),
                (7, "Know Your Enemy", "As a bonus action, learn all there is to know of a foe. "
                 "Once a day; after that it costs a die. A fifth die and two more maneuvers."),
                (10, "Improved Combat Superiority", "Your superiority dice are d10s. Two more "
                 "maneuvers."),
                (15, "Relentless", "Once a turn, when your dice are spent, a maneuver uses a d8 "
                 "for free. A sixth die and two more maneuvers."),
                (18, "Ultimate Combat Superiority", "Your superiority dice are d12s."),
            ),
        ),
        "eldritch_knight": Path(
            "Eldritch Knight",
            "Steel and sorcery: wizard spells, cast with Intelligence, beside your blade.",
            (
                (3, "Spellcasting", "Two wizard cantrips and three prepared spells, with slots "
                 "that grow as you level."),
                (7, "War Magic", "When you cast a cantrip as your action, you still make the rest "
                 "of your attacks."),
                (10, "Eldritch Strike", "A foe you hit has disadvantage on its next save against "
                 "your spells."),
                (15, "Arcane Charge", "After Action Surge you can step to the other lane for "
                 "free, with no parting swing."),
                (18, "Improved War Magic", "Level 1 and 2 spells leave you your other attacks "
                 "too."),
            ),
        ),
        "psi_warrior": Path(
            "Psi Warrior",
            "Mind over matter: psionic dice to shield friends and strike with force.",
            (
                (3, "Psionic Power", "A pool of psionic dice (four d6 at first). One comes back "
                 "on a short rest, all on a long one."),
                (3, "Protective Field", "Once a round a die + your Intelligence bonus comes off "
                 "a blow against you or a friend."),
                (3, "Psionic Strike", "Once a turn a hit deals a die + your Intelligence bonus "
                 "more, as force."),
                (7, "Telekinetic Thrust", "Psionic Strike throws the foe down unless it makes a "
                 "Strength save."),
                (10, "Guarded Mind", "You resist psychic damage, and spend a die to throw off "
                 "fear as your turn begins."),
                (15, "Bulwark of Force", "As a bonus action, +2 AC for the party for the fight. "
                 "Once a day; after that it costs a die."),
                (18, "Telekinetic Master", "As a bonus action, seize a foe with your mind: a "
                 "Strength save or it's held fast. Once a day; after that it costs a die."),
            ),
        ),
    },
    "Monk": {
        "open_hand": Path(
            "Warrior of the Open Hand",
            "The master of bare hands: foes fall, and wounds close.",
            (
                (3, "Open Hand Technique", "When Flurry of Blows hits, the foe makes a Dexterity "
                 "save or falls prone, and either way it can't take a parting swing."),
                (6, "Wholeness of Body", "As a bonus action, heal your martial arts die + your "
                 "Wisdom bonus. As many times a day as your Wisdom bonus."),
                (11, "Fleet Step", "After another bonus action you can still use Step of the "
                 "Wind."),
                (17, "Quivering Palm", "For 4 Focus, end the vibrations your fists set in a foe: "
                 "10d12 force, half on a Constitution save."),
            ),
        ),
        "shadow": Path(
            "Warrior of Shadow",
            "Darkness is a cloak, a road and a weapon.",
            (
                (3, "Shadow Arts", "You see in the dark. For 1 Focus, wrap yourself in magical "
                 "darkness: foes can't see you, and you see them well."),
                (6, "Shadow Step", "In the dark, step from one shadow to another as a bonus "
                 "action: change lanes unseen, and your next attack has advantage."),
                (11, "Improved Shadow Step", "For 1 Focus you can Shadow Step anywhere, and "
                 "strike once as you arrive."),
                (17, "Cloak of Shadows", "For 3 Focus you're invisible for the rest of the "
                 "fight."),
            ),
        ),
        "mercy": Path(
            "Warrior of Mercy",
            "Hands that heal, and hands that harm.",
            (
                (3, "Hand of Harm", "Once a turn, when your fists hit, 1 Focus deals your martial "
                 "arts die + your Wisdom bonus more, as necrotic."),
                (3, "Hand of Healing", "For 1 Focus, heal a friend your martial arts die + your "
                 "Wisdom bonus. It takes the place of a Flurry of Blows."),
                (6, "Physician's Touch", "Hand of Harm also poisons, and Hand of Healing ends "
                 "blindness, paralysis, poison or stunning."),
                (11, "Flurry of Healing and Harm", "Both are free as many times a day as your "
                 "Wisdom bonus."),
                (17, "Hand of Ultimate Mercy", "Once a day, for 5 Focus, a friend at 0 HP is "
                 "back up with 4d10 + your Wisdom bonus."),
            ),
        ),
        "elements": Path(
            "Warrior of the Elements",
            "Fists of flame, wind and stone that reach across the field.",
            (
                (3, "Elemental Attunement", "For 1 Focus, at the start of your turn: for the "
                 "fight your fists reach the back lane and strike with whichever element suits "
                 "the foe worst."),
                (6, "Elemental Burst", "For 2 Focus, a blast of three martial arts dice; a "
                 "Dexterity save halves it."),
                (11, "Stride of the Elements", "While attuned you fly: no foe gets a parting "
                 "swing at you."),
                (17, "Elemental Epitome", "While attuned you resist the elements, and your first "
                 "hit each turn deals another martial arts die."),
            ),
        ),
    },
    "Paladin": {
        "devotion": Path(
            "Oath of Devotion",
            "The knight in shining armour: a weapon that glows with your will.",
            (
                (3, "Sacred Weapon", "Channel Divinity: for the fight, add your Charisma bonus to "
                 "your attack rolls."),
                (7, "Aura of Devotion", "You and your friends can't be charmed."),
                (15, "Smite of Protection", "After a Divine Smite the party has +2 AC until your "
                 "next turn."),
                (20, "Holy Nimbus", "Once a day, as a bonus action, shine: foes in the front line "
                 "take radiant damage each turn."),
            ),
        ),
        "vengeance": Path(
            "Oath of Vengeance",
            "One foe at a time, and no mercy.",
            (
                (3, "Vow of Enmity", "Channel Divinity: advantage on attacks against one foe for "
                 "the fight. When it falls, the vow passes to another."),
                (7, "Relentless Avenger", "When foes break and run, your parting swing can stop "
                 "one in its tracks."),
                (15, "Soul of Vengeance", "Once a round, when the foe you've sworn against "
                 "attacks, you strike it."),
                (20, "Avenging Angel", "Once a day, as a bonus action, grow wings: foes in the "
                 "front line make a Wisdom save or are frightened, and you have advantage on "
                 "attacks against the frightened."),
            ),
        ),
        "ancients": Path(
            "Oath of the Ancients",
            "Champion of life and light, older than any temple.",
            (
                (3, "Nature's Wrath", "Channel Divinity: spectral vines hold the foes in the "
                 "front line unless they make a Strength save."),
                (7, "Aura of Warding", "You and your friends resist necrotic, psychic and radiant "
                 "damage."),
                (15, "Undying Sentinel", "Once a day, a felling blow leaves you with HP equal to "
                 "three times your level instead."),
                (20, "Elder Champion", "Once a day, as a bonus action: regain 10 HP each turn, "
                 "and foes have disadvantage on saves against your spells."),
            ),
        ),
        "glory": Path(
            "Oath of Glory",
            "Born for the songs: your smites lift the whole party.",
            (
                (3, "Inspiring Smite", "Channel Divinity, as your Divine Smite lands: 2d8 + your "
                 "level temporary HP, shared out among you."),
                (3, "Peerless Athlete", "Advantage on Athletics and Acrobatics checks."),
                (7, "Aura of Alacrity", "You walk 10 feet faster, and friends beside you keep "
                 "up."),
                (15, "Glorious Defense", "Once a round, add your Charisma bonus to a friend's AC "
                 "or yours against a hit. If it misses, you strike back. As many times a day as "
                 "your Charisma bonus."),
                (20, "Living Legend", "Once a day, as a bonus action: for the fight, once a turn "
                 "a weapon miss hits after all."),
            ),
        ),
    },
    "Ranger": {
        "hunter": Path(
            "Hunter",
            "The right tool for every prey.",
            (
                (3, "Hunter's Lore", "You know all there is to know of a foe under your Hunter's "
                 "Mark."),
                (3, "Hunter's Prey", "Colossus Slayer: once a turn 1d8 more to a foe that's "
                 "already hurt. Or Horde Breaker: once a turn a second swing, at another foe."),
                (7, "Defensive Tactics", "Escape the Horde: parting swings at you have "
                 "disadvantage. Or Multiattack Defense: a foe that hits you has disadvantage on "
                 "its other attacks that turn."),
                (11, "Superior Hunter's Prey", "Once a turn your Hunter's Mark also hurts a "
                 "second foe."),
                (15, "Superior Hunter's Defense", "Once a round you halve a blow that lands."),
            ),
        ),
        "gloom_stalker": Path(
            "Gloom Stalker",
            "First out of the dark, and gone again.",
            (
                (3, "Dread Ambusher", "Add your Wisdom bonus to initiative. Once a turn a weapon "
                 "hit deals 2d6 psychic more, as many times a day as your Wisdom bonus."),
                (3, "Umbral Sight", "You see in the dark, and in the dark foes can't see you."),
                (7, "Iron Mind", "Trained in Wisdom saves."),
                (11, "Stalker's Flurry", "Dread Ambusher deals 2d8, and brings a swing at another "
                 "foe, or fear if there is none."),
                (15, "Shadowy Dodge", "Once a round an attack on you has disadvantage."),
            ),
        ),
        "beast_master": Path(
            "Beast Master",
            "You don't hunt alone.",
            (
                (3, "Primal Companion", "A beast fights at your side, and its HP, AC and attacks "
                 "grow with you. Command it to strike as a bonus action; otherwise it dodges. If it "
                 "falls, a long rest brings it back, or a short rest and a spell slot."),
                (7, "Exceptional Training", "Your beast's strikes are pure force, which hardly "
                 "anything resists."),
                (11, "Bestial Fury", "Your beast strikes twice, and Hunter's Mark hurts for it "
                 "too."),
                (15, "Share Spells", "A spell you cast on yourself works on your beast as well."),
            ),
        ),
        "fey_wanderer": Path(
            "Fey Wanderer",
            "Touched by the Feywild: charming, eerie and hard to fool.",
            (
                (3, "Dreadful Strikes", "Once a turn your weapon deals 1d4 psychic more (1d6 from "
                 "level 11)."),
                (3, "Otherworldly Glamour", "Add your Wisdom bonus to Charisma checks. One more "
                 "skill: Deception, Performance or Persuasion."),
                (7, "Beguiling Twist", "Advantage on saves against charm and fear, and a foe that "
                 "fails to frighten you may be frightened itself."),
                (11, "Fey Reinforcements", "Once a day a fey spirit joins a fight at your call."),
                (15, "Misty Wanderer", "Misty Step without a slot, as many times a day as your "
                 "Wisdom bonus."),
            ),
        ),
    },
    "Rogue": {
        "assassin": Path(
            "Assassin",
            "Strike first, and make it count.",
            (
                (3, "Assassinate", "Advantage on initiative, and on attacks against foes that "
                 "haven't acted yet. A Sneak Attack on one of those deals your level more."),
                (3, "Assassin's Tools", "Trained with a disguise kit and a poisoner's kit, and "
                 "you carry both."),
                (9, "Infiltration Expertise", "Advantage on checks to pass yourself off as "
                 "someone else."),
                (13, "Envenom Weapons", "Cunning Strike: Poison deals 2d6 poison more, and "
                 "nothing resists it."),
                (17, "Death Strike", "A foe you Sneak Attack before it has acted makes a "
                 "Constitution save or takes double damage."),
            ),
        ),
        "thief": Path(
            "Thief",
            "The quickest hands in any city.",
            (
                (3, "Fast Hands", "Throwing a flask or using a wand, staff or rod is a bonus "
                 "action for you."),
                (3, "Second-Story Work", "Advantage on checks to climb and jump."),
                (9, "Supreme Sneak", "Cunning Strike: Stealth. For 1d6 of your Sneak Attack, an "
                 "attack from hiding doesn't give you away."),
                (13, "Use Magic Device", "Attune to four items, read any scroll, and one time in "
                 "six a wand's charges aren't spent."),
                (17, "Thief's Reflexes", "You take two turns in the first round of a fight."),
            ),
        ),
        "arcane_trickster": Path(
            "Arcane Trickster",
            "A thief with a spellbook: tricks, charms and an unseen hand.",
            (
                (3, "Spellcasting", "Two wizard cantrips and three prepared spells, cast with "
                 "Intelligence, with slots that grow as you level."),
                (3, "Mage Hand Legerdemain", "An unseen hand picks pockets and locks from across "
                 "the room, in the story."),
                (9, "Magical Ambush", "Foes have disadvantage on saves against a spell you cast "
                 "from hiding."),
                (13, "Versatile Trickster", "Cunning Strike: Trip can bring down a second foe."),
                (17, "Spell Thief", "Once a day, a foe that casts at your party makes an "
                 "Intelligence save or its spell comes to nothing."),
            ),
        ),
        "soulknife": Path(
            "Soulknife",
            "Blades of thought that leave no mark.",
            (
                (3, "Psionic Power", "A pool of psionic dice (four d6 at first). One comes back "
                 "on a short rest, all on a long one."),
                (3, "Psychic Blades", "A blade of psychic force is always in reach: 1d6 up close "
                 "or thrown, and a second one (1d4) as a bonus action. Choose it as your weapon "
                 "on the Party sheet."),
                (3, "Psi-Bolstered Knack", "When you fail a check with a trained skill, a psionic "
                 "die is added. It's only spent if that makes it a success."),
                (9, "Soul Blades", "When a blade misses, a psionic die is added to the roll, and "
                 "only spent if it hits. Or spend one to step to the other lane."),
                (13, "Psychic Veil", "Turn invisible. Once a day; after that it costs a die."),
                (17, "Rend Mind", "A foe your blades Sneak Attack makes a Wisdom save or is "
                 "stunned. Once a day; after that it costs three dice."),
            ),
        ),
    },
    "Sorcerer": {
        "draconic": Path(
            "Draconic Sorcery",
            "A dragon's blood, and in time its wings.",
            (
                (3, "Draconic Resilience", "One more HP for each level, and without armour your "
                 "AC is 10 + your Dexterity and Charisma bonuses."),
                (6, "Elemental Affinity", "Choose an element: you resist it, and spells of that "
                 "kind add your Charisma bonus to their damage."),
                (14, "Dragon Wings", "As a bonus action, fly for the fight: no parting swings, "
                 "and you change lanes for free. Once a day; after that it costs 3 sorcery "
                 "points."),
                (18, "Dragon Companion", "Once a day a dragon spirit joins a fight at your "
                 "call."),
            ),
        ),
        "wild_magic": Path(
            "Wild Magic Sorcery",
            "Even you don't know what comes next.",
            (
                (3, "Wild Magic Surge", "After a spell cast with a slot you roll a d20, and on a "
                 "20 the magic runs wild."),
                (3, "Tides of Chaos", "Take advantage on your next attack. The next spell you cast "
                 "with a slot then surges for certain, and the tides come back."),
                (6, "Bend Luck", "Once a round, a sorcery point: 1d4 off a foe's hit that only "
                 "just lands, or onto your own near miss."),
                (14, "Controlled Chaos", "Roll twice for each surge and keep the better."),
                (18, "Tamed Surge", "Once a day, as a bonus action, call the surge that helps "
                 "most."),
            ),
        ),
        "aberrant": Path(
            "Aberrant Sorcery",
            "Something looked at you from very far away, and left a gift.",
            (
                (3, "Psionic Spells", "A list of mind-bending spells, always ready."),
                (3, "Telepathic Speech", "Speak into the mind of anyone nearby, in the story."),
                (6, "Psionic Sorcery", "When you're out of slots, cast those spells for sorcery "
                 "points: as many as the spell's level."),
                (6, "Psychic Defenses", "You resist psychic damage, with advantage on saves "
                 "against charm and fear."),
                (14, "Revelation in Flesh", "For a sorcery point, as a bonus action, change your "
                 "body for the fight: no parting swings, and you change lanes for free."),
                (18, "Warping Implosion", "Space folds: foes in the front line take 3d10 force, "
                 "half on a Strength save, and you're in the back lane. Once a day; after that "
                 "it costs 5 sorcery points."),
            ),
        ),
        "clockwork": Path(
            "Clockwork Sorcery",
            "Order from a plane of gears: the dice behave when you're near.",
            (
                (3, "Clockwork Spells", "A list of warding spells, always ready."),
                (3, "Restore Balance", "Once a round, a foe's attack with advantage loses it. As "
                 "many times a day as your Charisma bonus."),
                (6, "Bastion of Law", "Spend up to 5 sorcery points: a friend gets a ward of as "
                 "many d8s that soaks up damage."),
                (14, "Trance of Order", "As a bonus action, for the fight: nobody has advantage "
                 "against you, and your spell attacks never roll under 10. Once a day; after "
                 "that it costs 5 sorcery points."),
                (18, "Clockwork Cavalcade", "Spirits of order share out 100 HP among the party "
                 "and end poison, fear and paralysis. Once a day; after that it costs 7 sorcery "
                 "points."),
            ),
        ),
    },
    "Warlock": {
        "fiend": Path(
            "Fiend Patron",
            "Power has a price. Someone else pays it.",
            (
                (3, "Dark One's Blessing", "When you drop a foe, you gain temporary HP equal to "
                 "your Charisma bonus plus your level."),
                (6, "Dark One's Own Luck", "When you fail a check or a save against a blast, 1d10 "
                 "is added. As many times a day as your Charisma bonus."),
                (10, "Fiendish Resilience", "Choose a kind of damage to resist. Change it between "
                 "fights."),
                (14, "Hurl Through Hell", "Once a day, your next hit sends the foe through the "
                 "lower planes: a Charisma save or 8d10 psychic, and it loses its turn."),
            ),
        ),
        "archfey": Path(
            "Archfey Patron",
            "Step sideways, and leave them wondering.",
            (
                (3, "Steps of the Fey", "Misty Step without a slot, as many times a day as your "
                 "Charisma bonus. Refreshing: 1d10 temporary HP. Taunting: foes in the front "
                 "line make a Wisdom save or have disadvantage against anyone but you until "
                 "your next turn."),
                (6, "Misty Escape", "Two more Steps: Disappearing (nobody sees you) and Dreadful "
                 "(2d10 psychic). And when a blow brings you to half HP or less, you vanish to "
                 "the back lane by yourself, for one of your Steps."),
                (10, "Beguiling Defenses", "You can't be charmed. Once a day you halve a heavy "
                 "blow, and the attacker makes a Wisdom save or takes as much psychic damage."),
                (14, "Bewitching Magic", "After an enchantment or illusion cast with a slot, you "
                 "slip out of the front line."),
            ),
        ),
        "celestial": Path(
            "Celestial Patron",
            "A light that heals, and burns.",
            (
                (3, "Healing Light", "A pool of d6s, one more than your level. As a bonus action, "
                 "heal a friend with up to your Charisma bonus of them."),
                (3, "Celestial Spells", "Healing and holy light, always ready."),
                (6, "Radiant Soul", "You resist radiant damage, and your fire and radiant spells "
                 "add your Charisma bonus to their damage."),
                (10, "Celestial Resilience", "Each rest gives you temporary HP equal to your level "
                 "+ your Charisma bonus, and friends half your level + your Charisma bonus."),
                (14, "Searing Vengeance", "Once a day, when you or a friend would lie dying, light "
                 "bursts out: they're up with half their HP, and foes take 2d8 + your Charisma "
                 "bonus radiant and are blinded."),
            ),
        ),
        "great_old_one": Path(
            "Great Old One Patron",
            "It doesn't know you exist. You know it does.",
            (
                (3, "Awakened Mind", "Speak mind to mind with someone nearby, in the story."),
                (3, "Psychic Spells", "Your spells turn to psychic damage against a foe that "
                 "shrugs off their usual kind."),
                (6, "Clairvoyant Combatant", "As a bonus action, reach into a foe's mind: a Wisdom "
                 "save, or for the fight it has disadvantage against you and you have advantage "
                 "against it. It comes back on a short rest."),
                (10, "Eldritch Hex", "Hex is always ready, and a hexed foe has disadvantage on "
                 "saves against you."),
                (10, "Thought Shield", "You resist psychic damage."),
                (14, "Create Thrall", "Once a day an aberrant spirit fights at your side."),
            ),
        ),
    },
    "Wizard": {
        "evocation": Path(
            "Evoker",
            "The biggest fire in the room.",
            (
                (3, "Evocation Savant", "Two more evocation spells in your book for nothing, and one more with "
                 "each new level of slots."),
                (3, "Potent Cantrip", "Your cantrips do half damage even on a miss or a made "
                 "save."),
                (6, "Sculpt Spells", "Your blasts bend around your friends, in the story as in a "
                 "fight."),
                (10, "Empowered Evocation", "Evocation spells add your Intelligence bonus to their "
                 "damage."),
                (14, "Overchannel", "Your next damage spell from a slot of level 5 or lower does "
                 "the most it can. Free once a day; after that it burns you."),
            ),
        ),
        "abjuration": Path(
            "Abjurer",
            "Nothing gets through.",
            (
                (3, "Abjuration Savant", "Two more abjuration spells in your book for nothing, and one more with "
                 "each new level of slots."),
                (3, "Arcane Ward", "A ward with twice your level + your Intelligence bonus in HP "
                 "takes damage for you. A long rest restores it, and each abjuration you cast "
                 "with a slot mends it by twice the slot's level."),
                (6, "Projected Ward", "Once a round it takes a blow for a friend."),
                (10, "Spell Breaker", "Counterspell is always ready."),
                (14, "Spell Resistance", "Advantage on saves against spells, and half damage from "
                 "them."),
            ),
        ),
        "divination": Path(
            "Diviner",
            "You saw this coming.",
            (
                (3, "Divination Savant", "Two more divination spells in your book for nothing, and one more with "
                 "each new level of slots."),
                (3, "Portent", "Each long rest, two d20s show you the future. Use one in place of "
                 "your own roll in the dice window, or let one decide a foe's next save."),
                (6, "Expert Divination", "Casting Mind Spike gives back a slot one level lower."),
                (10, "The Third Eye", "You see in the dark, and nothing invisible hides from "
                 "you."),
                (14, "Greater Portent", "Three d20s instead of two."),
            ),
        ),
        "illusion": Path(
            "Illusionist",
            "Real enough to hurt.",
            (
                (3, "Illusion Savant", "Two more illusion spells in your book for nothing, and one more with "
                 "each new level of slots."),
                (3, "Improved Illusions", "Your illusions have sound and sight, and reach further, "
                 "in the story."),
                (6, "Phantasmal Creatures", "Once a day a phantom beast fights at your side."),
                (10, "Illusory Self", "A blow that should have hit passes through a copy of you. "
                 "It comes back on a short rest."),
                (14, "Illusory Reality", "Make one part of an illusion real for a minute: a "
                 "bridge, a wall, a door. In a fight, that's a wall: +2 AC for the party."),
            ),
        ),
    },
}  # fmt: skip


def path_of(key: str | None) -> Path | None:
    for paths in PATHS.values():
        if key in paths:
            return paths[key]
    return None


def features_at(key: str | None, level: int) -> list[tuple[int, str, str]]:
    path = path_of(key)
    return [feature for feature in path.features if feature[0] <= level] if path else []


def gained(key: str | None, old_level: int, new_level: int) -> list[str]:
    """The names of what a path brings between two levels."""
    path = path_of(key)
    if path is None:
        return []
    return [name for at, name, _text in path.features if old_level < at <= new_level]
