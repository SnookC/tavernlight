// @vitest-environment jsdom
import { renderHook } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";
import { useTurnReadyTitle } from "./useTurnReadyTitle";

const BASE = "Tavernlight · AI Game Master";

function setHidden(hidden: boolean) {
  Object.defineProperty(document, "hidden", { configurable: true, get: () => hidden });
}

afterEach(() => { setHidden(false); document.title = BASE; });

test("when the GM finishes while you're in another window, the title says it's your turn", () => {
  document.title = BASE;
  setHidden(true);
  const { rerender } = renderHook(({ busy }) => useTurnReadyTitle(busy), { initialProps: { busy: true } });
  expect(document.title).toBe(BASE);
  rerender({ busy: false });
  expect(document.title).toBe("● Your turn · Tavernlight");
  setHidden(false);
  document.dispatchEvent(new Event("visibilitychange"));
  expect(document.title).toBe(BASE);
});

test("nothing changes when you're watching", () => {
  document.title = BASE;
  setHidden(false);
  const { rerender } = renderHook(({ busy }) => useTurnReadyTitle(busy), { initialProps: { busy: true } });
  rerender({ busy: false });
  expect(document.title).toBe(BASE);
});
