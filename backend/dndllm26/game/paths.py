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
            "Cutting Words: once a round, the first enemy hit on your party is cut by 1d8 (spends "
            "a Bardic Inspiration).",
        ),
        "valor": Path("College of Valor", "Trained for battle: +2 AC in fights."),
    },
    "Cleric": {
        "life": Path(
            "Life Domain",
            "Disciple of Life: your healing spells restore 2 more HP, plus 1 for each level of "
            "the slot.",
        ),
        "war": Path(
            "War Domain",
            "War Priest: your weapon hits and Sacred Flame deal 1d6 more damage.",
        ),
    },
    "Druid": {
        "moon": Path(
            "Circle of the Moon",
            "Combat Wild Shape: your beast forms have half as many HP again.",
        ),
        "land": Path(
            "Circle of the Land",
            "Natural Recovery: once between long rests, a short rest gives back spell slots (up "
            "to half your level).",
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
            "Draconic Resilience: +1 max HP per level and +2 AC in fights.",
        ),
        "wild_magic": Path(
            "Wild Magic Sorcery",
            "Tides of Chaos: your first attack in each fight has advantage.",
        ),
    },
    "Warlock": {
        "fiend": Path(
            "Fiend Patron",
            "Dark One's Blessing: when you drop a foe, you gain temporary HP equal to your "
            "Charisma bonus plus your level.",
        ),
        "archfey": Path(
            "Archfey Patron",
            "Fey Presence: once per short rest, beguile every foe so their blows land softer.",
        ),
    },
    "Wizard": {
        "evocation": Path(
            "Evoker",
            "Your damage spells (fire bolt, magic missile, fireball and the like) add your "
            "Intelligence bonus.",
        ),
        "abjuration": Path(
            "Abjurer",
            "Arcane Ward: each fight you start behind a ward that soaks your level + Intelligence "
            "bonus in damage.",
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
