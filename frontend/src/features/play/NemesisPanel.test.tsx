// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import type { Nemesis } from "../../types";
import { NemesisPanel } from "./NemesisPanel";

afterEach(cleanup);

const rusk: Nemesis = {
  name: "Rusk the Burned", first: "Rusk", kind: "bandit_captain", why: "ran from you, and has been laughed at for it", ended: "",
  learned: ["Wears a charm against fire"], men: 2, met: 1, story: [{ day: 3, text: "Rusk the Burned ran from you." }, { day: 9, text: "Rusk is hiring." }],
  hideout: "", at_the_door: false, can_ask: true, say: "", settled: []
};

it("shows who it is, what they've learned, and the latest first", () => {
  render(<NemesisPanel nemesis={rusk} onDo={async () => ""} onSay={() => {}} />);
  expect(screen.getByText("Rusk the Burned")).toBeInTheDocument();
  expect(screen.getByText("Wears a charm against fire.")).toBeInTheDocument();
  expect(screen.getByText("Pays two hired hands.")).toBeInTheDocument();
  const lines = screen.getByRole("list", { name: "What has passed between you" }).textContent!;
  expect(lines.indexOf("Day 9")).toBeLessThan(lines.indexOf("Day 3"));
});

it("asks around, goes there, and calls them out", async () => {
  const act = vi.fn(async () => "Rusk is hiding at the old tannery."), say = vi.fn();
  const { rerender } = render(<NemesisPanel nemesis={rusk} onDo={act} onSay={say} />);
  fireEvent.click(screen.getByRole("button", { name: "Ask where Rusk is" }));
  await waitFor(() => expect(act).toHaveBeenCalledWith("ask"));
  expect(await screen.findByText(/old tannery/)).toBeInTheDocument();
  rerender(<NemesisPanel nemesis={{ ...rusk, can_ask: false, hideout: "the old tannery", say: "I go to the old tannery." }} onDo={act} onSay={say} />);
  fireEvent.click(screen.getByRole("button", { name: "Go to the old tannery" }));
  expect(say).toHaveBeenCalledWith("I go to the old tannery.");
  rerender(<NemesisPanel nemesis={{ ...rusk, can_ask: false, hideout: "the old tannery", at_the_door: true }} onDo={act} onSay={say} />);
  fireEvent.click(screen.getByRole("button", { name: "Call Rusk out" }));
  await waitFor(() => expect(act).toHaveBeenCalledWith("call_out"));
});

it("offers money for peace at the door, or only a word, until they've heard enough", async () => {
  const act = vi.fn(async () => "Rusk lets it go.");
  const there = { ...rusk, can_ask: false, hideout: "the old tannery", at_the_door: true, price: 5000, listens: true };
  const { rerender } = render(<NemesisPanel nemesis={there} onDo={act} onSay={() => {}} />);
  fireEvent.click(screen.getByRole("button", { name: "Offer 5,000 gp for peace" }));
  await waitFor(() => expect(act).toHaveBeenCalledWith("pay"));
  await waitFor(() => expect(screen.getByRole("button", { name: "Say that you're sorry" })).toBeEnabled());
  fireEvent.click(screen.getByRole("button", { name: "Say that you're sorry" }));
  await waitFor(() => expect(act).toHaveBeenLastCalledWith("sorry"));
  rerender(<NemesisPanel nemesis={{ ...there, listens: false }} onDo={act} onSay={() => {}} />);
  expect(screen.queryByRole("button", { name: /for peace/ })).not.toBeInTheDocument();
});

it("keeps quiet when it's over", () => {
  render(<NemesisPanel nemesis={{ ...rusk, ended: "slain", settled: [{ name: "Vessa One-Eye", how: "captured" }, { name: rusk.name, how: "slain" }] }} onDo={async () => ""} onSay={() => {}} />);
  expect(screen.getByText("Dead, by your hand.")).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: /Ask|Go to|Call/ })).toBeNull();
  expect(screen.getByText("Settled before: Vessa One-Eye.")).toBeInTheDocument();
});
