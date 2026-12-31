// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import type { Spirit } from "../../types";
import { SpiritPanel } from "./SpiritPanel";

afterEach(cleanup);

const reason: Spirit = {
  name: "Old Reason", weapon: "longsword", plus: 1, wants: "wants the dead to lie still", likes: ["you put the dead back where they belong"], hates: ["you ran"], voice: "speaks aloud, to anybody who's near", manner: "dry",
  mood: "civil", sulks: false, points: 2, next: 5, story: [{ day: 4, text: "Old Reason is pleased." }], talk: [{ you: "Hello?", it: "Must we?" }]
};

it("says what it is, and what has been said", () => {
  render(<SpiritPanel spirit={reason} onTalk={async () => ""} />);
  expect(screen.getByText("+1 longsword")).toBeInTheDocument();
  expect(screen.getByRole("img", { name: "Trust 2 of 5" })).toBeInTheDocument();
  expect(screen.getByText("“Must we?”")).toBeInTheDocument();
  expect(screen.getByText("you put the dead back where they belong")).toBeInTheDocument();
});

it("is spoken to, and the box is empty again", async () => {
  const talk = vi.fn(async () => "I've had better mornings.");
  render(<SpiritPanel spirit={reason} onTalk={talk} />);
  const box = screen.getByRole("textbox", { name: "Say something to Old Reason" });
  expect(screen.getByRole("button", { name: "Say it" })).toBeDisabled();
  fireEvent.change(box, { target: { value: "  Are you well? " } });
  fireEvent.click(screen.getByRole("button", { name: "Say it" }));
  await waitFor(() => expect(talk).toHaveBeenCalledWith("Are you well?"));
  await waitFor(() => expect(box).toHaveValue(""));
});

it("is only steel while it sulks", () => {
  render(<SpiritPanel spirit={{ ...reason, sulks: true, plus: 0, mood: "sulking" }} onTalk={async () => ""} />);
  expect(screen.getByText("A plain longsword, while it sulks")).toBeInTheDocument();
  expect(screen.queryByRole("img", { name: /Trust/ })).not.toBeInTheDocument();
});
