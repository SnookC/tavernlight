// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test, vi } from "vitest";
import type { Fortune } from "../../types";
import { FortunePanel, stakes } from "./FortunePanel";

afterEach(cleanup);
const fortune = (more: Partial<Fortune["ventures"]> = {}): Fortune => ({
  worth: 1300, rank: 10, of: 12,
  above: [{ name: "Captain Ilse Varn", who: "a ferry owner", worth: 2000 }, { name: "Corvin Ashlock", who: "a salt merchant", worth: 5000 }],
  below: [{ name: "Mother Tansy", who: "a pie seller", worth: 800 }],
  ventures: { in_town: true, most: 500, full: false, running: [],
    offers: [{ key: "caravan", title: "The Spice Caravan", who: "Yasmira Dove", role: "a caravan master", pitch: "Six mules.", risk: "A fair risk", weeks: 2 }], ...more }
});

test("the ladder puts you between the richer and the poorer, richest on top", () => {
  render(<FortunePanel fortune={fortune()} purse={400} onStake={vi.fn()} />);
  const rungs = within(screen.getByRole("list", { name: "The rich, and you" })).getAllByRole("listitem").map((item) => item.textContent);
  expect(rungs[0]).toContain("Corvin Ashlock");
  expect(rungs[2]).toContain("Number 10 on the list");
  expect(rungs[2]).toContain("1,300 gp");
  expect(rungs[3]).toContain("Mother Tansy");
});

test("money goes into a venture, no more than the purse holds", async () => {
  const onStake = vi.fn().mockResolvedValue("Cora puts 100 gp into The Spice Caravan.");
  render(<FortunePanel fortune={fortune()} purse={400} onStake={onStake} />);
  const pick = screen.getByLabelText("Gold for The Spice Caravan");
  expect([...(pick as HTMLSelectElement).options].map((option) => Number(option.value))).toEqual([10, 25, 50, 100, 200, 300]);
  await userEvent.selectOptions(pick, "100");
  await userEvent.click(screen.getByRole("button", { name: "Put it in: 100 gp, The Spice Caravan" }));
  expect(onStake).toHaveBeenCalledWith("caravan", 100);
  expect(await screen.findByText(/puts 100 gp into/)).toBeInTheDocument();
});

test("an empty purse, a full slate and the wild each say so", () => {
  const { rerender } = render(<FortunePanel fortune={fortune()} purse={3} onStake={vi.fn()} />);
  expect(screen.getByText("You need 10 gp to join.")).toBeInTheDocument();
  rerender(<FortunePanel fortune={fortune({ full: true, running: [{ title: "Blue Glass", who: "Mirela Osk", stake: 200, due: 41 }] })} purse={300} onStake={vi.fn()} />);
  expect(screen.getByText(/Two ventures at a time/)).toBeInTheDocument();
  expect(screen.getByText(/News around day 41/)).toBeInTheDocument();
  rerender(<FortunePanel fortune={fortune({ in_town: false, offers: [] })} purse={300} onStake={vi.fn()} />);
  expect(screen.queryByText(/People with a plan/)).not.toBeInTheDocument();
});

test("stakes stop at what the hero is trusted with", () => {
  expect(stakes(100000, 50)).toEqual([10, 25, 50]);
  expect(stakes(5, 500)).toEqual([]);
});

test("your own barges take cargo, even with two ventures running", async () => {
  const onStake = vi.fn().mockResolvedValue("Cora loads 1,000 gp of cargo.");
  const cargo = [{ key: "cargo:barges", title: "Salt on Your Barges", who: "Tam Weir", role: "a bargeman", pitch: "Buy the salt.", risk: "Your own boats", weeks: 2, most: 1600 }];
  render(<FortunePanel fortune={fortune({ full: true, cargo })} purse={3000} onStake={onStake} />);
  expect(screen.getByText(/nobody else takes a share/)).toBeInTheDocument();
  await userEvent.selectOptions(screen.getByLabelText("Gold for Salt on Your Barges"), "1500");
  await userEvent.click(screen.getByRole("button", { name: "Load it: 1,500 gp, Salt on Your Barges" }));
  expect(onStake).toHaveBeenCalledWith("cargo:barges", 1500);
});
