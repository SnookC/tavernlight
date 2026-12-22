// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";
import { ChroniclePanel } from "./ChroniclePanel";

afterEach(cleanup);

test("lists the story so far, oldest first", () => {
  render(<ChroniclePanel entries={["Ash crossed the marsh.", "Ash swore to find the bell."]} />);
  const list = screen.getByRole("list", { name: "Story so far" });
  expect(within(list).getAllByRole("listitem").map((item) => item.textContent)).toEqual([
    "Ash crossed the marsh.",
    "Ash swore to find the bell."
  ]);
});

test("stays hidden until there is a story to tell", () => {
  const { container } = render(<ChroniclePanel entries={undefined} />);
  expect(container).toBeEmptyDOMElement();
});

test("a long story shows the latest five until you ask for all", async () => {
  const { default: userEvent } = await import("@testing-library/user-event");
  const entries = Array.from({ length: 9 }, (_, n) => `Entry ${n + 1}.`);
  render(<ChroniclePanel entries={entries} />);
  const list = screen.getByRole("list", { name: "Story so far" });
  expect(within(list).getAllByRole("listitem").map((item) => item.textContent)).toEqual([
    "Entry 5.", "Entry 6.", "Entry 7.", "Entry 8.", "Entry 9."
  ]);
  await userEvent.click(screen.getByRole("button", { name: "Show all 9 entries" }));
  expect(within(list).getAllByRole("listitem")).toHaveLength(9);
});
