// @vitest-environment jsdom
import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import type { BastionView } from "../../types";
import { BastionDialog } from "./BastionDialog";
import { BastionPanel } from "./BastionPanel";

afterEach(cleanup);

const catalog = [
  { key: "garden", name: "Garden", level: 5, order: "harvest", what: "Grows food.", always: "", why_not: "" },
  { key: "smithy", name: "Smithy", level: 5, order: "craft", what: "Forges arms.", always: "", why_not: "" },
  { key: "library", name: "Library", level: 5, order: "research", what: "Looks things up.", always: "", why_not: "" },
  { key: "pub", name: "Pub", level: 13, order: "research", what: "Listens.", always: "", why_not: "From level 13." }
];
const empty: BastionView = {
  day: 3, level: 5, gold: 600, slots: 2, founded_at: 5, kinds: ["House", "Inn"], catalog, bastion: null,
  plain_rooms: ["Ballroom"], sizes: { cramped: [500, 20], roomy: [1000, 45] }, walls_cost: [10000, 60]
};
const home: NonNullable<BastionView["bastion"]> = {
  name: "Thistledown Hall", kind: "Inn", place: "Eldoria", founded: 3, at_home: true, week_ends: 10,
  rooms: ["Bedroom (cramped)"], works: [], walls: false, defenders: 1, beasts: 0, lieutenants: 0, armed: false,
  goods: 0, horses: 0, waiting: [], vault: 0, ask: null, log: ["Day 3: founded."], can_swap: false,
  special: [
    { key: "garden", name: "Garden", order: "harvest", what: "Grows food.", always: "", shut: 0, doing: { label: "A healing potion", due: 10, topic: "" }, choices: [] },
    { key: "smithy", name: "Smithy", order: "craft", what: "Forges arms.", always: "", shut: 0, doing: null,
      choices: [{ key: "gear:dagger", label: "Dagger", cost: 1, days: 7, ask: "" }, { key: "gear:plate", label: "Plate armor", cost: 750, days: 150, ask: "" }] },
  ]
};

function handlers(view: BastionView) {
  return { load: vi.fn().mockResolvedValue(view), send: vi.fn().mockResolvedValue({ ...view, note: "Done." }), done: vi.fn().mockResolvedValue(undefined) };
}

it("founds a bastion with a name and the rooms the level allows", async () => {
  const run = handlers(empty);
  render(<BastionDialog handlers={run} onClose={() => {}} />);
  const found = await screen.findByRole("button", { name: "Found it here" });
  await userEvent.type(screen.getByLabelText("Its name"), "Thistledown Hall");
  await userEvent.selectOptions(screen.getByLabelText("What it is"), "Inn");
  await userEvent.click(screen.getByRole("checkbox", { name: /Garden/ }));
  expect((found as HTMLButtonElement).disabled).toBe(true);
  await userEvent.click(screen.getByRole("checkbox", { name: /Smithy/ }));
  expect((screen.getByRole("checkbox", { name: /Library/ }) as HTMLInputElement).disabled).toBe(true);
  await userEvent.click(found);
  expect(run.send).toHaveBeenCalledWith("", { name: "Thistledown Hall", kind: "Inn", rooms: ["garden", "smithy"] });
});

it("gives orders at home, and not for more gold than you have", async () => {
  const run = handlers({ ...empty, bastion: home });
  render(<BastionDialog handlers={run} onClose={() => {}} />);
  expect(await screen.findByText(/At work: A healing potion. Ready on day 10 \(7 days\)/)).toBeTruthy();
  const order = screen.getByRole("button", { name: "Give the order: Smithy" });
  await userEvent.selectOptions(screen.getByLabelText("Smithy: what to ask for"), "gear:plate");
  expect((order as HTMLButtonElement).disabled).toBe(true);
  await userEvent.selectOptions(screen.getByLabelText("Smithy: what to ask for"), "gear:dagger");
  await userEvent.click(order);
  expect(run.send).toHaveBeenCalledWith("order", { room: "smithy", choice: "gear:dagger", topic: "" });
  expect(await screen.findByText("Done.")).toBeTruthy();
});

it("only looks in from afar, but can still answer", async () => {
  const ask = { text: "Host the feast?", options: [["yes", "Host it (500 gp)"], ["no", "Decline"]] as [string, string][] };
  const run = handlers({ ...empty, bastion: { ...home, at_home: false, ask } });
  render(<BastionDialog handlers={run} onClose={() => {}} />);
  expect(await screen.findByText(/You're away/)).toBeTruthy();
  expect(screen.queryByRole("button", { name: /Give the order/ })).toBeNull();
  expect(screen.queryByRole("button", { name: "Stay for a week" })).toBeNull();
  await userEvent.click(within(screen.getByRole("group", { name: "They need an answer" })).getByRole("button", { name: "Decline" }));
  expect(run.send).toHaveBeenCalledWith("answer", { choice: "no" });
});

it("shows what went wrong", async () => {
  const run = handlers({ ...empty, bastion: home });
  run.send.mockRejectedValueOnce(new Error("Not in the middle of a fight."));
  render(<BastionDialog handlers={run} onClose={() => {}} />);
  await userEvent.click(await screen.findByRole("button", { name: "Stay for a week" }));
  await waitFor(() => expect(screen.getByRole("alert").textContent).toContain("middle of a fight"));
});

it("stands in the Journal, and leads home", async () => {
  const go = vi.fn();
  const run = handlers({ ...empty, bastion: home });
  const { rerender } = render(<BastionPanel card={{ can_found: true }} handlers={run} onGoHome={go} />);
  expect(screen.getByRole("button", { name: "Found your bastion" })).toBeTruthy();
  rerender(<BastionPanel handlers={run} onGoHome={go} card={{ can_found: false, name: "Thistledown Hall", kind: "Inn", place: "Eldoria",
    at_home: false, working: 1, idle: 1, next_day: 10, asks: true, waiting: 2, free_rooms: 0 }} />);
  expect(screen.getByText(/1 room is at work; news on day 10. 1 waiting for orders./)).toBeTruthy();
  expect(screen.getByRole("note").textContent).toContain("answer from you");
  await userEvent.click(screen.getByRole("button", { name: "Go home" }));
  expect(go).toHaveBeenCalledWith("I go home to Thistledown Hall.");
});
