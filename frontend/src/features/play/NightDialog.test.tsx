// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test, vi } from "vitest";
import { NightDialog, type NightTally } from "./NightDialog";

afterEach(cleanup);

const tally: NightTally = {
  moves: 12, fights_won: 2, fights_other: 1, loot: ["14 sp", "old map"],
  quests_done: ["Clear the mill"], quests_new: ["Follow the map"], deeds: ["First Blood"],
  levels: ["Mira reaches level 2 (Rogue)."], backup: "manual-2026-12-23.db"
};

test("tonight's tally, the backup and what happens next time", async () => {
  const onClose = vi.fn();
  const { container } = render(<NightDialog tally={tally} onClose={onClose} />);
  expect(screen.getByRole("heading", { name: "Tonight at the table" })).toBeInTheDocument();
  expect(screen.getByText("12 moves · 2 fights won · 1 other fight")).toBeInTheDocument();
  expect(screen.getByText("Clear the mill")).toBeInTheDocument();
  expect(screen.getByText("Mira reaches level 2 (Rogue).")).toBeInTheDocument();
  expect(screen.getByText(/14 sp, old map/)).toBeInTheDocument();
  expect(screen.getByText(/Backed up as manual-2026-12-23.db/)).toBeInTheDocument();
  expect(screen.getByText(/the GM will open with a recap of tonight/)).toBeInTheDocument();
  const { axe } = await import("vitest-axe");
  expect((await axe(container)).violations).toEqual([]);
  await userEvent.click(screen.getByRole("button", { name: "Good night" }));
  expect(onClose).toHaveBeenCalled();
});

test("a quiet night says so", () => {
  render(<NightDialog tally={{ ...tally, moves: 0, fights_won: 0, fights_other: 0, loot: [], quests_done: [],
    quests_new: [], deeds: [], levels: [], backup: "" }} onClose={vi.fn()} />);
  expect(screen.getByText("A quiet night: nothing much happened.")).toBeInTheDocument();
});
