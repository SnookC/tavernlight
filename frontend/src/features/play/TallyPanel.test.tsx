// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";
import { TallyPanel } from "./TallyPanel";

afterEach(cleanup);

test("the tally shows the adventure in numbers", () => {
  render(<TallyPanel tally={{ moves: 42, fights_won: 3, fights_fled: 1, foes_defeated: 7, natural_20s: 2, natural_1s: 4, gold_found: 31 }} />);
  expect(screen.getByText("Adventure so far")).toBeInTheDocument();
  expect(screen.getByText("42")).toBeInTheDocument();
  expect(screen.getByText("Foes defeated")).toBeInTheDocument();
  expect(screen.getByText("7")).toBeInTheDocument();
  expect(screen.getByText("31 gp")).toBeInTheDocument();
  expect(screen.getByText("Natural 1s")).toBeInTheDocument();
});

test("nothing shows before the first move", () => {
  const { container } = render(<TallyPanel tally={{ moves: 0, fights_won: 0, fights_fled: 0, foes_defeated: 0, natural_20s: 0, natural_1s: 0, gold_found: 0 }} />);
  expect(container).toBeEmptyDOMElement();
  render(<TallyPanel tally={undefined} />);
});
