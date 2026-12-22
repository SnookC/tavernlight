const ORDINALS: Record<string, string> = { "1": "1st", "2": "2nd", "3": "3rd" };
const NAMES: Record<string, string> = { hunters_mark: "Hunter's Mark" };

export function actionName(id: string): string {
  return NAMES[id] ?? id.split("_").map((word) => word.charAt(0).toUpperCase() + word.slice(1)).join(" ");
}

function record(value: unknown): Record<string, unknown> {
  return value && typeof value === "object" && !Array.isArray(value) ? (value as Record<string, unknown>) : {};
}

/** Label/value rows for a character's tracked resources, in the order a player reads a sheet. */
export function readResources(json: string): [string, string][] {
  let parsed: Record<string, unknown>;
  try {
    parsed = record(JSON.parse(json));
  } catch {
    return [];
  }
  const rows: [string, string][] = [];
  if (parsed.inspiration === true) rows.push(["Inspiration", "Yes: spend it on a roll"]);
  if (typeof parsed.hit_dice === "number") rows.push(["Hit dice", String(parsed.hit_dice)]);
  const slots = Object.entries(record(parsed.spell_slots));
  if (slots.length > 0) {
    rows.push(["Spell slots left", slots.map(([level, left]) => `${ORDINALS[level] ?? `${level}th`}: ${String(left)}`).join(" · ")]);
  }
  const uses = Object.entries(record(parsed.class_uses));
  if (uses.length > 0) rows.push(["Uses left", uses.map(([id, left]) => `${actionName(id)}: ${String(left)}`).join(" · ")]);
  const actions = Array.isArray(parsed.class_actions) ? parsed.class_actions.filter((item): item is string => typeof item === "string") : [];
  if (actions.length > 0) rows.push(["Actions & spells", actions.map(actionName).join(", ")]);
  return rows;
}
