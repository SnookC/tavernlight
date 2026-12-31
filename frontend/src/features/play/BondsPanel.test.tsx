// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import type { Bond } from "../../types";
import { BondsPanel } from "./BondsPanel";

afterEach(cleanup);

const elira: Bond = {
  id: 4, name: "Elira Vane", loyalty: 7, most: 14, mood: "is with you, for now", title: "", ended: "",
  story: [{ day: 3, text: "I don't sleep when it rains.", said: true }], place: "", here: false, say: "", there: "", ways: []
};

it("shows how loyal they are, and keeps what isn't told yet", () => {
  render(<BondsPanel bonds={[elira]} onGo={async () => ""} onSay={() => {}} />);
  expect(screen.getByRole("img", { name: "Loyalty 7 of 14" })).toBeInTheDocument();
  expect(screen.getByText("Something they don't talk about")).toBeInTheDocument();
  expect(screen.getByText("“I don't sleep when it rains.”")).toBeInTheDocument();
});

it("goes along to the place, and stands by them there", async () => {
  const say = vi.fn(), go = vi.fn(async () => "It's done.");
  const asked: Bond = { ...elira, title: "The Bell", place: "the old ferry landing", say: "We go with Elira Vane to the old ferry landing." };
  const { rerender } = render(<BondsPanel bonds={[asked]} onGo={go} onSay={say} />);
  fireEvent.click(screen.getByRole("button", { name: "Go with Elira to the old ferry landing" }));
  expect(say).toHaveBeenCalledWith(asked.say);
  rerender(<BondsPanel bonds={[{ ...asked, here: true, there: "A stone, nineteen names.", ways: [{ label: "Stand beside Elira", how: "DC 13" }, { label: "Speak first", how: "DC 14" }] }]} onGo={go} onSay={say} />);
  fireEvent.click(screen.getByRole("button", { name: /Speak first/ }));
  await waitFor(() => expect(go).toHaveBeenCalledWith(4, 1));
});

it("isn't there when nobody is", () => {
  const { container } = render(<BondsPanel bonds={[]} onGo={async () => ""} onSay={() => {}} />);
  expect(container).toBeEmptyDOMElement();
});
