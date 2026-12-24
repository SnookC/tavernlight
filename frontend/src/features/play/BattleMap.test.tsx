// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import type { Encounter } from "../../types";
import { EncounterPanel } from "./PlayScreen";

afterEach(cleanup);
beforeEach(() => { try { localStorage.clear(); } catch { /* no storage here */ } });

const base = { initiative: 5, armor_class: 13, conditions: [] as string[], death_successes: 0, death_failures: 0, defeated: false };
const encounter: Encounter = {
  id: 3, name: "Battle", status: "active", round_number: 1, current_combatant_id: 1, protagonist_combatant_id: 1,
  recent_events: [],
  combatants: [
    { ...base, id: 1, character_id: 7, name: "Mira", side: "party", lane: "front", max_hp: 20, current_hp: 20 },
    { ...base, id: 2, character_id: null, name: "Snag", side: "enemy", lane: "front", max_hp: 7, current_hp: 7, kind: "goblin" },
    { ...base, id: 3, character_id: null, name: "Grey", side: "enemy", lane: "back", max_hp: 11, current_hp: 11, kind: "wolf", conditions: ["prone"] }
  ],
  legal_actions: [{ id: "weapon_attack", label: "Weapon Attack", requires_target: true, target_type: "enemy", description: "Attack", resource: null }]
};
const scene = { place: "Neverwinter Wood", time: "night", weather: "light rain" };
const show = (over: Partial<Encounter> = {}, props = {}) => (
  <EncounterPanel encounter={{ ...encounter, ...over }} disabled={false} classes={{ 7: "Rogue" }} scene={scene}
    onAct={vi.fn(async () => undefined)} {...props} />
);

test("the fight is drawn as a map of the place, with a picture for each kind of foe", () => {
  const { container } = render(show());
  expect(container.querySelector(".battle-map")).toHaveAttribute("data-theme", "forest");
  const goblin = screen.getByRole("button", { name: /^Snag, unhurt/ });
  expect(goblin.querySelector(".token-art")).toHaveAttribute("data-icon", "goblin-head");
  expect(screen.getByRole("button", { name: /^Mira, 20 of 20 hit points, acting now/ })).toHaveClass("party", "acting");
});

test("clicking a token makes it the target, and the line below says how it is", async () => {
  const user = userEvent.setup();
  render(show());
  await user.click(screen.getByRole("button", { name: /^Grey/ }));
  expect(screen.getByRole("button", { name: /^Grey/ })).toHaveAttribute("aria-pressed", "true");
  expect(screen.getByRole("button", { name: /Weapon Attack/ })).toHaveTextContent("Target: Grey");
  expect(screen.getByRole("status", { name: "Selected fighter" })).toHaveTextContent(/Grey.*Unhurt.*back lane.*Prone/);
});

test("conditions are read out with the name", () => {
  render(show());
  expect(screen.getByRole("button", { name: "Grey, Prone, unhurt" })).toBeInTheDocument();
});

test("a hit shakes the token and floats the damage", () => {
  const { container, rerender } = render(show());
  expect(container.querySelector(".token-float")).toBeNull();
  rerender(show({ combatants: encounter.combatants.map((item) => item.id === 2 ? { ...item, current_hp: 2 } : item) }));
  expect(container.querySelector(".token-float.bad")).toHaveTextContent("−5");
  expect(screen.getByRole("button", { name: /^Snag/ })).toHaveClass("struck");
});

test("a player's own portrait is used for their token", () => {
  render(show({}, { portraits: { 7: "/mira.png" } }));
  expect(screen.getByRole("button", { name: /^Mira/ }).querySelector("img")).toHaveAttribute("src", "/mira.png");
});

test("the plain list is one click away and is remembered", async () => {
  const user = userEvent.setup();
  const { container, unmount } = render(show());
  await user.click(screen.getByRole("button", { name: "Show as a list" }));
  expect(container.querySelector(".battle-map")).toBeNull();
  expect(screen.getByText("back lane", { selector: "strong" })).toBeInTheDocument();
  unmount();
  const again = render(show());
  expect(again.container.querySelector(".battle-map")).toBeNull();
  await user.click(screen.getByRole("button", { name: "Show the map" }));
  expect(again.container.querySelector(".battle-map")).not.toBeNull();
});

test("the map has no automated accessibility problems", async () => {
  const { axe } = await import("vitest-axe");
  const { container } = render(show());
  expect((await axe(container)).violations).toEqual([]);
});
