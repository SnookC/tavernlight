import type { TownPlace, TownSheet } from "../types";

/** The sheet that the town is drawn on. */
export const WIDE = 1000;
export const HIGH = 760;
export type Spot = { x: number; y: number };
export type SmallHouse = Spot & { wide: number; turn: number; tone: number; lit: boolean };
export type TownPlan = { wall: Spot[]; gates: Spot[]; roads: string[]; houses: SmallHouse[]; trees: Spot[]; at: Map<string, Spot> };

const MIDDLE: Spot = { x: 500, y: 350 };
const spot = ([x, y]: readonly [number, number]): Spot => ({ x, y });

/** Where the thing that a town has one of stands. */
const OF_KIND: Record<string, Spot> = Object.fromEntries(Object.entries({
  market: [500, 350], inn: [418, 308], hall: [582, 308], potions: [418, 410], bank: [582, 410], theater: [500, 446], gone: [500, 262],
  temple: [512, 176], library: [392, 200], magic: [618, 205], home: [300, 236], lair: [716, 480],
  arms: [378, 506], watch: [508, 540], pit: [620, 508], stables: [796, 300], yard: [76, 196]
} as const).map(([key, at]) => [key, spot(at)]));
const HARBOR: Record<TownSheet["water"], Spot> = { sea: spot([500, 652]), river: spot([640, 636]), "": spot([800, 430]) };
const IN_A_STREET: Spot[] = ([
  [330, 300], [330, 418], [668, 300], [668, 418], [240, 306], [240, 424], [748, 236], [752, 410], [690, 238], [304, 480],
  [334, 188], [566, 130], [676, 168], [236, 246], [450, 236], [560, 232], [560, 494], [446, 482], [744, 346], [262, 368], [572, 562], [340, 556]
] as const).map(spot);
const OUTSIDE: Spot[] = ([
  [80, 64], [206, 48], [330, 40], [694, 40], [824, 62], [936, 96], [936, 214], [930, 470], [60, 430], [66, 560], [926, 576], [180, 592], [60, 316]
] as const).map(spot);
const BY_THE_WATER: Spot[] = ([[330, 660], [690, 656], [200, 650], [820, 652]] as const).map(spot);
const BY_THE_ROAD: Spot[] = ([[160, 704], [330, 716], [820, 700], [600, 716]] as const).map(spot);

/** The same number for the same words, whoever asks. */
export function hash(text: string): number {
  let sum = 2166136261;
  for (const letter of text) sum = Math.imul(sum ^ letter.codePointAt(0)!, 16777619);
  return sum >>> 0;
}

