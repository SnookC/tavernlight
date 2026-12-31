// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import { AbilityScores, COSTS, POINTS } from "./AbilityScores";
import { HeroManager } from "./HeroManager";
import { missing } from "./OwnBackground";

afterEach(cleanup);

it("puts a background together and sends it", async () => {
  const user = userEvent.setup();
  const onCreate = vi.fn().mockResolvedValue(undefined);
  render(<HeroManager heroes={[]} onCreate={onCreate} onUpdate={vi.fn()} onDelete={vi.fn()} />);
  await user.click(screen.getByRole("button", { name: "Create hero" }));
  await user.type(screen.getByLabelText("Hero name"), "Wren");
  await user.selectOptions(screen.getByLabelText("Background"), "own");
  expect(screen.getByRole("button", { name: "Add Hero" })).toBeDisabled();
  await user.type(screen.getByLabelText("What were you before?"), "Lighthouse keeper");
  for (const one of ["Constitution", "Wisdom", "Strength"]) await user.click(screen.getByRole("checkbox", { name: one }));
  expect(screen.getByRole("checkbox", { name: "Charisma" })).toBeDisabled();
  await user.click(screen.getByRole("checkbox", { name: "Perception" }));
  expect(screen.getByRole("status")).toHaveTextContent("Choose 1 more skill.");
  await user.click(screen.getByRole("checkbox", { name: "Nature" }));
  await user.selectOptions(screen.getByLabelText(/^Origin feat/), "tough");
  await user.selectOptions(screen.getByLabelText("A tool you know"), "carpenter");
  await user.selectOptions(screen.getByLabelText("Ability increases"), "wisdom constitution");
  await user.click(screen.getByRole("button", { name: "Add Hero" }));
  expect(onCreate).toHaveBeenCalledWith(expect.objectContaining({
    background: "own", raise_two: "wisdom", raise_one: "constitution",
    own_background: { name: "Lighthouse keeper", abilities: ["constitution", "wisdom", "strength"], skills: ["Perception", "Nature"], feat: "tough", tool: "carpenter" }
  }));
});

it("says what is missing", () => {
  expect(missing({ name: " ", abilities: [], skills: [], feat: "alert", tool: "" })).toMatch(/name/);
  expect(missing({ name: "Monk", abilities: ["wisdom"], skills: [], feat: "alert", tool: "" })).toBe("Choose 2 more abilities.");
  expect(missing({ name: "Monk", abilities: ["wisdom", "strength", "charisma"], skills: ["Nature", "Arcana"], feat: "alert", tool: "" })).toBe("");
});

it("buys ability scores with 27 points", async () => {
  const user = userEvent.setup();
  const onChange = vi.fn();
  render(<AbilityScores onChange={onChange} />);
  await user.selectOptions(screen.getByLabelText("How to set ability scores"), "points");
  for (const one of ["Strength", "Dexterity", "Constitution"]) await user.selectOptions(screen.getByLabelText(one), "15");
  expect(3 * COSTS[15]!).toBe(POINTS);
  expect(screen.getByRole("status")).toHaveTextContent("0 of 27 points left.");
  expect(onChange).toHaveBeenLastCalledWith({ strength: 15, dexterity: 15, constitution: 15, intelligence: 8, wisdom: 8, charisma: 8 });
  expect(screen.getAllByRole("option", { name: "9 (1 pts)" }).at(-1)).toBeDisabled();
});
