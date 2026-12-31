// Written by tools/folk_ts.py from the game's own tables. tests/game/test_folk.py checks they agree.
export type Folk = { name: string; note: string; choice?: { label: string; options: { key: string; name: string; text: string }[] } };
export type Background = { key: string; name: string; skills: string[]; abilities: string[]; summary: string; feat: string };

export const FOLK: Folk[] = [
  { name: "Aasimar", note: "Mortal, with a spark of the heavens: healing hands, light, and wings or worse from level 3. Sees 60 feet in the dark." },
  { name: "Dragonborn", note: "Scales, breath and pride. Choose the dragon: it decides your breath and what can't hurt you much. Sees 60 feet in the dark.", choice: { label: "Draconic ancestry", options: [
      { key: "red", name: "Red", text: "You breathe fire, and it does you half damage." },
      { key: "gold", name: "Gold", text: "You breathe fire, and it does you half damage." },
      { key: "brass", name: "Brass", text: "You breathe fire, and it does you half damage." },
      { key: "black", name: "Black", text: "You breathe acid, and it does you half damage." },
      { key: "copper", name: "Copper", text: "You breathe acid, and it does you half damage." },
      { key: "blue", name: "Blue", text: "You breathe lightning, and it does you half damage." },
      { key: "bronze", name: "Bronze", text: "You breathe lightning, and it does you half damage." },
      { key: "green", name: "Green", text: "You breathe poison, and it does you half damage." },
      { key: "silver", name: "Silver", text: "You breathe cold, and it does you half damage." },
      { key: "white", name: "White", text: "You breathe cold, and it does you half damage." }
    ] } },
  { name: "Dwarf", note: "Sturdy: one more hit point a level, and poison hardly bites. Sees 120 feet in the dark." },
  { name: "Elf", note: "Graceful and hard to charm. Choose a lineage for its magic. Sees 60 feet in the dark.", choice: { label: "Elven lineage", options: [
      { key: "high_elf", name: "High Elf", text: "Prestidigitation, Detect Magic from level 3 and Misty Step from 5." },
      { key: "wood_elf", name: "Wood Elf", text: "Druidcraft, Longstrider from level 3 and Pass without Trace from 5. Five feet faster." },
      { key: "drow", name: "Drow", text: "Dancing Lights, and Faerie Fire from level 3. You see twice as far in the dark." }
    ] } },
  { name: "Gnome", note: "Small, clever, and hard to fool with magic. Choose forest or rock. Sees 60 feet in the dark.", choice: { label: "Gnomish lineage", options: [
      { key: "forest_gnome", name: "Forest Gnome", text: "Minor Illusion, and Speak with Animals always ready." },
      { key: "rock_gnome", name: "Rock Gnome", text: "Mending and Prestidigitation, and a knack for tiny clockwork toys." }
    ] } },
  { name: "Goliath", note: "Seven feet of mountain folk, with a gift from the giants. Choose which.", choice: { label: "Giant ancestry", options: [
      { key: "stone", name: "Stone's Endurance", text: "By itself, when a blow lands hard: 1d12 + your Constitution bonus less." },
      { key: "fire", name: "Fire's Burn", text: "A weapon hit deals 1d10 fire more." },
      { key: "frost", name: "Frost's Chill", text: "A weapon hit deals 1d6 cold more and hobbles the foe." },
      { key: "hill", name: "Hill's Tumble", text: "A weapon hit knocks the foe prone." },
      { key: "cloud", name: "Cloud's Jaunt", text: "As a bonus action, be in the other lane at once." },
      { key: "storm", name: "Storm's Thunder", text: "By itself, when a foe hurts you: 1d8 thunder back." }
    ] } },
  { name: "Halfling", note: "Small, brave and Lucky: a natural 1 on your d20 is rolled again." },
  { name: "Human", note: "Resourceful: Heroic Inspiration every morning, one more skill and one more origin feat." },
  { name: "Orc", note: "Relentless: a rush of adrenaline, and one refusal to fall each day. Sees 120 feet in the dark." },
  { name: "Tiefling", note: "A fiend somewhere in the family. Choose the legacy for its magic and what can't hurt you much. Sees 60 feet in the dark.", choice: { label: "Fiendish legacy", options: [
      { key: "infernal", name: "Infernal", text: "Half damage from fire. Fire Bolt, and Hellish Rebuke from level 3." },
      { key: "abyssal", name: "Abyssal", text: "Half damage from poison. Poison Spray, Ray of Sickness from level 3 and Hold Person from 5." },
      { key: "chthonic", name: "Chthonic", text: "Half damage from necrotic. Chill Touch, False Life from level 3 and Ray of Enfeeblement from 5." }
    ] } },
  { name: "Half-Elf", note: "Between two worlds, and hard to charm. Sees 60 feet in the dark." },
  { name: "Half-Orc", note: "Once a long rest, stays up on 1 HP instead of dropping. Sees 60 feet in the dark." }
];

