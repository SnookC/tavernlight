import { expect, test } from "vitest";
import { goldIn } from "./purse";

test("a purse is counted in whole gold", () => {
  expect(goldIn('["rapier", "163 gp", "17 sp", "6 cp", "2 pp"]')).toBe(184);
  expect(goldIn('["silver bar", "arrows (20)"]')).toBe(0);
  expect(goldIn(undefined)).toBe(0);
  expect(goldIn("not json")).toBe(0);
});
