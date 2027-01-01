// @vitest-environment jsdom
import { cleanup, render } from "@testing-library/react";
import { afterEach, expect, it } from "vitest";
import { Told } from "./Told";

afterEach(cleanup);

it("leans on what stands between asterisks, and leaves other asterisks alone", () => {
  const { container, rerender } = render(<Told>{"They keep *asking* me things. *Really*."}</Told>);
  expect([...container.querySelectorAll("em")].map((one) => one.textContent)).toEqual(["asking", "Really"]);
  expect(container.textContent).toBe("They keep asking me things. Really.");
  rerender(<Told>{"2 * 3 * 4, and no more"}</Told>);
  expect(container.querySelector("em")).toBeNull();
  expect(container.textContent).toBe("2 * 3 * 4, and no more");
});
