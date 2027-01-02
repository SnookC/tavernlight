// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import type { Post } from "../../types";
import { PostCard, PostPanel } from "./PostPanel";

afterEach(cleanup);

const letter = { id: 9, title: "A letter from Edric Voss", from: "Edric Voss", text: "The cat has had kittens in the good scales.", signed: "Edric", day: 5, mine: "How are you?", new: true };
const post: Post = { letters: [letter], on_the_way: [], people: [{ name: "Edric Voss", attitude: "friendly" }, { name: "Marta Quill", attitude: "wary" }], why_not: "", price: "2 sp" };
const handlers = () => ({ send: vi.fn(async () => undefined), read: vi.fn(async () => undefined) });

it("opens a letter that has come, and answers it", async () => {
  const on = handlers();
  const { rerender } = render(<PostCard post={post} handlers={on} />);
  expect(screen.queryByText(/kittens/)).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "Open it" }));
  expect(on.read).toHaveBeenCalledWith(9);
  rerender(<PostCard post={{ ...post, letters: [{ ...letter, new: false }] }} handlers={on} />);
  expect(screen.getByRole("figure").textContent).toContain("kittens");
  fireEvent.click(screen.getByRole("button", { name: "Answer it" }));
  expect((screen.getByLabelText("To") as HTMLSelectElement).value).toBe("Edric Voss");
  fireEvent.change(screen.getByLabelText("Your letter"), { target: { value: " Keep me one. " } });
  fireEvent.click(screen.getByRole("button", { name: "Send it" }));
  await waitFor(() => expect(on.send).toHaveBeenCalledWith("Edric Voss", "Keep me one."));
  await waitFor(() => expect(screen.queryByRole("region", { name: "A letter from Edric Voss" })).toBeNull());
});

it("writes to somebody else from the journal, and says why it can't", async () => {
  const on = handlers();
  on.send.mockRejectedValueOnce(new Error("The coach takes 2 sp, and you have nothing."));
  const { rerender } = render(<PostPanel post={post} handlers={on} />);
  expect(screen.getByText(/You wrote: How are you\?/)).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "Write a letter" }));
  fireEvent.change(screen.getByLabelText("To"), { target: { value: "Marta Quill" } });
  fireEvent.change(screen.getByLabelText("Your letter"), { target: { value: "Hello." } });
  fireEvent.click(screen.getByRole("button", { name: "Send it" }));
  expect((await screen.findByRole("alert")).textContent).toContain("The coach takes 2 sp");
  rerender(<PostPanel post={{ ...post, why_not: "First the fight." }} handlers={on} />);
  expect((screen.getByRole("button", { name: "Send it" }) as HTMLButtonElement).disabled).toBe(true);
  expect(screen.getByText("First the fight.")).toBeTruthy();
});

it("isn't there before the hero has met anybody", () => {
  const { container } = render(<><PostPanel post={{ ...post, letters: [], people: [] }} handlers={handlers()} /><PostCard post={undefined} handlers={handlers()} /></>);
  expect(container.textContent).toBe("");
});
