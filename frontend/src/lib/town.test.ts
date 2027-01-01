import { describe, expect, it } from "vitest";
import type { TownPlace, TownSheet } from "../types";
import { HIGH, layTown, spotsFor, WIDE } from "./town";

const place = (key: string, kind = "door", quarter = ""): TownPlace => ({
  key, name: key, kind, quarter, what: "", keeper: "", busy: false, shut: false, here: false, new: false, mine: false, trouble: "", notes: [], panel: "", opens: "", say: ""
});
const KINDS = ["inn", "market", "arms", "potions", "magic", "temple", "hall", "watch", "library", "bank", "theater", "pit", "stables", "harbor", "yard", "gone", "lair", "home"];
const town = (more: Partial<TownSheet> = {}): TownSheet => ({
  name: "", size: "city", water: "sea", seed: 2, hour: "morning", in_town: true,
  places: [...KINDS.map((kind) => place(`the ${kind}`, kind, "heart")), ...Array.from({ length: 14 }, (_, n) => place(`shop ${n}`)), ...Array.from({ length: 10 }, (_, n) => place(`farm ${n}`, "outside", "outside"))], ...more
});

describe("the town's sheet", () => {
  for (const water of ["", "river", "sea"] as const) it(`has room for everything, ${water || "far from any water"}`, () => {
    const sheet = town({ water });
    const at = spotsFor(sheet.places, water), spots = [...at.values()];
    expect(at.size).toBe(sheet.places.length);
    for (const [index, one] of spots.entries()) {
      expect(one.x).toBeGreaterThan(20); expect(one.x).toBeLessThan(WIDE - 20);
      expect(one.y).toBeGreaterThan(30); expect(one.y).toBeLessThan(HIGH - 10);
      for (const other of spots.slice(index + 1)) expect(Math.hypot(one.x - other.x, one.y - other.y)).toBeGreaterThanOrEqual(50);
    }
  });

  it("is the same town tomorrow, and another one somewhere else", () => {
    expect(layTown(town())).toEqual(layTown(town()));
    expect(layTown(town({ seed: 3 })).houses).not.toEqual(layTown(town()).houses);
  });

  it("leaves a shop where it was when another one opens", () => {
    const some = [place("elara's shop"), place("the spice exchange"), place("miller's house")];
    const before = spotsFor(some, ""), after = spotsFor([...some, place("a new bakery"), place("cartwright's end")], "");
    for (const one of some) expect(after.get(one.key)).toEqual(before.get(one.key));
  });

  it("keeps the houses off the streets and out from under the signs, and a village small", () => {
    const sheet = town(), plan = layTown(sheet);
    expect(plan.houses.length).toBeGreaterThan(40);
    for (const house of plan.houses) for (const spot of plan.at.values()) expect(Math.hypot(house.x - spot.x, house.y - spot.y + 10)).toBeGreaterThan(38);
    expect(layTown(town({ size: "village", places: [] })).houses.length).toBeLessThan(layTown(town({ places: [] })).houses.length / 2);
  });
});