/** Dice that fall the same way every time for the same town. */
export function diceFor(seed: number): () => number {
  let state = (seed * 2654435761) >>> 0;
  return () => {
    state = (state + 0x6d2b79f5) >>> 0;
    let t = state;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

const far = (a: Spot, b: Spot) => Math.hypot(a.x - b.x, a.y - b.y);

/** Everybody gets a spot of their own, and keeps it: by what it is, and else by its name. */
export function spotsFor(places: TownPlace[], water: TownSheet["water"]): Map<string, Spot> {
  const at = new Map<string, Spot>(), taken: Spot[] = [];
  const free = (one: Spot) => taken.every((other) => far(one, other) >= 50);
  const give = (place: TownPlace, one: Spot) => { at.set(place.key, one); taken.push(one); };
  const later: TownPlace[] = [];
  for (const place of places) {
    const own = place.kind === "harbor" ? HARBOR[water] : place.quarter === "outside" ? undefined : OF_KIND[place.kind];
    if (own && free(own)) give(place, own); else later.push(place);
  }
  for (const place of later) {
    const outside = place.quarter === "outside", afloat = place.kind === "harbor" && water === "sea";
    const row = outside ? [...OUTSIDE, ...(water ? [] : BY_THE_ROAD)] : afloat ? BY_THE_WATER : IN_A_STREET;
    const first = hash(place.key) % row.length;
    for (let step = 0; step < row.length; step += 1) {
      const one = row[(first + step) % row.length]!;
      if (free(one)) { give(place, one); break; }
    }
  }
  return at;
}

const SIZE = { village: 0.84, town: 0.92, city: 1 } as const;

function inside(point: Spot, wall: Spot[], part: number): boolean {
  let within = false;
  for (let i = 0, j = wall.length - 1; i < wall.length; j = i, i += 1) {
    const a = { x: MIDDLE.x + (wall[i]!.x - MIDDLE.x) * part, y: MIDDLE.y + (wall[i]!.y - MIDDLE.y) * part };
    const b = { x: MIDDLE.x + (wall[j]!.x - MIDDLE.x) * part, y: MIDDLE.y + (wall[j]!.y - MIDDLE.y) * part };
    if (a.y > point.y !== b.y > point.y && point.x < ((b.x - a.x) * (point.y - a.y)) / (b.y - a.y) + a.x) within = !within;
  }
  return within;
}

/** The whole sheet, drawn from the town's own number: the same streets every time. */
export function layTown(town: TownSheet): TownPlan {
  const dice = diceFor(town.seed + 17);
  const size = SIZE[town.size];
  const wall = Array.from({ length: 18 }, (_, index): Spot => {
    const angle = (index / 18) * Math.PI * 2, rough = 0.95 + dice() * 0.1;
    return { x: MIDDLE.x + Math.cos(angle) * 352 * size * rough, y: MIDDLE.y + Math.sin(angle) * 246 * size * rough };
  });
  const gates: Spot[] = [{ x: MIDDLE.x + 352 * size, y: 358 }, { x: MIDDLE.x - 352 * size, y: 358 }, { x: 452, y: MIDDLE.y - 246 * size }];
  const roads = ["M0 372Q160 340 320 358T680 358 1000 340", "M470 0Q438 90 452 200T470 330"];
  if (town.water !== "sea") { gates.push({ x: 444, y: MIDDLE.y + 246 * size }); roads.push("M470 372Q440 460 444 560T420 760"); }
  const at = spotsFor(town.places, town.water), stands = [...at.values()];
  const open = (one: Spot) => Math.abs(one.y - 358) > 24 && !(one.y < 340 && Math.abs(one.x - 452) < 20) && !(one.y > 372 && town.water !== "sea" && Math.abs(one.x - 446) < 20) && far(one, MIDDLE) > 62;
  const houses: SmallHouse[] = [];
  for (let y = 120; y < 600; y += 31) for (let x = 150; x < 860; x += 35) {
    const one = { x: x + (dice() - 0.5) * 13 + ((y / 31) % 2 ? 16 : 0), y: y + (dice() - 0.5) * 10 };
    const wide = 17 + dice() * 8, turn = (dice() - 0.5) * 18, tone = Math.floor(dice() * 4), lit = dice() < 0.4, thin = dice() < (town.size === "village" ? 0.62 : town.size === "town" ? 0.25 : 0.07);
    if (!thin && inside(one, wall, 0.93) && open(one) && stands.every((other) => far(one, { x: other.x, y: other.y - 10 }) > 40)) houses.push({ ...one, wide, turn, tone, lit });
  }
  const trees: Spot[] = [];
  for (let tries = 0; tries < 220 && trees.length < 64; tries += 1) {
    const one = { x: 14 + dice() * 972, y: 20 + dice() * (town.water === "sea" ? 560 : town.water ? 570 : 720) };
    if (!inside(one, wall, 1.09) && Math.abs(one.y - 358) > 34 && Math.abs(one.x - 452) > 34 && stands.every((other) => far(one, other) > 52) && trees.every((other) => far(one, other) > 24)) trees.push(one);
  }
  return { wall, gates, roads, houses, trees: trees.sort((a, b) => a.y - b.y), at };
}

/** "a boathouse", once you're on your way there, is the boathouse. */
export const thePlace = (spot: string) => spot.replace(/^an? /i, "the ");
