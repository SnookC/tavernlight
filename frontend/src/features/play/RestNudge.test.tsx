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
