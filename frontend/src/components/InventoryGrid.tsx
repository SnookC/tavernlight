import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { inventorySlots, type CoinKind, type InventorySlot, type MagicNotes } from "../lib/inventory";

const TIP_WIDTH = 220;

const METAL_NAME: Record<CoinKind, string> = {
  pp: "platinum", gp: "gold", ep: "electrum", sp: "silver", cp: "copper"
};

function amountLine(slot: InventorySlot): string | null {
  if (slot.coin) return `You have ${slot.quantity} ${METAL_NAME[slot.coin]}`;
  return slot.quantity > 1 ? `You have ${slot.quantity}` : null;
}

/** Inventory as an icon grid. Hover, focus or tap an icon to see what it is and how many you have. */
export function InventoryGrid({ entries, magic }: { entries: string[]; magic?: { items: MagicNotes } }) {
  const slots = inventorySlots(entries, magic?.items);
  const [open, setOpen] = useState<string | null>(null);
  // A touch tap fires a pretend hover just before the click; remember it so the click keeps the tip open.
  const openedByHover = useRef<string | null>(null);
  const [place, setPlace] = useState<{ left: number; top?: number; bottom?: number }>({ left: 0, top: 0 });
  const [host, setHost] = useState<HTMLElement | null>(null);

  /**
   * The tip floats above the cards (they clip anything inside them). Inside a drawer it must live in
   * the drawer itself, because browsers draw open dialogs above the rest of the page. It sits below
   * the icon when there is room, otherwise above, and never runs past the edges.
   */
  function show(key: string, button: HTMLElement) {
    const dialog = button.closest("dialog");
    const target: HTMLElement = dialog ?? document.body;
    const frame = dialog
      ? dialog.getBoundingClientRect()
      : { left: 0, top: 0, width: window.innerWidth, height: window.innerHeight };
    const rect = button.getBoundingClientRect();
    const centre = rect.left - frame.left + rect.width / 2;
    const left = Math.max(8, Math.min(centre - TIP_WIDTH / 2, frame.width - TIP_WIDTH - 8));
    const roomBelow = frame.top + frame.height - rect.bottom;
    setHost(target);
    setPlace(
      roomBelow > 140
        ? { left, top: rect.bottom - frame.top + 6 }
        : { left, bottom: frame.top + frame.height - rect.top + 6 }
    );
    setOpen(key);
  }

  useEffect(() => {
    if (open === null) return undefined;
    const close = () => setOpen(null);
    window.addEventListener("scroll", close, true);
    window.addEventListener("resize", close);
    return () => {
      window.removeEventListener("scroll", close, true);
      window.removeEventListener("resize", close);
    };
  }, [open]);
  if (slots.length === 0) return <p className="hint">No inventory listed.</p>;
  return (
    <ul className="inventory-grid" aria-label="Inventory">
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
              data-rarity={slot.rarity}
              aria-label={`${slot.coin || slot.quantity > 1 ? `${slot.label}: ${slot.quantity}` : slot.label}${slot.attuned ? ", attuned" : ""}`}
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
              {slot.attuned && <span className="inventory-bond" aria-hidden="true">✦</span>}
              {(slot.coin || slot.quantity > 1) && (
                <span className="inventory-count" aria-hidden="true">
                  {slot.coin ? slot.quantity : `×${slot.quantity}`}
                </span>
              )}
            </button>
            {showing && createPortal(
              <div
                className={`inventory-tip${host && host !== document.body ? " in-dialog" : ""}`}
                role="tooltip"
                id={tipId}
                style={{ ...place, width: TIP_WIDTH }}
              >
                <strong>{slot.label}</strong>
                {amount && <span>{amount}</span>}
                {slot.description && <small>{slot.description}</small>}
              </div>,
              host ?? document.body
            )}
          </li>
        );
      })}
    </ul>
  );
}
