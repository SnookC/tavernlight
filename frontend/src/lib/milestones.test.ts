import { expect, test } from "vitest";
import { milestoneLabel } from "./milestones";

test("progress counts toward the next level all the way to ten, in plain words", () => {
  expect(milestoneLabel(0)).toBe("1 milestone to level 2 (0 earned)");
  expect(milestoneLabel(6)).toBe("2 milestones to level 6 (6 earned)");
  expect(milestoneLabel(15)).toBe("1 milestone to level 10 (15 earned)");
  expect(milestoneLabel(16)).toBe("Top level reached (16 milestones)");
});
