// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { act, cleanup, fireEvent, render, renderHook, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { axe } from "vitest-axe";
import type { HearingControls } from "../../hooks/useHearing";
import { useWay } from "../../hooks/useWay";
import { asDiary } from "../../lib/diary";
import type { Turn } from "../../types";
import { MicButton, OutLoud } from "./OutLoud";
import { Storybook } from "./Storybook";
import { WaysButton } from "./WaysToPlay";

beforeEach(() => { vi.useFakeTimers({ shouldAdvanceTime: true }); });
afterEach(() => { cleanup(); vi.useRealTimers(); window.localStorage.clear(); });

const ears = (words: string[], more: Partial<HearingControls> = {}): HearingControls => ({
  status: { state: "ready" }, listening: "off", listen: vi.fn(async () => words.shift() ?? ""), finish: vi.fn(), meter: { current: null }, ready: vi.fn(async () => true), ...more
});
const TURNS = [["DM", "You wake up."], ["Player", "I open the door."], ["Roll", "Perception 12"], ["DM", "You open the door.\n\n\"You're late,\" she tells you."]]
  .map(([speaker, content], index) => ({ id: index + 1, campaign_id: 1, speaker, content, created_at: "2026-01-01T00:00:00" })) as Turn[];

it("keeps a way to play for each campaign", async () => {
  const chosen = vi.fn();
  function Table() { const ways = useWay(7); return <><WaysButton ways={ways} onChosen={chosen} /><output>{ways.way} {ways.words}</output></>; }
  const { container } = render(<Table />);
  fireEvent.click(screen.getByRole("button", { name: "Ways to play" }));
  expect((await axe(container)).violations).toEqual([]);
  fireEvent.click(screen.getByRole("radio", { name: /I open the door/ }));
  fireEvent.click(screen.getByRole("button", { name: /Storybook/ }));
  expect(chosen).toHaveBeenCalledWith("storybook");
  expect(screen.getByText("storybook i")).toBeInTheDocument();
  expect(renderHook(() => useWay(7)).result.current.way).toBe("storybook");
  expect(renderHook(() => useWay(8)).result.current.way).toBe("whole");
});

it("offers a vow that can't be taken back, and only once", () => {
  const onVow = vi.fn(async () => {});
  const ways = { way: "whole" as const, words: "you" as const, choose: vi.fn() };
  const ask = vi.spyOn(window, "confirm").mockReturnValue(false);
  const { rerender } = render(<WaysButton ways={ways} onChosen={vi.fn()} oneLife={{ vowed: false, may: true, days: 0 }} hero="Mira" onVow={onVow} />);
  fireEvent.click(screen.getByRole("button", { name: "Ways to play" }));
  fireEvent.click(screen.getByRole("button", { name: "Take the vow" }));
  expect(onVow).not.toHaveBeenCalled();
  ask.mockReturnValue(true);
  fireEvent.click(screen.getByRole("button", { name: "Take the vow" }));
  expect(onVow).toHaveBeenCalledTimes(1);
  rerender(<WaysButton ways={ways} onChosen={vi.fn()} oneLife={{ vowed: true, may: false, days: 9 }} hero="Mira" onVow={onVow} />);
  expect(screen.getByText(/Day 9\. Mira is still here\./)).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Take the vow" })).toBeNull();
  ask.mockRestore();
});

it("is only the story, in a storybook", async () => {
  const { container } = render(<Storybook title="Rain" place="The inn" when="Day 2, evening" turns={TURNS} draft="" waiting="Somewhere behind the screen, dice are rolling." asTold={asDiary} />);
  expect(screen.getByText("I wake up.")).toBeInTheDocument();
  expect(screen.getByText("\"You're late,\" she tells me.")).toBeInTheDocument();
  expect(screen.queryByText(/Perception/)).toBeNull();
  expect(screen.getByRole("status")).toHaveTextContent("dice are rolling");
  expect((await axe(container)).violations).toEqual([]);
});

const TABLE = { speaking: false, free: true, choices: ["Talk to Mara", "Try the door"], roll: "", onAgain: vi.fn(), onRoll: vi.fn(), onHush: vi.fn() };

it("listens when it's the player's turn, and makes the move", async () => {
  const onMove = vi.fn();
  const hearing = ears(["The second one."]);
  const { container } = render(<OutLoud {...TABLE} hearing={hearing} onMove={onMove} />);
  expect(hearing.listen).not.toHaveBeenCalled();
  await act(async () => { await vi.advanceTimersByTimeAsync(1200); });
  expect(onMove).toHaveBeenCalledExactlyOnceWith("Try the door");
  expect(screen.getByText("You said: “The second one.”")).toBeInTheDocument();
  expect((await axe(container)).violations).toEqual([]);
});

it("doesn't listen to itself", async () => {
  const hearing = ears(["Hello."]);
  const onHush = vi.fn();
  render(<OutLoud {...TABLE} hearing={hearing} speaking onMove={vi.fn()} onHush={onHush} />);
  await act(async () => { await vi.advanceTimersByTimeAsync(5000); });
  expect(hearing.listen).not.toHaveBeenCalled();
  expect(hearing.finish).toHaveBeenCalledWith(false);
  fireEvent.click(screen.getByRole("button", { name: "I know, I know" }));
  expect(onHush).toHaveBeenCalled();
});

it("rolls by itself, and rests when it's told to", async () => {
  const onRoll = vi.fn();
  const { rerender } = render(<OutLoud {...TABLE} hearing={ears([])} free={false} roll="Stealth" onMove={vi.fn()} onRoll={onRoll} />);
  expect(screen.getByRole("status")).toHaveTextContent("Stealth. The dice are rolling");
  await act(async () => { await vi.advanceTimersByTimeAsync(1600); });
  expect(onRoll).toHaveBeenCalledTimes(1);
  const hearing = ears(["Stop listening."]);
  rerender(<OutLoud {...TABLE} hearing={hearing} onMove={vi.fn()} />);
  await act(async () => { await vi.advanceTimersByTimeAsync(1200); });
  expect(screen.getByRole("status")).toHaveTextContent("Not listening");
  await act(async () => { await vi.advanceTimersByTimeAsync(5000); });
  expect(hearing.listen).toHaveBeenCalledTimes(1);
  fireEvent.click(screen.getByRole("button", { name: /Listen again/ }));
  await act(async () => { await vi.advanceTimersByTimeAsync(1200); });
  expect(hearing.listen).toHaveBeenCalledTimes(2);
});

it("speaks of other things in a fight", () => {
  render(<OutLoud {...TABLE} fight hearing={ears([], { listening: "waiting" })} choices={["Fire Bolt", "Dodge"]} onMove={vi.fn()} />);
  expect(screen.getByRole("status")).toHaveTextContent("Your turn. What do you do?");
  expect(screen.getByRole("list", { name: "What you can do" })).toHaveTextContent("Fire BoltDodge");
});

it("offers to learn listening when it can't", () => {
  const hearing = ears([], { status: { state: "needs_download" } });
  render(<OutLoud {...TABLE} hearing={hearing} onMove={vi.fn()} />);
  fireEvent.click(screen.getByRole("button", { name: /Teach it to listen/ }));
  expect(hearing.ready).toHaveBeenCalled();
});

it("takes one sentence beside the box", async () => {
  const onHeard = vi.fn();
  render(<MicButton hearing={ears(["I nod."])} disabled={false} onHeard={onHeard} />);
  fireEvent.click(screen.getByRole("button", { name: "Say your move" }));
  await act(async () => { await vi.advanceTimersByTimeAsync(10); });
  expect(onHeard).toHaveBeenCalledWith("I nod.");
});
