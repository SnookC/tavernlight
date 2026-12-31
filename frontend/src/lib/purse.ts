const WORTH: Record<string, number> = { pp: 1000, gp: 100, ep: 50, sp: 10, cp: 1 };

/** Whole gold pieces in a pack, from its saved list ("163 gp", "7 sp"). */
export function goldIn(inventoryJson: string | undefined): number {
  let copper = 0;
  try {
    const entries: unknown = JSON.parse(inventoryJson ?? "[]");
    for (const entry of Array.isArray(entries) ? entries : []) {
      const coin = /^\s*([\d,]+)\s*(pp|gp|ep|sp|cp)\s*$/i.exec(String(entry));
      if (coin) copper += Number((coin[1] ?? "").replace(/,/g, "")) * (WORTH[(coin[2] ?? "").toLowerCase()] ?? 0);
    }
  } catch { return 0; }
  return Math.floor(copper / 100);
}

/** "1,250 gp" */
export const gold = (amount: number): string => `${amount.toLocaleString("en-US")} gp`;
