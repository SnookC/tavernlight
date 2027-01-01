import type { CombatActionOption, Combatant, Encounter } from "../types";

/** What somebody means who says what they do in a fight, in their own words. */
export type FightMove = { action: CombatActionOption; target: number | null; words: string; lane?: "front" | "back" };

const SMALL = new Set("a an the my your his her its their i i'll i'm me to at on in of with and then now it them him by for from into up out this that please let's let us go do use using try again some one".split(" "));
const ORDER: Record<string, number> = { first: 0, second: 1, third: 2, fourth: 3, other: 1, last: -1 };
const MEANS: [RegExp, string[]][] = [
  [/\b(?:end (?:my |the )?turn|i'?m done|that's (?:it|all)|pass|nothing(?: else)?|wait for (?:it|them))\b/, ["end_turn", "dodge"]],
  [/\b(?:run away|flee|get out of here|escape|retreat|let's run)\b/, ["flee"]],
  [/\b(?:surrender|give up|lay down my)\b/, ["surrender"]],
  [/\b(?:drink|potion)\b/, ["drink_potion"]],
  [/\b(?:hide|sneak out of sight|duck behind)\b/, ["cunning_hide", "hide"]],
  [/\b(?:dodge|defend|keep my guard|parry everything)\b/, ["patient_defense", "dodge"]],
  [/\b(?:step back|fall back|move back|behind the others|step forward|move up|to the front|close in)\b/, ["move_lane"]],
  [/\b(?:grapple|grab hold|wrestle)\b/, ["grapple"]],
  [/\b(?:shove|push|knock (?:him|her|it|them) (?:down|over))\b/, ["shove"]],
  [/\b(?:attack|hit|strike|stab|slash|shoot|swing|cut|smash|charge|lunge|fire at|fight|kill|finish)\b/, ["weapon_attack"]],
];

const plain = (text: string) => text.toLowerCase().replace(/[’]/g, "'").replace(/[^a-z0-9' ]+/g, " ").replace(/\s+/g, " ").trim();
const words = (text: string) => plain(text).split(" ").filter((word) => word && !SMALL.has(word));
const root = (word: string) => word.replace(/(?:ing|ed|es|s)$/, "");

/** The longest name of an action that's all there. "Ray of Frost" beats "Frost", and "fire" alone isn't Fire Bolt. */
function named(said: string, actions: CombatActionOption[]): CombatActionOption | null {
  const heard = new Set(words(said).map(root));
  let best: CombatActionOption | null = null, most = 0;
  for (const action of actions) {
    if (action.id === "improvise" || action.id === "weapon_attack") continue;
    const name = words(action.label).map(root);
    const letters = name.join("").length;
    if (name.length && name.every((word) => heard.has(word)) && letters > most) { best = action; most = letters; }
  }
  return best;
}

function targetOf(said: string, side: Combatant[], chosen: number | null): number | null {
  const up = side.filter((one) => !one.defeated && one.current_hp > 0);
  if (!up.length) return null;
  const text = ` ${plain(said)} `;
  const called = up.filter((one) => words(one.name).some((word) => word.length > 2 && text.includes(` ${word} `)) || words(one.name).some((word) => text.includes(` ${word}s `)));
  const among = called.length ? called : up;
  const which = Object.keys(ORDER).find((word) => text.includes(` ${word} `));
  if (which && among.length > 1) return (ORDER[which]! < 0 ? among[among.length - 1] : among[ORDER[which]!])?.id ?? among[0]!.id;
  const share = (one: Combatant) => one.current_hp / Math.max(1, one.max_hp);
  if (/\b(?:weakest|wounded|hurt|bloodied|nearly dead)\b/.test(text)) return [...among].sort((a, b) => share(a) - share(b))[0]!.id;
  if (/\b(?:strongest|biggest|leader|boss|big one|captain|chief)\b/.test(text)) return [...among].sort((a, b) => b.max_hp - a.max_hp)[0]!.id;
  if (called.length) return called.find((one) => one.id === chosen)?.id ?? called[0]!.id;
  return up.find((one) => one.id === chosen)?.id ?? up[0]!.id;
}

export function inAFight(said: string, encounter: Encounter, chosen: number | null = null): FightMove | null {
  const text = plain(said);
  if (!text) return null;
  const actions = encounter.legal_actions;
  const by = (id: string) => actions.find((one) => one.id === id);
  let action = named(said, actions);
  if (!action) for (const [means, ids] of MEANS) {
    if (!means.test(text)) continue;
    action = ids.map(by).find(Boolean) ?? null;
    if (action) break;
  }
  action ??= by("improvise") ?? null;
  if (!action) return null;
  const enemies = encounter.combatants.filter((one) => one.side === "enemy");
  const party = encounter.combatants.filter((one) => one.side === "party");
  const me = party.find((one) => one.id === encounter.protagonist_combatant_id);
  let target: number | null = null;
  if (action.requires_target) {
    if (action.target_type === "enemy") {
      const open = action.only_targets ? enemies.filter((one) => action!.only_targets!.includes(one.id)) : enemies;
      target = targetOf(said, open, chosen);
    } else {
      const named_ = party.find((one) => words(one.name).some((word) => word.length > 2 && ` ${text} `.includes(` ${word} `)));
      const worst = [...party].filter((one) => !one.defeated || one.current_hp <= 0).sort((a, b) => a.current_hp / Math.max(1, a.max_hp) - b.current_hp / Math.max(1, b.max_hp))[0];
      target = (/\b(?:me|myself)\b/.test(text) ? me?.id : undefined) ?? named_?.id ?? worst?.id ?? null;
    }
  } else if (action.id === "improvise") target = targetOf(said, enemies, chosen);
  return { action, target, words: said.trim(), ...(action.id === "move_lane" ? { lane: /\b(?:back|behind|away)\b/.test(text) ? "back" as const : "front" as const } : {}) };
}

const COMMON = new Set(["improvise", "move_lane", "study", "help", "shove", "grapple", "surrender", "demand_surrender", "disengage", "dodge", "hide", "flee"]);

/** What somebody could say, for somebody who doesn't know yet: a blow, then what only they can do, then what anyone can. */
export function sayable(actions: CombatActionOption[], most = 10): string[] {
  const own = actions.filter((one) => one.id !== "weapon_attack" && !COMMON.has(one.id));
  const anyone = ["dodge", "hide", "flee"].flatMap((id) => actions.filter((one) => one.id === id));
  const blow = actions.filter((one) => one.id === "weapon_attack");
  return [...blow, ...own.slice(0, most - blow.length - anyone.length), ...anyone].map((one) => one.label);
}
