import { expect, test } from "vitest";
import { edgeNote, luckPoints } from "./luck";

const hero = (level: number, sheet: object) => ({ role: "protagonist", level, resources_json: JSON.stringify(sheet) });

test("a Lucky hero has their proficiency bonus in luck points, less what's spent", () => {
  expect(luckPoints(hero(1, { feats: ["lucky"] }))).toBe(2);
  expect(luckPoints(hero(5, { feats: ["lucky"], luck_used: 1 }))).toBe(2);
  expect(luckPoints(hero(1, { feats: ["lucky"], luck_used: 5 }))).toBe(0);
  expect(luckPoints(hero(1, { feats: ["alert"] }))).toBe(0);
  expect(luckPoints(undefined)).toBe(0);
});

test("the dice dialog says why there are two dice", () => {
  expect(edgeNote("Mara", "")).toBe("Advantage (Mara): roll two d20s and keep the higher.");
  expect(edgeNote("Prone, Vex", "")).toBe("Advantage (Prone, Vex): roll two d20s and keep the higher.");
  expect(edgeNote("", "Shooting in melee")).toBe("Disadvantage (Shooting in melee): roll two d20s and keep the lower.");
  expect(edgeNote("", "poisoned")).toBe("Disadvantage (Poisoned): roll two d20s and keep the lower.");
  expect(edgeNote("Mara", "poisoned")).toBe("Advantage (Mara) and disadvantage (Poisoned) cancel out: one ordinary roll.");
  expect(edgeNote("", "")).toBe("");
});
