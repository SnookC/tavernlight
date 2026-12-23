import { actionName } from "./resources";

const EFFECTS: Record<string, string> = {
  poisoned: "−2 to your attacks in fights and disadvantage on checks. A short rest ends it.",
  frightened: "−2 to your attacks in fights and disadvantage on checks. A short rest ends it.",
  exhausted: "−2 to your attacks in fights and disadvantage on checks. A long rest ends it.",
  raging: "+2 weapon damage and half damage from blows until the fight ends.",
  wild_shape: "In beast form: hits come off the beast's HP first, and you fight with its bite or claws (a wolf, then a black bear from level 4 and a brown bear from level 8).",
  blinded: "−2 to attacks and −2 to defense in fights.",
  prone: "−2 to attacks and −2 to defense in fights. Stand up to end it.",
  restrained: "−2 to attacks and −2 to defense in fights.",
  stunned: "−2 to defense in fights; a stunned foe loses its next turn.",
  paralyzed: "−2 to defense in fights.",
  reckless: "Attacked recklessly: foes get +2 to hit you until your next turn.",
  in_darkness: "Fighting in the dark with no light and no darkvision: −2 to hit. A torch or lantern in anyone's pack fixes it.",
  seared: "Seared by radiant light: a vampire can't heal on its next turn.",
  surprised: "Caught off guard: loses its first turn of the fight.",
  hidden: "Out of sight: foes look for someone else, and your next attack has advantage. Attacking gives you away.",
  wounded: "Badly hurt after a lost fight. A long rest clears it.",
  blessed: "+2 to attacks.",
  inspired: "+2 to attacks.",
  mage_armor: "defense of at least 13 + Dex.",
  shielded: "+5 defense.",
  dodging: "+2 defense.",
  chilled: "Chilled by a shadow's touch: −2 to attacks until the fight ends.",
  sapped: "Reeling from a blow: −2 to its next attack.",
  vexing: "You have the foe's measure: advantage on your next weapon attack.",
  slowed: "Hobbled: if its side breaks and runs, it can't get away.",
  grappled: "Held fast: it has to fight whoever holds it, and if its side breaks it is taken captive."
};

/** "Poisoned: −2 to your attacks in fights." — or just the name for conditions with no rule. */
export function describeCondition(condition: string): string {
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
