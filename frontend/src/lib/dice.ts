import type { RollResult } from "../types";

const SIDES = new Set([4, 6, 8, 10, 12, 20, 100]);

/** Notation that makes the 3D dice land on the server's roll, e.g. "1d20@17". */
export function diceNotation(roll: RollResult): string | null {
  const match = /(\d*)d(\d+)/i.exec(roll.formula);
  if (!match || !roll.rolls.length) return null;
  const sides = Number(match[2]);
  if (!SIDES.has(sides) || roll.rolls.some((value) => value < 1 || value > sides)) return null;
  return `${roll.rolls.length}d${sides}@${roll.rolls.join(",")}`;
}

export type RollHeadline = { title: string; tone: "success" | "failure" | "critical" | "critical-fail"; math: string };

export function rollHeadline(roll: RollResult): RollHeadline {
  const success = roll.outcome.toLowerCase().startsWith("success");
  const d20 = /d20/i.test(roll.formula);
  const keepHigh = /kh1/i.test(roll.formula);
  const keepLow = /kl1/i.test(roll.formula);
  const kept = roll.rolls.length > 1
    ? (keepHigh ? Math.max(...roll.rolls) : keepLow ? Math.min(...roll.rolls) : success ? Math.max(...roll.rolls) : Math.min(...roll.rolls))
    : roll.rolls[0];
  const modifier = roll.modifier > 0 ? ` + ${roll.modifier}` : roll.modifier < 0 ? ` − ${Math.abs(roll.modifier)}` : "";
  const dice = roll.rolls.length > 1 ? `(${roll.rolls.join(", ")})` : `${roll.rolls[0] ?? ""}`;
  if (!d20 && (roll.dc === null || roll.dc <= 1)) {
    // Damage or healing dice: there's nothing to beat, only a total.
    return { title: `Rolled ${roll.total}`, tone: "success", math: `(${roll.rolls.join(", ")})${modifier} = ${roll.total}` };
  }
  const versus = roll.dc === null ? "" : ` vs DC ${roll.dc}`;
  const math = modifier ? `${dice}${modifier} = ${roll.total}${versus}` : `Rolled ${roll.total}${versus}`;
  if (d20 && kept === 20) return { title: "Natural 20!", tone: "critical", math };
  if (d20 && kept === 1) return { title: "Natural 1", tone: "critical-fail", math };
  return { title: success ? "Success" : "Failure", tone: success ? "success" : "failure", math };
}

/** A fight action's die that has nothing to beat (Dodge, Rage, Bless): resolved without a roll. */
export function isAutomaticRoll(roll: { formula: string; dc: number | null; ability?: string }): boolean {
  return (roll.ability === undefined || roll.ability === "Combat") && /^1d20$/i.test(roll.formula.trim())
    && roll.dc !== null && roll.dc <= 1;
}

/** One line for the story and the header: "(9, 16) + 7 = 23 vs DC 12: success". */
export function rollSummary(result: RollResult): string {
  const modifier = result.modifier > 0 ? ` + ${result.modifier}` : result.modifier < 0 ? ` - ${Math.abs(result.modifier)}` : "";
  const kept = /kh1|kl1/i.test(result.formula);
  const dice = kept ? `(${result.rolls.join(", ")})` : result.rolls.join(" + ");
  if (!/d20/i.test(result.formula) && (result.dc === null || result.dc <= 1)) {
    return `${dice}${modifier} = ${result.total}`;  // damage or healing
  }
  const dc = result.dc === null ? "" : ` vs DC ${result.dc}`;
  const plain = !modifier && result.rolls.length === 1;  // "14 vs DC 10", not "14 = 14 vs DC 10"
  return `${plain ? result.total : `${dice}${modifier} = ${result.total}`}${dc}: ${result.outcome}`;
}

/** "Dexterity saving throw", "Strength (Athletics) check" or "Intelligence check". */
export function checkTitle(ability: string, skill: string | null | undefined): string {
  const saving = /sav/i.test(`${ability} ${skill ?? ""}`);
  if (saving) return `${ability.split(/\s+/)[0]} saving throw`;
  return `${ability}${skill ? ` (${skill})` : ""} check`;
}
