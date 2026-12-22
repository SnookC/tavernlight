// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";
import { HowToPlay } from "./HowToPlay";

afterEach(cleanup);

test("explains the rules a beginner meets, in sections", () => {
  render(<HowToPlay />);
  for (const heading of ["Taking a turn", "Dice checks", "Inspiration", "Hit points and danger", "Resting", "Conditions", "Companions", "Published adventures", "Your Journal"]) {
    expect(screen.getByRole("heading", { name: heading })).toBeInTheDocument();
  }
  expect(screen.getByText(/1-in-6 chance/)).toBeInTheDocument();
});
