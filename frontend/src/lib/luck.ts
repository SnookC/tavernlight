type Sheet = { role: string; level: number; resources_json: string };

/** Luck points a Lucky hero has left today: as many as their proficiency bonus. */
export function luckPoints(hero?: Sheet): number {
  if (!hero) return 0;
  try {
    const sheet = JSON.parse(hero.resources_json || "{}") as { feats?: string[]; luck_used?: number };
    if (!sheet.feats?.includes("lucky")) return 0;
    return Math.max(0, 2 + Math.floor((hero.level - 1) / 4) - Number(sheet.luck_used ?? 0));
  } catch {
    return 0;
  }
}

/** A Diviner's Portent dice still to be used, each a d20 that has already been rolled. */
export function portents(hero?: Sheet): number[] {
  if (!hero) return [];
  try {
    const sheet = JSON.parse(hero.resources_json || "{}") as { subclass?: string; portents?: unknown };
    if (sheet.subclass !== "divination" || !Array.isArray(sheet.portents)) return [];
    return sheet.portents.map(Number).filter((value) => value >= 1 && value <= 20).sort((a, b) => b - a);
  } catch {
    return [];
  }
}

const capital = (text: string) => text.charAt(0).toUpperCase() + text.slice(1);

/** Why this roll has two dice, or why it doesn't after all. */
export function edgeNote(helpedBy: string, hinderedBy: string): string {
  const good = capital(helpedBy);
  const bad = capital(hinderedBy);
  if (good && bad) return `Advantage (${good}) and disadvantage (${bad}) cancel out: one ordinary roll.`;
  if (good) return `Advantage (${good}): roll two d20s and keep the higher.`;
  if (bad) return `Disadvantage (${bad}): roll two d20s and keep the lower.`;
  return "";
}
