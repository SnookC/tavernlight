// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test, vi } from "vitest";
import { QuickActions } from "./PlayScreen";

afterEach(cleanup);

test("New ideas asks for fresh suggestions", async () => {
  let finish = () => {};
  const onNewIdeas = vi.fn(() => new Promise<void>((resolve) => { finish = resolve; }));
  render(<QuickActions choices={["Press on down the corridor."]} selectedAction="" disabled={false}
    onSelect={vi.fn()} onNewIdeas={onNewIdeas} />);
  await userEvent.click(screen.getByRole("button", { name: /New ideas/ }));
  expect(onNewIdeas).toHaveBeenCalledOnce();
  expect(screen.getByRole("button", { name: /Thinking/ })).toBeDisabled();
  finish();
  expect(await screen.findByRole("button", { name: /New ideas/ })).toBeEnabled();
});

test("with no suggestions there is no made-up list, just the way to ask", () => {
  render(<QuickActions choices={[]} selectedAction="" disabled={false} onSelect={vi.fn()} onNewIdeas={vi.fn(async () => undefined)} />);
  expect(screen.queryByText(/sealed ruins/)).not.toBeInTheDocument();
  expect(screen.getByText(/ask for ideas/)).toBeInTheDocument();
});

test("the idea that leads into the next chapter says so", () => {
  const onSelect = vi.fn();
  render(<QuickActions onward="Go to the Lantern Feast." choices={["Go to the Lantern Feast.", "Ask about the log."]} selectedAction="" disabled={false} onSelect={onSelect} />);
  const step = screen.getByRole("button", { name: /Go to the Lantern Feast/ });
  expect(step.className).toContain("onward");
  expect(step.textContent).toContain("The next chapter");
  expect(screen.getByRole("button", { name: "Ask about the log." }).className).toBe("");
  fireEvent.click(step);
  expect(onSelect).toHaveBeenCalledWith("Go to the Lantern Feast.");
});
