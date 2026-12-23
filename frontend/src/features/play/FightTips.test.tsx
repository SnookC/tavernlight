// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, test } from "vitest";
import { FightTips } from "./FightTips";

beforeEach(() => window.localStorage.clear());
afterEach(cleanup);

test("a first fight shows a few plain tips that can be put away for good", async () => {
  const { unmount } = render(<FightTips fightsWon={0} />);
  expect(screen.getByRole("region", { name: "Fight tips" })).toHaveTextContent("Pick an action");
  expect(screen.getByText(/number keys/i)).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Got it" }));
  expect(screen.queryByRole("region", { name: "Fight tips" })).not.toBeInTheDocument();
  unmount();
  render(<FightTips fightsWon={0} />);
  expect(screen.queryByRole("region", { name: "Fight tips" })).not.toBeInTheDocument();
});

test("veterans of a few fights never see them", () => {
  render(<FightTips fightsWon={3} />);
  expect(screen.queryByRole("region", { name: "Fight tips" })).not.toBeInTheDocument();
});

test("the tips have no automated accessibility problems", async () => {
  const { axe } = await import("vitest-axe");
  const { container } = render(<FightTips fightsWon={0} />);
  expect((await axe(container)).violations).toEqual([]);
});
