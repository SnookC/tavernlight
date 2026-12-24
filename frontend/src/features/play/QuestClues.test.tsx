// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, it } from "vitest";
import { QuestClues, TruthsTold } from "./QuestClues";

afterEach(cleanup);
const ghost = { title: "Investigate the ghost", clues: ["A shadow with a lantern was seen after midnight."], left: 2, truth: "" };

it("lists the clues found and says how many are left", () => {
  const { rerender, container } = render(<QuestClues mystery={ghost} />);
  expect(screen.getByRole("list", { name: "Clues: Investigate the ghost" }).textContent).toContain("lantern");
  expect(screen.getByText(/Two more clues to find/)).toBeTruthy();
  rerender(<QuestClues mystery={{ ...ghost, clues: [], left: 3 }} />);
  expect(screen.getByText(/Three clues to find/)).toBeTruthy();
  rerender(<QuestClues mystery={{ ...ghost, left: 1 }} />);
  expect(screen.getByText(/One more clue to find/)).toBeTruthy();
  rerender(<QuestClues mystery={{ ...ghost, left: 0 }} />);
  expect(screen.getByText(/You know enough/)).toBeTruthy();
  rerender(<QuestClues />);
  expect(container.textContent).toBe("");
});

it("tells the truth only when it's over", () => {
  render(<TruthsTold mysteries={[ghost, { ...ghost, title: "Find Tam", truth: "Runa took the chest." }]} />);
  expect(screen.getByText("What was behind it: Find Tam")).toBeTruthy();
  expect(screen.queryByText(/behind it: Investigate/)).toBeNull();
});
