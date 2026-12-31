// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import type { JobsView } from "../../types";
import { HiredHands } from "./HiredHands";

afterEach(cleanup);

const view = (more: Partial<JobsView> = {}): JobsView => ({
  in_town: true, full: false, offers: [], taken: [],
  hands: [{ key: "dagny_holt", name: "Dagny Holt", character_class: "Cleric", ancestry: "Dwarf", role: "a mendicant priest", says: "I mend what gets broken.", quirk: "used to be rich", wage: 10 }],
  hired: [], party_full: false, ...more
});

it("hires somebody and says what became of it", async () => {
  const onHire = vi.fn().mockResolvedValue("Dagny Holt joins you.");
  render(<HiredHands jobs={view()} onHire={onHire} onLetGo={vi.fn()} />);
  expect(screen.getByText("Dwarf Cleric, a mendicant priest. Used to be rich.")).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Hire Dagny Holt" }));
  expect(onHire).toHaveBeenCalledWith("dagny_holt");
  expect(await screen.findByText("Dagny Holt joins you.")).toBeInTheDocument();
});

it("lets somebody go, and has no room for a fifth", async () => {
  const onLetGo = vi.fn().mockResolvedValue("Brock shakes your hand and goes.");
  render(<HiredHands jobs={view({ hired: [{ id: 7, name: "Brock Larkin", wage: 1200 }], party_full: true })} onHire={vi.fn()} onLetGo={onLetGo} />);
  expect(screen.getByText("1,200 gp a day")).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: /^Hire / })).not.toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Let Brock Larkin go" }));
  expect(onLetGo).toHaveBeenCalledWith(7);
});

it("shows nothing on the open road", () => {
  const { container } = render(<HiredHands jobs={view({ hands: [] })} onHire={vi.fn()} onLetGo={vi.fn()} />);
  expect(container).toBeEmptyDOMElement();
});
