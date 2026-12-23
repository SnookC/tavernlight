// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";
import { SkillsList, skillBonus } from "./SkillsList";

afterEach(cleanup);

const hero = {
  level: 5, strength: 16, dexterity: 14, constitution: 12, intelligence: 10, wisdom: 13, charisma: 8,
  skills_json: JSON.stringify(["Athletics", "Perception"]), saves_json: JSON.stringify(["strength", "constitution"])
};

test("skill bonuses use the ability and proficiency", () => {
  expect(skillBonus(hero, "Athletics")).toBe(6); // +3 Str, +3 proficiency at level 5
  expect(skillBonus(hero, "Stealth")).toBe(2); // +2 Dex, not proficient
  expect(skillBonus(hero, "Perception")).toBe(4); // +1 Wis, +3
});

test("the list marks proficient skills and saves", () => {
  render(<SkillsList character={hero} />);
  expect(screen.getByText("Athletics").closest("li")).toHaveTextContent("+6");
  expect(screen.getByText("Athletics").closest("li")).toHaveClass("proficient");
  expect(screen.getByText("Deception").closest("li")).toHaveTextContent("−1");
  expect(screen.getByText("Strength save").closest("li")).toHaveTextContent("+6");
  expect(screen.getByText("Wisdom save").closest("li")).toHaveTextContent("+1");
});

test("the game's own bonuses win and Expertise is starred", () => {
  render(<SkillsList character={hero} sheet={{ bonuses: { Stealth: 9 }, expertise: ["Stealth"] }} />);
  const stealth = screen.getByText("Stealth").closest("li")!;
  expect(stealth).toHaveTextContent("+9");
  expect(stealth.querySelector("abbr")).toHaveAttribute("title", "Expertise: double proficiency");
});
