// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, render, waitFor } from "@testing-library/react";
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
