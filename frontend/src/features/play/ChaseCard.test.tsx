// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import type { Chase } from "../../types";
import { ChaseCard } from "./ChaseCard";

afterEach(cleanup);

const hodge: Chase = {
  stage: "run", mode: "hunter", who: "Hodge", key: "bandit", gap: 70, far: 240, round: 2, rounds: 12, hp: 4, max_hp: 11, hurdle: "", ground: "town", hero: "Mira", klass: "Rogue",
  log: ["Hodge has 60 feet of a start. Go!", "Mira runs: 60 feet."],
  choices: [{ do: "dash", who: 0, label: "Run", how: "60 feet; 4 more before you're out of breath" }, { do: "friend", who: 9, label: "Send Pell round the other side", how: "Survival, DC 13" }, { do: "stop", who: 0, label: "Let them go", how: "" }]
};

it("shows how far it is, and runs", async () => {
  const move = vi.fn(async () => {});
  render(<ChaseCard chase={hodge} onMove={move} />);
  expect(screen.getByRole("img", { name: /Hodge is 70 feet ahead of you/ })).toBeInTheDocument();
  expect(screen.getByText("Round 2 of 12 · Hodge is hurt")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: /^Run/ }));
  await waitFor(() => expect(move).toHaveBeenCalledWith("dash", 0));
  await waitFor(() => expect(screen.getByRole("button", { name: /Send Pell/ })).toBeEnabled());
  fireEvent.click(screen.getByRole("button", { name: /Send Pell/ }));
  await waitFor(() => expect(move).toHaveBeenCalledWith("friend", 9));
});

it("turns the track round when you're the one who runs", () => {
  render(<ChaseCard chase={{ ...hodge, mode: "quarry", far: 200, hurdle: "Geese" }} onMove={async () => {}} />);
  expect(screen.getByRole("img", { name: /You're 70 feet ahead of Hodge; at 200 you're safe/ })).toBeInTheDocument();
  expect(screen.getByText("Geese.")).toBeInTheDocument();
});

it("says why when a move can't be made", async () => {
  render(<ChaseCard chase={hodge} onMove={async () => { throw new Error("That can't be done just now."); }} />);
  fireEvent.click(screen.getByRole("button", { name: /^Run/ }));
  expect(await screen.findByRole("alert")).toHaveTextContent("can't be done");
});
