// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test, vi } from "vitest";
import { Languages } from "./Languages";

afterEach(cleanup);

test("the languages still open are chosen one at a time", async () => {
  const onChoose = vi.fn(async () => undefined);
  render(<Languages name="Cora" sheet={{ known: ["Common"], left: 2, from: ["Elvish", "Orc"] }} onChoose={onChoose} />);
  expect(screen.getByText("Speaks Common")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Learn it" })).toBeDisabled();
  await userEvent.selectOptions(screen.getByRole("combobox", { name: "A language for Cora" }), "Orc");
  await userEvent.click(screen.getByRole("button", { name: "Learn it" }));
  expect(onChoose).toHaveBeenCalledWith("Orc");
});

test("with nothing left to choose there is only the list", () => {
  render(<Languages name="Cora" sheet={{ known: ["Common", "Elvish", "Orc"], left: 0, from: [] }} onChoose={vi.fn()} />);
  expect(screen.getByText("Speaks Common, Elvish, Orc")).toBeInTheDocument();
  expect(screen.queryByRole("combobox")).toBeNull();
});
