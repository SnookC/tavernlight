import { expect, test } from "vitest";
import { conditionName, describeCondition, exhaustionLevel, readConditions } from "./conditions";

test("each condition explains what it does in plain words", () => {
  expect(describeCondition("poisoned")).toBe("Poisoned: Disadvantage on your attacks and checks. A short rest ends it.");
  expect(describeCondition("prone")).toBe("Prone: On the ground: disadvantage on attacks. Up close, attacks against you have advantage; from afar, disadvantage. Standing up ends it.");
  expect(describeCondition("mage_armor")).toBe("Mage Armor: defense of at least 13 + Dex.");
  expect(describeCondition("strange_glow")).toBe("Strange Glow");
});

test("reads stored conditions safely", () => {
  expect(readConditions('["poisoned","prone"]')).toEqual(["poisoned", "prone"]);
  expect(readConditions("oops")).toEqual([]);
});

test("a held foe explains the grip", () => {
  expect(describeCondition("grappled")).toContain("taken captive");
});

test("weapon mastery conditions explain themselves", () => {
  expect(describeCondition("sapped")).toMatch(/disadvantage on its next attack/);
  expect(describeCondition("vexing")).toMatch(/advantage on your next weapon attack/);
  expect(describeCondition("slowed")).toMatch(/can't get away/);
});

test("shows exhaustion by its level, and what that level costs", () => {
  expect(exhaustionLevel('{"exhaustion": 3}', '["exhausted"]')).toBe(3);
  expect(exhaustionLevel("{}", '["exhausted"]')).toBe(1);
  expect(exhaustionLevel('{"exhaustion": 3}', "[]")).toBe(0);
  expect(conditionName("exhausted", 3)).toBe("Exhausted 3");
  expect(conditionName("poisoned", 3)).toBe("Poisoned");
  expect(describeCondition("exhausted", 3)).toBe("Exhausted 3: −6 to checks, saves and attacks. A long rest takes one level away; level 6 is death.");
});
