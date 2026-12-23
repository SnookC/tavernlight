// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { WeaponPicker } from "./WeaponPicker";

afterEach(cleanup);

test("the hero picks which weapon to fight with", () => {
  const onWield = vi.fn();
  render(<WeaponPicker name="Mira" entries={["shortbow", "lockpicks", "+1 Dagger (2)", "15 gp"]} inFight={false} onWield={onWield} />);
  const select = screen.getByLabelText("Fights with");
  expect(select).toHaveValue("shortbow");
  fireEvent.change(select, { target: { value: "+1 dagger" } });
  expect(onWield).toHaveBeenCalledWith("+1 dagger");
});

test("it waits for the fight to end, and hides with fewer than two weapons", async () => {
  const { unmount } = render(<WeaponPicker name="Mira" entries={["shortbow", "dagger"]} inFight onWield={vi.fn()} />);
  expect(screen.getByLabelText("Fights with")).toBeDisabled();
  unmount();
  const { container } = render(<WeaponPicker name="Mira" entries={["shortbow", "rope"]} inFight={false} onWield={vi.fn()} />);
  expect(container).toBeEmptyDOMElement();
  cleanup();
  const { container: full } = render(<WeaponPicker name="Mira" entries={["shortbow", "dagger"]} inFight={false} onWield={vi.fn()} />);
  const { axe } = await import("vitest-axe");
  expect((await axe(full)).violations).toEqual([]);
});
