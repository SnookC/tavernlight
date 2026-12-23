// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { Portrait } from "./Portrait";

afterEach(cleanup);

test("no portrait yet: offer to add one", () => {
  const onUpload = vi.fn(async () => undefined);
  render(<Portrait name="Mira" onUpload={onUpload} onRemove={vi.fn()} />);
  expect(screen.queryByRole("img")).toBeNull();
  const file = new File(["x"], "mira.png", { type: "image/png" });
  fireEvent.change(screen.getByLabelText("Add a portrait for Mira"), { target: { files: [file] } });
  expect(onUpload).toHaveBeenCalledWith(file);
});

test("a portrait shows, and can be changed or removed", () => {
  const onRemove = vi.fn(async () => undefined);
  render(<Portrait name="Mira" src="/api/p.png" onUpload={vi.fn()} onRemove={onRemove} />);
  expect(screen.getByRole("img", { name: "Mira" })).toHaveAttribute("src", "/api/p.png");
  expect(screen.getByLabelText("Change Mira's portrait")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Remove Mira's portrait" }));
  expect(onRemove).toHaveBeenCalled();
});

test("nothing without a way to upload", () => {
  const { container } = render(<Portrait name="Mira" />);
  expect(container).toBeEmptyDOMElement();
});
