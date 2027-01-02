// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { axe } from "vitest-axe";
import { RehearsalShelf } from "./RehearsalShelf";

afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

const STORY = { number: 7, title: "The Late Ferry", hero: "Bram Sedge, Orc Barbarian", by: "a fighter", moves: 1 };
const reply = (body: unknown, status = 200) => vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } })));

it("opens an evening to read, and closes it again", async () => {
  reply({ ...STORY, lines: [{ who: "gm", text: "The ferry is late.\n\nIt rains." }, { who: "player", text: "I wait." }, { who: "roll", text: "Perception: 14" }], end: "Level 1, 7 of 9 HP. In the pack: 15 gp." });
  const { container } = render(<RehearsalShelf stories={[STORY]} />);
  const button = screen.getByRole("button", { name: /The Late Ferry.*1 move\./ });
  expect(button).toHaveAttribute("aria-expanded", "false");
  fireEvent.click(button);
  const story = await screen.findByRole("region", { name: "The story: The Late Ferry" });
  expect(story).toHaveTextContent("The ferry is late.It rains.I wait.Perception: 14At the end: Level 1, 7 of 9 HP.");
  expect((await axe(container)).violations).toEqual([]);
  fireEvent.click(button);
  expect(screen.queryByRole("region", { name: /The story/ })).not.toBeInTheDocument();
});

it("says so when an evening has made room for a newer one", async () => {
  reply({ detail: "That evening isn't on the shelf any more." }, 404);
  render(<RehearsalShelf stories={[STORY]} />);
  fireEvent.click(screen.getByRole("button"));
  expect(await screen.findByRole("alert")).toBeInTheDocument();
});

it("isn't there while nothing has been played", () => {
  const { container } = render(<RehearsalShelf stories={[]} />);
  expect(container).toBeEmptyDOMElement();
});
