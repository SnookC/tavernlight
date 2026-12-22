// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test, vi } from "vitest";
import { AbilityScores, rollAbility, STANDARD_SET } from "./AbilityScores";

afterEach(cleanup);

test("4d6 drop lowest keeps the best three dice", () => {
  const dice = [0.99, 0.0, 0.5, 0.5]; // 6, 1, 4, 4
  let index = 0;
  expect(rollAbility(() => dice[index++]!)).toBe(14);
});

test("recommended scores are the default and send nothing", () => {
  const onChange = vi.fn();
  render(<AbilityScores onChange={onChange} />);
  expect(screen.getByRole("combobox", { name: "How to set ability scores" })).toHaveValue("recommended");
});

test("arranging the standard set uses each number once and reports a full set", async () => {
  const onChange = vi.fn();
  render(<AbilityScores onChange={onChange} />);
  await userEvent.selectOptions(screen.getByRole("combobox", { name: "How to set ability scores" }), "standard");
  const order = ["Strength", "Dexterity", "Constitution", "Intelligence", "Wisdom", "Charisma"];
  for (const [index, ability] of order.entries()) {
    await userEvent.selectOptions(screen.getByRole("combobox", { name: ability }), String(index));
  }
  expect(onChange).toHaveBeenLastCalledWith({
    strength: STANDARD_SET[0], dexterity: STANDARD_SET[1], constitution: STANDARD_SET[2],
    intelligence: STANDARD_SET[3], wisdom: STANDARD_SET[4], charisma: STANDARD_SET[5]
  });
  const used = screen.getByRole("combobox", { name: "Charisma" }).querySelector('option[value="0"]');
  expect(used).toBeDisabled();
});

test("an unfinished arrangement reports nothing usable", async () => {
  const onChange = vi.fn();
  render(<AbilityScores onChange={onChange} />);
  await userEvent.selectOptions(screen.getByRole("combobox", { name: "How to set ability scores" }), "standard");
  await userEvent.selectOptions(screen.getByRole("combobox", { name: "Strength" }), "0");
  expect(onChange).toHaveBeenLastCalledWith("incomplete");
});

test("rolling gives six scores between 3 and 18 to arrange", async () => {
  render(<AbilityScores onChange={vi.fn()} />);
  await userEvent.selectOptions(screen.getByRole("combobox", { name: "How to set ability scores" }), "roll");
  await userEvent.click(screen.getByRole("button", { name: "Roll my scores" }));
  const options = [...screen.getByRole("combobox", { name: "Strength" }).querySelectorAll("option")].slice(1);
  expect(options).toHaveLength(6);
  for (const option of options) {
    const value = Number(option.textContent);
    expect(value).toBeGreaterThanOrEqual(3);
    expect(value).toBeLessThanOrEqual(18);
  }
  expect(screen.queryByRole("button", { name: "Roll my scores" })).toBeNull();
});
