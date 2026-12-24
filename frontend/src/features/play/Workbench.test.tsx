// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import type { Bench } from "../../types";
import { DowntimeDialog } from "./DowntimeDialog";

afterEach(cleanup);

const bench: Bench = {
  trades: ["Woodcarver's tools"], to_pick: 0, making: null, learning: null, a_week: 25,
  can_make: [
    { item: "arrows", takes: "Woodcarver's tools", who: "Cora", days: 1, cost: "5 sp", makes: 20, can: true, scroll: false },
    { item: "shortbow", takes: "Woodcarver's tools", who: "Cora", days: 3, cost: "12 gp 5 sp", makes: 1, can: false, scroll: false },
    { item: "scroll of fireball", takes: "Arcana or calligrapher's supplies", who: "Vell", days: 5, cost: "150 gp", makes: 1, can: true, scroll: true }
  ],
  lessons: [{ trade: "smith", name: "Smith's tools", does: "blades", free: true, weeks: 8 }, { trade: "herbalism", name: "Herbalism kit", does: "potions", free: false, weeks: 8 }]
};
const open = (over: Partial<Bench> = {}) => {
  const api = { load: vi.fn(async () => ({ ...bench, ...over })), pick: vi.fn(async () => ({ ...bench, to_pick: 0 })), work: vi.fn(async () => {}) };
  const onClose = vi.fn();
  render(<DowntimeDialog bench={api} onSpend={vi.fn()} onClose={onClose} />);
  return { api, onClose };
};

test("choose what to make and how many", async () => {
  const { api, onClose } = open();
  fireEvent.click(screen.getByRole("radio", { name: "Make something" }));
  const make = await screen.findByLabelText("Make");
  expect(screen.getByRole("option", { name: "arrows (20): 5 sp, a day" })).toBeInTheDocument();
  expect(screen.getByRole("option", { name: "scroll of fireball: 150 gp, 5 days" })).toBeInTheDocument();
  fireEvent.change(screen.getByLabelText("How many"), { target: { value: "2" } });
  expect(screen.queryByRole("button", { name: "Spend the days" })).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "Start making it" }));
  expect(api.work).toHaveBeenCalledWith({ do: "make", item: "arrows", count: 2 });
  expect(onClose).toHaveBeenCalled();
  fireEvent.change(make, { target: { value: "shortbow" } });
  expect(screen.getByRole("button", { name: /Not enough coin/ })).toBeDisabled();
});

test("unfinished work comes first", async () => {
  const { api } = open({ making: { item: "breastplate", count: 1, left: 12, days: 40, who: "Cora" } });
  fireEvent.click(screen.getByRole("radio", { name: "Make something" }));
  fireEvent.click(await screen.findByRole("button", { name: "Work on it for 12 days" }));
  expect(api.work).toHaveBeenCalledWith({ do: "go_on" });
});

test("take lessons by the week", async () => {
  const { api } = open();
  fireEvent.click(screen.getByRole("radio", { name: "Learn a trade" }));
  fireEvent.change(await screen.findByLabelText("Trade"), { target: { value: "herbalism" } });
  fireEvent.change(screen.getByLabelText("Weeks"), { target: { value: "4" } });
  fireEvent.click(screen.getByRole("button", { name: "Take lessons for 100 gp" }));
  expect(api.work).toHaveBeenCalledWith({ do: "learn", trade: "herbalism", weeks: 4 });
});

test("an artisan says which trade it was", async () => {
  const { api } = open({ to_pick: 1, can_make: [] });
  fireEvent.click(screen.getByRole("radio", { name: "Make something" }));
  fireEvent.click(await screen.findByRole("button", { name: "Smith's tools" }));
  expect(api.pick).toHaveBeenCalledWith("smith");
  expect(screen.queryByRole("button", { name: "Herbalism kit" })).toBeNull();
});
