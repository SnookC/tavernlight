// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import type { PuzzleView } from "../../types";
import { PuzzleCard } from "./PuzzleCard";

afterEach(cleanup);

const device = (kind: PuzzleView["kind"], shown: PuzzleView["shown"], state: Partial<PuzzleView["state"]> = {}, more: Partial<PuzzleView> = {}): PuzzleView => ({
  kind, title: "The Device", ask: "Do this.", chest: "a coffer let into the wall", attempt: 0, shown, state: { now: null, said: "", left: 3, past: [], ...state },
  hint: "", can_hint: true, hint_skill: "Arcana", hint_dc: 12, force_dc: 20, ...more
});
const draw = (puzzle: PuzzleView) => { const act = vi.fn(async () => "Well."); render(<PuzzleCard puzzle={puzzle} onAct={act} />); return act; };

it("takes an answer to a riddle in the player's words", async () => {
  const act = draw(device("riddle", { text: "I have a bed and never sleep in it." }, { past: [{ tried: "a duck" }], left: 2 }));
  expect(screen.getByText(/Not: a duck/)).toBeInTheDocument();
  expect(screen.getByText("2 mistakes until it goes off.")).toBeInTheDocument();
  fireEvent.change(screen.getByLabelText("Your answer"), { target: { value: " a river " } });
  fireEvent.click(screen.getByRole("button", { name: "Say it" }));
  await waitFor(() => expect(act).toHaveBeenCalledWith({ do: "move", move: "a river" }));
  expect(await screen.findByText("Well.")).toBeInTheDocument();
});

it("pulls one lever at a time", async () => {
  const act = draw(device("levers", {}, { now: [true, false, false, true, true, true], left: 8 }));
  fireEvent.click(screen.getByRole("button", { name: "Lever 2, down" }));
  await waitFor(() => expect(act).toHaveBeenCalledWith({ do: "move", move: 1 }));
  expect(screen.getByText("8 pulls until it goes off.")).toBeInTheDocument();
});

it("turns the dials and presses them together", async () => {
  const act = draw(device("dials", { signs: ["sun", "moon", "star", "wave", "flame"], dials: 4 }, { past: [{ tried: ["sun", "sun", "moon", "star"], white: 1, grey: 2 }] }));
  expect(screen.getByText(/1 white, 2 grey/)).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: /Dial 1: sun/ }));
  fireEvent.click(screen.getByRole("button", { name: /Dial 1: moon/ }));
  fireEvent.click(screen.getByRole("button", { name: "Press" }));
  await waitFor(() => expect(act).toHaveBeenCalledWith({ do: "move", move: ["star", "sun", "sun", "sun"] }));
});

it("puts the chosen stones on the scales", async () => {
  const act = draw(device("scales", { stones: [3, 5, 8, 13], goal: 16 }));
  fireEvent.click(screen.getByRole("button", { name: "3" }));
  fireEvent.click(screen.getByRole("button", { name: "5" }));
  fireEvent.click(screen.getByRole("button", { name: "13" }));
  fireEvent.click(screen.getByRole("button", { name: "5" }));
  fireEvent.click(screen.getByRole("button", { name: "Put them on" }));
  await waitFor(() => expect(act).toHaveBeenCalledWith({ do: "move", move: [3, 13] }));
});

it("turns the statues as the verse says", async () => {
  const act = draw(device("statues", { statues: ["The King", "The Queen", "The Knight", "The Fool"], verse: ["The King looks east."], sides: ["north", "east", "south", "west"] }));
  fireEvent.click(screen.getByRole("button", { name: /The King looks north/ }));
  fireEvent.click(screen.getByRole("button", { name: "Step back" }));
  await waitFor(() => expect(act).toHaveBeenCalledWith({ do: "move", move: ["east", "north", "north", "north"] }));
});

it("lets only the next row of the floor be stepped on", async () => {
  const act = draw(device("floor", { rows: [["sun", "key"], ["moon", "fish"]], words: ["what wakes the cock", "what the wolf talks to"] }, { now: 1, past: [{ sunk: [[1, 1]] }] }));
  const floor = screen.getByRole("group", { name: "The floor" });
  expect(within(floor).getByRole("button", { name: "Row 1: sun" })).toBeDisabled();
  expect(within(floor).getByRole("button", { name: "Row 2: fish, sunk" })).toBeDisabled();
  fireEvent.click(within(floor).getByRole("button", { name: "Row 2: moon" }));
  await waitFor(() => expect(act).toHaveBeenCalledWith({ do: "move", move: 0 }));
});

it("offers a closer look once, and a hammer always", async () => {
  const act = draw(device("riddle", { text: "?" }));
  fireEvent.click(screen.getByRole("button", { name: "Study it (Arcana, DC 12)" }));
  await waitFor(() => expect(act).toHaveBeenCalledWith({ do: "hint" }));
  cleanup();
  draw(device("riddle", { text: "?" }, {}, { can_hint: false, hint: "Bridges are built because of it." }));
  expect(screen.queryByRole("button", { name: /Study it/ })).toBeNull();
  expect(screen.getByText(/Bridges are built/)).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Break it open (Athletics, DC 20)" })).toBeEnabled();
});

it("can't be worked while somebody is watching", () => {
  draw(device("levers", {}, { now: [true, false, false, true, true, true] }, { watched: true }));
  expect(screen.getByText(/won't stand by/)).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Lever 1, up" })).toBeDisabled();
});
