import { useState } from "react";

export type LanguageSheet = { known: string[]; left: number; from: string[] };

/** What a hero speaks and reads, and the languages still to be chosen. */
export function Languages({ name, sheet, onChoose }: { name: string; sheet?: LanguageSheet; onChoose?: (language: string) => Promise<unknown> }) {
  const [picked, setPicked] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  if (!sheet || (sheet.known.length < 2 && !sheet.left)) return null;
  const choice = sheet.from.includes(picked) ? picked : "";
  const choose = async () => {
    setBusy(true);
    setError("");
    try { await onChoose?.(choice); setPicked(""); } catch (reason: unknown) { setError(String((reason as Error)?.message ?? reason)); }
    setBusy(false);
  };
  return (
    <div className="languages">
      <small>Speaks {sheet.known.join(", ")}</small>
      {sheet.left > 0 && onChoose && <span className="language-pick">
        <select aria-label={`A language for ${name}`} value={choice} disabled={busy} onChange={(event) => setPicked(event.target.value)}>
          <option value="">{sheet.left === 1 ? "One more language to choose" : `${sheet.left} more languages to choose`}</option>
          {sheet.from.map((one) => <option key={one} value={one}>{one}</option>)}
        </select>
        <button type="button" className="secondary" disabled={busy || !choice} onClick={() => void choose()}>Learn it</button>
      </span>}
      {error && <small className="error-text" role="alert">{error}</small>}
    </div>
  );
}
