// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { GmMemoryPanel } from "./GmMemoryPanel";

afterEach(cleanup);

test("lists what the GM remembers and lets you strike a fact or add one", async () => {
  const onEdit = vi.fn(async () => undefined);
  render(<GmMemoryPanel facts={["Mara keeps the gate", "Mira owes 50 gp"]} onEdit={onEdit} />);
  const list = screen.getByRole("list", { name: "What the GM remembers" });
  expect(list).toHaveTextContent("Mara keeps the gate");
  fireEvent.click(screen.getByRole("button", { name: "Forget: Mira owes 50 gp" }));
  expect(onEdit).toHaveBeenCalledWith({ remove: "Mira owes 50 gp" });
  fireEvent.change(screen.getByLabelText("Remind the GM"), { target: { value: "The door needs a brass key" } });
  await waitFor(() => expect(screen.getByRole("button", { name: "Remember" })).toBeEnabled());
  fireEvent.click(screen.getByRole("button", { name: "Remember" }));
  expect(onEdit).toHaveBeenCalledWith({ add: "The door needs a brass key" });
  await waitFor(() => expect(screen.getByLabelText("Remind the GM")).toHaveValue(""));
});

test("pin a fact so it never rolls off, and unpin it", async () => {
  const onEdit = vi.fn(async () => undefined);
  render(<GmMemoryPanel facts={["The king is my father", "Mara keeps the gate"]} pinned={["The king is my father"]} onEdit={onEdit} />);
  fireEvent.click(screen.getByRole("button", { name: "Unpin: The king is my father" }));
  expect(onEdit).toHaveBeenCalledWith({ unpin: "The king is my father" });
  await waitFor(() => expect(screen.getByRole("button", { name: "Pin: Mara keeps the gate" })).toBeEnabled());
  fireEvent.click(screen.getByRole("button", { name: "Pin: Mara keeps the gate" }));
  expect(onEdit).toHaveBeenCalledWith({ pin: "Mara keeps the gate" });
});

test("an empty memory says so", () => {
  render(<GmMemoryPanel facts={[]} onEdit={async () => undefined} />);
  expect(screen.getByText(/Nothing yet/)).toBeInTheDocument();
});

test("the panel is accessible", async () => {
  const { axe } = await import("vitest-axe");
  const { container } = render(<GmMemoryPanel facts={["A fact"]} onEdit={async () => undefined} />);
  expect((await axe(container)).violations).toEqual([]);
});
