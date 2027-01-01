// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { AcrossTheTable } from "./AcrossTheTable";

afterEach(cleanup);

test("asks who the question is for, and the story hears it only when it's meant to", () => {
  const say = vi.fn();
  const onSettled = vi.fn();
  render(<AcrossTheTable held={{ words: "How do I heal?", say }} onAsk={vi.fn(async () => {})} onSettled={onSettled} />);
  expect(screen.getByRole("button", { name: "Ask the GM" })).toHaveFocus();
  fireEvent.click(screen.getByRole("button", { name: "Say it in the story" }));
  expect(say).toHaveBeenCalledOnce();
  expect(onSettled).toHaveBeenCalledWith(false);
});

test("shows the answer and the rule itself, until it's put away", async () => {
  const onAsk = vi.fn(async () => {});
  const onSettled = vi.fn();
  const view = render(<AcrossTheTable held={{ words: "How do I  heal?", say: vi.fn() }} onAsk={onAsk} onSettled={onSettled} />);
  fireEvent.click(screen.getByRole("button", { name: "Ask the GM" }));
  expect(screen.getByRole("status")).toHaveTextContent("thinks about it");
  await waitFor(() => expect(onSettled).toHaveBeenCalledWith(true));
  view.rerender(<AcrossTheTable held={null} onAsk={onAsk} onSettled={onSettled}
    talk={[{ question: "How do I heal?", answer: "Sleep on it.", rules: [{ title: "Long rest", text: "Eight hours." }] }]} />);
  expect(screen.getByText("Sleep on it.")).toBeInTheDocument();
  expect(screen.getByRole("list", { name: "The rule itself" })).toHaveTextContent("Long rest. Eight hours.");
  fireEvent.click(screen.getByRole("button", { name: "Put the answer away" }));
  expect(screen.queryByText("Sleep on it.")).toBeNull();
});

test("an old answer isn't brought up again", () => {
  const { container } = render(<AcrossTheTable held={null} onAsk={vi.fn(async () => {})} onSettled={vi.fn()} talk={[{ question: "Old?", answer: "Yes." }]} />);
  expect(container).toBeEmptyDOMElement();
});
