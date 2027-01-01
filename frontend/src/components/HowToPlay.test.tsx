// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { HowToPlay } from "./HowToPlay";

afterEach(cleanup);

const load = vi.fn(async () => [
  { title: "Advantage and disadvantage", group: "The dice", text: "Roll two d20s and keep the higher, or the lower." },
  { title: "Cover", group: "A turn in a fight", text: "A low wall gives +2 to AC." }
]);

test("explains the rules a beginner meets, in sections", async () => {
  render(<HowToPlay load={load} />);
  for (const heading of ["Taking a turn", "Dice checks", "Inspiration", "Hit points and danger", "Resting", "Conditions", "Companions", "Adventures", "Your Journal"]) {
    expect(screen.getByRole("heading", { name: heading })).toBeInTheDocument();
  }
  expect(screen.getByText(/1-in-6 chance/)).toBeInTheDocument();
  expect(await screen.findByText("A turn in a fight")).toBeInTheDocument();
});

test("a word can be looked up, and the guide comes back when it's cleared", async () => {
  render(<HowToPlay load={load} />);
  await screen.findByText("The dice");
  const box = screen.getByRole("searchbox", { name: "Look up a rule" });
  fireEvent.change(box, { target: { value: "cover" } });
  expect(screen.getByText("A low wall gives +2 to AC.")).toBeInTheDocument();
  expect(screen.queryByRole("heading", { name: "Taking a turn" })).toBeNull();
  fireEvent.change(box, { target: { value: "zeppelin" } });
  expect(screen.getByText(/Nothing under that word/)).toBeInTheDocument();
  fireEvent.change(box, { target: { value: "" } });
  expect(screen.getByRole("heading", { name: "Taking a turn" })).toBeInTheDocument();
});

test("the guide stands without the rules", async () => {
  render(<HowToPlay load={async () => { throw new Error("offline"); }} />);
  expect(screen.getByRole("heading", { name: "Taking a turn" })).toBeInTheDocument();
});
