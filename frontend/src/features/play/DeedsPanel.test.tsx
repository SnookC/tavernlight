// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";
import { DeedsPanel } from "./DeedsPanel";

afterEach(cleanup);

const DEEDS = [
  { id: "dragonslayer", title: "Dragonslayer", how: "Slay a dragon.", earned: true },
  { id: "veteran", title: "Veteran", how: "Win 10 fights.", earned: false }
];

test("earned deeds show as badges and the rest say how to earn them", () => {
  render(<DeedsPanel deeds={DEEDS} />);
  expect(screen.getByRole("button", { name: "Deeds, 1 of 2" })).toBeInTheDocument();
  const earned = screen.getByRole("list", { name: "Deeds earned" });
  expect(within(earned).getByText("Dragonslayer")).toBeInTheDocument();
  expect(within(earned).queryByText("Veteran")).not.toBeInTheDocument();
  expect(screen.getByText(/Win 10 fights/)).toBeInTheDocument();
});

test("a new party sees an encouraging note", () => {
  render(<DeedsPanel deeds={DEEDS.map((deed) => ({ ...deed, earned: false }))} />);
  expect(screen.getByText(/No deeds yet/)).toBeInTheDocument();
});

test("nothing shows without deeds, and the panel is accessible", async () => {
  const { container } = render(<DeedsPanel deeds={undefined} />);
  expect(container).toBeEmptyDOMElement();
  cleanup();
  const { container: full } = render(<DeedsPanel deeds={DEEDS} />);
  const { axe } = await import("vitest-axe");
  expect((await axe(full)).violations).toEqual([]);
});
