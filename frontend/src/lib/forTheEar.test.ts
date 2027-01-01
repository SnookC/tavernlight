import { expect, it } from "vitest";
import type { Encounter } from "../types";
import { forTheEar, nextInTheFight, roundForTheEar } from "./forTheEar";

it("tells a round without the sums", () => {
  expect(forTheEar("Mira hits Ogre for 14 damage. Sable throws up a Shield, and the blow glances off (level 1 slot). Morale check: 1 vs DC 10. With half their side down, Ogre breaks and flees."))
    .toBe("Mira hits Ogre for 14 damage. Sable throws up a Shield, and the blow glances off. With half their side down, Ogre breaks and flees.");
});

it("leaves out the misses when there's a lot to tell", () => {
  const long = Array.from({ length: 6 }, (_, n) => `Goblin ${n} misses Mira. Goblin ${n} hits Odo for 3 damage.`).join(" ");
  expect(forTheEar(long)).not.toContain("misses");
  expect(forTheEar(long).match(/hits/g)).toHaveLength(6);
  expect(forTheEar("")).toBe("");
});

it("says whose turn is next", () => {
  const fight = { status: "active", by_hand: { on: true, can: true, hero: "Mira", playing: "Odo" } } as unknown as Encounter;
  expect(nextInTheFight(fight)).toBe("Odo, it's your turn.");
  expect(nextInTheFight({ ...fight, by_hand: { ...fight.by_hand!, on: false } })).toBe("It's your turn.");
  expect(nextInTheFight({ ...fight, status: "victory" })).toBe("");
  expect(nextInTheFight({ ...fight, status: "victory", moved_on: true })).toBeNull();
  expect(nextInTheFight(null)).toBeNull();
});

it("tells the blows once, and never the dice", () => {
  const dice = "Combat (Weapon Attack): 1d20+3 -> [11] +3 = 14 vs DC 15: failure";
  const blows = "Sable misses Snag. Sable throws up a Shield (level 1 slot).";
  expect(roundForTheEar(`${blows}\n\nRain runs off the roof.`, [dice, blows], "It's your turn."))
    .toBe("Sable misses Snag. Sable throws up a Shield.\n\nRain runs off the roof.\n\nIt's your turn.");
  expect(roundForTheEar("", [dice, blows], "")).toBe("Sable misses Snag. Sable throws up a Shield.");
  expect(roundForTheEar("", [dice], "Odo, it's your turn.")).toBe("Odo, it's your turn.");
});
