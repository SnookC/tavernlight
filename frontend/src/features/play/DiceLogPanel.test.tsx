// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";
import { DiceLogPanel } from "./DiceLogPanel";

afterEach(cleanup);

const LOG = {
  d20_count: 2,
  d20_average: 10.5,
  rolls: [
    { id: 2, what: "Stealth: Sneak past", formula: "1d20+5", faces: [20], natural: 20, modifier: 5, total: 25, dc: 15, outcome: "success" as const },
    { id: 1, what: "Weapon attack", formula: "1d20+3", faces: [1], natural: 1, modifier: 3, total: 4, dc: 13, outcome: "failure" as const }
  ]
};

test("the log shows each roll and how fair the dice have been", () => {
  render(<DiceLogPanel log={LOG} />);
  expect(screen.getByText(/average 10.5 over 2 rolls/)).toBeInTheDocument();
  expect(screen.getByText("Stealth: Sneak past")).toBeInTheDocument();
  expect(screen.getByText("25 vs DC 15 · success")).toBeInTheDocument();
  expect(screen.getByText(/natural 20/)).toBeInTheDocument();
  expect(screen.getByText(/natural 1$/)).toBeInTheDocument();
});

test("no rolls, no panel; and it's accessible", async () => {
  const { container } = render(<DiceLogPanel log={{ rolls: [], d20_count: 0, d20_average: null }} />);
  expect(container).toBeEmptyDOMElement();
  cleanup();
  const { container: full } = render(<DiceLogPanel log={LOG} />);
  const { axe } = await import("vitest-axe");
  expect((await axe(full)).violations).toEqual([]);
});
