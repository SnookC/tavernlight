import { expect, test } from "vitest";
import { weaponsIn } from "./weapons";

test("silvered weapons are weapons too", () => {
  expect(weaponsIn(["silvered longsword", "rope", "+1 dagger"])).toEqual(["silvered longsword", "+1 dagger"]);
});
