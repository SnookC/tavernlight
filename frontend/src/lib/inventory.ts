/**
 * Turns inventory entries ("healing potion (3)", "25 gp") into icon slots for the Party panel.
 * Icons are game-icons.net SVGs under /icons/items (CC BY 3.0, credited in NOTICE.md).
 */

export type CoinKind = "pp" | "gp" | "ep" | "sp" | "cp";

export interface InventorySlot {
  key: string;
  label: string;
  quantity: number;
  icon: string;
  description: string;
  coin?: CoinKind;
  rarity?: string;
  attuned?: boolean;
}

/** What the game itself says about a magic item in the pack. */
export type MagicNotes = Record<string, { note: string; rarity: string; attuned?: boolean }>;

const COIN_ORDER: CoinKind[] = ["pp", "gp", "ep", "sp", "cp"];
const COINS: Record<CoinKind, { label: string; description: string }> = {
  pp: { label: "Platinum pieces", description: "Rare, heavy coins. One is worth 10 gold." },
  gp: { label: "Gold pieces", description: "The standard coin for gear, lodging and bribes." },
  ep: { label: "Electrum pieces", description: "Old coins of gold and silver. One is worth half a gold." },
  sp: { label: "Silver pieces", description: "Everyday coins. Ten make one gold piece." },
  cp: { label: "Copper pieces", description: "Small change. A hundred make one gold piece." }
};
const METALS: Record<string, CoinKind> = {
  platinum: "pp", gold: "gp", electrum: "ep", silver: "sp", copper: "cp"
};
const NUMBER_WORDS: Record<string, number> = {
  a: 1, an: 1, one: 1, two: 2, three: 3, four: 4, five: 5, six: 6, seven: 7, eight: 8, nine: 9, ten: 10,
  eleven: 11, twelve: 12
};
const PURE_COIN = /^(?:(platinum|gold|electrum|silver|copper)(?:\s+(?:pieces?|coins?))?|(pp|gp|ep|sp|cp))$/;

