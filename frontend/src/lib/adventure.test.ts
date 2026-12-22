import { describe, expect, it } from "vitest";
import type { LoreDocument } from "../types";
import { adventureLabel, adventureBooks } from "./adventure";

const book = (extra: Partial<LoreDocument>): LoreDocument => ({
  id: 1, filename: "Lost Mine.pdf", status: "ready", chunks: 1, size_bytes: 1, page_count: 1, attempts: 1,
  embed_model: "", created_at: "", updated_at: "", error: null, ...extra
});

describe("adventure labels", () => {
  it("shows guide progress while it is being prepared", () => {
    expect(adventureLabel(book({ adventure_status: "building", adventure_done: 12, adventure_total: 40 })))
      .toBe("Preparing adventure: section 12 of 40");
  });
  it("explains a book that must be read first", () => {
    expect(adventureLabel(book({ adventure_status: "waiting" }))).toBe("Adventure: reading the book first");
  });
  it("says when the guide is ready", () => {
    expect(adventureLabel(book({ adventure_status: "ready", adventure_total: 40, adventure_done: 40 }))).toBe("Adventure guide ready");
  });
  it("shows nothing for ordinary books", () => {
    expect(adventureLabel(book({}))).toBeNull();
  });
  it("lists only books marked as adventures", () => {
    const list = [book({ id: 1 }), book({ id: 2, adventure_status: "building" }), book({ id: 3, adventure_status: "ready" })];
    expect(adventureBooks(list).map((item) => item.id)).toEqual([2, 3]);
  });
});
