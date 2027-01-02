import { useEffect, useId, useMemo, useState } from "react";
import { getJson } from "../lib/api";
import { lookUp, type Rule } from "../lib/lookUp";

const loadRules = () => getJson<Rule[]>("/rules");

const SECTIONS: { title: string; points: string[] }[] = [
  {
    title: "Taking a turn",
    points: [
      "Type what your hero does, or pick a suggested action and edit it. The GM describes what happens.",
      "New to all this? Type your question where your moves go: \"How do I heal?\", \"Can I turn into a bird?\". The game asks whether it's for the GM, and the answer comes with the rule itself. The story doesn't move.",
      "Any word you don't know can be looked up at the top of this guide. All of them together are at the bottom: The rules, word by word.",
      "Be specific: \"I ask the guard who passed through tonight\" works better than \"talk\".",
      "On a wide screen the Party and the Journal stay open beside the story; their buttons hide and show them. The square button at the top makes the game full-screen, and Esc or the same button brings it back."
    ]
  },
  {
    title: "Dice checks",
    points: [
      "When the outcome is uncertain and failing would matter, the GM asks for a check. Press Roll Dice, or choose \"I rolled my own dice\" and type in what your real dice show.",
      "You need to meet or beat the DC. The window says which number the die has to show and how likely that is. A natural 20 or 1 only decides attacks and death saves: a check goes by its total, as in the 2024 rules.",
      "Say what you try, not what you find. \"I search the chest\" gets an answer; \"I find a million gold in it\" gets a laugh.",
      "A failure still moves the story: expect a cost, a new danger or a price for what you learn.",
      "Jumping has numbers of its own: with a run-up you clear as many feet as your Strength score, and half that from a standstill. A gap within that needs no roll.",
      "Your hero speaks Common and two more languages (rogues, druids and rangers know others besides). Choose them on the Party sheet. What's said or written in a tongue you don't know stays a riddle, unless a friend, a scholar or a spell helps.",
    ]
  },
  {
    title: "Inspiration",
    points: [
      "The GM may award it for play that is true to your hero, clever, or brave at a real cost.",
      "Sneaking with companions is a group Stealth check: everyone rolls, and it works if at least half the party passes.",
      "Being poisoned or frightened means disadvantage on checks: two d20s, keep the lower. A companion's help cancels it out. Exhaustion comes in levels: each one takes 2 off every check, save and attack, and level 6 is death.",
      "Ask a companion for help by name (\"Mara helps me lift the gate\") and, if a roll is needed, you roll with advantage: two d20s, keep the higher.",
      "On a dice check, press Roll with Inspiration to roll two d20s and keep the higher. You hold one at a time."
    ]
  },
  {
    title: "Hit points and danger",
    points: [
      "Falls, traps, poison and fire hurt even outside fights; the game rolls the damage.",
      "Traps are the 2024 book's: poisoned darts, a needle in a lock, pits, a falling net, a rolling stone, a collapsing roof and a statue that breathes fire, harder as you gain levels. One locked chest in four has a needle: look for traps first (DC 15), then disarm it.",
      "Three contagions are about: Sewer Plague (sewers, and the bites of rats), Cackle Fever and Sight Rot. They show after a few days, and are fought off with Constitution saves. Three nights in bed give advantage. Lesser Restoration ends Sight Rot.",
      "Frozen and scorched lands have weather of their own. Hours outdoors in killing cold mean a Constitution save (DC 10) or a level of exhaustion; in scorching heat too, unless somebody carries water. Heavy rain and sandstorms give disadvantage on Perception.",
      "At 0 HP you fall unconscious. A conscious companion may stabilise you; otherwise death saves decide: three successes and you wake with 1 HP, three failures and your hero dies.",
      "A cleric of level 5 (or paladin of level 9) can cast Revivify on someone who has only just died, once the fight is over and before you make another move. It costs a 3rd-level slot and a diamond or 300 gp.",
      "A temple can do it for longer. Raise Dead costs 2,500 gp (2,000 for the casting, 500 for the diamond) within ten days, and Resurrection 21,000 gp after that. In a town, you can pay it for a fallen friend. If it's your own hero who died, their people carry the body in and sell what they must of the businesses to pay for it. Whoever comes back has 1 HP and −4 on every d20 roll, one less after each long rest.",
      "If your hero dies, the story goes on: choose another hero from your library to carry it."
    ]
  },
  {
    title: "Resting",
    points: [
      "A short rest spends hit dice to heal a little, lets poison, fear, charm and being knocked prone wear off, and gives back Second Wind, Action Surge, Flurry of Blows and a Warlock's pact slots.",
      "Go a whole day and night without a long rest and everyone makes a Constitution save (DC 10, 5 harder each day after) or gains a level of exhaustion. Each long rest takes one level away.",
      "A long rest heals fully, refills spell slots, clears conditions and wakes you the next morning. One a day: you can't sleep again until evening. In a safe place you can also take Downtime: days spent working, brewing healing potions, carousing, researching or just letting time go by, ending fully rested. Saying it works too: I work at the forge for a week, or: I find an inn and sleep. With companions along, one of them may open up by the campfire. They take turns.",
      "The Market button (beside Journal, and in the World panel) shows when you're somewhere that trades: a shop, a market, an inn, or with a peddler on the road. Go there in the story first. It sells at Player's Handbook prices to whichever hero you pick, and buys gear back at half price. Under \"Spells cast for you\" a temple heals you, ends poison or a curse of tiredness, or wards you, for the prices in the 2024 rules. You can also just say it: \"I pay the priest to cure the poison\".",
      "Buying works in your own words too: \"I buy a rope and two torches\" pays what's on the shelf. Name a lower price and it's haggling, a Persuasion check. Ask what somebody would give for your things, and nothing is sold until you say so.",
      "Gear does what the 2024 book says when you use it in a move: a costume, a magnifying glass, perfume or a climber's kit gives advantage, and a book on the subject or a map adds 5. In a fight you can throw a net or a flask of oil (the next fire burns for 5 more), spill ball bearings under the front line, or put basic poison on a blade. Packs are unpacked when you buy them, and stables sell horses, carts and boats.",
      "Each shop has its own goods: a smithy has weapons and armor, an apothecary has potions, and a market or general store has everything, with a few enchanted things on the Magic shelf that change every week. Gems and unusual goods are sold through the story: when somebody names a price for something in your pack, the offer waits under the scene. Sell takes it, Ask for more is a Persuasion check, once, and it's gone after a few moves or when you leave.",
      "Quests with something to find out have a real answer, and three clues to it. Ask people who could know, look in likely places, win a check. The Journal keeps the clues under the quest.",
      "Fortune, in the Journal, shows where you stand among the rich and who in town has a plan and needs money. Put in 10 gp or more; after some weeks a d20 decides. Safe ones bring a tenth, wild ones can bring four times your stake or nothing at all. When one fails at its worst, finding out why is a job. Boats of your own carry your own cargo, with nobody to share the profit.",
      "Businesses, in the Journal, are what you own: they pay every week for as long as you have them. Trouble stops the money until you send some or go there and look into it. When you pass somebody on the ladder of the rich, a letter comes; read it above your move, whenever you like. Any place you own can have a new name: press Rename.",
      "News and secrets sell, but not for a fortune: up to 25 gp a day for a beginner, and 500 gp for the greatest names. Whoever hires you pays when the job is done.",
      "Trade goods (salt, silk, saffron, gold bars) are for making money: markets and general stores sell them, prices differ from town to town and change every week, and they sell for what they're worth there, not for half. Each place only has, and wants, so much in a week. Word from the road tells what other markets you know are paying.",
      "Make things yourself in Downtime, by the 2024 rules: the material is half the shop price, a day's work makes 10 gp worth, and it takes the trade (smith, woodcarver, weaver, a herbalism kit...). Some backgrounds and classes bring one; a new trade takes about ten weeks of lessons at 25 gp a week. Casters who know Arcana or carry calligrapher's supplies can write scrolls of the spells they have ready. Friends with the same trade share the days, and big work carries on another time. Saying it works too: I spend the day carving arrows; I spend two weeks learning to brew.",
      "Shops are shut at night, but an inn always has a room: 5 sp per traveler makes that night's long rest safe and lets the party take Downtime there.",
      "Hurt but no time to rest? Patch up on the Party tab: drink a potion, or let a healer spend a spell slot or Lay on Hands.",
      "Outside an inn, town, temple or other safe place a long rest has a 1-in-6 chance of being interrupted. Whoever has the sharpest eyes keeps watch and may spot trouble in time."
    ]
  },
  {
    title: "Fights",
    points: [
      "Setting out on a journey (\"we set off along the road\", \"I ride to Phandalin\") makes the GM roll for wandering trouble: 18 or more on a d20 by day, 16 or more at night. One quiet journey in three has something else to show: a small meeting, a wonder or a riddle by the wayside.",
      "You see how hurt an enemy looks (Unhurt, Hurt, Bloodied, Near death), not its hit points.",
      "Some monsters have tricks: trolls regenerate unless burned, zombies are hard to put down, wights and specters drain life, shadows chill, specters take half from any weapon, wolves and kobolds fight in packs, goblins, kobolds, harpies and hill giants strike past your front line, ghouls paralyze, mimics stick, minotaurs charge, mages open with a fireball, priests heal their allies, vampire spawn heal when they bite, ettins can't be surprised, hell hounds breathe fire, spiders, wyverns and scorpions carry venom, gelatinous cubes engulf, a basilisk's gaze turns flesh to stone, and dragons breathe by color (fire, cold, lightning, poison or acid). The truly legendary (adult dragons, vampire lords, mummy lords, liches) can refuse three failed saves and strike again between turns. There are 329 creatures in all, every one that the 2024 rules give away, from the cat to the tarrasque, and trouble on the road comes from the land you are in: owlbears in the woods, chuuls on the coast, wraiths in old mines. Not all of it wants a fight. Three times in ten it would rather have something else, and some of it only wants to talk. Their numbers are the ones in the 2024 rules: some hits carry fire, frost or venom with no save, and in 2024 a magic sword gets no further than a plain one against a foe that resists steel. Foes faced in the Journal keeps notes on the ones you meet.",
      "Damage has a type. A foe immune to it takes nothing, a resistant one half, a vulnerable one double: fire does nothing to a fire elemental and ruins a mummy, and a mace shatters skeletons. Carry a second kind of weapon or spell.",
      "Venom, claws and gazes call for saving throws, which the game rolls and shows. Pick a fight with something far beyond you and it will be exactly as strong as the book says: you'll be warned, and running is allowed.",
      "Healer companions patch up anyone who drops below half health, while their spell slots last.",
      "Companions fight like their class. Barbarians rage, hurt fighters catch a Second Wind, clerics open with Bless, paladins smite big foes, and casters hit a crowd of three or more with their biggest area spell, once a fight, and spend one slot on their best single-target spell (Scorching Ray, Guiding Bolt and the like) against a big foe. Set a companion's Orders on their Party card to Hold their magic and they save their spell slots for later, healing only someone who falls.",
      "Tick \"Take them alive\" under the fight's buttons and your party's melee blows knock foes out instead of killing them. They wake within the hour, and can be questioned, tied up or handed in. Arrows and most spells still kill. Some wanted notices pay half as much again for somebody alive.",
      "Once half of the enemies are down, the rest test their nerve once. If it breaks, they flee (people may surrender instead) and the fight is won. Mindless undead never run.",
      "You can flee too: it takes a successful roll.",
      "Weather counts outdoors: in thick fog archers can't pick out your back line, and in a thunderstorm Call Lightning deals an extra d10. A strong wind gives disadvantage on arrows and throws, and heavy rain and wind put out torches (a lantern burns on).",
      "Poisons are for sale under the counter: at an apothecary to those who know people (rogues, criminals, the poisoner's kit), and on any black market. Coat a blade (a bonus action) or blow a powder in a face, or slip one into a cup in the story. With a poisoner's kit you can milk a dead wyvern or spider (Nature, DC 20).",
      "Underground, or outdoors at night, someone needs a torch or lantern. Without one, heroes without darkvision fight blind: disadvantage on their attacks, and foes who see in the dark have advantage on them.",
      "Under water, melee blows that don't stab have disadvantage, and so does every shot, unless you swim by nature or by magic. Fire does half. You can hold your breath for a minute or more, depending on your Constitution.",
      "Who you were born as counts, by the 2024 rules. Elves, tieflings, gnomes, dragonborn and goliaths also choose a lineage, a legacy, a dragon or a giant, which brings spells, a breath or a gift of its own. The first card on the Party sheet says what your folk can do and what's left of it today. In a fight, these show up as bonus actions, or under 'And also' when you attack; a few work by themselves (a goliath of stone shrugs off part of a heavy blow, a half-orc or an orc stays up on 1 HP once a day).",
      "Your background, not your ancestry, raises your abilities: +2 to one and +1 to another, or +1 to three. It also trains two skills and brings a feat. None fits? Choose \"Make your own\" and put one together: a name, three abilities, two skills, an origin feat and a tool.",
      "Sneak up first: if your last roll was a successful Stealth check and a fight breaks out right after, your foes are caught off guard: they roll initiative with disadvantage, and you start the fight unseen, with advantage on your first attack.",
      "From level 2 a Rogue can Hide (a Stealth roll against 15). While hidden, foes go for someone else and your next attack has advantage.",
      "On a keyboard, press 1 to 9 to pick a fight action (the number shows on each button).",
      "Your Weapon Attack uses your chosen weapon: its damage (a greataxe 1d12, a dagger 1d4) plus your Strength or Dexterity bonus. Carrying more than one? Pick with Fights with under Inventory on the Party tab, between fights. A versatile weapon (longsword, spear, quarterstaff...) does more damage in two hands, when you carry no shield. Bows use your Dexterity, finesse weapons like a dagger or rapier the better of Strength and Dexterity, other melee weapons Strength.",
      "Your AC comes from the armor you carry: light armor adds your Dexterity, medium up to +2, heavy none, and a shield adds 2, if your class is trained in it. With none, it's 10 + Dexterity (barbarians add Constitution, monks Wisdom). Heavy armor, and padded, scale or half plate, is noisy: disadvantage on Stealth.",
      "Between fights you can hand things to each other (a potion for the healer, coin for a friend) or leave junk behind, with Give or leave behind under Inventory.",
      "Fighters, barbarians, paladins, rangers and rogues (companions too) know their weapon's mastery. A longsword saps the foe (disadvantage on its next attack), a rapier sets up your next attack, a greataxe cleaves into a second foe, a greatsword grazes even on a miss, a bow stops foes running away, and more. Your Weapon Attack button says which one you have.",
      "Some moves are bonus actions (Rage, Cunning Action, Flurry of Blows, Healing Word, drinking a potion and more): use one first and you still get your main action that turn.",
      "Shove knocks a foe prone with an Athletics check, so everyone hits it more easily until it gets up. Huge foes can't be shoved.",
      "The battle map shows your party on the left and your foes on the right, back lanes at the edges. Click a token to target it. Rings show how hurt everyone is: exactly for your party, roughly for foes.",
      "From the back lane anyone can Hide (a Stealth check) to slip out of sight; your next attack comes from hiding, which gives a rogue a Sneak Attack opening.",
      "Study recalls what you know of a foe (Religion for the undead and fiends, History for people and giants, Nature for beasts, dragons, oozes and plants, Arcana for the rest): its toughness, armor, how hard it hits, its tricks, and which damage types it ignores or can't bear.",
      "With a companion beside you, Help distracts a foe so your companion's next attack on it has advantage.",
      "Try anything: write what you do in the line above the buttons. Sand in the eyes, a rope around the legs, a chandelier on somebody's head: the GM picks the check, the dice decide, and it can blind, trip, catch, scare or hurt a foe, keep it busy, or give you cover or an opening. It takes your action, and the same trick gets harder each time (+5).",
      "You can also talk your way out of a fight on that line. It's the Influence action: DC 15 or more, at disadvantage because they're hostile. A good offer (food for a beast, coin for a hired blade) or a fight that has turned your way makes up for that. They listen once, and some never do, like the walking dead.",
      "Against people (not beasts or monsters) you can Surrender: the fight ends and the party is taken captive, unhurt. Then it's up to you: talk, bargain, wait or escape.",
      "Once at least one of them has fallen, you can turn it around: Demand Surrender is an Intimidation check (easier once half their side is down, harder the more are still standing). Succeed and the rest give up; fail and they fight on. Once a fight.",
      "Disengage backs you out of the front line without the parting swing you'd take from just changing lane.",
      "Grapple grabs a foe with an Athletics check: it has to fight you and can't run, so if its side breaks it is taken captive. Use it on someone you want to question.",
      "Bows and crossbows belong in the back line: archers start there, and shooting from the front line with a foe in your face is at disadvantage.",
      "Stepping back from the front line to the back gives a foe in the front line a parting swing at you. A rogue's Cunning Action and Misty Step slip away without it.",
      "Carrying a healing potion? Drink it mid-fight for 2d4+2 HP (stronger ones give more). Other potions work too: giant strength, heroism, speed and the rest, each a bonus action.",
      "Acid, alchemist's fire and holy water are thrown at one foe, who makes a Dexterity save to jump clear. Alchemist's fire keeps burning. Holy water only hurts fiends and the undead.",
      "Win and you search the fallen. People carry coin and now and then a potion of healing; beasts and the mindless dead carry nothing. Foes who ran took their purses with them."
    ]
  },
  {
    title: "Magic items",
    points: [
      "Great foes and hoards hold magic that suits your level: every item in the 2024 rules, more than 250 of them, and enchantments for any weapon or armor. Hover an item to see what it does; its color shows how rare it is (green uncommon, blue rare, purple very rare, orange legendary).",
      "Some items work only once you're attuned to them, an hour's quiet with the item. You can be attuned to three at most. Any rest fills your free places by itself, and Magic items on the Party sheet lets you choose.",
      "Some answer only to certain heroes: a wand of fireballs needs a spellcaster, a holy avenger a paladin.",
      "Magic weapons, armor and shields count only while you use them: the weapon you fight with, the best armor you can wear.",
      "Wands and staffs cast from their own charges, with their own save DC. Some charges come back each long rest. Use the very last one and there's a small chance the wand crumbles.",
      "A potion's effect lasts until your next rest or until the time of day changes.",
      "What an item does in a fight is a button there: a horn to blow, a figurine to throw, a staff to break. What it casts in the story is on the Magic list with your spells, even if you're no caster, or just say so: \"I gaze into the crystal ball.\"",
      "Some things are used between fights, with a button under Magic items: draw from a mysterious deck, plant a bean, tear a patch off a robe, build a golem that serves you for good, or cast a spell into a ring for later.",
      "A few items are cursed. You only find out once you're attuned, and then nothing but Remove Curse (a caster's, or 300 gp at a temple) sets you free.",
      "Magic arrows and bolts fit themselves to your bow. One that hits has spent its magic; one that misses you pick up again.",
      "Everyday magic (a bag of holding, an immovable rod) works in the story: tell the GM how you use it."
    ]
  },
  {
    title: "Spells",
    points: [
      "Outside a fight, the Magic button (beside Journal) lists the spells your party can cast there: Knock, Detect Magic, Speak with Animals, Fly and well over a hundred more. Some happen at once, like Aid or Goodberry. The rest go into your next move, for you to say what they're for. Typing \"I cast Knock on the gate\" works too.",
      "The GM is told exactly what each spell does, and any save is rolled in the open. A ritual takes no spell slot, only ten minutes. Lasting spells show in the Magic window until their time is up, and a caster can hold one concentration spell at a time.",
      "Some spells use up something costly, such as a diamond for Raise Dead or ruby dust for Continual Flame. The Magic window shows the price, and it comes out of the party's purse. Steeds, skeletons and ghouls that you call up beforehand walk into each fight with you until they fall or their magic ends.",
      "Magic helps by itself where the rules say so: Guidance adds 1d4 to a check, Enhance Ability gives advantage, Pass without Trace adds 10 to Stealth, a charm wins people over, and Feather Fall catches whoever falls.",
      "There are about 275 spells. A caster has a set number ready, and the Party sheet's Spells list shows them. Tick another and it takes an open place, or pushes out one the game had filled in for you.",
      "Clerics, druids and wizards choose afresh after each long rest. Paladins and rangers swap one spell then. Bards, sorcerers and warlocks swap one with each new level.",
      "Wizards prepare from their spellbook: six spells, two more with each level, and any they copy from scrolls (50 gp for each spell level, and an Arcana check).",
      "In a fight, spells have a part of their own with a tab for each level. A Cast at picker casts one from a higher slot, which makes it stronger. You can spend one slot a turn.",
      "Concentration: Bless, Web, Hold Person and many more last only while you hold them, one at a time. A hard hit may break it, and dropping to 0 HP does. The fight panel shows what each hero is holding.",
      "Some spells strike again. A Flaming Sphere, a Spiritual Weapon or Call Lightning gets a button of its own on later turns, with no slot.",
      "Shield and Counterspell go off by themselves when they help. Switch them off, or Hellish Rebuke on, under Reactions in the Spells list.",
      "Found a spell scroll? A spellcaster who can cast spells of its level can read it in a fight to cast the spell once without a slot. Healing scrolls work in Patch up too."
    ]
  },
  {
    title: "Conditions",
    points: [
      "Poisoned, frightened, prone and the like show on the Party sheet. Hover one to see what it does.",
      "In a fight they give advantage or disadvantage: two dice, and you keep the better or the worse. However many of each there are, one of each cancels out. Under each attack you can see what tilts it against the foe you've picked.",
      "Prone: easy to hit up close, hard to hit from afar. Asleep or paralyzed: a hit from up close is a critical.",
      "A paralyzed hero loses their turns until a saving throw shakes it off, so keep away from ghouls."
    ]
  },
  {
    title: "Endings, and what comes after",
    points: [
      "When the story feels told, open the Journal and find The end of the tale, under Your table. The GM writes the last page: what became of you and everybody who mattered. Say what you'd wish for your hero, if you like. You can still play on.",
      "Keep a hero for another adventure, there or on a companion's Party card, and they go into your Hero Library as they are: level, gear, gold, feats and spells. A campaign begun with them starts at their level. Businesses, bastions and debts stay behind.",
      "Settings has your tale as a book: chapters, portraits, the people, the deeds. One file that opens in any browser."
    ]
  },
  {
    title: "Companions",
    points: [
      "Earn an NPC's friendship and they may agree to join you (up to four in the party). The GM plays them.",
      "Or hire somebody: Hired hands in the Journal shows who is looking for work in this town, new faces every week. They cost 2 gp a day for each level, fight like any companion, and go when your purse is empty. Their gear is their own; what you lend them comes back.",
      "At level 3 your hero takes a path (a subclass) on the Party sheet. Companions take theirs on their own. See Paths, below.",
      "At levels 4, 8, 12, 16 and 19 (fighters also at 6 and 14, rogues also at 10) you choose your own ability increase on the Party sheet, or one of 46 feats instead, each of which also raises an ability by 1. Some ask for a 13 in an ability first. Heroes can reach level 20; past level 10 each level takes three milestones. A small task that was done without a single check won or a fight counts as done, and brings none.",
      "Your background brings an origin feat from level 1, and a human chooses a second one and an extra skill. Epic boons open at level 19. The Feats card on the Party sheet shows what each does and what it leaves you to choose.",
      "Lucky heroes have luck points: on a dice check, press Spend a luck point for advantage. They come back with a long rest.",
      "Fighters choose a fighting style at level 1, and paladins and rangers at level 2. There are twelve, from Archery (+2 to hit from afar) and Defense (+1 AC in armor) to Protection (your shield spoils a blow at a friend) and Thrown Weapon Fighting. A paladin or ranger may take two cantrips instead.",
      "With a light weapon in each hand (a shortsword and a dagger, or two daggers), Off-hand Attack swings the second one as a bonus action.",
      "Each companion's Party card has Orders for fights: Go all out, or Hold their magic to save spell slots for later.",
      "Add a portrait to any hero's card: a PNG, JPEG or WebP picture of up to 5 MB."
    ]
  },
  {
    title: "Your class",
    points: [
      "The Party sheet has a card for your class: what it gives at your level, what's left of it today, and what's still to come, up to level 20.",
      "Classes leave things to choose: a cleric's or druid's order, a sorcerer's Metamagic, a warlock's invocations, a wizard's mastered spells. The game picks for you until you do, and a new level lets you change some of them.",
      "Between fights the same card has the trades you can make: spell slots into sorcery points and back, a slot into Inspiration or a Wild Shape, Magical Cunning.",
      "Metamagic: press Quickened, Heightened, Twinned or Empowered Spell first, then cast. Seeking and Transmuted Spell work by themselves when they'd help, and Subtle Spell is for the story.",
      "Brutal Strike (barbarians, level 9) gives up Reckless Attack's advantage for more damage and an effect. Cunning Strike (rogues, level 5) gives up Sneak Attack dice for one, and from level 11 And also adds a second.",
      "Fighters may fail a check or a save and still make it: Tactical Mind and Indomitable step in by themselves when they'd help."
    ]
  },
  {
    title: "Paths",
    points: [
      "Every class has four paths. Tick one to see everything it gives, at level 3 and later. The choice is for good.",
      "The Party sheet shows your path: what it does, what you have left of it today, and what's still to come.",
      "Its moves have a part of their own in the fight panel: a Battle Master's maneuvers, a paladin's Channel Divinity, a monk's Hand of Healing. Moves that cost no action say so.",
      "Much of a path works by itself: extra damage once a turn, parries and ripostes, a reaction that softens a blow. The fight log says when it does.",
      "Some paths leave something to choose: maneuvers, a hunter's prey, a beast master's beast. The game picks for you until you do.",
      "Eldritch Knights and Arcane Tricksters cast wizard spells, chosen in the Spells list like any caster's.",
      "Wild Shape: a druid knows four beasts (six from level 4, eight from level 8), chosen on the Party sheet from 83, and may swap one after each long rest. In a fight you have the beast's armor and attacks, your own HP and some temporary HP on top; hands and most spells have to wait.",
      "It works in the story too: \"I turn into a rat and slip under the door.\" It takes a use and lasts half your level in hours, or until you say \"I change back\". Rats fit through holes, cats climb, hawks see everything, and you can still talk, which people find alarming.",
      "Polymorph makes a beast of a friend, or of you: a giant ape at level 7, a tyrannosaurus at 8. The beast's hit points lie on top of your own, and when they are gone so is the spell. Nobody casts, speaks or uses class features in a borrowed shape. Shapechange takes any creature you have seen, dragons and their breath included, and leaves you your spells. In the story: \"I polymorph Brom into an elephant.\"",
      "A Diviner wakes with d20s already rolled. The dice window offers them in place of your own roll, and in a fight you can spring the lowest on a foe's next save.",
      "Wild Magic: a spell cast with a slot surges on a 20, or for certain after Tides of Chaos. Anything may happen."
    ]
  },
  {
    title: "Adventures",
    points: [
      "Seventeen adventures come with the game, from level 1 to the end of an empire. Pick one when you start a campaign, or open the Journal and use Choose an adventure in a campaign you're already playing.",
      "The GM knows the whole story and tells you only what your hero finds out. You can wander off, side with the wrong people or solve it your own way. Plot pull in the Journal sets how firmly you're steered back.",
      "Foes are matched to your party's strength, so any adventure works at any level. Each part you finish earns a milestone. If the GM hasn't noticed that a part is over, Is the story stuck? turns the page.",
      "A campaign can begin at any level up to 20, with the gold and magic items the rules give heroes of that level. Choose it beside your party.",
      "In Lore, mark an adventure PDF with the Adventure button, then pick it when you start a new campaign.",
      "The GM follows its story but lets you roam. Plot pull in the Journal sets how soon it steers you back."
    ]
  },
  {
    title: "An evening in town",
    points: [
      "Your Journal has a panel for what there is to do in town. The dice table and the fighting pit open in the evening; Wait for the evening lets the day go by.",
      "Bones, the dice game: three dice each, then one more at a time, and whoever is nearest to 21 without going over takes the stakes. They roll first, under a cup, with one die showing. A tie is theirs, and an exact 21 pays you half as much again.",
      "Played plainly, the table wins a little in the long run. What tips it is reading a face (Insight), a raise that drives them out (Deception), or turning a die (Sleight of Hand). That last one is cheating: whoever is caught loses the stake and is barred for a week.",
      "Everybody brings a purse. Win all of it, and they go home and stay away for a fortnight.",
      "The pit has twenty names on its board, and one bout an evening. You start with the first who's a match for you, and you may bet on yourself. Nobody dies in the pit: if you go down, you lose your bet, and come round with 1 hit point and all your things. Beat the last name, and you're the champion, with a challenger every week.",
      "Every twenty days there's a feast, in every town. Each has two contests, and you may enter one: three rounds against three others. Each round you go steadily, or all out: the better of two dice, but a 1, 2 or 3 on either loses the round."
    ]
  },
  {
    title: "Chases",
    points: [
      "When a foe runs from a fight, you can go after them. When you run, somebody may come after you: 1 time in 3, and always if they hold a grudge.",
      "Every round you both run. A Dash is twice your speed, and you have breath for 3 of them, and one more for every point of your Constitution modifier. After that each one takes a DC 10 Constitution save, or it costs a level of exhaustion. The same goes for them.",
      "Half the time there's something in the way. Take it in one of two ways, or go round and lose 10 feet.",
      "Short cuts, a companion who goes round the other side, a shout for help in town, an arrow: all of them can win you ground, or lose you some. If you're the one who runs, pull something down behind you, or hide once you have a lead of 60 feet. Out in the open, a horse of your own is worth a great deal.",
      "Catch them and it's a fight again, with the wounds that they ran with. At 240 feet they're gone. When you're 200 feet ahead, you are."
    ]
  },
  {
    title: "The people with you",
    points: [
      "Companions have a Loyalty score, on their card in the Journal. It starts at half the highest Charisma in the party and can't go above it. Stand by them and it rises; run while they're on the ground, or leave them waiting for weeks, and it falls. At 0, they go.",
      "Everybody has something that they don't talk about at first. On some evenings, when you take a long rest, one of them says a little more. The third time, they ask you to come along to a place.",
      "Go there together, and there are three ways to go about it: they do it with your help, you do it, or it costs money. There's one try. It can end well or badly, and either way they won't forget who was there. When it ends well, they learn a new feat.",
      "People you hire by the day are different: they're loyal to their wage."
    ]
  },
  {
    title: "Weapons that talk",
    points: [
      "The last chest of an old place, or one from a treasure map, sometimes holds a weapon with a mind of its own. You can have one at a time.",
      "It has a name, a way of talking and something that it wants. Its card in the Journal says what pleases it and what crosses it. Please it, and its magic grows: +2 from level 5, +3 from level 11.",
      "Cross it, and you make a Charisma save. If you fail, it sulks, and it's a plain weapon until you do something that it likes.",
      "You can talk to it, on its card. That doesn't move the story."
    ]
  },
  {
    title: "Somebody remembers you",
    points: [
      "A foe who can think and gets away may hold a grudge: one who ran from you, one who saw you run, or one who beat you. They get a name and a card in the Journal. If nobody has got away for a long while, somebody you killed may turn out to have had a sister.",
      "They learn from every fight with you. A charm against your fire, heavier armor, poison on the blade: the card says what to expect. They grow with you, and every few days they do something about it, such as hiring people, buying a weapon with magic in it, or writing you a letter.",
      "Some days they come for you. You can also go to them: ask in town where they are (once a day, DC 13), go there, and call them out.",
      "Kill them, take them prisoner or talk them out of it, and it's settled, which is worth a milestone. A prison holds them for a month or so, once."
    ]
  },
  {
    title: "Old places",
    points: [
      "Your Journal lists three dungeons that people speak of. Press Set out, or write that you go there. Others come up after a fortnight, and a place you leave unfinished is still there when you come back, as you left it.",
      "Inside, the game keeps the map and draws it as you go: the rooms you've seen, the ways on, what is locked, and where somebody still lives. Press a way, press a room you know, or write it: \"I sneak north\", \"back to the bell room\".",
      "A locked way wants its lock picked (Dexterity) or to be broken down (Strength), at DC 15, or Knock. The way to the heart of the place is never locked: what is locked or hidden is something extra. Breaking doors down makes noise, and whoever sleeps next door wakes up.",
      "Search a room for hidden doors, and for traps in the rooms beyond. Sharp eyes (your passive Perception) may see a trap in time by themselves.",
      "Some who live there are asleep, some are busy and will talk, and some attack at sight. Sneaking past, talking and fighting all count. The master of the place, in its last room, always speaks first: two good arguments win them over, two bad ones end their patience.",
      "One chest or two in every old place are held shut by a device: a stone face with a riddle, levers, dials, scales, statues or a floor of signs. You solve it yourself, on its card. Your hero can study it once for a hint (DC 12), or break it open (Athletics, DC 20). Too many mistakes, or a failed blow, and its trap goes off. Then it sets itself anew.",
      "A riddle can also be answered in the story: \"It's an echo!\", I tell the face.",
      "Dealing with the master, one way or the other, is worth a milestone, and the best of the treasure is in their room. Leaving is always possible, by the way you came.",
    ]
  },
  {
    title: "Treasure maps",
    points: [
      "Now and then there's an old map under the gold in a chest, or somebody at the dice table pays with one. The Journal then has a panel for it.",
      "The map shows a piece of country with a few landmarks, and there are clues in the margin. Exactly one square fits all of them. Work out which.",
      "Press Go there, or write that you travel to the place. Once you're there, pick the square and dig. Three holes are a day's work."
    ]
  },
  {
    title: "Money and business",
    points: [
      "In town the Journal has a Business part. People with a plan and no gold look for a stake; it comes back in some weeks, and a d20 says with how much. Two at a time is the most, and cargo on your own boats beside them.",
      "Stalls, mills, ships and mines are for sale too. A business sends you about a twentieth of its price every week, and now and then trouble that you can pay for or see to yourself.",
      "You can also buy in the story: \"Twelve thousand, and the theater is mine\". Pay, let them say it's yours, and it goes on the books. The same goes for a share in somebody else's mine.",
      "You can have money on your word: \"Lend me 300 gold for a week\", or \"Half the price now, and you get first pick\". It goes on the books under Fortune, with a day. Pay it back there or in the story, or bring them the goods. On the day, they come for it.",
      "Shops for magic have real magic on the shelf, other things every week. What a dealer lays on the counter is yours when you've paid for it.",
      "Treasure you find is counted by the game, by your level. Open the chest, and a card shows what lies there: take what you like, or say \"I take it all\".",
      "A dragon's nest full of gold is real gold. Sneak in and fill your bags, and you have what the bags hold. Slay the dragon, and the whole hoard is yours. But dragons count: rob one that lives, and it comes for its gold within a few days.",
      "The Journal says how rich you are, who is richer, and who writes to you about it."
    ]
  },
  {
    title: "Far places",
    points: [
      "Twelve places lie days away from any town: a well, a stair, a hall with no roof. The Journal has a map of them under Far places. Each asks a little of whoever comes, and gives something that can't be bought.",
      "You walk a day at a time and choose the pace: 18 miles a day if you go slowly, 24 at an ordinary pace, 30 in a hurry. A slow party finds its way more easily and sees trouble coming. A fast one doesn't. Mountains and marshes let nobody hurry.",
      "Take food: everybody eats one ration a night, and going hungry wears you out. When the packs get light, whoever's best at Survival looks for something to eat along the way, unless you're in a hurry.",
      "The sky matters. Rain and fog slow you down, a storm halves the day, and out in killing cold or heat everybody makes a Constitution save.",
      "Things happen on the road, and sometimes somebody's waiting there. You can fight, let them go by, or talk, and you're better off if you saw them first.",
      "A charm does its work once or a few times, and then it's gone. From level 11 the places give a blessing instead, and that stays. Neither can be sold, dropped or given away."
    ]
  },
  {
    title: "The town on one sheet",
    points: [
      "The Journal has the whole town, under In town: the inn, the smithy, the temple, the docks. What the story has named stands there by that name. What it hasn't named yet has a name all the same, and somebody behind the counter, and the storyteller knows them too. So the smithy's still the same smithy next month.",
      "Click on a place to see what it's for, and Go there sends your move. A pin shows where you are. A glow means that there's a lot going on at this hour, and at night most shops are shut.",
      "Your own businesses are on it, with a red mark where there's trouble. So are your bastion, work on the notice board, a feast in the square, the graveyard with your dead in it, and a door that wasn't there on Tuesday.",
      "The place under Location, at the top of the screen, leads to it too. When the story has never said what the town is called, you can say so yourself."
    ]
  },
  {
    title: "Doors to other worlds",
    points: [
      "From level 5 there's a door somewhere in town that wasn't there before. It stays for ten days, and then there's another one, somewhere else. The Journal has it under Places. There are eight, and the last of them opens at level 17. Whoever carries an amulet of the planes, a cubic gate or a well of many worlds can choose.",
      "Behind it you meet five things, one after another, and something like a thread leads home. What goes right earns a mark. What goes wrong costs a strand, and when the third is gone you're out, with nothing. You can follow the thread home whenever you like.",
      "Every world has a law of its own. In one an hour may be a minute at home, or a month. In one there's no luck, and every d20 is a 10. In one nobody stays down. In one anything can be had by signing for it, and you get the bill at the door.",
      "At the heart of each there's somebody who takes marks: one for a charm, three for something useful, five for a blessing, which is for good. In one of them there's a cloth with five things on it, at the book's own prices."
    ]
  },
  {
    title: "A land of your own",
    points: [
      "From level 5 there are three lands to be had: one that the crown gives away, and has given away four times, one that costs 6,000 gp, and one that costs 60,000. The Journal has them under Land, whenever you're in town.",
      "Three things matter, each from 0 to 10. Grain goes up in autumn and down in winter. Order slips by itself. Love has to be earned. Light taxes are liked, and heavy ones aren't.",
      "Every week somebody comes for a word with you. The card is on the main screen. There's always more than one way, and every one of them has its price. Whoever has waited for three weeks goes home and talks about it. When one of the three things is nearly gone, that's who comes next, and it won't wait.",
      "What's in the coffers pays for it. You can put gold in and take it out. Fifteen things can be built, one at a time: a granary for the winter, a watchtower for order, a road for the taxes, a statue for nothing at all. They're drawn on the map.",
      "After some weeks your neighbor may write, and it's war. Answer the letter well, pay, meet their champion at noon, or get ready. There are four weeks, and time for one thing in each: call people up, drill them, hire soldiers, go and look, dig.",
      "The day itself is five moments, and you can only be in one place at a time. What you do moves the line, and so do the numbers on both sides and how they feel about it. The light part of the bar is where you've won, the red part where they have. Some ways are only open if you've got them ready.",
      "Win, and a village comes over to you. Lose, and it costs half the coffers and something that you've built. With a title you can also go to war yourself. The rules have nothing on armies: every roll is a check like any other, every fight a fight.",
      "With enough people and enough things built the holder of a land is a baron or a baroness, and then more than that. Messengers only find you where there are people."
    ]
  },
  {
    title: "Beasts with a name",
    points: [
      "The Journal has a board under Places, with notices for five beasts at a time. Each is a creature of the book that has grown old and set in its ways, and there's money on it. The board goes by what your party can face, and says so when something's beyond you.",
      "Each has something over its kind: a hide that nothing gets through, say, or a bite that goes bad. And each minds something. Find out what, and it loses what it has over the others. What it eats and where it sleeps are worth knowing too. You can ask for each of the three once a day, in town.",
      "Out on its trail you try one thing a day. A good day brings you nearer. A bad one lets it know that you're there, and a beast that knows it's hunted may come to you by night, on ground that it has chosen.",
      "Get there unseen and the ground is yours: a pit, nets, something in its food, a place out of the wind. There's time for three of those if it knows nothing of you, and for fewer if it does.",
      "At half its strength it breaks away and goes home, unless it's held fast, or you've blocked the way. Follow the blood at once and it's as weak as you left it. Wait for the morning and you've both slept. In its lair it's cornered, and stays.",
      "Afterward you choose what becomes of it. Something of it goes on your wall either way, and the town pays what it promised."
    ]
  },
  {
    title: "The other trade",
    points: [
      "Every town has a few houses that somebody might like to visit after dark: three a week. The Journal lists them under The other trade, with what they're worth.",
      "Look a house over by day to learn what's in the way: whatever you know of is 2 easier at night. Then go in: a wall, a yard, a floor, a lock and the way out, with three ways past each.",
      "A failed roll makes noise. At three marks of alarm they've seen you: run from the watch, fight it, or give yourself up. You can slip out at any time with what you have.",
      "What you steal can't be shown to anybody. A fence pays half, and after three good nights somebody may offer you a chair at a better table.",
      "The town gets warier with every job, and calms down by one a week. If you're taken, a judge names a fine or some days in jail. You can argue, pay, serve, or be gone in the morning.",
      "Paladins and clerics who travel with you don't like it."
    ]
  },
  {
    title: "A ship of your own",
    points: [
      "Ships are sold in harbors, at the Player's Handbook's prices: a keelboat for 3,000 gp, a sailing ship for 10,000, up to an airship for 40,000. If you can afford one, the Journal shows the way.",
      "Go aboard to see the chart. Each of the nine ports sells some things cheaply and gives a lot for others. Load what's cheap here and dear there, set sail, and sell it when you land.",
      "The crew is paid 2 gp a day for every hand. Every day at sea the wind blows as it likes, and now and then something happens: storms, pirates, fog, whales, a stowaway in the flour. You decide what to do about it.",
      "A ship has hit points, and a damage threshold: a small knock doesn't hurt her. Mending her costs 20 gp for a hit point, in any port. At 0 she sinks, with everything that's in her, and you wake up on a beach.",
      "Look after the crew. A crew that isn't paid, or is asked for too much, comes to you with its hats in its hands. Three days ashore make up for a lot."
    ]
  },
  {
    title: "Work for hire",
    points: [
      "In town, Work in the Journal lists four jobs with who pays, how much, and whether to expect a fight. There are new ones every few days.",
      "Take it makes the job a quest. Set out and Report back fill in your next move; when the GM sees it done, the game pays you what was promised.",
      "Every job has something about it you aren't told. Ask around before you do as you're asked.",
      "Ask for more is a Persuasion check, once for each job.",
      "Whoever you finish a job for becomes a friend. Somebody friendly gives you Advantage when you try to sway them; somebody hostile, Disadvantage. A good turn (mend a fence, carry a load) warms people a step, once a day.",
      "No coin at all? Downtime in town earns a little every day."
    ]
  },
  {
    title: "Your bastion",
    points: [
      "From level 5 you can found a place of your own. It costs nothing and stands where you are when you found it. The Journal has a card for it.",
      "Orders are given at home: Go home puts the trip into your next move. Each room does one thing at a time and says which day it will be done. Whatever is ready while you're away waits for you there.",
      "A week in which nobody has orders is a week of keeping house, and something may happen. If your people ask you something, you can answer from anywhere; no answer counts as no.",
      "Raiders take defenders: a Barrack brings more, an Armory and a wall protect them. With nobody to defend it, a room is wrecked for a week.",
      "To get rich: buy goods for the Storehouse and sell them a week later. The profit grows with your level."
    ]
  },
  {
    title: "Your Journal",
    points: [
      "Where you are and when, your quests, the people you've met and how they feel, the Story so far and a map of your travels. Head to, under the map, puts a trip back to any place you've been into your next move.",
      "Keep out of my game: list anything you don't want in your story, and the GM will leave it out.",
      "Rumors: hear three leads you could chase from where you stand. Follow puts one in your next move. Topics you keep out of your game never turn up.",
      "My notes: a private notepad for clues and plans. The GM never sees it.",
      "Dice log: every roll, newest first, with its dice, bonus, total and DC, and how your d20s have averaged. The GM never fudges a roll, and this is how you can check.",
      "Deeds: renown the party earns, like Dragonslayer or Against the Odds. Once earned, a deed is yours for good, and people in the world may have heard of it.",
      "Groups: how the city watch, guilds, villages and others regard you as a whole. Foes still at large hold grudges and may come back.",
      "Quests can fail in the story, and you can give one up yourself (you can have five active at once). One that nobody has mentioned for a long while is put away by itself. It's in the Journal under World, and one click takes it up again.",
      "Done for the night? Call it a night (beside Journal) shows what happened this session, saves a backup, and has the GM open with a recap next time."
    ]
  },
  {
    title: "When the GM gets it wrong",
    points: [
      "Tell it again (above the scene) retells the last scene if it came out badly. What the dice decided stands: a roll, a fight, a wound, how a venture went.",
      "With a note, beside Tell it again, lets you say what to do differently (\"Mara should be friendlier\", \"less gore\"). The GM follows it for that scene, unless it would break the rules, the dice or what's established.",
      "Take back my move undoes your last move and everything that came of it, coins and quests included (same limits), and puts your words back in the box to change. Use it when the game heard something you didn't mean.",
      "Try another opening: before your first move, the GM can start the adventure a different way.",
      "What the GM remembers: strike out a wrong fact, add a reminder, or pin up to five facts so they're never forgotten. You can also take a stray name off the People list.",
      "Ask the GM: out-of-character questions about what your hero would know or how a rule works. The story doesn't move.",
      "More of this, please and My hero's own goal tell the GM what you enjoy and what your hero is after.",
      "Out in the wild, a long rest eats a ration per hero. Go hungry and you make a DC 10 Constitution save or gain a level of exhaustion, and that night's sleep takes no exhaustion away. Towns and inns feed you; rations cost 5 sp a day. Short on food? Forage once a day (a Survival check) to find more.",
      "Settings → Backups: Back up now keeps a copy of your save, say before a risky choice.",
      "Settings → Current adventure: rename, archive (hide it) or delete a campaign. Deleting asks you to type its name and backs up your save first."
    ]
  },
  {
    title: "Ways to play",
    points: [
      "Ways to play, beside Journal, changes how you sit at the table. The story, the rules and the dice stay the same, each campaign keeps its own way, and you can change it in the middle of a scene.",
      "Out loud: the Game Master speaks, and then it listens. Say your move, or \"the second one\" for a suggested action. \"Say that again\", \"take that back\", \"I give in\" and \"stop listening\" work too. Dice roll by themselves. Learning to listen takes one download, and what you say is written down on your own PC and never kept.",
      "In every other way there's a microphone beside the box. What you say lands in the box, so that you can look it over first.",
      "Storybook: only the story, page after page, with no numbers and no panels. The dice roll behind the screen.",
      "At the table: full screen, the sounds of the place, and your own real dice. Roll them and type in what they show.",
      "Fights go out loud too: \"I attack the second goblin\", \"Fire Bolt at the big one\", \"I hide\", or a trick of your own.",
      "In whose words: \"You open the door\", or \"I open the door\" for a story that reads like a diary.",
      "One life: a vow for a hero at level 1. No moves taken back, no scene told again, and when they die, the story is over and gets its last page. Nobody can take the vow back.",
      "A party of your own: on a companion's sheet under Party, Play lets you see through their eyes. Your hero comes along as a companion, and you can change back whenever you like, except in a fight.",
      "The whole party by hand: with companions along, tick Play the whole party in a fight, and their turns are yours too, with their own spells and moves. If your hero goes down, the others fight on.",
      "When a hero dies for good, somebody new can arrive, or a companion who was there goes on with the story and takes up their pack.",
      "What kind of hero: in the Journal under Your wishes, Talker, Thief, Detective, Villain and others tell the GM what to give you more of."
    ]
  },
  {
    title: "The voices in your head",
    points: [
      "Journal → The voices in your hero's head: pick one or two out of nine, such as Greed, Fear, Mercy or Mischief. You can change them at any time.",
      "Now and then, one of them has something to say about the scene, and a move ready. Giving in makes that move for you and earns Inspiration, once a day.",
      "You never have to listen. \"Not now\" costs nothing."
    ]
  },
  {
    title: "Rehearsals",
    points: [
      "Settings → Rehearsals lets your storyteller practice while you're away, for half an hour or all night. It plays with made-up heroes on a copy of the game, and your own adventures are never touched.",
      "Every mistake is counted, such as speaking for your hero or getting a dead man up again. Then it tries something against them on the very same scenes, and if there are clearly fewer mistakes, tries it again on others. Only what helps twice is kept, because once can be luck.",
      "It tries two kinds of things by turns: a lesson in one sentence, and another way of telling, such as writing more calmly, reading less of the story again, or looking at every sentence before you see it. Each has to be worth the wait as well.",
      "What it has learned stands there with its proof, and you can put any lesson away. Now and then it checks the old ones again, and forgets those that don't help any more.",
      "The newest evenings that it has played stay there to read, from the first scene to the last move.",
      "Most evenings are short. Every fourth one is long: somebody who knows the game takes a job for pay, goes where it leads and comes back for the money, at any level up to the fifth. All the while the game compares what the story says with its books.",
      "Is there a better storyteller for your PC? Let another one that's installed audition: both tell the same twenty scenes, and you see who makes fewer mistakes, who is faster, and a few pairs of scenes to read without knowing who wrote which. Nothing is changed until you choose.",
      "You have the last word. It writes some scenes twice, once by itself and once with what it has learned, and you say which reads better. Which is which comes out only after you've chosen.",
      "If you play in the meantime, the rehearsal waits. It also waits for other games: it gives the graphics card back and looks again every few minutes. The time that it waits is added at the end. Leave the game and the PC on."
    ]
  },
  {
    title: "Your storyteller",
    points: [
      "The Game Master is an AI that lives on your own PC. Nothing that you write leaves it, there's nothing to pay, and once it's here it works without the internet.",
      "Settings → Your storyteller offers three, and says which one suits your graphics card. The big one remembers the most, the quick one answers about twice as fast, and the little one is for a small card.",
      "Bringing another one takes a while, once. You can close the window in the meantime, and if the line breaks off it goes on from where it was. Changing back takes a second.",
      "If you've got Ollama on this PC, the game uses it, with the storytellers that are in it, and wakes it if it's asleep.",
      "A turn that suddenly takes much longer usually means that the graphics card is short of memory. Close other programs that use it (games, video, another AI), or take the quick one."
    ]
  }
];

