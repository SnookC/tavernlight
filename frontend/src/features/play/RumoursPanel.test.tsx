// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test, vi } from "vitest";
import { RumoursPanel } from "./RumoursPanel";

afterEach(cleanup);

test("listen for rumours, then follow one into your next move", async () => {
  const onListen = vi.fn(async () => undefined);
  const onFollow = vi.fn();
  const { container } = render(<RumoursPanel rumours={["Smugglers use the old lighthouse after dark."]}
    onListen={onListen} onFollow={onFollow} />);
  await userEvent.click(screen.getByRole("button", { name: "Listen for new rumours" }));
  expect(onListen).toHaveBeenCalled();
  await userEvent.click(screen.getByRole("button", { name: "Follow: Smugglers use the old lighthouse after dark." }));
  expect(onFollow).toHaveBeenCalledWith("I look into the rumour: Smugglers use the old lighthouse after dark.");
  const { axe } = await import("vitest-axe");
  expect((await axe(container)).violations).toEqual([]);
});

test("before any rumours, one button to listen, and none while busy", () => {
  render(<RumoursPanel rumours={[]} onListen={vi.fn()} onFollow={vi.fn()} />);
  expect(screen.getByRole("button", { name: "Listen for rumours" })).toBeEnabled();
  cleanup();
  render(<RumoursPanel rumours={[]} onListen={vi.fn()} onFollow={vi.fn()} disabled />);
  expect(screen.getByRole("button", { name: "Listen for rumours" })).toBeDisabled();
});

test("out in the wild there's nobody to gossip with", () => {
  render(<RumoursPanel rumours={["An old lead."]} onListen={vi.fn()} onFollow={vi.fn()} alone />);
  expect(screen.getByText(/nobody out here/)).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Listen for new rumours" })).toBeDisabled();
  expect(screen.getByRole("button", { name: "Follow: An old lead." })).toBeEnabled();
});
