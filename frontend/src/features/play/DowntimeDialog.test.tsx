// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { DowntimeDialog } from "./DowntimeDialog";

afterEach(cleanup);

test("pick an activity and a number of days, then spend them", () => {
  const onSpend = vi.fn();
  render(<DowntimeDialog onSpend={onSpend} onClose={() => undefined} />);
  fireEvent.click(screen.getByRole("radio", { name: /Brew potions/ }));
  fireEvent.change(screen.getByLabelText("Days"), { target: { value: "3" } });
  expect(screen.getByText(/75 gp of herbs/)).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Spend the days" }));
  expect(onSpend).toHaveBeenCalledWith("brew", 3, "");
});

test("research needs something to look into", async () => {
  const onSpend = vi.fn();
  render(<DowntimeDialog onSpend={onSpend} onClose={() => undefined} />);
  fireEvent.click(screen.getByRole("radio", { name: /Research/ }));
  const spend = screen.getByRole("button", { name: "Spend the days" });
  expect(spend).toBeDisabled();
  fireEvent.change(screen.getByLabelText("What to research"), { target: { value: "the Shattered Gate" } });
  fireEvent.click(spend);
  expect(onSpend).toHaveBeenCalledWith("research", 1, "the Shattered Gate");
});

test("waiting can take a month, and a week is the most for the rest", () => {
  const onSpend = vi.fn();
  render(<DowntimeDialog onSpend={onSpend} onClose={() => undefined} />);
  fireEvent.click(screen.getByRole("radio", { name: /Let the days go by/ }));
  fireEvent.change(screen.getByLabelText("Days"), { target: { value: "28" } });
  fireEvent.click(screen.getByRole("button", { name: "Spend the days" }));
  expect(onSpend).toHaveBeenCalledWith("wait", 28, "");
  fireEvent.click(screen.getByRole("radio", { name: /Carouse/ }));
  expect(screen.getByLabelText("Days")).toHaveValue("7");
});

test("the dialog is accessible", async () => {
  const { axe } = await import("vitest-axe");
  const { container } = render(<DowntimeDialog onSpend={() => undefined} onClose={() => undefined} />);
  expect((await axe(container)).violations).toEqual([]);
});
