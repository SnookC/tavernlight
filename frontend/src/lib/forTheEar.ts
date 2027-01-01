import type { Encounter } from "../types";

const LONG = 10, MOST = 14; // sentences

/** A round of a fight as somebody would tell it across the table: what happened, without the sums. */
export function forTheEar(log: string): string {
  const said = log.replace(/\s*\([^()]*\)/g, "").split(/(?<=[.!?])\s+/).map((one) => one.trim())
    .filter((one) => one && !/^(?:Morale check|Deed earned|Win your)\b/.test(one));
  const told = said.length > LONG ? said.filter((one) => !/\bmiss(?:es|ed)?\b/.test(one)) : said;
  return told.slice(-MOST).join(" ");
}

const DICE = /^[^:\n]{1,80}:\s*\d*d\d+/; // "Combat (Weapon Attack): 1d20+3 -> [11] +3 = 14 vs DC 15: failure"

/** A round that was just fought. The scene often begins with the blows themselves, so they're told only once. */
export function roundForTheEar(scene: string, log: string[], next: string): string {
  const blows = log.map((one) => one.trim()).filter((one) => one && !DICE.test(one));
  const told = scene.split(/\n{2,}/).map((part) => part.trim()).filter(Boolean).map((part) => blows.includes(part) ? forTheEar(part) : part);
  const untold = blows.filter((one) => !scene.includes(one)).map(forTheEar);
  return [...told, ...untold, next].filter(Boolean).join("\n\n");
}

/** Whose turn is next, for somebody who isn't looking. "" when it's just over, null when there's no fight. */
export function nextInTheFight(encounter: Encounter | null | undefined): string | null {
  if (!encounter || encounter.moved_on) return null;
  if (encounter.status !== "active") return "";
  const who = encounter.by_hand?.on && encounter.by_hand.can ? encounter.by_hand.playing : "";
  return who ? `${who}, it's your turn.` : "It's your turn.";
}