export const BACKGROUNDS: Background[] = [
  { key: "acolyte", name: "Acolyte", skills: ["Insight", "Religion"], abilities: ["intelligence", "wisdom", "charisma"], summary: "Raised in a temple; knows the rites and the faithful.", feat: "Magic Initiate (Cleric)" },
  { key: "guild_artisan", name: "Artisan", skills: ["Investigation", "Persuasion"], abilities: ["strength", "dexterity", "intelligence"], summary: "Learned a trade in a workshop, and what things are worth.", feat: "Crafter" },
  { key: "charlatan", name: "Charlatan", skills: ["Deception", "Sleight of Hand"], abilities: ["dexterity", "constitution", "charisma"], summary: "A con artist with a false identity ready to wear.", feat: "Skilled" },
  { key: "criminal", name: "Criminal", skills: ["Sleight of Hand", "Stealth"], abilities: ["dexterity", "constitution", "intelligence"], summary: "Knows the underworld and how to slip past the watch.", feat: "Alert" },
  { key: "entertainer", name: "Entertainer", skills: ["Acrobatics", "Performance"], abilities: ["strength", "dexterity", "charisma"], summary: "A performer; you can always find a stage and a crowd.", feat: "Musician" },
  { key: "farmer", name: "Farmer", skills: ["Animal Handling", "Nature"], abilities: ["strength", "constitution", "wisdom"], summary: "Grew up close to the land, with beasts and long days.", feat: "Tough" },
  { key: "guard", name: "Guard", skills: ["Athletics", "Perception"], abilities: ["strength", "intelligence", "wisdom"], summary: "Stood watch on walls and gates, one eye on each side.", feat: "Alert" },
  { key: "guide", name: "Guide", skills: ["Stealth", "Survival"], abilities: ["dexterity", "constitution", "wisdom"], summary: "Knows wild country, and brings people through it alive.", feat: "Magic Initiate (Druid)" },
  { key: "hermit", name: "Hermit", skills: ["Medicine", "Religion"], abilities: ["constitution", "wisdom", "charisma"], summary: "Lived apart for years, with time to think and to heal.", feat: "Healer" },
  { key: "merchant", name: "Merchant", skills: ["Animal Handling", "Persuasion"], abilities: ["constitution", "intelligence", "charisma"], summary: "Rode with caravans, buying low and selling high.", feat: "Lucky" },
  { key: "noble", name: "Noble", skills: ["History", "Persuasion"], abilities: ["strength", "intelligence", "charisma"], summary: "Born to a family of rank; doors open, and grudges follow.", feat: "Skilled" },
  { key: "sage", name: "Sage", skills: ["Arcana", "History"], abilities: ["constitution", "intelligence", "wisdom"], summary: "Years among books; you know where to look things up.", feat: "Magic Initiate (Wizard)" },
  { key: "sailor", name: "Sailor", skills: ["Acrobatics", "Perception"], abilities: ["strength", "dexterity", "wisdom"], summary: "Crossed the sea before the mast, and drank in every port.", feat: "Tavern Brawler" },
  { key: "scribe", name: "Scribe", skills: ["Investigation", "Perception"], abilities: ["dexterity", "intelligence", "wisdom"], summary: "Copied books and accounts, and missed no mistakes.", feat: "Skilled" },
  { key: "soldier", name: "Soldier", skills: ["Athletics", "Intimidation"], abilities: ["strength", "dexterity", "constitution"], summary: "Served in a company; soldiers still salute your rank.", feat: "Savage Attacker" },
  { key: "wayfarer", name: "Wayfarer", skills: ["Insight", "Sleight of Hand"], abilities: ["dexterity", "wisdom", "charisma"], summary: "Grew up on the streets, living on wits and small luck.", feat: "Lucky" },
  { key: "folk_hero", name: "Folk Hero", skills: ["Animal Handling", "Survival"], abilities: ["strength", "constitution", "wisdom"], summary: "Common folk remember the day you stood up for them.", feat: "Tough" },
  { key: "outlander", name: "Outlander", skills: ["Athletics", "Survival"], abilities: ["strength", "constitution", "wisdom"], summary: "Grew up in the wilds; you can always find food and the way.", feat: "Healer" }
];

