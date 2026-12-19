import { describe, expect, it } from "vitest";
import type { LoreDocument } from "../types";
import { loreProgress } from "./loreProgress";

const book = (extra: Partial<LoreDocument>): LoreDocument => ({
  id: 1, filename: "Monster Manual.pdf", status: "indexing", chunks: 0, size_bytes: 1, page_count: 0,
  attempts: 1, embed_model: "", created_at: "", updated_at: "", error: null,
  progress_done: null, progress_total: null, reading_scans: false, ...extra
});

describe("loreProgress", () => {
  it("counts scanned pages while they are read", () => {
    expect(loreProgress(book({ progress_done: 12, progress_total: 360, reading_scans: true }))).toEqual({
      label: "Reading scanned pages 12 of 360", percent: 3
    });
  });

  it("counts ordinary pages too", () => {
    expect(loreProgress(book({ progress_done: 50, progress_total: 200 }))?.label).toBe("Reading pages 50 of 200");
  });

  it("says when the pages are being made searchable", () => {
    expect(loreProgress(book({ progress_done: 360, progress_total: 360, reading_scans: true }))).toEqual({
      label: "Making the pages searchable for the GM", percent: 100
    });
  });

  it("shows nothing for books that are not being read", () => {
    expect(loreProgress(book({ status: "ready" }))).toBeNull();
    expect(loreProgress(book({ status: "indexing" }))).toBeNull();
  });
});
