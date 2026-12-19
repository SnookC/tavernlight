import { useRef, useState } from "react";
import { inventorySlots, type CoinKind, type InventorySlot } from "../lib/inventory";

const TIP_WIDTH = 220;

const METAL_NAME: Record<CoinKind, string> = {
  pp: "platinum", gp: "gold", ep: "electrum", sp: "silver", cp: "copper"
};

function amountLine(slot: InventorySlot): string | null {
  if (slot.coin) return `You have ${slot.quantity} ${METAL_NAME[slot.coin]}`;
  return slot.quantity > 1 ? `You have ${slot.quantity}` : null;
}

/** Inventory as an icon grid. Hover, focus or tap an icon to see what it is and how many you have. */
export function InventoryGrid({ entries }: { entries: string[] }) {
  const slots = inventorySlots(entries);
  const [open, setOpen] = useState<string | null>(null);
  // A touch tap fires a pretend hover just before the click; remember it so the click keeps the tip open.
  const openedByHover = useRef<string | null>(null);
  const grid = useRef<HTMLUListElement>(null);
  const [place, setPlace] = useState<{ top: number; left: number }>({ top: 0, left: 0 });

  /** Put the tip under the icon, kept inside the grid so the drawer never clips it. */
  function show(key: string, button: HTMLElement) {
    const width = Math.min(TIP_WIDTH, grid.current?.clientWidth ?? TIP_WIDTH);
    const maxLeft = Math.max(0, (grid.current?.clientWidth ?? width) - width);
    const centre = button.offsetLeft + button.offsetWidth / 2;
    setPlace({ top: button.offsetTop + button.offsetHeight + 6, left: Math.min(maxLeft, Math.max(0, centre - width / 2)) });
    setOpen(key);
  }
  if (slots.length === 0) return <p className="hint">No inventory listed.</p>;
  return (
    <ul className="inventory-grid" aria-label="Inventory" ref={grid}>
      {slots.map((slot) => {
        const amount = amountLine(slot);
        const tipId = `inventory-tip-${slot.key.replace(/[^a-z0-9]+/gi, "-")}`;
        const showing = open === slot.key;
        return (
          <li key={slot.key}>
            <button
              type="button"
              className="inventory-slot"
              data-coin={slot.coin}
              aria-label={slot.coin || slot.quantity > 1 ? `${slot.label}: ${slot.quantity}` : slot.label}
              aria-describedby={showing ? tipId : undefined}
              onMouseEnter={(event) => { openedByHover.current = slot.key; show(slot.key, event.currentTarget); }}
              onMouseLeave={() => {
                openedByHover.current = null;
                setOpen((current) => (current === slot.key ? null : current));
              }}
              onFocus={(event) => show(slot.key, event.currentTarget)}
              onBlur={() => setOpen((current) => (current === slot.key ? null : current))}
              onClick={(event) => {
                if (openedByHover.current === slot.key) {
                  openedByHover.current = null;
                  show(slot.key, event.currentTarget);
                  return;
                }
                if (open === slot.key) setOpen(null);
                else show(slot.key, event.currentTarget);
              }}
            >
              <span
                className="inventory-icon"
                aria-hidden="true"
                style={{ WebkitMaskImage: `url(/icons/items/${slot.icon}.svg)`, maskImage: `url(/icons/items/${slot.icon}.svg)` }}
              />
              {(slot.coin || slot.quantity > 1) && (
                <span className="inventory-count" aria-hidden="true">
                  {slot.coin ? slot.quantity : `×${slot.quantity}`}
                </span>
              )}
            </button>
            {showing && (
              <div className="inventory-tip" role="tooltip" id={tipId} style={{ top: place.top, left: place.left, width: TIP_WIDTH }}>
                <strong>{slot.label}</strong>
                {amount && <span>{amount}</span>}
                {slot.description && <small>{slot.description}</small>}
              </div>
            )}
          </li>
        );
      })}
    </ul>
  );
}
