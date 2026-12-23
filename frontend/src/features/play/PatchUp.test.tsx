// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test, vi } from "vitest";
import { PatchUp, type HealOption } from "./PatchUp";

afterEach(cleanup);

const heroes = [
  { id: 1, name: "Ash", current_hp: 3, max_hp: 12 },
  { id: 2, name: "Bryn", current_hp: 10, max_hp: 10 },
  { id: 3, name: "Cole", current_hp: 4, max_hp: 9 }
];
const options: HealOption[] = [
  { healer_id: 2, healer: "Bryn", method: "cure_wounds", label: "Cure Wounds", cost: "level 1 slot", self_only: false },
  { healer_id: 1, healer: "Ash", method: "potion", label: "Drink Healing Potion", cost: "1 potion in pack", self_only: true }
];

test("offers each way to heal the wounded and sends the chosen one", async () => {
  const user = userEvent.setup();
  const onHeal = vi.fn().mockResolvedValue("Bryn uses Cure Wounds on Cole: +6 HP (9/9).");
  render(<PatchUp heroes={heroes} load={() => Promise.resolve(options)} onHeal={onHeal} />);
  expect(await screen.findByText("Patch up")).toBeInTheDocument();
  const target = screen.getByRole("combobox", { name: "Who Bryn heals with Cure Wounds" });
  expect(target).toHaveTextContent("Ash");
  expect(target).not.toHaveTextContent("Bryn"); // already at full health
  await user.selectOptions(target, "3");
  await user.click(screen.getByRole("button", { name: "Bryn: Cure Wounds" }));
  expect(onHeal).toHaveBeenCalledWith(2, "cure_wounds", 3);
  expect(await screen.findByText("Bryn uses Cure Wounds on Cole: +6 HP (9/9).")).toBeInTheDocument();
});

test("the result stays on screen after the last wound is healed", async () => {
  const user = userEvent.setup();
  const onHeal = vi.fn().mockResolvedValue("Ash drinks a healing potion: +9 HP (12/12).");
  const one = [{ id: 1, name: "Ash", current_hp: 3, max_hp: 12 }];
  const { rerender } = render(<PatchUp heroes={one} load={() => Promise.resolve(options)} onHeal={onHeal} />);
  await user.click(await screen.findByRole("button", { name: "Ash: Drink Healing Potion" }));
  rerender(<PatchUp heroes={[{ ...one[0]!, current_hp: 12 }]} load={() => Promise.resolve(options)} onHeal={onHeal} />);
  expect(await screen.findByText("Ash drinks a healing potion: +9 HP (12/12).")).toBeInTheDocument();
  expect(screen.getByText("Everyone is at full health.")).toBeInTheDocument();
});

test("a potion is for whoever carries it", async () => {
  const user = userEvent.setup();
  const onHeal = vi.fn().mockResolvedValue("ok");
  render(<PatchUp heroes={heroes} load={() => Promise.resolve(options)} onHeal={onHeal} />);
  await user.click(await screen.findByRole("button", { name: "Ash: Drink Healing Potion" }));
  expect(onHeal).toHaveBeenCalledWith(1, "potion", 1);
});

test("nothing shows when nobody is hurt", async () => {
  const load = vi.fn().mockResolvedValue(options);
  const { container } = render(<PatchUp heroes={heroes.map((h) => ({ ...h, current_hp: h.max_hp }))}
    load={load} onHeal={vi.fn()} />);
  await waitFor(() => expect(container).toBeEmptyDOMElement());
});

test("the Patch up box has no automated accessibility problems", async () => {
  const { axe } = await import("vitest-axe");
  const { container } = render(<PatchUp heroes={heroes} load={() => Promise.resolve(options)} onHeal={vi.fn()} />);
  await screen.findByText("Patch up");
  expect((await axe(container)).violations).toEqual([]);
});
