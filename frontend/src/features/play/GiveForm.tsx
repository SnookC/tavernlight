import { useMemo, useState } from "react";
import { inventorySlots } from "../../lib/inventory";

/** Hand an item or coin to another party member, or leave it behind for good (between fights). */
export function GiveForm({ name, entries, others, onGive, onDrop }: {
  name: string;
  entries: string[];
  others: { id: number; name: string }[];
  onGive: (item: string, amount: number, to: number) => Promise<void> | void;
  onDrop?: (item: string, amount: number) => Promise<void> | void;
}) {
  const items = useMemo(() => inventorySlots(entries).map((slot) => ({
    value: slot.coin ?? slot.label.toLowerCase(), label: slot.label, max: slot.quantity
  })), [entries]);
  const [item, setItem] = useState("");
  const [amountText, setAmountText] = useState("1");
  const [to, setTo] = useState<number | null>(null);
  const [confirmDrop, setConfirmDrop] = useState(false);
  if (items.length === 0 || (others.length === 0 && !onDrop)) return null;
  const chosen = items.find((entry) => entry.value === item) ?? items[0]!;
  const amount = Math.max(1, Math.min(chosen.max, Math.floor(Number(amountText)) || 1));
  const recipient = others.find((other) => other.id === to) ?? others[0];
  return (
    <details className="give-form">
      <summary>Give or leave behind</summary>
      <label><span>Item</span>
        <select aria-label="Item" value={chosen.value} onChange={(event) => { setItem(event.target.value); setAmountText("1"); setConfirmDrop(false); }}>
          {items.map((entry) => <option key={entry.value} value={entry.value}>{entry.label} ({entry.max})</option>)}
        </select></label>
      <label><span>How many</span>
        <input aria-label="How many" type="number" min={1} max={chosen.max} value={amountText}
          onChange={(event) => { setAmountText(event.target.value); setConfirmDrop(false); }} /></label>
      {others.length > 1 && <label><span>To</span>
        <select aria-label={`Give ${name}'s item to`} value={recipient?.id} onChange={(event) => setTo(Number(event.target.value))}>
          {others.map((other) => <option key={other.id} value={other.id}>{other.name}</option>)}
        </select></label>}
      <div className="give-actions">
        {recipient && <button type="button" className="secondary" onClick={() => void onGive(chosen.value, amount, recipient.id)}>
          Give to {recipient.name}</button>}
        {onDrop && (confirmDrop
          ? <button type="button" className="secondary danger" onClick={() => { setConfirmDrop(false); void onDrop(chosen.value, amount); }}>
            Leave {amount} behind for good?</button>
          : <button type="button" className="link-button" onClick={() => setConfirmDrop(true)}>Leave behind</button>)}
      </div>
    </details>
  );
}
