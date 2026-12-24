import { describe, expect, it } from "vitest";
import { gpuNote } from "./gpu";

describe("gpuNote", () => {
  it("says nothing when the model sits fully on the graphics card", () => {
    expect(gpuNote({ "qwen3.5:9b": 100 })).toBeNull();
  });
  it("says nothing when no model is loaded yet", () => {
    expect(gpuNote({})).toBeNull();
    expect(gpuNote(undefined)).toBeNull();
  });
  it("warns when a model runs on the processor", () => {
    const note = gpuNote({ "qwen2.5:14b": 0 });
    expect(note?.short).toBe("Running on processor (slow)");
    expect(note?.detail).toContain("qwen2.5:14b");
    expect(note?.detail).toContain("processor");
  });
  it("warns when a model only partly fits on the card", () => {
    const note = gpuNote({ "big:20b": 60 });
    expect(note?.short).toBe("Model partly on processor");
    expect(note?.detail).toContain("60%");
  });
});
