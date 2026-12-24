// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test, vi } from "vitest";
import { RestNudge, wantsRest } from "./RestNudge";

afterEach(cleanup);

test("rest words are spotted, other uses of 'rest' are not", () => {
  for (const move of ["I take a short rest", "We make camp for the night", "I catch my breath", "Long rest", "I rest by the fire"]) {
    expect(wantsRest(move)).toBe(true);
  }
  for (const move of ["I tell her the rest of the story", "I arrest the thief", "I search the room"]) {
    expect(wantsRest(move)).toBe(false);
  }
});

test("the nudge offers the real rests", async () => {
  const onRest = vi.fn(async () => undefined);
  render(<RestNudge move="I take a short rest" onRest={onRest} />);
  expect(screen.getByText(/hit points come back only with a rest/i)).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Short rest (1 hour)" }));
  expect(onRest).toHaveBeenCalledWith("short", 1);
});

test("nothing shows for an ordinary move", () => {
  const { container } = render(<RestNudge move="I climb the wall" onRest={vi.fn(async () => undefined)} />);
  expect(container).toBeEmptyDOMElement();
});

test("buying or selling points to the Market", async () => {
  const { wantsMarket, MarketNudge } = await import("./RestNudge");
  expect(wantsMarket("I buy a new shortsword")).toBe(true);
  expect(wantsMarket("I sell my old armour to the smith")).toBe(true);
  expect(wantsMarket("I buy time by talking")).toBe(false);
  expect(wantsMarket("I ask the guard about the gate")).toBe(false);
  const onOpen = vi.fn();
  render(<MarketNudge move="I buy a healing potion" onOpen={onOpen} />);
  await userEvent.click(screen.getByRole("button", { name: "Open the Market" }));
  expect(onOpen).toHaveBeenCalledOnce();
});

test("shopping away from any shop offers to look for one", async () => {
  const { MarketNudge } = await import("./RestNudge");
  const onLook = vi.fn();
  render(<MarketNudge move="I buy a healing potion" onLook={onLook} />);
  expect(screen.queryByRole("button", { name: "Open the Market" })).not.toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Look for a shop" }));
  expect(onLook).toHaveBeenCalledOnce();
});

test("looking for food in the wild points to Forage", async () => {
  const { wantsForage, ForageNudge } = await import("./RestNudge");
  expect(wantsForage("I forage for berries")).toBe(true);
  expect(wantsForage("I hunt for food in the woods")).toBe(true);
  expect(wantsForage("I hunt the goblin down")).toBe(false);
  const onForage = vi.fn(async () => undefined);
  render(<ForageNudge move="I look for something to eat" onForage={onForage} />);
  await userEvent.click(screen.getByRole("button", { name: "Forage (Survival check)" }));
  expect(onForage).toHaveBeenCalledOnce();
});

test("changing weapons points to the Party sheet", async () => {
  const { wantsWield, WieldNudge } = await import("./RestNudge");
  expect(wantsWield("I draw my dagger")).toBe(true);
  expect(wantsWield("I equip the longsword")).toBe(true);
  expect(wantsWield("I switch to my bow")).toBe(true);
  expect(wantsWield("I draw a map of the tunnels")).toBe(false);
  const onOpen = vi.fn();
  render(<WieldNudge move="I wield my axe" onOpen={onOpen} />);
  await userEvent.click(screen.getByRole("button", { name: "Open the Party sheet" }));
  expect(onOpen).toHaveBeenCalledOnce();
});
