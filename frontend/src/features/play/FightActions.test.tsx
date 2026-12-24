// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import type { Encounter } from "../../types";
import { FightActions } from "./FightActions";

afterEach(cleanup);
beforeEach(() => localStorage.clear());

const act = (id: string, label: string, more = {}) => ({ id, label, requires_target: false, target_type: "none", description: "", resource: null, ...more });
const spell = (id: string, label: string, level: number, more = {}) => act(id, label, { group: "spells", spell_level: level, ...more });
const fight = (actions: object[]) => ({
  id: 7, name: "Fight", status: "active", round_number: 1, current_combatant_id: 1, protagonist_combatant_id: 1, recent_events: [],
  combatants: [{ id: 2, name: "Ogre", side: "enemy", lane: "front", conditions: [], defeated: false }], legal_actions: actions
}) as unknown as Encounter;

function show(actions: object[]) {
  const onAct = vi.fn(async () => undefined);
  render(<FightActions encounter={fight(actions)} disabled={false} targetId={2} allyTargetId={1} heroLane="back" onAct={onAct} />);
  return onAct;
}

test("spells stand apart from other actions, with their levels as tabs", async () => {
  const user = userEvent.setup();
  const onAct = show([act("weapon_attack", "Weapon Attack"), spell("fire_bolt", "Fire Bolt", 0), spell("shatter", "Shatter", 2),
    spell("magic_missile", "Magic Missile", 1), spell("again_flaming_sphere", "Roll the Sphere", 2)]);
  const spells = screen.getByRole("group", { name: "Spells" });
  expect(within(spells).queryByText("Weapon Attack")).toBeNull();
  await user.click(within(spells).getByRole("button", { name: "Level 1" }));
  expect(within(spells).getByText("Magic Missile")).toBeInTheDocument();
  expect(within(spells).queryByText("Shatter")).toBeNull();
  expect(within(spells).getByText("Roll the Sphere")).toBeInTheDocument();
  await user.click(within(spells).getByRole("button", { name: /Magic Missile/ }));
  expect(onAct).toHaveBeenCalledWith(7, "magic_missile", null, null, null);
});

test("a fighter without spells sees one plain list, with number keys", async () => {
  const user = userEvent.setup();
  const onAct = show([act("weapon_attack", "Weapon Attack"), act("dodge", "Dodge")]);
  expect(screen.queryByRole("group", { name: "Spells" })).toBeNull();
  await user.keyboard("2");
  expect(onAct).toHaveBeenCalledWith(7, "dodge", null, null, null);
});

test("a path's moves stand under its name, and what anyone can do comes last", async () => {
  const user = userEvent.setup();
  const onAct = vi.fn(async () => undefined);
  render(<FightActions encounter={fight([act("dodge", "Dodge", { group: "tactics" }), act("weapon_attack", "Weapon Attack"),
    act("trip_attack", "Trip Attack", { group: "path" })])} disabled={false} targetId={2} allyTargetId={1} pathName="Battle Master" onAct={onAct} />);
  expect(within(screen.getByRole("group", { name: "Battle Master" })).getByText("Trip Attack")).toBeInTheDocument();
  expect(within(screen.getByRole("group", { name: "Anyone can" })).getByText("Dodge")).toBeInTheDocument();
  await user.keyboard("1");
  expect(onAct).toHaveBeenLastCalledWith(7, "weapon_attack", null, null, null);
  await user.keyboard("3");
  expect(onAct).toHaveBeenLastCalledWith(7, "dodge", null, null, null);
});

test("a second Cunning Strike effect goes along with the first", async () => {
  const user = userEvent.setup();
  const onAct = show([act("cunning_trip", "Cunning Strike: Trip", { also: [{ id: "cunning_withdraw", label: "Withdraw (1d6 less)" }] })]);
  await user.selectOptions(screen.getByLabelText("Cunning Strike: Trip: a second effect"), "cunning_withdraw");
  await user.click(screen.getByRole("button", { name: /Cunning Strike: Trip/ }));
  expect(onAct).toHaveBeenCalledWith(7, "cunning_trip", null, null, null, "cunning_withdraw");
});
