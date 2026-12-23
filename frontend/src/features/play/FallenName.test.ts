import { expect, test } from "vitest";
import type { FallenHero } from "../../types";
import { fallenHeroName } from "./PlayScreen";

const dead = (name: string, role: string): FallenHero => ({ name, role, ancestry: "Human", character_class: "Rogue",
  level: 1, cause: "Killed by a wolf.", place: "Road", died_at: "2026-12-23T00:00:00Z" });

test("the header names the fallen hero while a successor is chosen", () => {
  expect(fallenHeroName([dead("Ash", "protagonist"), dead("Brin", "companion")])).toBe("Ash");
  expect(fallenHeroName([dead("Brin", "companion")])).toBeNull();
  expect(fallenHeroName(undefined)).toBeNull();
});