/** What a background of the player's own making can be put together from. */
export type Part = { key: string; name: string; text: string };
export const ORIGIN_FEATS: Part[] = [
  { key: "alert", name: "Alert", text: "Add your proficiency bonus to initiative: you act sooner. You can also swap places in the order with a friend as a fight begins." },
  { key: "crafter", name: "Crafter", text: "A fifth off the price of ordinary gear at the Market." },
  { key: "healer", name: "Healer", text: "With a healer's kit you can patch someone up, in a fight or between them: they spend a hit die and recover it plus your proficiency bonus. A 1 on your healing dice is rolled again." },
  { key: "lucky", name: "Lucky", text: "Luck points equal to your proficiency bonus each day: spend one for advantage on a roll, or for disadvantage on a foe's attack on you." },
  { key: "magic_initiate_cleric", name: "Magic Initiate (Cleric)", text: "Two cleric cantrips of your choice, and a level 1 spell that's always ready and free once a day." },
  { key: "magic_initiate_druid", name: "Magic Initiate (Druid)", text: "Two druid cantrips of your choice, and a level 1 spell that's always ready and free once a day." },
  { key: "magic_initiate_wizard", name: "Magic Initiate (Wizard)", text: "Two wizard cantrips of your choice, and a level 1 spell that's always ready and free once a day." },
  { key: "musician", name: "Musician", text: "You play as the party rests, and wake them to something: Heroic Inspiration after a short or long rest, if you have none." },
  { key: "tavern_brawler", name: "Tavern Brawler", text: "Once a turn, a hit with bare hands drives the foe to the back lane, unless you'd rather keep it close." },
  { key: "savage_attacker", name: "Savage Attacker", text: "Your weapon damage is rolled twice and the higher roll is kept." },
  { key: "skilled", name: "Skilled", text: "Training in any three skills you choose." },
  { key: "tough", name: "Tough", text: "+2 maximum HP for every level you have, now and later." }
];
export const TOOLS: Part[] = [
  { key: "thieves", name: "Thieves' tools", text: "locks and traps" },
  { key: "smith", name: "Smith's tools", text: "blades, shields, metal armour and ironware" },
  { key: "leatherworker", name: "Leatherworker's tools", text: "leather and hide armour, slings, whips, packs and pouches" },
  { key: "woodcarver", name: "Woodcarver's tools", text: "bows, crossbows, arrows, staffs and wands" },
  { key: "carpenter", name: "Carpenter's tools", text: "clubs, staffs, chests, ladders and torches" },
  { key: "weaver", name: "Weaver's tools", text: "padded armour, clothes, nets, tents and rope" },
  { key: "alchemist", name: "Alchemist's supplies", text: "acid, alchemist's fire, oil and perfume" },
  { key: "brewer", name: "Brewer's supplies", text: "antitoxin, and something to drink" },
  { key: "cook", name: "Cook's utensils", text: "rations for the road" },
  { key: "tinker", name: "Tinker's tools", text: "lanterns, locks, traps, bells and firearms" },
  { key: "calligrapher", name: "Calligrapher's supplies", text: "ink, and spell scrolls for those who can cast" },
  { key: "cartographer", name: "Cartographer's tools", text: "maps" },
  { key: "cobbler", name: "Cobbler's tools", text: "climbing gear, and boots that fit" },
  { key: "glassblower", name: "Glassblower's tools", text: "bottles, lenses and vials" },
  { key: "jeweler", name: "Jeweler's tools", text: "holy symbols and arcane crystals" },
  { key: "mason", name: "Mason's tools", text: "block and tackle, and walls that stay up" },
  { key: "potter", name: "Potter's tools", text: "jugs and lamps" },
  { key: "disguise", name: "Disguise kit", text: "costumes" },
  { key: "poisoner", name: "Poisoner's kit", text: "basic poison" },
  { key: "herbalism", name: "Herbalism kit", text: "healing potions, healer's kits, candles and antitoxin" }
];
export const SKILLS: string[] = ["Athletics", "Acrobatics", "Sleight of Hand", "Stealth", "Arcana", "History", "Investigation", "Nature", "Religion", "Animal Handling", "Insight", "Medicine", "Perception", "Survival", "Deception", "Intimidation", "Performance", "Persuasion"];
