// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { act, cleanup, fireEvent, render, renderHook, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { axe } from "vitest-axe";
import { useRehearsal, type RehearsalControls } from "../../hooks/useRehearsal";
import type { RehearsalView } from "../../types";
import { RehearsalPanel, timeLeft } from "./Rehearsal";

afterEach(() => { cleanup(); vi.unstubAllGlobals(); vi.useRealTimers(); });

const VIEW: RehearsalView = {
  running: false, doing: "", began: "", ended: "", minutes: 0, left: 0, evenings: 0, turns: 0, scenes: 0, wrong: [], learned: [], tried: [], unlearned: [],
  findings: [], log: [], last: null, lessons: [], yours: { scenes: 0, wrong: [] }
};
const controls = (view: Partial<RehearsalView>): RehearsalControls => ({
  view: { ...VIEW, ...view }, error: "", start: vi.fn(async () => {}), stop: vi.fn(async () => {}), setLesson: vi.fn(async () => {})
});

it("begins for as long as you like", async () => {
  const rehearsal = controls({});
  const { container } = render(<RehearsalPanel rehearsal={rehearsal} />);
  fireEvent.click(screen.getByRole("button", { name: "All night" }));
  expect(rehearsal.start).toHaveBeenCalledWith(480);
  expect(screen.queryByRole("link", { name: /Save the report/ })).toBeNull();
  expect((await axe(container)).violations).toEqual([]);
});

it("says what it's doing, and can be stopped", () => {
  const rehearsal = controls({ running: true, began: "2026-12-31T23:00", doing: "Evening 3: Odo Finch", left: 200, evenings: 2, turns: 31, learned: ["x"] });
  render(<RehearsalPanel rehearsal={rehearsal} />);
  expect(screen.getByRole("status")).toHaveTextContent("Evening 3: Odo Finchabout 3.5 hours left");
  fireEvent.click(screen.getByRole("button", { name: /Stop/ }));
  expect(rehearsal.stop).toHaveBeenCalled();
});

it("shows each lesson with its proof, and lets you put it away", async () => {
  const rehearsal = controls({
    began: "2026-12-31T23:00", ended: "The time was up.", evenings: 9, turns: 120, scenes: 100, wrong: [["Lists your options", 20]], learned: ["a (b)"],
    findings: [{ what: "No suggested actions", where: "Bard", times: 2 }], yours: { scenes: 40, wrong: [] },
    lessons: [{ number: 0, kind: "menu", name: "Lists your options", text: "End on something that happens.", before: 12, after: 2, of: 24, on: true, own: false, proved: true }]
  });
  const { container } = render(<RehearsalPanel rehearsal={rehearsal} />);
  expect(screen.getByText(/12 of 24 scenes before, 2 after/)).toBeInTheDocument();
  expect(screen.getByText("20 of 100")).toBeInTheDocument();
  expect(screen.getByText("None in 40 scenes.")).toBeInTheDocument();
  expect(screen.getByText(/It learned one thing\./)).toBeInTheDocument();
  expect(screen.getByRole("link", { name: /Save the report/ })).toHaveAttribute("href", "/api/rehearsal/report");
  fireEvent.click(screen.getByRole("checkbox"));
  expect(rehearsal.setLesson).toHaveBeenCalledWith(0, false);
  expect((await axe(container)).violations).toEqual([]);
});

it("tells the time as people do", () => {
  expect([timeLeft(1), timeLeft(45), timeLeft(120), timeLeft(225)]).toEqual(["nearly done", "45 minutes left", "about 2 hours left", "about 4 hours left"]);
});

it("looks again as long as it's going on", async () => {
  vi.useFakeTimers();
  const asked = vi.fn(async () => new Response(JSON.stringify({ ...VIEW, running: asked.mock.calls.length < 3 }), { status: 200, headers: { "Content-Type": "application/json" } }));
  vi.stubGlobal("fetch", asked);
  const { result } = renderHook(() => useRehearsal());
  await act(async () => { await vi.advanceTimersByTimeAsync(10); });
  expect(result.current.view?.running).toBe(true);
  for (let turn = 0; turn < 5; turn += 1) await act(async () => { await vi.advanceTimersByTimeAsync(5_000); });
  expect(result.current.view?.running).toBe(false);
  expect(asked).toHaveBeenCalledTimes(3);
});

it("what has helped only once isn't counted as learned", () => {
  const lesson = { number: 0, kind: "stock", name: "Uses the same old phrases", text: "Leave the mood out.", before: 9, after: 3, of: 24, on: true, own: true };
  render(<RehearsalPanel rehearsal={controls({ lessons: [lesson] })} />);
  expect(screen.getByRole("heading", { name: "Helped once" })).toBeInTheDocument();
  expect(screen.getByText("Leave the mood out.")).toBeInTheDocument();
  expect(screen.queryByRole("checkbox")).not.toBeInTheDocument();
  expect(screen.queryByText("What it has learned")).not.toBeInTheDocument();
});
