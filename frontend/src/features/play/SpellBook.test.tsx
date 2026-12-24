// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test, vi } from "vitest";
import type { SpellCard } from "../../types";
import { SpellBook } from "./SpellBook";

afterEach(cleanup);

const option = (key: string, name: string, level: number, tags: string[] = []) => ({ key, name, level, text: `${name} text.`, tags });
const card: SpellCard = {
  cantrips: ["fire_bolt"], cantrip_limit: 1, prepared: ["shield", "sleep"], prepared_limit: 2, always: [], arcana: [],
  chosen: ["shield"], changes: 0, when: "Spells can be changed after a long rest.", reactions: { shield: true },
  book: ["shield", "sleep", "grease"], book_size: 6, book_chosen: [], scrolls: [{ key: "web", name: "Web", price: 100 }],
  options: [option("fire_bolt", "Fire Bolt", 0), option("ray_of_frost", "Ray of Frost", 0), option("shield", "Shield", 1, ["reaction"]),
    option("sleep", "Sleep", 1, ["concentration"]), option("grease", "Grease", 1), option("bane", "Bane", 1)]
};

function show(change: Partial<SpellCard> = {}, more = {}) {
  const props = { onChoose: vi.fn(async () => undefined), onReaction: vi.fn(async () => undefined), onCopy: vi.fn(async () => undefined), ...more };
  render(<SpellBook name="Iris" characterClass="Wizard" card={{ ...card, ...change }} inFight={false} {...props} />);
  return props;
}

test("the list shows what's ready and how many places there are", async () => {
  const user = userEvent.setup();
  show();
  await user.click(screen.getByText("Spells"));
  expect(screen.getByText("2 of 2 ready")).toBeInTheDocument();
  expect(screen.getByRole("checkbox", { name: /Shield text/ })).toBeChecked();
  expect(screen.getByRole("checkbox", { name: /Grease text/ })).not.toBeChecked();
});

test("choosing another spell pushes out one that was filled in, never one that was chosen", async () => {
  const user = userEvent.setup();
  const { onChoose } = show();
  await user.click(screen.getByText("Spells"));
  await user.click(screen.getByRole("checkbox", { name: /Grease text/ }));
  await user.click(screen.getByRole("button", { name: "Save these spells" }));
  expect(onChoose).toHaveBeenCalledWith({ prepared: ["shield", "grease"] });
});

test("giving up a chosen spell needs a change to spend", async () => {
  const user = userEvent.setup();
  show();
  await user.click(screen.getByText("Spells"));
  expect(screen.getByRole("checkbox", { name: /Shield text/ })).toBeDisabled();
  expect(screen.getByText(/changed after a long rest/)).toBeInTheDocument();
  cleanup();
  show({ changes: 99 });
  await user.click(screen.getByText("Spells"));
  expect(screen.getByRole("checkbox", { name: /Shield text/ })).toBeEnabled();
});

test("a wizard writes new pages and copies scrolls", async () => {
  const user = userEvent.setup();
  const { onChoose, onCopy } = show();
  await user.click(screen.getByText("Spells"));
  await user.click(screen.getByRole("button", { name: "Write Bane in the spellbook" }));
  expect(onChoose).toHaveBeenCalledWith({ book: ["bane"] });
  await user.click(screen.getByRole("button", { name: "Copy Web from its scroll (100 gp)" }));
  expect(onCopy).toHaveBeenCalledWith("web");
});

test("reaction spells can be held back", async () => {
  const user = userEvent.setup();
  const { onReaction } = show();
  await user.click(screen.getByText("Spells"));
  const row = screen.getByRole("group", { name: "Reactions" });
  await user.click(within(row).getByRole("checkbox", { name: /Shield goes up by itself/ }));
  expect(onReaction).toHaveBeenCalledWith("shield", false);
});
