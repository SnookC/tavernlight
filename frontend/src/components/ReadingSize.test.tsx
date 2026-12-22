// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, test } from "vitest";
import { applySavedReadingSize, DiceSoundToggle, ReadingSize } from "./ReadingSize";

beforeEach(() => { localStorage.clear(); document.documentElement.style.removeProperty("--story-scale"); });
afterEach(cleanup);

test("the story text can be made larger, and the choice is remembered", async () => {
  render(<ReadingSize />);
  expect(screen.getByRole("radio", { name: "Normal" })).toBeChecked();
  await userEvent.click(screen.getByRole("radio", { name: "Largest" }));
  expect(document.documentElement.style.getPropertyValue("--story-scale")).toBe("1.3");
  expect(localStorage.getItem("tavernlight.readingSize")).toBe("largest");
  document.documentElement.style.removeProperty("--story-scale");
  applySavedReadingSize();
  expect(document.documentElement.style.getPropertyValue("--story-scale")).toBe("1.3");
});

test("a damaged saved value falls back to normal", () => {
  localStorage.setItem("tavernlight.readingSize", "gigantic");
  applySavedReadingSize();
  expect(document.documentElement.style.getPropertyValue("--story-scale")).toBe("1");
});

test("dice sound can be switched off and on", async () => {
  render(<DiceSoundToggle />);
  const box = screen.getByRole("checkbox", { name: "Dice sound" });
  expect(box).toBeChecked();
  await userEvent.click(box);
  expect(localStorage.getItem("tavernlight.diceSound")).toBe("off");
  await userEvent.click(box);
  expect(localStorage.getItem("tavernlight.diceSound")).toBeNull();
});
