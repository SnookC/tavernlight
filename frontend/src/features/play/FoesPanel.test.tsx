// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";
import { FoesPanel } from "./FoesPanel";

afterEach(cleanup);

test("foes faced lists each kind, what happened, and what you've learned", () => {
  render(<FoesPanel foes={[
    { name: "Bandit", met: 4, defeated: 2, fled: 1, surrendered: 1, known: "About 11 HP, AC 12, hits for 1d6+1" },
    { name: "Wolf", met: 1, defeated: 0, fled: 1, surrendered: 0, known: "" }
  ]} />);
  expect(screen.getByText("Foes faced")).toBeInTheDocument();
  expect(screen.getByText("Met 4 · beaten 2 · fled 1 · surrendered 1")).toBeInTheDocument();
  expect(screen.getByText("About 11 HP, AC 12, hits for 1d6+1")).toBeInTheDocument();
  expect(screen.getByText("Beat two to learn more.")).toBeInTheDocument();
});

test("nothing shows before the first fight", () => {
  const { container } = render(<FoesPanel foes={[]} />);
  expect(container).toBeEmptyDOMElement();
});
