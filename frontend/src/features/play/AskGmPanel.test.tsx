// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { AskGmPanel } from "./AskGmPanel";

afterEach(cleanup);

test("ask the GM a question out of character and see the recent answers", async () => {
  const onAsk = vi.fn(async () => undefined);
  render(<AskGmPanel talk={[{ question: "When does the watch patrol?", answer: "At dusk." }]} onAsk={onAsk} />);
  expect(screen.getByText("At dusk.")).toBeInTheDocument();
  const ask = screen.getByRole("button", { name: "Ask" });
  expect(ask).toBeDisabled();
  fireEvent.change(screen.getByLabelText("Ask the GM"), { target: { value: "Can I climb the wall?" } });
  fireEvent.click(ask);
  expect(onAsk).toHaveBeenCalledWith("Can I climb the wall?");
  await waitFor(() => expect(screen.getByLabelText("Ask the GM")).toHaveValue(""));
});

test("past questions can be cleared", () => {
  const onClear = vi.fn(async () => undefined);
  render(<AskGmPanel talk={[{ question: "Q?", answer: "A." }]} onAsk={async () => undefined} onClear={onClear} />);
  fireEvent.click(screen.getByRole("button", { name: "Clear these" }));
  expect(onClear).toHaveBeenCalled();
});

test("nothing without a way to ask", () => {
  const { container } = render(<AskGmPanel talk={[]} />);
  expect(container).toBeEmptyDOMElement();
});

test("the panel is accessible", async () => {
  const { axe } = await import("vitest-axe");
  const { container } = render(<AskGmPanel talk={[{ question: "Q?", answer: "A." }]} onAsk={async () => undefined} />);
  expect((await axe(container)).violations).toEqual([]);
});
