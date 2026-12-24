import { actionName } from "./resources";

const EFFECTS: Record<string, string> = {
  poisoned: "Disadvantage on your attacks and checks. A short rest ends it.",
  frightened: "Disadvantage on your attacks and checks. A short rest ends it.",
  raging: "+2 weapon damage and half damage from blows until the fight ends.",
  wild_shape: "In beast form: hits come off the beast's HP first, and you fight with its bite or claws (a wolf, then a black bear from level 4 and a brown bear from level 8).",
  blinded: "Disadvantage on your attacks, and attacks against you have advantage.",
  prone: "On the ground: disadvantage on attacks. Up close, attacks against you have advantage; from afar, disadvantage. Standing up ends it.",
  restrained: "Disadvantage on attacks, and attacks against you have advantage.",
  stunned: "Loses its next turn, and attacks against it have advantage.",
  paralyzed: "Can't move: turns are lost until a save shakes it off. Attacks have advantage, and a hit from up close is critical.",
  reckless: "Attacked recklessly: foes have advantage against you until your next turn.",
  in_darkness: "Fighting in the dark with no light and no darkvision: disadvantage on your attacks, and foes who see in the dark have advantage. A torch or lantern in anyone's pack fixes it.",
  seared: "Seared by radiant light: a vampire can't heal on its next turn.",
  surprised: "Caught off guard: rolled initiative with disadvantage.",
  hidden: "Out of sight: foes look for someone else, and your next attack has advantage. Attacking gives you away.",
  wounded: "Badly hurt after a lost fight. A long rest clears it.",
  blessed: "+1d4 to attacks and saving throws.",
  inspired: "Bardic Inspiration: a die to add when your next roll falls short.",
  mage_armor: "defense of at least 13 + Dex.",
  shielded: "+5 defense.",
  dodging: "Attacks against you have disadvantage.",
  chilled: "Chilled by a shadow's touch: −2 to attacks until the fight ends.",
  terrified: "Terrified: disadvantage on attacks. A Wisdom save at the end of each round shakes it off.",
  ablaze: "On fire: burned again at the start of each of its turns.",
  confused: "Confused: each turn it may do nothing or swing at whoever is nearest, until a save clears its head.",
  sleeping: "Asleep or dazed: loses its turns until hurt or shaken awake. A hit from up close is critical.",
  exposed: "Outlined in light: attacks against it have advantage.",
  hindered: "Disadvantage on its next attacks.",
  hasted: "Quickened: +2 defense and one more weapon attack each turn, until the fight ends.",
  corroded: "Metal armour eaten away: −1 AC until the fight ends.",
  sapped: "Reeling from a blow: disadvantage on its next attack.",
  vexing: "You have the foe's measure: advantage on your next weapon attack.",
  slowed: "Hobbled: if its side breaks and runs, it can't get away.",
  opened: "Reeling from a crushing blow: attacks against it have advantage until its next turn ends.",
  envenomed: "Poison on the blade: the next hit deals 2d8 more, and the foe must save or be poisoned.",
  grappled: "Held fast: it has to fight whoever holds it, and if its side breaks it is taken captive."
};

/** Exhaustion has levels 1 to 6, kept in the hero's resources; old saves count as level 1. */
export function exhaustionLevel(resourcesJson: string, conditionsJson: string): number {
  if (!readConditions(conditionsJson).includes("exhausted")) return 0;
  try {
    const level = Number(JSON.parse(resourcesJson || "{}")?.exhaustion);
    return Number.isFinite(level) && level >= 1 ? Math.min(6, Math.floor(level)) : 1;
  } catch {
    return 1;
  }
}

export function conditionName(condition: string, level = 0): string {
  return condition === "exhausted" ? `Exhausted ${Math.max(1, level)}` : actionName(condition);
}

/** "Poisoned: Disadvantage on your attacks and checks." — or just the name for conditions with no rule. */
export function describeCondition(condition: string, level = 0): string {
  if (condition === "exhausted") {
    const steps = Math.max(1, level);
    return `${conditionName(condition, steps)}: −${steps * 2} to checks, saves and attacks. A long rest takes one level away; level 6 is death.`;
  }
  const name = actionName(condition);
  const effect = EFFECTS[condition];
  return effect ? `${name}: ${effect}` : name;
}

export function readConditions(json: string): string[] {
  try {
    const parsed: unknown = JSON.parse(json);
    return Array.isArray(parsed) ? parsed.filter((item): item is string => typeof item === "string") : [];
  } catch {
    return [];
  }
}