/** A plain-words guide to how play works, and every rule of the table to look up, for players new to D&D. */
export function HowToPlay({ load = loadRules }: { load?: () => Promise<Rule[]> }) {
  const [rules, setRules] = useState<Rule[]>([]);
  const [sought, setSought] = useState("");
  const searchId = useId();
  useEffect(() => {
    let here = true;
    load().then((all) => { if (here) setRules(all); }).catch(() => undefined); // without them, the guide is still a guide
    return () => { here = false; };
  }, [load]);
  const found = useMemo(() => lookUp(sought, rules, SECTIONS), [sought, rules]);
  const groups = [...new Set(rules.map((rule) => rule.group))];
  return (
    <div className="how-to-play">
      <div className="rule-search">
        <label htmlFor={searchId}>Look up a rule</label>
        <input id={searchId} type="search" value={sought} placeholder="advantage, hide, spell slot…" autoComplete="off"
          onChange={(event) => setSought(event.target.value)} />
      </div>
      {found ? (
        <div className="rules-found" aria-live="polite">
          {found.rules.length + found.points.length === 0 && <p>Nothing under that word. You can also ask the GM: type your question where your moves go.</p>}
          <dl>{found.rules.map((rule) => <div key={rule.title}><dt>{rule.title}</dt><dd>{rule.text}</dd></div>)}</dl>
          {found.points.length > 0 && <h3>In this game</h3>}
          <ul>{found.points.map((hit) => <li key={hit.point}><small>{hit.section}</small> {hit.point}</li>)}</ul>
        </div>
      ) : (<>
        {SECTIONS.map((section) => (
          <section key={section.title}>
            <h3>{section.title}</h3>
            <ul>{section.points.map((point) => <li key={point}>{point}</li>)}</ul>
          </section>
        ))}
        {groups.length > 0 && <section>
          <h3>The rules, word by word</h3>
          {groups.map((group) => (
            <details key={group}>
              <summary>{group}</summary>
              <dl>{rules.filter((rule) => rule.group === group).map((rule) => <div key={rule.title}><dt>{rule.title}</dt><dd>{rule.text}</dd></div>)}</dl>
            </details>
          ))}
        </section>}
      </>)}
    </div>
  );
}
