// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { axe } from "vitest-axe";
import { InnerVoicesPanel, InnerWhisper } from "./InnerVoices";

afterEach(cleanup);

const NOW = { voice: "greed", name: "Greed", line: "Nobody has counted those.", move: "I pocket a few of the coins.", earns: true };

it("says its line, and has a move ready", async () => {
  const onAnswer = vi.fn(async () => {});
  const { container } = render(<InnerWhisper now={NOW} busy={false} onAnswer={onAnswer} />);
  expect(screen.getByRole("complementary", { name: "Greed, in your head" })).toHaveTextContent("Nobody has counted those.");
  fireEvent.click(screen.getByRole("button", { name: /I pocket a few of the coins\.\s*Inspiration/ }));
  expect(onAnswer).toHaveBeenLastCalledWith(true);
  fireEvent.click(screen.getByRole("button", { name: "Not now" }));
  expect(onAnswer).toHaveBeenLastCalledWith(false);
  expect((await axe(container)).violations).toEqual([]);
});

it("is quiet most of the time", () => {
  expect(render(<InnerWhisper now={null} busy={false} onAnswer={vi.fn()} />).container).toBeEmptyDOMElement();
});

it("lets in two at most", async () => {
  const onChoose = vi.fn(async () => {});
  const all = ["Greed", "Pride", "Fear"].map((name) => ({ key: name.toLowerCase(), name, told: `About ${name}.` }));
  const { container, rerender } = render(<InnerVoicesPanel inner={{ mine: ["greed"], most: 2, all, now: null }} hero="Mira" onChoose={onChoose} />);
  fireEvent.click(screen.getByRole("checkbox", { name: /Pride/ }));
  expect(onChoose).toHaveBeenCalledWith(["greed", "pride"]);
  rerender(<InnerVoicesPanel inner={{ mine: ["greed", "pride"], most: 2, all, now: null }} hero="Mira" onChoose={onChoose} />);
  expect(screen.getByRole("checkbox", { name: /Fear/ })).toBeDisabled();
  expect((await axe(container)).violations).toEqual([]);
});
