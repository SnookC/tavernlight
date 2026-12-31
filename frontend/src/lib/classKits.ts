/** What each class starts with when the inventory is left empty (the game's own class kits). */
export const CLASS_KITS: Record<string, string[]> = {
  Fighter: ["longsword", "shield", "chain mail", "healing potion"],
  Rogue: ["shortsword", "shortbow", "leather armor", "thieves' tools"],
  Cleric: ["mace", "shield", "scale mail", "holy symbol"],
  Wizard: ["quarterstaff", "spellbook", "component pouch"],
  Ranger: ["longbow", "shortsword", "leather armor", "healer's kit"],
  Barbarian: ["greataxe", "handaxe (2)", "explorer's pack"],
  Paladin: ["longsword", "shield", "chain mail", "holy symbol"],
  Sorcerer: ["light crossbow", "component pouch", "dagger (2)"],
  Warlock: ["light crossbow", "leather armor", "arcane focus", "dagger (2)"],
  Druid: ["quarterstaff", "leather armor", "wooden shield", "druidic focus"],
  Monk: ["shortsword", "dart (10)"],
  Bard: ["dagger (2)", "leather armor", "lute", "healing potion"]
};

/** The pack that each class sets out with: light, rope, food and the rest (backend: goods.PACK_OF). */
export const CLASS_PACKS: Record<string, string> = {
  Barbarian: "an explorer's pack", Bard: "an entertainer's pack", Cleric: "a priest's pack", Druid: "an explorer's pack",
  Fighter: "a dungeoneer's pack", Monk: "an explorer's pack", Paladin: "a priest's pack", Ranger: "an explorer's pack",
  Rogue: "a burglar's pack", Sorcerer: "a dungeoneer's pack", Warlock: "a scholar's pack", Wizard: "a scholar's pack"
};
