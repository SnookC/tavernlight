// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import type { Journey } from "../../types";
import { JourneyPanel, RoadCard } from "./JourneyPanel";

afterEach(cleanup);

const atHome: Journey = {
  trip: null, at: null, why: "", rations: 4, mouths: 2, gold: 50,
  places: [
    { key: "well", name: "the Well at the World's Elbow", land: "up in the hills", miles: 70, about: "about 3 days", talk: "The water's so cold.", x: 30, y: 40, been: false, won: false },
    { key: "stair", name: "the Stair of Ten Thousand", land: "high in the mountains", miles: 110, about: "about 7 days", talk: "Everybody carries a stone.", x: 22, y: 14, been: true, won: true }
  ]
};
const road: Journey = {
  ...atHome, places: [],
  trip: { to: "well", name: "the Well at the World's Elbow", land: "up in the hills", back: false, miles: 70, left: 46, days: 1, guide: false, log: ["Day 1: Overcast."], home: "The Gilded Otter", way: 10, event: null,
    paces: [{ key: "slow", name: "Slow", miles: 18, note: "Advantage", can: true }, { key: "normal", name: "Normal", miles: 24, note: "Loud", can: true }, { key: "fast", name: "Fast", miles: 30, note: "Blind", can: false }] }
};

it("tells what's said about a place, warns about the food, and sets out", async () => {
  const act = vi.fn(async () => "Off."), gone = vi.fn();
  render(<JourneyPanel journey={atHome} onAct={act} onGone={gone} />);
  expect(screen.queryByRole("button", { name: "Set out" })).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "the Well at the World's Elbow, 70 miles" }));
  expect(screen.getByText(/The water's so cold/)).toBeInTheDocument();
  expect(screen.getByText(/you'd need about 8 more/)).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Set out" }));
  await waitFor(() => expect(gone).toHaveBeenCalled());
  expect(act).toHaveBeenCalledWith({ do: "set_out", what: "well" });
});

it("walks a day at the pace that's chosen, or turns back", async () => {
  const act = vi.fn(async () => "Day 2.");
  render(<RoadCard journey={road} onAct={act} />);
  expect(screen.getByText("46")).toBeInTheDocument();
  expect(screen.getByRole("img", { name: "34% of the way" })).toBeInTheDocument();
  expect(screen.getByRole("button", { name: /Fast, 30 miles/ })).toBeDisabled();
  fireEvent.click(screen.getByRole("button", { name: /Slow, 18 miles/ }));
  await waitFor(() => expect(act).toHaveBeenCalledWith({ do: "on", what: "slow" }));
  await waitFor(() => expect(screen.getByRole("button", { name: "Turn back" })).toBeEnabled());
  fireEvent.click(screen.getByRole("button", { name: "Turn back" }));
  await waitFor(() => expect(act).toHaveBeenLastCalledWith({ do: "back" }));
});

it("deals with what's in the road before anything else", async () => {
  const act = vi.fn(async () => "Done.");
  render(<RoadCard journey={{ ...road, trip: { ...road.trip!, event: { title: "No Bridge", told: "There was a bridge.", choices: [{ label: "Swim", how: "Athletics, DC 14" }, { label: "Pay the ferry", how: "100 gp" }] } } }} onAct={act} />);
  expect(screen.queryByRole("button", { name: /Slow/ })).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: /Pay the ferry/ }));
  await waitFor(() => expect(act).toHaveBeenCalledWith({ do: "choose", way: 1 }));
});

it("asks what the place asks, once", async () => {
  const act = vi.fn(async () => "It drinks.");
  const at = { key: "well", name: "the Well at the World's Elbow", land: "up in the hills", look: "A well, with a queue.", miles: 70, open: true, won: false, rites: [{ label: "Drink", how: "Insight, DC 14", can: true }, { label: "Throw in a coin", how: "300 gp", can: false }] };
  const { rerender } = render(<RoadCard journey={{ ...road, trip: null, at }} onAct={act} />);
  expect(screen.getByRole("button", { name: /Throw in a coin/ })).toBeDisabled();
  fireEvent.click(screen.getByRole("button", { name: /Drink/ }));
  await waitFor(() => expect(act).toHaveBeenCalledWith({ do: "ask", way: 0 }));
  rerender(<RoadCard journey={{ ...road, trip: null, at: { ...at, open: false, won: true } }} onAct={act} />);
  expect(screen.getByText("It has given you what it gives.")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Turn for home" })).toBeInTheDocument();
});
