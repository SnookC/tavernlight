// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import type { Crime, Heist } from "../../types";
import { CrimePanel, HeistCard } from "./CrimePanel";

afterEach(cleanup);

const town: Crime = {
  job: null, heat: 2, word: "people are locking their doors", late: true, pocket: true, table: false, asked: true, dues: 200, good: 3, hot: ["a jade frog"], hot_worth: 45,
  marks: [{ key: "judge", name: "The Judge's Lodging", owner: "Justice Amity Crowe", look: "A thin grey house.", worth: 495, known: ["old ivy, up to the second floor"], can_case: true }]
};
const inside: Heist = {
  stage: "in", house: "The Judge's Lodging", alarm: 1, most: 3, log: ["The blanket tears."], sack: [], zone: "The yard", step: 2, steps: 5, told: "Two dogs.",
  ways: [{ label: "Sit down, and let them come", how: "Animal Handling, DC 14" }, { label: "Along the fence", how: "Acrobatics, DC 14" }]
};

it("shows whose house, and what's known of it", async () => {
  const act = vi.fn(async () => "You learn that they've a cat."), go = vi.fn();
  render(<CrimePanel crime={town} onAct={act} onInside={go} />);
  expect(screen.getByRole("img", { name: "Heat 2 of 10" })).toBeInTheDocument();
  expect(screen.getByText(/You know of old ivy/)).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Look it over" }));
  await waitFor(() => expect(act).toHaveBeenCalledWith({ do: "case", what: "judge" }));
  expect(await screen.findByText("You learn that they've a cat.")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Go in" }));
  await waitFor(() => expect(go).toHaveBeenCalled());
  expect(act).toHaveBeenLastCalledWith({ do: "in", what: "judge" });
});

it("waits for the dark", () => {
  const wait = vi.fn(async () => "");
  render(<CrimePanel crime={{ ...town, late: false }} onAct={async () => ""} onWait={wait} />);
  expect(screen.queryByRole("button", { name: "Go in" })).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Wait for the dark" }));
  expect(wait).toHaveBeenCalled();
});

it("goes through a house one step at a time, or out", async () => {
  const act = vi.fn(async () => "");
  render(<HeistCard heist={inside} onAct={act} />);
  expect(screen.getByRole("img", { name: "Alarm 1 of 3" })).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: /Along the fence/ }));
  await waitFor(() => expect(act).toHaveBeenCalledWith({ do: "try", way: 1 }));
  await waitFor(() => expect(screen.getByRole("button", { name: /Slip out/ })).toBeEnabled());
  fireEvent.click(screen.getByRole("button", { name: /Slip out/ }));
  await waitFor(() => expect(act).toHaveBeenCalledWith({ do: "leave" }));
});

it("runs, fights or gives up, and then there's a judge", async () => {
  const act = vi.fn(async () => "Run!");
  const { rerender } = render(<HeistCard heist={{ ...inside, stage: "seen", alarm: 3 }} onAct={act} />);
  fireEvent.click(screen.getByRole("button", { name: /^Run/ }));
  await waitFor(() => expect(act).toHaveBeenCalledWith({ do: "run" }));
  rerender(<HeistCard heist={{ ...inside, stage: "court", fine: 900, days: 15, can_pay: false, talked: false, tried: true }} onAct={act} />);
  expect(screen.getByText("“900 gp,” says the judge, “or 15 days.”")).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: /^Pay/ })).not.toBeInTheDocument();
  expect(screen.queryByRole("button", { name: /gone in the morning/ })).not.toBeInTheDocument();
  await waitFor(() => expect(screen.getByRole("button", { name: "Serve 15 days" })).toBeEnabled());
  fireEvent.click(screen.getByRole("button", { name: "Serve 15 days" }));
  await waitFor(() => expect(act).toHaveBeenCalledWith({ do: "serve" }));
});
