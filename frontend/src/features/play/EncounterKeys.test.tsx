// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import type { Encounter } from "../../types";
import { EncounterPanel } from "./PlayScreen";

afterEach(cleanup);

const encounter: Encounter = {
  id: 3, name: "Battle with Bandits", status: "active", round_number: 1,
  current_combatant_id: 10, protagonist_combatant_id: 10, recent_events: [],
  combatants: [
    { id: 10, character_id: 2, name: "Mira", side: "party", lane: "front", initiative: 11, max_hp: 9,
      current_hp: 9, armor_class: 14, conditions: [], death_successes: 0, death_failures: 0, defeated: false },
    { id: 11, character_id: null, name: "Bandit", side: "enemy", lane: "front", initiative: 10, max_hp: 11,
      current_hp: 11, armor_class: 12, conditions: [], death_successes: 0, death_failures: 0, defeated: false }
  ],
  legal_actions: [
    { id: "weapon_attack", label: "Weapon Attack", requires_target: true, target_type: "enemy",
      description: "Attack", resource: null },
    { id: "dodge", label: "Dodge", requires_target: false, target_type: "none", description: "Dodge", resource: null }
  ]
};

test("number keys pick fight actions", () => {
  const onAct = vi.fn(async () => undefined);
  render(<EncounterPanel encounter={encounter} disabled={false} onAct={onAct} />);
  expect(screen.getByRole("button", { name: /Weapon Attack/ })).toHaveTextContent("1");
  fireEvent.keyDown(window, { key: "2" });
  expect(onAct).toHaveBeenCalledWith(3, "dodge", null, null, null);
  fireEvent.keyDown(window, { key: "1" });
  expect(onAct).toHaveBeenLastCalledWith(3, "weapon_attack", 11, null, null);
});

test("number keys do nothing while typing or when the panel is busy", () => {
  const onAct = vi.fn(async () => undefined);
  const { rerender } = render(<><input aria-label="notes" /><EncounterPanel encounter={encounter} disabled={false} onAct={onAct} /></>);
  fireEvent.keyDown(screen.getByLabelText("notes"), { key: "1" });
  expect(onAct).not.toHaveBeenCalled();
  rerender(<><input aria-label="notes" /><EncounterPanel encounter={encounter} disabled onAct={onAct} /></>);
  fireEvent.keyDown(window, { key: "1" });
  expect(onAct).not.toHaveBeenCalled();
});

test("the fight panel has no automated accessibility problems", async () => {
  const { axe } = await import("vitest-axe");
  const { container } = render(<EncounterPanel encounter={encounter} disabled={false} onAct={vi.fn(async () => undefined)} />);
  expect((await axe(container)).violations).toEqual([]);
});

test("the fight header says how dangerous it looks", () => {
  render(<EncounterPanel encounter={{ ...encounter, danger: "Deadly" }} disabled={false} onAct={vi.fn(async () => undefined)} />);
  expect(screen.getByText("Deadly fight")).toHaveAttribute("title", "How these foes measure up against your party");
});

test("the whole fight can be read back", async () => {
  const { default: userEvent } = await import("@testing-library/user-event");
  const user = userEvent.setup();
  render(<EncounterPanel encounter={{ ...encounter, recent_events: ["Bandit ducks."],
    log: ["Mira hits Bandit for 4 damage.", "Bandit ducks."] }} disabled={false} onAct={vi.fn(async () => undefined)} />);
  await user.click(screen.getByText("Whole fight (2 lines)"));
  expect(screen.getByRole("list", { name: "Whole fight" })).toHaveTextContent("Mira hits Bandit for 4 damage.");
});

test("a spell can be cast with a higher slot", () => {
  const onAct = vi.fn(async () => undefined);
  const withSpell: Encounter = {
    ...encounter,
    legal_actions: [{ id: "magic_missile", label: "Magic Missile", requires_target: true, target_type: "enemy",
      description: "Auto damage", resource: "Level 1 slot · 4 remaining", slot_levels: [1, 2, 3] }]
  };
  render(<EncounterPanel encounter={withSpell} disabled={false} onAct={onAct} />);
  fireEvent.change(screen.getByLabelText("Magic Missile slot level"), { target: { value: "3" } });
  fireEvent.click(screen.getByRole("button", { name: /Magic Missile/ }));
  expect(onAct).toHaveBeenCalledWith(3, "magic_missile", 11, null, 3);
});

