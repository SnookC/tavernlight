// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import { FindCard } from "./FindCard";

afterEach(cleanup);

const find = { items: [
  { item: "24000 gp", name: "24,000 gp", note: "" },
  { item: "amulet of health", name: "amulet of health", note: "Rare: Constitution 19" },
] };

it("shows what was found and takes one thing, or all of it", async () => {
  const user = userEvent.setup();
  const onTake = vi.fn().mockResolvedValue("Cora takes 24,000 gp.");
  render(<FindCard find={find} onTake={onTake} />);
  expect(screen.getByText("Rare: Constitution 19")).toBeTruthy();
  await user.click(screen.getByRole("button", { name: "Take 24,000 gp" }));
  expect(onTake).toHaveBeenCalledWith(["24000 gp"]);
  expect((await screen.findByRole("status")).textContent).toBe("Cora takes 24,000 gp.");
  await user.click(screen.getByRole("button", { name: "Take it all" }));
  expect(onTake).toHaveBeenLastCalledWith(null);
});

it("is nowhere to be seen without a find", () => {
  const { container } = render(<FindCard find={null} onTake={vi.fn()} />);
  expect(container.innerHTML).toBe("");
});
