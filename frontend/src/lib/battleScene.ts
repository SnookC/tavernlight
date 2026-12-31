import type { Combatant } from "../types";

export type SceneTheme =
  | "forest" | "cave" | "dungeon" | "crypt" | "graveyard" | "town" | "tavern" | "road" | "swamp"
  | "snow" | "desert" | "shore" | "ship" | "mountain" | "castle" | "fire" | "deep" | "library" | "sky" | "pit";
export type Weather = "rain" | "storm" | "snow" | "fog" | null;

/** The same places that waters.py takes for "under water". */
const UNDER_WATER = /\bunder ?water\b|\b(?:under|beneath|below) the (?:\w+ )?(?:waves?|surface|water|sea|lake|river|ocean)\b|\b(?:sea|ocean|lake|river)[ -]?(?:floor|bed|bottom)\b|\bbottom of the (?:\w+ )?(?:sea|ocean|lake|river|harbou?r)\b|\bsubmerged\b/i;
export const underWater = (place: string): boolean => UNDER_WATER.test(place);

/** What a place looks like, from the words in its name. The most telling words come first. */
const THEMES: readonly (readonly [SceneTheme, RegExp])[] = [
  ["deep", UNDER_WATER],
  ["pit", /\b(fighting pits?|pit fights?|arenas?|colosseum|amphitheat\w+|gladiat\w+)\b/],
  ["sky", /\b(airships?|skyships?|cloud (?:castle|city|palace|island)|(?:among|above|over) the clouds|floating (?:island|castle|city))\b/],
  ["fire", /\b(lava|volcan\w*|hell|infern\w*|abyss\w*|burning)\b/],
  ["snow", /\b(snow\w*|ice|icy|icewind|frost\w*|frozen|glacier|tundra|winter)\b/],
  ["ship", /\b(ship|deck|galley|sloop|aboard)\b/],
  ["library", /\b(librar\w+|archives?|scriptorium|bookshop|reading room|study)\b/],
  ["tavern", /\b(inn|taverns?|alehouse|taproom|pub|common room|kitchen)\b/],
  ["graveyard", /\b(graveyard|cemetery|churchyard|barrows?|graves?)\b/],
  ["crypt", /\b(crypts?|tombs?|catacombs?|mausoleum|sepulch\w+|ossuary)\b/],
  ["cave", /\b(caves?|caverns?|grotto|underdark|mines?|tunnels?|burrow|lair|den|hideout)\b/],
  ["castle", /\b(castle|keep|throne|palace|manor|hall|temple|cathedral|shrine|abbey|tower|fort\w*|citadel)\b/],
  ["dungeon", /\b(dungeon|cells?|prison|gaol|jail|sewers?|vaults?|cellar|ruins?|corridor|chamber|labyrinth)\b/],
  ["swamp", /\b(swamp|marsh|mere|bog|fen|mire|bayou)\b/],
  ["desert", /\b(desert|dunes?|wastes?|sands|oasis|badlands)\b/],
  ["shore", /\b(beach|shore|coast\w*|harbou?r|docks?|cove|cliffs?|bay|island|lake|river\w*)\b/],
  ["forest", /\b(forests?|woods?|woodland|grove|thicket|jungle|glade|trees|wilds?)\b/],
  ["mountain", /\b(mountains?|peaks?|pass|ledge|crags?|summit|ridge|gorge|ravine|canyon)\b/],
  ["town", /\b(town|city|village|streets?|market|square|gate|gatehouse|alley|shop|guild|district|phandalin|neverwinter|waterdeep)\b/]
];

export function sceneTheme(place: string): SceneTheme {
  const text = place.toLowerCase();
  return THEMES.find(([, words]) => words.test(text))?.[0] ?? "road";
}

const INDOORS = new Set<SceneTheme>(["cave", "dungeon", "crypt", "tavern", "castle", "library", "deep"]);

/** How dark it is and what is falling from the sky. Neither matters under a roof. */
export function skyOver(theme: SceneTheme, time: string, weather: string): { dark: number; weather: Weather } {
  if (INDOORS.has(theme)) return { dark: 0, weather: null };
  const sky = weather.toLowerCase();
  const kind: Weather = /storm|thunder/.test(sky) ? "storm" : /rain|drizzle|shower/.test(sky) ? "rain"
    : /snow|sleet|blizzard/.test(sky) ? "snow" : /fog|mist/.test(sky) ? "fog" : null;
  const dark = { night: 0.45, evening: 0.22, dawn: 0.14 }[time.toLowerCase()] ?? 0;
  return { dark, weather: kind };
}

export type Spot = { x: number; y: number };
const COLUMNS = { party: { back: 12, front: 35 }, enemy: { front: 65, back: 88 } } as const;

/** Where each fighter stands, in percent of the map: the party faces its foes, back lanes behind. */
export function tokenSpots(combatants: readonly Combatant[]): Record<number, Spot> {
  const spots: Record<number, Spot> = {};
  for (const side of ["party", "enemy"] as const) {
    for (const lane of ["front", "back"] as const) {
      const rank = combatants.filter((item) => item.side === side && item.lane === lane);
      rank.forEach((item, index) => {
        const crowd = rank.length;
        const y = crowd === 1 ? 62 : 44 + (index * 40) / (crowd - 1);
        const stagger = crowd > 2 ? (index % 2 ? 5 : -5) : 0;
        spots[item.id] = { x: COLUMNS[side][lane] + (side === "party" ? stagger : -stagger), y };
      });
    }
  }
  return spots;
}

/** How full the ring around a token is. Foes only show roughly how hurt they are. */
export function healthShare(item: Pick<Combatant, "side" | "current_hp" | "max_hp" | "defeated">): number {
  if (item.defeated || item.current_hp <= 0) return 0;
  const share = item.current_hp / Math.max(1, item.max_hp);
  if (item.side === "party") return Math.round(Math.min(1, share) * 100);
  return share >= 1 ? 100 : share > 0.5 ? 72 : share > 0.25 ? 40 : 15;
}

/** A repeatable source of random numbers, so a place looks the same every time you fight there. */
export function seeded(text: string): () => number {
  let state = 2166136261;
  for (const letter of text) state = Math.imul(state ^ letter.charCodeAt(0), 16777619);
  return () => {
    state = (state + 0x6d2b79f5) | 0;
    let mixed = Math.imul(state ^ (state >>> 15), 1 | state);
    mixed = (mixed + Math.imul(mixed ^ (mixed >>> 7), 61 | mixed)) ^ mixed;
    return ((mixed ^ (mixed >>> 14)) >>> 0) / 4294967296;
  };
}