/** First match wins, so specific items sit above general ones. */
const CATALOG: { match: RegExp; icon: string; description: string }[] = [
  { match: /^vial of acid$/, icon: "acid", description: "Throw it in a fight: 2d6 acid unless the foe jumps clear (Dexterity save)." },
  { match: /^alchemist'?s fire$/, icon: "molotov", description: "Throw it in a fight: 1d4 fire, and it burns the foe again on each of its turns (Dexterity save to dodge)." },
  { match: /^holy water$/, icon: "holy-water", description: "Throw it at a fiend or the undead in a fight: 2d8 radiant (Dexterity save to dodge)." },
  { match: /^antitoxin$/, icon: "standing-potion", description: "Drink it for advantage on saving throws against poison for an hour." },
  { match: /^belt of |girdle/, icon: "belt", description: "A broad belt with a heavy buckle." },
  { match: /bracers/, icon: "bracers", description: "Guards for the forearms." },
  { match: /headband/, icon: "headband-knot", description: "Worn around the brow." },
  { match: /^robe of |mantle/, icon: "robe", description: "A robe worked with symbols." },
  { match: /ioun stone|stone of good luck|brooch|scarab/, icon: "emerald", description: "A small, strange stone." },
  { match: /broom/, icon: "magic-broom", description: "A broom." },
  { match: /carpet/, icon: "red-carpet", description: "A carpet." },
  { match: /folding boat/, icon: "canoe", description: "A folding boat." },
  { match: /eversmoking|bottle of/, icon: "bottled-shadow", description: "A stoppered bottle." },
  { match: /periapt|medallion/, icon: "gem-pendant", description: "Worn around the neck." },
  { match: /potion of superior healing/, icon: "standing-potion", description: "Drink it to regain 8d4 + 8 hit points." },
  { match: /potion of supreme healing/, icon: "standing-potion", description: "Drink it to regain 10d4 + 20 hit points." },
  { match: /greater healing|potion of greater/, icon: "standing-potion", description: "Drink it to regain 4d4 + 4 hit points." },
  { match: /healing potion|potion of healing/, icon: "standing-potion", description: "Drink it to regain 2d4 + 2 hit points." },
  { match: /potion|elixir|philter/, icon: "magic-potion", description: "A magical draught. Its effect may be unknown." },
  { match: /^boots of elvenkind$/, icon: "leather-boot", description: "Magic: advantage on Stealth checks while carried." },
  { match: /^cloak of elvenkind$/, icon: "cloak", description: "Magic: advantage on Stealth checks while carried." },
  { match: /^eyes of the eagle$/, icon: "spyglass", description: "Magic: advantage on Perception checks while carried." },
  { match: /^eyes of minute seeing$/, icon: "magnifying-glass", description: "Magic: advantage on Investigation checks while carried." },
  { match: /^gloves of swimming and climbing$/, icon: "gauntlet", description: "Magic: advantage on Athletics checks while carried." },
  { match: /^gloves of thievery$/, icon: "gauntlet", description: "Magic: +5 to Sleight of Hand checks, picking locks included." },
  { match: /^goggles of night$/, icon: "crystal-ball", description: "Magic: see in the dark, as an elf does." },
  { match: /^wand of magic missiles$/, icon: "crystal-wand", description: "Magic: in a fight, fires Magic Missile without a spell slot. 7 charges; a long rest recharges it." },
  { match: /^scroll of /, icon: "tied-scroll", description: "A spell scroll. A spellcaster who can cast spells of its level can read it in a fight to cast the spell once, without using a slot." },
  { match: /thieves'? tools|lock ?picks?/, icon: "lockpicks", description: "Picks and files for opening locks and disarming traps." },
  { match: /healer'?s kit|first.?aid/, icon: "first-aid-kit", description: "Bandages and salves. Lets you stabilize a dying ally." },
  { match: /component pouch/, icon: "pouch-with-beads", description: "Odds and ends a spellcaster uses as spell components." },
  { match: /holy symbol|amulet of the|reliquary/, icon: "holy-symbol", description: "A sacred emblem that focuses divine magic." },
  { match: /spell ?book/, icon: "spell-book", description: "Holds the spells a wizard has learned." },
  { match: /longsword|broadsword|greatsword/, icon: "broadsword", description: "A soldier's blade. 1d8 slashing, or 1d10 with two hands." },
  { match: /shortsword/, icon: "broadsword", description: "A light, quick blade. 1d6 piercing." },
  { match: /rapier/, icon: "sword-hilt", description: "A slender dueling blade. 1d8 piercing." },
  { match: /scimitar|sabre|saber|sword|blade/, icon: "sword-hilt", description: "A sharp blade for close fighting." },
  { match: /dagger|knife|dirk/, icon: "plain-dagger", description: "Light and easy to throw. 1d4 piercing." },
  { match: /mace|club|cudgel/, icon: "flanged-mace", description: "A heavy striking weapon. 1d6 bludgeoning." },
  { match: /^(?:\+[1-3] )?warhammer$/, icon: "warhammer", description: "A heavy hammer. 1d8 bludgeoning, or 1d10 with two hands (no shield)." },
  { match: /hammer|maul/, icon: "warhammer", description: "A heavy hammer. 1d8 bludgeoning." },
  { match: /^(?:\+[1-3] )?battleaxe$/, icon: "battle-axe", description: "A broad axe. 1d8 slashing, or 1d10 with two hands (no shield)." },
  { match: /glaive|halberd/, icon: "spears", description: "A heavy polearm with a long reach. 1d10 slashing, two hands." },
  { match: /sickle/, icon: "plain-dagger", description: "A curved farm blade, light enough for the off hand. 1d4 slashing." },
  { match: /axe/, icon: "battle-axe", description: "A broad axe. 1d8 slashing." },
  { match: /quarterstaff|staff/, icon: "wizard-staff", description: "A sturdy staff. 1d6 bludgeoning, 1d8 with two hands." },
  { match: /crossbow/, icon: "crossbow", description: "A bolt thrower. 1d8 piercing." },
  { match: /longbow/, icon: "pocket-bow", description: "A tall bow with long range. 1d8 piercing." },
  { match: /shortbow|bow/, icon: "pocket-bow", description: "A light bow. 1d6 piercing." },
  { match: /arrows?|bolts?|quiver/, icon: "quiver", description: "Ammunition for a bow or crossbow." },
  { match: /^(?:\+[1-3] )?spear$/, icon: "spears", description: "A long thrusting weapon. 1d6 piercing, or 1d8 with two hands (no shield)." },
  { match: /spear|javelin|pike|lance/, icon: "spears", description: "A long thrusting weapon. 1d6 piercing." },
  { match: /whip/, icon: "whip", description: "A lash with reach. 1d4 slashing." },
  { match: /sling/, icon: "sling", description: "Hurls stones. 1d4 bludgeoning." },
  { match: /flail|morningstar|morning star/, icon: "flail", description: "A spiked weapon on a chain or haft. 1d8." },
  { match: /trident/, icon: "trident", description: "A three-pronged spear. 1d8 piercing, or 1d10 with two hands (no shield)." },
  { match: /shield|buckler/, icon: "checked-shield", description: "Held on one arm to turn aside blows. The shield you start with is already in your AC." },
  { match: /chain ?mail|chain shirt|plate|splint|ring mail/, icon: "chain-mail", description: "Heavy metal armor. Strong protection, but noisy." },
  { match: /scale mail|breastplate|half plate/, icon: "scale-mail", description: "Medium armor of overlapping metal." },
  { match: /leather|hide armor|padded|armor|armour/, icon: "leather-armor", description: "Light armor that lets you move freely." },
  { match: /helm|helmet/, icon: "visored-helm", description: "Protects your head." },
  { match: /gauntlets?|gloves?/, icon: "gauntlet", description: "Protects your hands." },
  { match: /boots?|shoes?/, icon: "leather-boot", description: "Sturdy footwear." },
  { match: /cloak|cape|robe/, icon: "cloak", description: "Keeps off the weather, or hides you." },
  { match: /lute|lyre|harp|instrument/, icon: "lyre", description: "A musical instrument." },
  { match: /flute|pipes|recorder/, icon: "flute", description: "A wind instrument." },
  { match: /drum/, icon: "drum", description: "A percussion instrument." },
  { match: /rope|twine|cord/, icon: "rope-coil", description: "Useful for climbing, tying and hauling." },
  { match: /torch/, icon: "torch", description: "Burns for about an hour and lights the way." },
  { match: /lantern/, icon: "lantern-flame", description: "A steady light that is hard to blow out." },
  { match: /candle/, icon: "candle-light", description: "A small, dim light." },
  { match: /ration|bread|food|biscuit/, icon: "bread", description: "Food for the road." },
  { match: /meat|jerky|sausage/, icon: "meat", description: "Food for the road." },
  { match: /cheese/, icon: "cheese-wedge", description: "Food for the road." },
  { match: /waterskin|water|canteen/, icon: "water-flask", description: "Drinking water for the journey." },
  { match: /wine|brandy|spirits/, icon: "wine-bottle", description: "A bottle of something strong." },
  { match: /ale|beer|mead/, icon: "beer-stein", description: "A drink for the tavern." },
  { match: /map/, icon: "treasure-map", description: "Shows the way somewhere." },
  { match: /letter|envelope|missive/, icon: "envelope", description: "A written message." },
  { match: /note|journal|quill|ink/, icon: "scroll-quill", description: "Writing, or the means to write." },
  { match: /scroll|parchment|page/, icon: "scroll-unfurled", description: "Written pages. Some hold magic." },
  { match: /book|tome|ledger|grimoire/, icon: "book-cover", description: "A bound book." },
  { match: /key/, icon: "key", description: "Opens something." },
  { match: /crown|tiara|circlet/, icon: "crown", description: "A symbol of rank, and worth a fortune." },
  { match: /diamond ring|signet/, icon: "diamond-ring", description: "A valuable ring." },
  { match: /ring/, icon: "ring", description: "A ring, perhaps magical." },
  { match: /necklace|amulet|pendant|locket|talisman/, icon: "gem-pendant", description: "Worn around the neck. Might be magical." },
  { match: /gem|jewel|ruby|emerald|sapphire|diamond|pearl|opal|crystal shard/, icon: "gems", description: "A precious stone you can sell or trade." },
  { match: /wand/, icon: "crystal-wand", description: "A wand that channels magic." },
  { match: /orb|crystal ball/, icon: "crystal-ball", description: "A crystal sphere, often used for magic." },
  { match: /crowbar|prybar/, icon: "crowbar", description: "Gives advantage when forcing things open." },
  { match: /magnifying glass|lens/, icon: "magnifying-glass", description: "Helps you inspect small details." },
  { match: /spyglass|telescope/, icon: "spyglass", description: "Makes distant things look close." },
  { match: /compass/, icon: "compass", description: "Always points north." },
  { match: /herbs?|herbalism/, icon: "herbs-bundle", description: "Medicinal or alchemical plants." },
  { match: /bandage/, icon: "bandage-roll", description: "Dresses wounds." },
  { match: /mirror/, icon: "mirror-mirror", description: "A small reflective mirror." },
  { match: /dice|cards/, icon: "dice-six-faces-five", description: "For games of chance." },
  { match: /tent|bedroll/, icon: "camping-tent", description: "Shelter for a night outdoors." },
  { match: /feather|quill/, icon: "feather", description: "A feather." },
  { match: /backpack|knapsack|pack/, icon: "knapsack", description: "Carries your gear." },
  { match: /bag|sack|pouch|purse/, icon: "swap-bag", description: "A bag for carrying things." }
];

function singular(word: string): string {
  if (/ies$/.test(word) && word.length > 4) return `${word.slice(0, -3)}y`;
  if (/(?:s|x|ch|sh)es$/.test(word)) return word.slice(0, -2);
  if (/s$/.test(word) && !/(?:ss|'s|s')$/.test(word) && word.length > 3) return word.slice(0, -1);
  return word;
}

function keyFor(name: string): string {
  const words = name.split(" ");
  words[words.length - 1] = singular(words[words.length - 1] ?? "");
  return words.join(" ");
}

function parse(entry: string): { name: string; quantity: number; coin?: CoinKind } | null {
  let name = entry.trim().toLowerCase().replace(/\s+/g, " ");
  if (!name) return null;
  let quantity: number | null = null;
  let leadingCount = false;
  const trailing = name.match(/\s*(?:\((\d+)\)|[x×]\s*(\d+))$/);
  if (trailing) {
    quantity = Number(trailing[1] ?? trailing[2]);
    name = name.slice(0, trailing.index).trim();
  }
  const leading = name.match(/^(\d+)\s+/);
  if (leading && quantity === null) {
    quantity = Number(leading[1]);
    leadingCount = true;
    name = name.slice(leading[0].length);
  } else {
    const word = name.split(" ")[0] ?? "";
    if (word in NUMBER_WORDS && name.includes(" ")) {
      quantity ??= NUMBER_WORDS[word] ?? 1;
      leadingCount = true;
      name = name.slice(word.length + 1);
    }
  }
  name = name.replace(/^(?:the|some)\s+/, "");
  const coin = name.match(PURE_COIN);
  if (coin && quantity !== null) {
    return { name, quantity, coin: coin[1] ? METALS[coin[1]] : (coin[2] as CoinKind) };
  }
  if (leadingCount && quantity !== null && quantity > 1) name = keyFor(name);
  return { name, quantity: quantity ?? 1 };
}

// Magic items that change fight numbers (matches the game's own list).
const PROTECTION: { match: RegExp; icon: string; bonus: number }[] = [
  { match: /^cloak of protection$/, icon: "cloak", bonus: 1 },
  { match: /^ring of protection$/, icon: "ring", bonus: 1 },
  { match: /^bracers of defen[cs]e$/, icon: "gauntlet", bonus: 2 }
];

function describe(name: string): { icon: string; description: string } {
  const flat = PROTECTION.find((item) => item.match.test(name));
  if (flat) return { icon: flat.icon, description: `Magic: +${flat.bonus} AC while carried.` };
  const plus = /^\+([1-3])\s+(.+)$/.exec(name);
  if (plus) {
    const base = CATALOG.find((item) => item.match.test(plus[2]!));
    if (base) {
      const armour = /shield|buckler|mail|plate|splint|leather|hide|armou?r|breastplate|chain/.test(plus[2]!);
      const magic = armour ? `Magic: +${plus[1]} AC.` : `Magic: +${plus[1]} to hit and damage.`;
      return { icon: base.icon, description: `${magic} ${base.description}` };
    }
  }
  const found = CATALOG.find((item) => item.match.test(name));
  return found ? { icon: found.icon, description: found.description } : { icon: "swap-bag", description: "" };
}

const capitalise = (text: string) => text.charAt(0).toUpperCase() + text.slice(1);

export function inventorySlots(entries: string[], magic: MagicNotes = {}): InventorySlot[] {
  const coins = new Map<CoinKind, number>();
  const items = new Map<string, InventorySlot>();
  for (const entry of entries) {
    const parsed = parse(entry);
    if (!parsed) continue;
    if (parsed.coin) {
      coins.set(parsed.coin, (coins.get(parsed.coin) ?? 0) + parsed.quantity);
      continue;
    }
    const key = keyFor(parsed.name);
    const existing = items.get(key);
    if (existing) {
      existing.quantity += parsed.quantity;
    } else {
      const known = magic[parsed.name];
      items.set(key, {
        key, label: capitalise(parsed.name), quantity: parsed.quantity, ...describe(parsed.name),
        ...(known ? { description: known.note, rarity: known.rarity, attuned: known.attuned } : {})
      });
    }
  }
  const money = COIN_ORDER.filter((coin) => (coins.get(coin) ?? 0) > 0).map((coin) => ({
    key: coin,
    label: COINS[coin].label,
    quantity: coins.get(coin) ?? 0,
    icon: "two-coins",
    description: COINS[coin].description,
    coin
  }));
  return [...money, ...items.values()];
}


/** Extra AC from magic gear in the pack, counted like the game does in fights. */
export function magicArmor(entries: string[]): number {
  let armour = 0, shield = 0, flat = 0;
  for (const entry of entries) {
    const parsed = parse(entry);
    if (!parsed || parsed.coin) continue;
    const name = parsed.name;
    const protection = PROTECTION.find((item) => item.match.test(name));
    if (protection) { flat += protection.bonus; continue; }
    const plus = /^\+([1-3])\s+(.+)$/.exec(name);
    if (!plus) continue;
    const bonus = Number(plus[1]);
    if (/^(shield)$/.test(plus[2]!)) shield = Math.max(shield, bonus);
    else if (/^(armou?r|leather( armou?r)?|studded leather|hide( armou?r)?|chain shirt|chain ?mail|scale mail|breastplate|half plate|ring mail|splint|plate( armou?r)?)$/.test(plus[2]!)) armour = Math.max(armour, bonus);
  }
  return armour + shield + flat;
}
