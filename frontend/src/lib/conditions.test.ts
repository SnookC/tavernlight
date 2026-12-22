import { expect, test } from "vitest";
import { describeCondition, readConditions } from "./conditions";

test("each condition explains what it does in plain words", () => {
  expect(describeCondition("poisoned")).toBe("Poisoned: −2 to your attacks in fights and disadvantage on checks. A short rest ends it.");
  expect(describeCondition("prone")).toBe("Prone: −2 to attacks and −2 to defense in fights. Stand up to end it.");
  expect(describeCondition("mage_armor")).toBe("Mage Armor: defense of at least 13 + Dex.");
  expect(describeCondition("strange_glow")).toBe("Strange Glow");
});

test("reads stored conditions safely", () => {
  expect(readConditions('["poisoned","prone"]')).toEqual(["poisoned", "prone"]);
  expect(readConditions("oops")).toEqual([]);
});
