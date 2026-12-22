// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { act, cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import type { RollResult } from "../types";
import { DiceTray } from "./DiceTray";

afterEach(() => { cleanup(); vi.useRealTimers(); });

const roll = (id: number, rolls: number[], outcome = "success"): RollResult => ({
  id, pending_roll_id: id, formula: "1d20+3", rolls, modifier: 3, total: rolls[0]! + 3, dc: 15, outcome, reason: "Climb" });

function fakeBox() {
  const box = { roll: vi.fn(async () => ({ total: 0 })), clearDice: vi.fn() };
  return { box, create: vi.fn(async () => box) };
}

test("throws the dice for a new roll and then shows the outcome", async () => {
  const { box, create } = fakeBox();
  const { rerender } = render(<DiceTray roll={roll(1, [12])} createBox={create} />);
  expect(create).not.toHaveBeenCalled(); // the roll already on screen isn't re-thrown
  await act(async () => { rerender(<DiceTray roll={roll(2, [17])} createBox={create} />); });
  expect(box.roll).toHaveBeenCalledWith("1d20@17");
  expect(await screen.findByRole("status")).toHaveTextContent("Success");
  expect(screen.getByRole("status")).toHaveTextContent("17 + 3 = 20 vs DC 15");
});

test("still shows the outcome when 3D dice can't run", async () => {
  const create = vi.fn(async () => { throw new Error("no WebGL"); });
  const { rerender } = render(<DiceTray roll={null} createBox={create} />);
  await act(async () => { rerender(<DiceTray roll={roll(3, [2], "failure")} createBox={create} />); });
  expect(await screen.findByRole("status")).toHaveTextContent("Failure");
});

test("a second roll replaces the first", async () => {
  const { box, create } = fakeBox();
  const { rerender } = render(<DiceTray roll={null} createBox={create} />);
  await act(async () => { rerender(<DiceTray roll={roll(4, [5], "failure")} createBox={create} />); });
  await act(async () => { rerender(<DiceTray roll={roll(5, [20])} createBox={create} />); });
  expect(box.roll).toHaveBeenLastCalledWith("1d20@20");
  expect(screen.getAllByRole("status")).toHaveLength(1);
  expect(screen.getByRole("status")).toHaveTextContent("Natural 20!");
});

test("dice settings only use table surfaces the dice library knows", async () => {
  const { DICE_CONFIG } = await import("./DiceTray");
  const surface = (DICE_CONFIG as Record<string, unknown>).theme_surface;
  expect(surface === undefined || ["green-felt", "red-felt", "blue-felt", "wood_table"].includes(String(surface))).toBe(true);
});

test("reveals the result even if the 3D throw never finishes", async () => {
  vi.useFakeTimers();
  try {
    const box = { roll: vi.fn(() => new Promise<unknown>(() => undefined)), clearDice: vi.fn() };
    const create = vi.fn(async () => box);
    const landed = vi.fn();
    const { rerender } = render(<DiceTray roll={null} createBox={create} onLanded={landed} />);
    await act(async () => { rerender(<DiceTray roll={roll(6, [9])} createBox={create} onLanded={landed} />); });
    expect(landed).not.toHaveBeenCalled();
    await act(async () => { await vi.advanceTimersByTimeAsync(6_500); });
    expect(landed).toHaveBeenCalledWith(6);
  } finally {
    vi.useRealTimers();
  }
});

test("with dice sound turned off, the dice land silently", async () => {
  localStorage.setItem("tavernlight.diceSound", "off");
  const box = { roll: vi.fn(async () => undefined), clearDice: vi.fn(), volume: 60 };
  const create = vi.fn(async () => box);
  const { rerender } = render(<DiceTray roll={null} createBox={create} />);
  await act(async () => { rerender(<DiceTray roll={roll(9, [12])} createBox={create} />); });
  expect(box.roll).toHaveBeenCalled();
  expect(box.volume).toBe(0);
  localStorage.removeItem("tavernlight.diceSound");
  await act(async () => { rerender(<DiceTray roll={roll(10, [4])} createBox={create} />); });
  expect(box.volume).toBe(60);
});
