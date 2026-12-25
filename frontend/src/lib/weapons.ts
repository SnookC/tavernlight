/** Weapons a hero can fight with (the same list as the game's weapon table). */
export const WEAPONS: readonly string[] = [
  "dagger",
  "club",
  "sling",
  "dart",
  "whip",
  "sickle",
  "light hammer",
  "handaxe",
  "javelin",
  "mace",
  "quarterstaff",
  "spear",
  "shortsword",
  "scimitar",
  "shortbow",
  "hand crossbow",
  "light crossbow",
  "longsword",
  "rapier",
  "battleaxe",
  "warhammer",
  "flail",
  "morningstar",
  "war pick",
  "trident",
  "longbow",
  "greatclub",
  "heavy crossbow",
  "glaive",
  "halberd",
  "pike",
  "lance",
  "greataxe",
  "greatsword",
  "maul",
  "pistol",
  "musket",
  "psychic blade"
];

const PLUS = /^(?:\+[1-3]\s+|silver(?:ed)?\s+)+/;

/** "+1 Longsword (2)" -> "+1 longsword": the item's name as the game stores it. */
export function itemName(entry: string): string {
  return entry.replace(/\s*\(\d+\)\s*$/, "").trim().toLowerCase();
}

/** The weapons in a pack, in pack order (the first is the one the hero fights with). */
export function weaponsIn(entries: string[], magic: readonly string[] = []): string[] {
  return entries.map(itemName).filter((name) => magic.includes(name) || WEAPONS.includes(name.replace(PLUS, "")));
}
