// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";
import type { Encounter } from "../../types";
import { EncounterOutcome } from "./PlayScreen";

afterEach(cleanup);

const base: Encounter = {
  id: 1, name: "Battle with Orcs", status: "victory", round_number: 3, current_combatant_id: null,
  protagonist_combatant_id: 1, legal_actions: [], recent_events: [], combatants: []
};

test("a won fight shows rounds, damage, crits and what was found", () => {
  render(<EncounterOutcome encounter={{ ...base, summary: {
    rounds: 3, damage: [{ name: "Kael", dealt: 43 }, { name: "Wren", dealt: 12 }], crits: 1, found: ["12 sp", "healing potion"]
  } }} />);
  expect(screen.getByText("Victory — the way forward is open.")).toBeInTheDocument();
  const summary = screen.getByLabelText("Fight summary");
  expect(summary).toHaveTextContent("3 rounds");
  expect(summary).toHaveTextContent("Kael 43");
  expect(summary).toHaveTextContent("Wren 12");
  expect(summary).toHaveTextContent("1 critical hit");
  expect(summary).toHaveTextContent("Found 12 sp, healing potion");
});

test("a finished fight can be read back", () => {
  render(<EncounterOutcome encounter={{ ...base, log: ["Kael hits Orc 1 for 13 damage."] }} />);
  expect(screen.getByText("Read the whole fight")).toBeInTheDocument();
});

test("older fights without a summary still show the banner", () => {
  render(<EncounterOutcome encounter={base} />);
  expect(screen.queryByLabelText("Fight summary")).toBeNull();
});

test("a bout is won or lost in words of its own", () => {
  const bout = { name: "Lump", rung: 10, bet: 5, purse: 150, pays: 100, won: false };
  render(<EncounterOutcome encounter={{ ...base, status: "defeat", bout }} />);
  expect(screen.getByText(/The bout is Lump's/)).toBeInTheDocument();
  expect(screen.queryByText(/the fight is lost/i)).toBeNull();
});