test("an attack shows what will tilt its roll", () => {
  const tilted: Encounter = {
    ...encounter,
    legal_actions: [{ id: "weapon_attack", label: "Weapon Attack", requires_target: true, target_type: "enemy",
      description: "Attack", resource: null, edge: "Disadvantage: Shooting in melee" }]
  };
  render(<EncounterPanel encounter={tilted} disabled={false} onAct={vi.fn(async () => undefined)} />);
  expect(screen.getByText("Disadvantage: Shooting in melee")).toBeInTheDocument();
});

test("an action that only works on some foes says so and waits for one of them", () => {
  const onAct = vi.fn(async () => undefined);
  const mixed: Encounter = {
    ...encounter,
    combatants: [...encounter.combatants.map((c) => c.id === 11 ? { ...c, name: "Troll" } : c),
      { id: 12, character_id: null, name: "Bandit", side: "enemy", lane: "front", initiative: 9, max_hp: 11,
        current_hp: 11, armor_class: 12, conditions: [], death_successes: 0, death_failures: 0, defeated: false }],
    legal_actions: [{ id: "hold_person", label: "Hold Person", requires_target: true, target_type: "enemy",
      description: "Paralyse a person", resource: null, only_targets: [12] }]
  };
  render(<EncounterPanel encounter={mixed} disabled={false} onAct={onAct} />);
  const button = screen.getByRole("button", { name: /Hold Person/ });
  expect(button).toBeDisabled();
  expect(button).toHaveTextContent("Won't work on Troll");
  fireEvent.keyDown(window, { key: "1" });
  expect(onAct).not.toHaveBeenCalled();
});

test("a bow held up close says how to get clear", () => {
  const cornered: Encounter = {
    ...encounter,
    legal_actions: [
      { id: "weapon_attack", label: "Weapon Attack", requires_target: true, target_type: "enemy",
        description: "Attack", resource: null, edge: "Disadvantage: Shooting in melee" },
      { id: "disengage", label: "Disengage", requires_target: false, target_type: "none", description: "Back out", resource: null }
    ]
  };
  render(<EncounterPanel encounter={cornered} disabled={false} onAct={vi.fn(async () => undefined)} />);
  expect(screen.getByText(/Disengage to the back lane/)).toBeInTheDocument();
});

test("no such hint when nothing is shot up close", () => {
  render(<EncounterPanel encounter={encounter} disabled={false} onAct={vi.fn(async () => undefined)} />);
  expect(screen.queryByText(/Disengage to the back lane/)).not.toBeInTheDocument();
});

test("a rogue is pointed at Cunning Action instead", () => {
  const rogue: Encounter = {
    ...encounter,
    legal_actions: [
      { id: "weapon_attack", label: "Weapon Attack", requires_target: true, target_type: "enemy",
        description: "Attack", resource: null, edge: "Disadvantage: Shooting in melee" },
      { id: "disengage", label: "Disengage", requires_target: false, target_type: "none", description: "Back out", resource: null },
      { id: "cunning_action", label: "Cunning Action", requires_target: false, target_type: "none", description: "Slip away", resource: null }
    ]
  };
  render(<EncounterPanel encounter={rogue} disabled={false} onAct={vi.fn(async () => undefined)} />);
  expect(screen.getByText(/Cunning Action slips you to the back lane/)).toBeInTheDocument();
});

test("the player can take everybody's turns, and sees whose turn it is", async () => {
  const onPlayAll = vi.fn(async () => undefined);
  const { rerender } = render(<EncounterPanel encounter={{ ...encounter, by_hand: { on: false, can: true, hero: "Mira", playing: "Mira" } }}
    disabled={false} onAct={vi.fn()} onPlayAll={onPlayAll} />);
  expect(screen.queryByText(/You're playing|Your turn:/)).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole("checkbox", { name: /Play the whole party/ }));
  expect(onPlayAll).toHaveBeenCalledWith(true);
  rerender(<EncounterPanel encounter={{ ...encounter, by_hand: { on: true, can: true, hero: "Mira", playing: "Odo" } }}
    disabled={false} onAct={vi.fn()} onPlayAll={onPlayAll} />);
  expect(screen.getByText(/You're playing/)).toHaveTextContent("You're playing Odo now");
});

test("somebody alone isn't asked", () => {
  render(<EncounterPanel encounter={{ ...encounter, by_hand: { on: false, can: false, hero: "Mira", playing: "Mira" } }}
    disabled={false} onAct={vi.fn()} onPlayAll={vi.fn()} />);
  expect(screen.queryByRole("checkbox", { name: /whole party/ })).not.toBeInTheDocument();
});
