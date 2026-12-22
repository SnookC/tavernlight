import { expect, test } from "vitest";
import { milestoneLabel } from "./milestones";

test("progress counts toward the next level all the way to ten", () => {
  expect(milestoneLabel(0)).toBe("Milestones: 0 · level 2 at 1");
  expect(milestoneLabel(6)).toBe("Milestones: 6 · level 6 at 8");
  expect(milestoneLabel(15)).toBe("Milestones: 15 · level 10 at 16");
  expect(milestoneLabel(16)).toBe("Milestones: 16 · top level reached");
});
