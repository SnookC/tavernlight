// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";
import { TravelMap } from "./TravelMap";

afterEach(cleanup);

const journey = {
  places: [
    { name: "Lantern Gate", visits: 2, current: false },
    { name: "Market", visits: 1, current: true },
    { name: "Old Mill", visits: 1, current: false }
  ],
  routes: [[0, 1], [1, 2]] as [number, number][]
};

test("draws each place, each road, and marks where you are", () => {
  render(<TravelMap map={journey} />);
  const map = screen.getByRole("img", { name: "Map of places you've visited. You are at Market." });
  expect(within(map).getByText("Lantern Gate")).toBeInTheDocument();
  expect(within(map).getByText("Old Mill")).toBeInTheDocument();
  expect(map.querySelectorAll("line")).toHaveLength(2);
  expect(map.querySelector(".map-place.current text")?.textContent).toBe("Market");
});

test("nothing to draw until you've been somewhere", () => {
  const { container } = render(<TravelMap map={{ places: [], routes: [] }} />);
  expect(container).toBeEmptyDOMElement();
});

test("a map from an older save without data draws nothing", () => {
  const { container } = render(<TravelMap map={undefined} />);
  expect(container).toBeEmptyDOMElement();
});

test("names near the edge line up inward so they are never cut off", () => {
  render(<TravelMap map={journey} />);
  const anchors = [...document.querySelectorAll(".map-place text")].map((label) => label.getAttribute("text-anchor"));
  expect(anchors).toContain("start");
  expect(anchors).toContain("end");
});

test("one place is not a map yet", () => {
  const { container } = render(<TravelMap map={{ places: [{ name: "Lantern Gate", visits: 1, current: true }], routes: [] }} />);
  expect(container).toBeEmptyDOMElement();
});

test("head back to a place you've been: it becomes your next move", async () => {
  const { default: userEvent } = await import("@testing-library/user-event");
  const { vi } = await import("vitest");
  const onTravel = vi.fn();
  render(<TravelMap map={journey} onTravel={onTravel} />);
  expect(screen.queryByRole("button", { name: "Market" })).toBeNull(); // you're already there
  await userEvent.click(screen.getByRole("button", { name: "Old Mill" }));
  expect(onTravel).toHaveBeenCalledWith("I head to Old Mill.");
});
