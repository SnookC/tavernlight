// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { DesktopControls } from "./DesktopControls";

afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

test("tells the player when the last update was blocked", async () => {
  vi.stubGlobal("fetch", vi.fn(async (input: string) => String(input).endsWith("/desktop/alive")
    ? Response.json({ app: "Tavernlight", version: "0.1.2", vault_dir: null, can_quit: true,
      update_error: "The update couldn't start. Your antivirus may have blocked it." })
    : Response.json({ current: "0.1.2", latest: "0.1.2", available: false })));
  const onNotice = vi.fn();
  render(<DesktopControls onNotice={onNotice} />);
  await waitFor(() => expect(onNotice).toHaveBeenCalledWith(expect.stringContaining("antivirus")));
});

test("coming back to the window after a while looks for a new version", async () => {
  let latest = "1.0.0";
  const fetched = vi.fn(async (input: string) => String(input).endsWith("/desktop/alive")
    ? Response.json({ app: "Tavernlight", version: "1.0.0", vault_dir: null, can_quit: true })
    : Response.json({ current: "1.0.0", latest, available: latest !== "1.0.0" }));
  vi.stubGlobal("fetch", fetched);
  const now = vi.spyOn(Date, "now").mockReturnValue(1_000_000);
  render(<DesktopControls onNotice={vi.fn()} />);
  await waitFor(() => expect(fetched).toHaveBeenCalledWith(expect.stringMatching(/desktop\/update$/), expect.anything()));
  latest = "1.1.0";
  fireEvent.focus(window);
  expect(fetched).toHaveBeenCalledTimes(2);
  now.mockReturnValue(1_000_000 + 11 * 60_000);
  fireEvent.focus(window);
  expect(await screen.findByRole("button", { name: "Update to 1.1.0" })).toBeInTheDocument();
  now.mockRestore();
});
