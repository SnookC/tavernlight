// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import type { JobsView } from "../../types";
import { JobsPanel } from "./JobsPanel";

afterEach(cleanup);

const offer = { key: "cellar", title: "Something in the Cellar", who: "Marta Quill", role: "an innkeeper", pitch: "The cat won't go down there.", pay: 15, risk: "May come to a fight", haggled: false };
const board: JobsView = { in_town: true, full: false, taken: [], offers: [offer, { ...offer, key: "letter", title: "A Sealed Letter", haggled: true }] };
const run = () => ({ onTake: vi.fn().mockResolvedValue("Job taken."), onHaggle: vi.fn().mockResolvedValue("She goes up to 20 gp."), onMove: vi.fn() });

it("offers work, and lets you ask for more once", async () => {
  const on = run();
  render(<JobsPanel jobs={board} {...on} />);
  expect(screen.getAllByText(/Marta Quill, an innkeeper. May come to a fight./)).toHaveLength(2);
  expect(screen.queryByRole("button", { name: "Ask for more: A Sealed Letter" })).toBeNull();
  await userEvent.click(screen.getByRole("button", { name: "Ask for more: Something in the Cellar" }));
  expect(on.onHaggle).toHaveBeenCalledWith("cellar");
  expect((await screen.findByRole("status")).textContent).toContain("20 gp");
  await userEvent.click(screen.getByRole("button", { name: "Take it: Something in the Cellar" }));
  expect(on.onTake).toHaveBeenCalledWith("cellar");
});

it("helps with the jobs in hand, and says why there are no others", async () => {
  const on = run();
  const taken = [{ title: "A Sealed Letter", who: "Osric Tannen", pay: 1200, spot: "the last house on Lantern Street" }];
  const { rerender } = render(<JobsPanel jobs={{ in_town: false, full: false, offers: [], taken }} {...on} />);
  expect(screen.getByText(/no work out here/)).toBeTruthy();
  expect(screen.getByText(/pays 1,200 gp. The last house on Lantern Street./)).toBeTruthy();
  await userEvent.click(screen.getByRole("button", { name: "Report back: A Sealed Letter" }));
  expect(on.onMove).toHaveBeenCalledWith("I go back to Osric Tannen and report on the job: A Sealed Letter.");
  rerender(<JobsPanel jobs={{ ...board, full: true, taken }} {...on} />);
  expect(screen.getByText(/Two jobs at a time is plenty/)).toBeTruthy();
  expect(screen.queryByRole("button", { name: /Take it/ })).toBeNull();
});

it("sends you to collect your pay when a job is done", async () => {
  const on = run();
  render(<JobsPanel jobs={{ ...board, owed: [{ title: "A Sealed Letter", who: "Osric Tannen", pay: 1200 }] }} {...on} />);
  expect(screen.getByText(/Osric Tannen will pay when you tell them/)).toBeTruthy();
  await userEvent.click(screen.getByRole("button", { name: "Collect the pay: A Sealed Letter" }));
  expect(on.onMove).toHaveBeenCalledWith("I go to Osric Tannen, tell them the job is done, and ask for my pay.");
});

it("shows what went wrong", async () => {
  const on = run();
  on.onTake.mockRejectedValueOnce(new Error("Somebody else has taken that job."));
  render(<JobsPanel jobs={board} {...on} />);
  await userEvent.click(screen.getByRole("button", { name: "Take it: A Sealed Letter" }));
  expect((await screen.findByRole("alert")).textContent).toContain("Somebody else");
});

it("says what you have already, and whom to bring it to", async () => {
  const on = run();
  const job = { title: "The Box That Walked", who: "Edric Voss", pay: 40, spot: "a boathouse" };
  const { rerender } = render(<JobsPanel jobs={{ ...board, taken: [job] }} {...on} />);
  await userEvent.click(screen.getByRole("button", { name: "Set out: The Box That Walked" }));
  expect(on.onMove).toHaveBeenCalledWith("I set out for the boathouse to do the job for Edric Voss.");
  rerender(<JobsPanel jobs={{ ...board, taken: [{ ...job, has: "goldsmith's strongbox" }] }} {...on} />);
  expect(screen.getByText("Edric Voss pays 40 gp. You have the goldsmith's strongbox.")).toBeTruthy();
  expect(screen.queryByRole("button", { name: /Set out/ })).toBeNull();
  await userEvent.click(screen.getByRole("button", { name: "Bring it back: The Box That Walked" }));
  expect(on.onMove).toHaveBeenCalledWith("I go back to Edric Voss and bring them the goldsmith's strongbox.");
});
