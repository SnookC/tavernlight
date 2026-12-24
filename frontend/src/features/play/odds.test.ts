import { expect, it } from "vitest";
import { rollInWords } from "./odds";

it("says which face the die has to show", () => {
  expect(rollInWords("1d20+1", 15)).toBe("Roll a 20-sided die and add 1. You need 14 or higher on the die: about 35% likely.");
  expect(rollInWords("1d20-1", 10)).toBe("Roll a 20-sided die and take off 1. You need 11 or higher on the die: about 50% likely.");
  expect(rollInWords("1d20", 20)).toContain("You need a 20 on the die: about 5% likely.");
});

it("knows two dice are better or worse than one", () => {
  expect(rollInWords("1d20+1", 12, "helped")).toBe("Roll two 20-sided dice, keep the higher and add 1. You need 11 or higher on the die: about 75% likely.");
  expect(rollInWords("1d20+1", 12, "hindered")).toContain("keep the lower and add 1. You need 11 or higher on the die: about 25% likely.");
  expect(rollInWords("1d20", 20, "hindered")).toContain("less than 5% likely");
});

it("is honest when it can't fail, can't work, or has more dice in it", () => {
  expect(rollInWords("1d20+9", 10)).toContain("You can't miss this one.");
  expect(rollInWords("1d20+2", 25)).toContain("Even a 20 falls short");
  expect(rollInWords("1d20+2", 15, "", true)).toContain("Reach 15 or more in total");
  expect(rollInWords("3d6", 12)).toBe("Reach 12 or more in total and it works.");
});
