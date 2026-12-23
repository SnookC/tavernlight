import { describe, expect, it, test } from "vitest";
import { checkTitle, diceNotation, rollHeadline, rollSummary } from "./dice";

const roll = (formula: string, rolls: number[], extra: Partial<{ modifier: number; total: number; dc: number | null; outcome: string }> = {}) => ({
  id: 1, pending_roll_id: 1, formula, rolls, modifier: 3, total: rolls[0]! + 3, dc: 15, outcome: "success", reason: "", ...extra
});

test("dice notation lands the dice on the server's numbers", () => {
  expect(diceNotation(roll("1d20+3", [17]))).toBe("1d20@17");
  expect(diceNotation(roll("2d20kh1+3", [4, 17]))).toBe("2d20@4,17");
  expect(diceNotation(roll("1d8+2", [5]))).toBe("1d8@5");
  expect(diceNotation(roll("3d6", [1, 2, 6]))).toBe("3d6@1,2,6");
  expect(diceNotation(roll("1d7", [3]))).toBeNull();
  expect(diceNotation(roll("1d20", [25]))).toBeNull();
});

test("headline names the outcome and natural 20s and 1s", () => {
  expect(rollHeadline(roll("1d20+3", [17]))).toEqual({ title: "Success", tone: "success", math: "17 + 3 = 20 vs DC 15" });
  expect(rollHeadline(roll("1d20+3", [20])).title).toBe("Natural 20!");
  expect(rollHeadline(roll("1d20+3", [1], { outcome: "failure", total: 4 }))).toMatchObject({ title: "Natural 1", tone: "critical-fail" });
  expect(rollHeadline(roll("1d20-1", [9], { modifier: -1, total: 8, outcome: "failure" })).math).toBe("9 − 1 = 8 vs DC 15");
});

test("plain rolls read naturally", () => {
  expect(rollHeadline(roll("1d20", [10], { modifier: 0, total: 10, outcome: "failure" })).math).toBe("Rolled 10 vs DC 15");
});

test("an inspired roll keeps the higher die even when it still fails", () => {
  const failed = roll("2d20kh1+3", [1, 9], { total: 12, outcome: "failure" });
  expect(rollHeadline(failed).title).toBe("Failure");
  const crit = roll("2d20kh1+3", [20, 2], { total: 23, outcome: "success" });
  expect(rollHeadline(crit).title).toBe("Natural 20!");
});

test("a damage or healing roll with no DC reads as a total, not a success", () => {
  const blast = roll("2d10", [4, 7], { modifier: 0, total: 11, dc: null });
  expect(rollHeadline(blast)).toEqual({ title: "Rolled 11", tone: "success", math: "(4, 7) = 11" });
  const oldSave = roll("1d10", [8], { modifier: 0, total: 8, dc: 1 });  // saved before the fix
  expect(rollHeadline(oldSave).math).toBe("(8) = 8");
});

test("rolls that can't fail are automatic", async () => {
  const { isAutomaticRoll } = await import("./dice");
  expect(isAutomaticRoll({ formula: "1d20", dc: 1, ability: "Combat" })).toBe(true);
  expect(isAutomaticRoll({ formula: "1d20+5", dc: 13, ability: "Combat" })).toBe(false);
  expect(isAutomaticRoll({ formula: "1d10", dc: 1, ability: "Combat" })).toBe(false);  // healing dice matter
  expect(isAutomaticRoll({ formula: "1d20", dc: 1, ability: "Dexterity" })).toBe(false);
});

test("the one-line roll summary keeps only the die that counts", async () => {
  const { rollSummary } = await import("./dice");
  expect(rollSummary(roll("2d20kh1+7", [9, 16], { modifier: 7, total: 23, dc: 12 }))).toBe("(9, 16) + 7 = 23 vs DC 12: success");
  expect(rollSummary(roll("1d20+3", [14], { total: 17, dc: 15 }))).toBe("14 + 3 = 17 vs DC 15: success");
  expect(rollSummary(roll("2d6", [3, 4], { modifier: 0, total: 7, dc: null }))).toBe("3 + 4 = 7");
});

describe("checkTitle", () => {
  it("names a saving throw as one", () => {
    expect(checkTitle("Dexterity", "Saving Throw")).toBe("Dexterity saving throw");
    expect(checkTitle("Wisdom saving throw", null)).toBe("Wisdom saving throw");
  });
  it("names a skill check", () => {
    expect(checkTitle("Strength", "Athletics")).toBe("Strength (Athletics) check");
    expect(checkTitle("Intelligence", null)).toBe("Intelligence check");
  });
});

test("a single die with no modifier isn't written as '14 = 14'", () => {
  expect(rollSummary(roll("1d20", [14], { modifier: 0, total: 14, dc: 10 }))).toBe("14 vs DC 10: success");
  expect(rollSummary(roll("1d20+5", [14], { modifier: 5, total: 19, dc: 10 }))).toBe("14 + 5 = 19 vs DC 10: success");
});
