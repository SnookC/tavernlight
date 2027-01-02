// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import type { Sheet } from "../../types";
import { NewsPanel } from "./NewsSheet";

afterEach(cleanup);

const sheet: Sheet = {
  title: "The Eldoria Chimney", motto: "Also good for wrapping fish", issue: 2, day: 8, number: 712,
  stories: [{ headline: "GOOSE AT LARGE", text: "A goose has taken the bridge." }, { headline: "ROOF GONE", text: "It's on the school now." }],
  wanted: ["I row. You keep what's in the water in the water. Gil Merriweather."], notices: ["LOST: my way."],
  letter: { text: "Who's paying for the bridge?", signed: "An Old Resident" }, advice: { headline: "SAVING CANDLES", text: "Go to bed." }, weather: "thick fog"
};

it("is bought, read and folded up again", async () => {
  const buy = vi.fn(async () => sheet);
  const { rerender } = render(<NewsPanel news={{ sale: { title: sheet.title, headline: "GOOSE AT LARGE", price: "2 cp" }, sheet: null }} onBuy={buy} />);
  expect(screen.getByText(/A boy is shouting: “GOOSE AT LARGE!”/)).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "Buy it (2 cp)" }));
  await waitFor(() => expect(screen.getByRole("heading", { name: "ROOF GONE" })).toBeTruthy());
  expect(screen.getByText("LOST: my way.")).toBeTruthy();
  fireEvent.click(screen.getByText("Fold it up"));
  expect(screen.queryByText("LOST: my way.")).toBeNull();
  rerender(<NewsPanel news={{ sale: null, sheet }} onBuy={buy} />);
  fireEvent.click(screen.getByRole("button", { name: "Read it again" }));
  expect(screen.getByText("An Old Resident")).toBeTruthy();
});

it("says so when there's no copper left, and isn't there out in the wild", async () => {
  const { container, rerender } = render(<NewsPanel news={{ sale: { title: "The Owl", headline: "MYSTERY SMELL", price: "2 cp" }, sheet: null }} onBuy={async () => { throw new Error("The boy doesn't give credit."); }} />);
  fireEvent.click(screen.getByRole("button", { name: "Buy it (2 cp)" }));
  expect((await screen.findByRole("alert")).textContent).toContain("credit");
  rerender(<NewsPanel news={null} onBuy={async () => sheet} />);
  expect(container.textContent).toBe("");
});
