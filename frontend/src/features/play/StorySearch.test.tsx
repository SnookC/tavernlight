// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test, vi } from "vitest";
import { StorySearch } from "./StorySearch";

afterEach(cleanup);

test("finds an old moment and shows who said it and when", async () => {
  const onSearch = vi.fn(async () => [
    { turn_id: 9, turn_number: 12, speaker: "DM", snippet: "a stout woman named Berta Hollow…" },
    { turn_id: 4, turn_number: 5, speaker: "Player", snippet: "I ask Berta about the mill." }
  ]);
  render(<StorySearch onSearch={onSearch} />);
  await userEvent.type(screen.getByRole("searchbox", { name: "Search the story" }), "berta{Enter}");
  expect(onSearch).toHaveBeenCalledWith("berta");
  expect(await screen.findByText((_text, element) => element?.tagName === "P" && element.textContent === "a stout woman named Berta Hollow…")).toBeInTheDocument();
  expect(screen.getByText("GM · turn 12")).toBeInTheDocument();
  expect(screen.getByText("You · turn 5")).toBeInTheDocument();
  expect(document.querySelectorAll("mark")).toHaveLength(2);
  expect(document.querySelector("mark")?.textContent).toBe("Berta");
});

test("says so when nothing matches, and ignores one-letter searches", async () => {
  const onSearch = vi.fn(async () => []);
  render(<StorySearch onSearch={onSearch} />);
  const box = screen.getByRole("searchbox", { name: "Search the story" });
  await userEvent.type(box, "a{Enter}");
  expect(onSearch).not.toHaveBeenCalled();
  await userEvent.type(box, "zz{Enter}");
  expect(await screen.findByText("Nothing in the story matches “azz”.")).toBeInTheDocument();
});
