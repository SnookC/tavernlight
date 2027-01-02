// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it } from "vitest";
import { PapersPanel } from "../features/play/PapersPanel";
import { laidOut, type WrittenThing } from "../lib/papers";
import { StoryParagraph } from "./Written";

afterEach(cleanup);

const note: WrittenThing = {
  turn: 4, kind: "letter", title: "A note", text: "Find Josune and retrieve the lantern.", signed: "F.", raw: "Find Josune and retrieve the lantern. —F.", where: "A note lies under the cup."
};

it("lays a letter on the table and goes on with the story below it", () => {
  const { container } = render(<StoryParagraph papers={[note]} text="You unfold it. The words on it read, “Find Josune and retrieve the lantern. —F.” Outside, a dog barks." />);
  expect([...container.querySelectorAll(":scope > p")].map((one) => one.textContent)).toEqual(["You unfold it. The words on it read:", "Outside, a dog barks."]);
  const paper = screen.getByRole("figure", { name: "A note, word for word" });
  expect(paper.textContent).toBe("Find Josune and retrieve the lantern.F.");
  expect(paper.className).toContain("written-letter");
});

it("leaves a sentence in one piece that goes on after the words", () => {
  const plaque = { ...note, kind: "stone" as const, title: "A plaque", text: "To the twelve", raw: "To the twelve", signed: "" };
  const text = "A plaque reads “To the twelve”, and below it somebody has spat.";
  expect(laidOut(text, [plaque])).toEqual([{ said: text }]);
  expect(laidOut("Nothing is written here.", [plaque])).toEqual([{ said: "Nothing is written here." }]);
});

it("keeps everything that was read in the journal", () => {
  const many = Array.from({ length: 5 }, (_, index) => ({ ...note, turn: index, raw: `${index} ${note.raw}`, text: `${index} ${note.text}` }));
  render(<PapersPanel papers={many} />);
  expect(screen.getAllByRole("figure")).toHaveLength(3);
  fireEvent.click(screen.getByRole("button", { name: "Show all 5" }));
  expect(screen.getAllByRole("figure")).toHaveLength(5);
  cleanup();
  const { container } = render(<PapersPanel papers={[]} />);
  expect(container.textContent).toBe("");
});
