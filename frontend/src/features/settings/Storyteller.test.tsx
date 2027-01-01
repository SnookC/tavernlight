// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { act, cleanup, fireEvent, render, renderHook, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { axe } from "vitest-axe";
import { useStoryteller, type StorytellerControls } from "../../hooks/useStoryteller";
import type { StorytellerView } from "../../types";
import { StorytellerCard, StorytellerSettings, gigabytes, howLong } from "./Storyteller";

afterEach(() => { cleanup(); vi.unstubAllGlobals(); vi.useRealTimers(); });

const choice = (key: string, more = {}) => ({
  key, name: `The ${key} one`, model: `model:${key}`, told: `About ${key}.`, best: false, here: false, bring: 9_264_000_000, warning: "", fits: true, ...more
});
const VIEW: StorytellerView = {
  state: "none", own: false, can_bring: true, card: { name: "AMD Radeon RX 9060 XT", gigabytes: 16 }, free: 5e11, model: "model:big", failed: "", note: "", coming: null,
  choices: [choice("big", { best: true }), choice("middle", { bring: 4_954_000_000 }), choice("small", { warning: "Slow." })]
};
const teller = (view: Partial<StorytellerView>, more = {}): StorytellerControls => ({
  view: { ...VIEW, ...view }, error: "", bring: vi.fn(async () => {}), halt: vi.fn(async () => {}), look: vi.fn(async () => {}), goBack: vi.fn(async () => {}), ...more
});

it("offers the one that suits this PC, and brings it", async () => {
  const controls = teller({});
  const { container } = render(<StorytellerCard teller={controls} onHeroes={vi.fn()} />);
  expect(screen.getByText(/Your graphics card is the AMD Radeon RX 9060 XT, with 16 GB/)).toBeInTheDocument();
  expect(screen.getByRole("radio", { name: /The big one/ })).toBeChecked();
  fireEvent.click(screen.getByRole("button", { name: "Bring it here (9.3 GB)" }));
  expect(controls.bring).toHaveBeenCalledWith("big");
  fireEvent.click(screen.getByRole("radio", { name: /The middle one/ }));
  fireEvent.click(screen.getByRole("button", { name: "Bring it here (5.0 GB)" }));
  expect(controls.bring).toHaveBeenLastCalledWith("middle");
  expect((await axe(container)).violations).toEqual([]);
});

it("says how far along it is, and can be stopped", async () => {
  const controls = teller({ state: "coming", coming: { choice: "big", step: "model", told: "Bringing the storyteller", done: 4.5e9, total: 9e9, left: 600 } });
  const heroes = vi.fn();
  const { container } = render(<StorytellerCard teller={controls} onHeroes={heroes} />);
  expect(screen.getByRole("status")).toHaveTextContent("4.5 GB of 9.0 GB, about 10 minutes left");
  expect(screen.getByRole("progressbar")).toHaveAttribute("value", "50");
  fireEvent.click(screen.getByRole("button", { name: /make your hero/ }));
  expect(heroes).toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button", { name: /Stop for now/ }));
  expect(controls.halt).toHaveBeenCalled();
  expect((await axe(container)).violations).toEqual([]);
});

it("isn't there when there's somebody to tell the story", () => {
  const { container, rerender } = render(<StorytellerCard teller={teller({ state: "ready" })} onHeroes={vi.fn()} />);
  expect(container).toBeEmptyDOMElement();
  rerender(<StorytellerCard teller={teller({ state: "elsewhere" })} onHeroes={vi.fn()} />);
  expect(container).toBeEmptyDOMElement();
});

it("says what went wrong, and doesn't offer what doesn't fit", () => {
  render(<StorytellerCard teller={teller({ state: "failed", failed: "The connection keeps breaking off.", choices: [choice("big", { best: true, fits: false })] })} onHeroes={vi.fn()} />);
  expect(screen.getByRole("alert")).toHaveTextContent("The connection keeps breaking off.");
  expect(screen.getByRole("button", { name: "Try again" })).toBeDisabled();
  expect(screen.getByText(/isn't enough room on the disk/)).toBeInTheDocument();
});

it("can be changed in the settings", async () => {
  const controls = teller({ state: "ready", choices: [choice("big", { best: true, here: true, bring: 0 }), choice("middle")] });
  const { container } = render(<StorytellerSettings teller={controls} />);
  expect(screen.getByRole("button", { name: /This one tells your story/ })).toBeDisabled();
  fireEvent.click(screen.getByRole("radio", { name: /The middle one/ }));
  fireEvent.click(screen.getByRole("button", { name: /Bring it and use it/ }));
  expect(controls.bring).toHaveBeenCalledWith("middle");
  expect((await axe(container)).violations).toEqual([]);
});

it("can have an engine of its own, and go back", () => {
  const mine = teller({ state: "ready", choices: [choice("big", { here: true })] });
  const { rerender } = render(<StorytellerSettings teller={mine} />);
  fireEvent.click(screen.getByRole("button", { name: "bring an engine of its own" }));
  expect(mine.bring).toHaveBeenCalledWith("big", true);
  const own = teller({ state: "ready", own: true, theirs: true, choices: [choice("big", { here: true })] });
  rerender(<StorytellerSettings teller={own} />);
  fireEvent.click(screen.getByRole("button", { name: "Go back to Ollama" }));
  expect(own.goBack).toHaveBeenCalled();
});

it("tells sizes and times as people do", () => {
  expect([gigabytes(11.2e9), gigabytes(4.68e9), gigabytes(274e6)]).toEqual(["11 GB", "4.7 GB", "274 MB"]);
  expect([howLong(null), howLong(20), howLong(70), howLong(600), howLong(3600), howLong(9000)])
    .toEqual(["", "less than a minute left", "about a minute left", "about 10 minutes left", "about an hour left", "about 2.5 hours left"]);
});

it("watches it come, and says so once when it's here", async () => {
  vi.useFakeTimers();
  const answers = [
    { ...VIEW }, { ...VIEW, state: "coming", coming: { choice: "big", step: "model", told: "Coming", done: 1, total: 2, left: null } },
    { ...VIEW, state: "ready", note: "It writes about 40 words a second." }
  ];
  vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify(answers.shift() ?? { ...VIEW, state: "ready" }), { status: 200, headers: { "Content-Type": "application/json" } })));
  const arrived = vi.fn();
  const { result } = renderHook(() => useStoryteller(false, arrived));
  await act(async () => { await vi.advanceTimersByTimeAsync(10); });
  expect(result.current.view?.state).toBe("none");
  await act(async () => { await result.current.bring("big"); });
  expect(result.current.view?.state).toBe("coming");
  await act(async () => { await vi.advanceTimersByTimeAsync(1300); });
  expect(result.current.view?.state).toBe("ready");
  expect(arrived).toHaveBeenCalledExactlyOnceWith("It writes about 40 words a second.");
});
