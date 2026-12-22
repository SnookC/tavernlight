// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import type { LoreDocument } from "../../types";
import { LorePanel } from "./LorePanel";

afterEach(cleanup);

const doc = (extra: Partial<LoreDocument>): LoreDocument => ({
  id: 1, filename: "Book.pdf", status: "ready", chunks: 10, size_bytes: 2048, page_count: 3, attempts: 1,
  embed_model: "", created_at: "", updated_at: "", error: null, ...extra
});

function renderPanel(lore: LoreDocument[], onToggleAdventure = vi.fn()) {
  render(<LorePanel lore={lore} worker={null} onRefresh={vi.fn()} onUpload={vi.fn()} onDelete={vi.fn()}
    onToggleAdventure={onToggleAdventure} />);
  return onToggleAdventure;
}

test("a book can be marked as an adventure", () => {
  const toggle = renderPanel([doc({ id: 3, filename: "Lost Mine.pdf" })]);
  const button = screen.getByRole("button", { name: "Use Lost Mine.pdf as an adventure" });
  expect(button).toHaveAttribute("aria-pressed", "false");
  fireEvent.click(button);
  expect(toggle).toHaveBeenCalledWith(3, true);
});

test("an adventure shows its guide progress and can be unmarked", () => {
  const toggle = renderPanel([doc({ id: 3, filename: "Lost Mine.pdf", adventure_status: "building", adventure_done: 4, adventure_total: 30 })]);
  expect(screen.getByText("Preparing adventure: section 4 of 30")).toBeInTheDocument();
  const button = screen.getByRole("button", { name: "Use Lost Mine.pdf as an adventure" });
  expect(button).toHaveAttribute("aria-pressed", "true");
  fireEvent.click(button);
  expect(toggle).toHaveBeenCalledWith(3, false);
});
