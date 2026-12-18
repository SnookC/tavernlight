// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";
import { RollResultCard } from "./RollResultCard";

afterEach(cleanup);

test("shows the roll result big and clear", () => {
  render(<RollResultCard roll={{ id: 1, pending_roll_id: 1, formula: "1d20+3", rolls: [17], modifier: 3, total: 20,
    dc: 15, outcome: "success", reason: "Strength (Athletics) check" }} />);
  const card = screen.getByRole("region", { name: "Roll result" });
  expect(card).toHaveTextContent("20");
  expect(card).toHaveTextContent("Success");
  expect(card).toHaveTextContent("17 + 3 = 20 vs DC 15");
  expect(card).toHaveTextContent("Strength (Athletics) check");
});
