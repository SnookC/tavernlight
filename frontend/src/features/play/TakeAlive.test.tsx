// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test, vi } from "vitest";
import { TakeAlive } from "./TakeAlive";

afterEach(cleanup);

test("the word is given with one press, and taken back with another", async () => {
  const onChange = vi.fn(async () => undefined);
  render(<TakeAlive wanted={false} onChange={onChange} />);
  const box = screen.getByRole("checkbox", { name: /Take them alive/ });
  await userEvent.click(box);
  expect(onChange).toHaveBeenLastCalledWith(true);
  expect(box).toBeChecked();
  await userEvent.click(box);
  expect(onChange).toHaveBeenLastCalledWith(false);
});

test("if it doesn't get through, the box says so and goes back", async () => {
  render(<TakeAlive wanted={false} onChange={vi.fn(async () => { throw new Error("no"); })} />);
  await userEvent.click(screen.getByRole("checkbox"));
  expect(screen.getByRole("checkbox")).not.toBeChecked();
  expect(screen.getByText(/didn't get through/)).toBeInTheDocument();
});
