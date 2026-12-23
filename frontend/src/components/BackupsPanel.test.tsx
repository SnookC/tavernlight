// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test, vi } from "vitest";
import { BackupsPanel } from "./BackupsPanel";

afterEach(cleanup);

const list = [
  { name: "tavernlight-2026-12-22.db", size: 552960, modified: 1797990000 },
  { name: "tavernlight-2026-12-21.db", size: 540000, modified: 1797900000 }
];

test("backups are listed by day and one can be chosen after a confirmation", async () => {
  const onRestore = vi.fn(async () => "Chosen. Close Tavernlight and open it again.");
  render(<BackupsPanel load={async () => list} onRestore={onRestore} />);
  expect(await screen.findByText("22 Dec 2026")).toBeInTheDocument();
  expect(screen.getByText("21 Dec 2026")).toBeInTheDocument();
  await userEvent.click(screen.getAllByRole("button", { name: "Restore" })[1]!);
  expect(onRestore).not.toHaveBeenCalled();
  expect(screen.getByText(/replace your current save/i)).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Yes, restore 21 Dec 2026" }));
  expect(onRestore).toHaveBeenCalledWith("tavernlight-2026-12-21.db");
  expect(await screen.findByText("Chosen. Close Tavernlight and open it again.")).toBeInTheDocument();
});

test("with no backups yet it says when the first will be made", async () => {
  render(<BackupsPanel load={async () => []} onRestore={vi.fn()} />);
  expect(await screen.findByText(/first backup is made the next time Tavernlight starts/i)).toBeInTheDocument();
});

test("a backup can be made now, and saved copies show their time", async () => {
  const saved = { name: "tavernlight-saved-2026-12-23-040506.db", size: 552960, modified: 1798000000 };
  const onBackUp = vi.fn(async () => undefined);
  let listing = list;
  render(<BackupsPanel load={async () => listing} onRestore={vi.fn()} onBackUp={async () => { listing = [saved, ...list]; await onBackUp(); }} />);
  await userEvent.click(await screen.findByRole("button", { name: "Back up now" }));
  expect(onBackUp).toHaveBeenCalled();
  expect(await screen.findByText("23 Dec 2026, 04:05 (saved by you)")).toBeInTheDocument();
});
