// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { act, cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, test } from "vitest";
import { PanelTitle, unfold } from "./PanelTitle";

beforeEach(() => window.localStorage.clear());
afterEach(cleanup);

test("a panel folds, and stays folded the next time", async () => {
  const { unmount } = render(<PanelTitle id="work" icon={null}>Work</PanelTitle>);
  const title = screen.getByRole("button", { name: "Work" });
  expect(title).toHaveAttribute("aria-expanded", "true");
  await userEvent.click(title);
  expect(title).toHaveAttribute("aria-expanded", "false");
  unmount();
  render(<PanelTitle id="work" icon={null}>Work</PanelTitle>);
  expect(screen.getByRole("button", { name: "Work" })).toHaveAttribute("aria-expanded", "false");
});

test("a long list starts folded, and a jump opens it", () => {
  render(<PanelTitle id="timeline" icon={null} folded>Timeline</PanelTitle>);
  const title = screen.getByRole("button", { name: "Timeline" });
  expect(title).toHaveAttribute("aria-expanded", "false");
  act(() => unfold("world"));
  expect(title).toHaveAttribute("aria-expanded", "false");
  act(() => unfold("timeline"));
  expect(title).toHaveAttribute("aria-expanded", "true");
});

test("broken storage is no trouble", () => {
  window.localStorage.setItem("tavernlight.folded", "nonsense");
  render(<PanelTitle id="map" icon={null}>Map</PanelTitle>);
  expect(screen.getByRole("button", { name: "Map" })).toHaveAttribute("aria-expanded", "true");
});
