// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import type { Chart } from "../../types";
import { TreasureMaps } from "./TreasureMaps";

afterEach(cleanup);

const chart: Chart = {
  item: "treasure map of Widow's Heath", place: "Widow's Heath", here: false, say: "I travel to Widow's Heath.", size: 9, left: 3,
  marks: [{ kind: "oak", name: "the split oak", x: 2, y: 3 }, { kind: "well", name: "the dry well", x: 7, y: 1 }],
  clues: ["It lies further north than the split oak."], dug: [[0, 0]]
};

it("shows nothing without a map", () => {
  const { container } = render(<TreasureMaps charts={[]} onDig={async () => ""} onSay={() => {}} />);
  expect(container).toBeEmptyDOMElement();
});

it("can be read anywhere, and leads the way", () => {
  const say = vi.fn();
  render(<TreasureMaps charts={[chart]} onDig={async () => ""} onSay={say} />);
  fireEvent.click(screen.getByRole("button", { name: "Go to Widow's Heath" }));
  expect(say).toHaveBeenCalledWith("I travel to Widow's Heath.");
  fireEvent.click(screen.getByRole("button", { name: "Read the map of Widow's Heath" }));
  expect(screen.getByText("It lies further north than the split oak.")).toBeInTheDocument();
  expect(screen.getByRole("img", { name: "C4: the split oak" })).toBeInTheDocument();
  expect(screen.getByRole("img", { name: "A1: a hole you've dug" })).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "E3" }));
  expect(screen.getByRole("button", { name: "Dig at E3" })).toBeDisabled();  // not there yet
});

it("digs where the player points", async () => {
  const dig = vi.fn(async () => "Nothing but clay and roots.");
  render(<TreasureMaps charts={[{ ...chart, here: true }]} onDig={dig} onSay={() => {}} />);
  fireEvent.click(screen.getByRole("button", { name: /Read the map/ }));
  fireEvent.click(screen.getByRole("button", { name: "E3" }));
  fireEvent.click(screen.getByRole("button", { name: "Dig at E3" }));
  await waitFor(() => expect(dig).toHaveBeenCalledWith(chart.item, 4, 2));
  expect(await screen.findByText("Nothing but clay and roots.")).toBeInTheDocument();
});

it("rolls the map up when the chest is found", async () => {
  const { rerender } = render(<TreasureMaps charts={[{ ...chart, here: true }]} onDig={async () => "The spade strikes wood. Under Widow's Heath lies a chest."} onSay={() => {}} />);
  fireEvent.click(screen.getByRole("button", { name: /Read the map/ }));
  fireEvent.click(screen.getByRole("button", { name: "E3" }));
  fireEvent.click(screen.getByRole("button", { name: "Dig at E3" }));
  await waitFor(() => expect(screen.queryByRole("heading", { name: "In the margin" })).toBeNull());
  rerender(<TreasureMaps charts={[]} onDig={async () => ""} onSay={() => {}} />);
  expect(screen.getByText(/The spade strikes wood/)).toBeInTheDocument();
});
