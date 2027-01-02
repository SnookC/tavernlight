// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { axe } from "vitest-axe";
import type { RehearsalAudition } from "../../types";
import { AuditionPanel, loadOthers } from "./Audition";

afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

const RESULT: RehearsalAudition = {
  model: "qwen2.5:7b", beside: "qwen2.5:14b", when: "2027-01-02T03:10", scenes: 20, bad: 11, bad_beside: 5, words: 120, words_beside: 131, seconds: 4.1,
  seconds_beside: 9.3, verdict: "It makes clearly more mistakes, and it's 2.3 times as fast.", wrong: [["Lists your options", 6, 1]]
};

it("offers whoever else is installed, and nobody is asked before you look", async () => {
  const load = vi.fn(async () => ["qwen2.5:7b"]), audition = vi.fn();
  const { container } = render(<AuditionPanel auditions={[]} running={false} onAudition={audition} load={load} />);
  expect(load).not.toHaveBeenCalled();
  const details = container.querySelector("details")!;
  details.open = true;
  fireEvent(details, new Event("toggle"));
  fireEvent.click(await screen.findByRole("button", { name: "qwen2.5:7b" }));
  expect(audition).toHaveBeenCalledWith("qwen2.5:7b");
  expect((await axe(container)).violations).toEqual([]);
});

it("shows both side by side", async () => {
  const { container } = render(<AuditionPanel auditions={[RESULT]} running onAudition={vi.fn()} />);
  expect(screen.getByText(/clearly more mistakes/)).toBeInTheDocument();
  expect(screen.getByText("January 2, beside qwen2.5:14b")).toBeInTheDocument();
  expect(screen.getByRole("row", { name: "With a mistake 11 5" })).toBeInTheDocument();
  expect(screen.getByRole("row", { name: "Lists your options 6 1" })).toBeInTheDocument();
  expect(container.querySelector("details")).toBeNull();
  expect((await axe(container)).violations).toEqual([]);
});

it("leaves out the storyteller you have and the one that only reads", async () => {
  const told = { chat_model: "qwen2.5:14b", embed_model: "nomic-embed-text", models: ["nomic-embed-text:latest", "qwen2.5:14b", "qwen2.5:7b"].map((name) => ({ name, capabilities: [] })) };
  vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify(told), { headers: { "Content-Type": "application/json" } })));
  expect(await loadOthers()).toEqual(["qwen2.5:7b"]);
});
