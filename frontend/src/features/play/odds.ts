/** What a check asks for, in words a first-time player can use: the face the die has to show. */
export function rollInWords(formula: string, dc: number, edge: "helped" | "hindered" | "" = "", extras = false): string {
  const plain = /^1d20\s*([+-]\s*\d+)?$/i.exec(formula.trim());
  if (!plain) return `Reach ${dc} or more in total and it works.`;
  const bonus = Number((plain[1] ?? "0").replace(/\s+/g, ""));
  const need = dc - bonus;
  const adds = bonus > 0 ? ` and add ${bonus}` : bonus < 0 ? ` and take off ${-bonus}` : "";
  const dice = edge === "helped" ? "Roll two 20-sided dice, keep the higher"
    : edge === "hindered" ? "Roll two 20-sided dice, keep the lower" : "Roll a 20-sided die";
  const start = `${dice}${adds}. `;
  if (extras) return `${start}Reach ${dc} or more in total and it works.`;
  if (need <= 1) return `${start}You can't miss this one.`;
  if (need > 20) return `${start}Even a 20 falls short: you'd need help to do this.`;
  const one = (21 - need) / 20;
  const chance = edge === "helped" ? 1 - (1 - one) ** 2 : edge === "hindered" ? one ** 2 : one;
  return `${start}You need ${need === 20 ? "a 20" : `${need} or higher`} on the die: about ${Math.round(chance * 20) * 5}% likely.`
    .replace("about 0%", "less than 5%").replace("about 100%", "almost certain").replace("almost certain likely", "almost certain");
}
