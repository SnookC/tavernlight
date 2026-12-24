import { MailOpen } from "lucide-react";
import { useState } from "react";
import type { RichLetter } from "../../types";

/** A letter from somebody the hero has become richer than. It waits, sealed, until it's opened. */
export function LetterCard({ letter, disabled = false, onAnswer }: {
  letter: RichLetter | null | undefined;
  disabled?: boolean;
  onAnswer: (name: string, answer: string) => Promise<string>;
}) {
  const [open, setOpen] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  if (!letter) return null;
  const from = letter.name.charAt(0).toUpperCase() + letter.name.slice(1);
  const answer = async (key: string) => {
    setBusy(true);
    setError("");
    try { await onAnswer(letter.name, key); setOpen(""); } catch (reason: unknown) { setError(String((reason as Error)?.message ?? reason)); }
    setBusy(false);
  };
  const reading = open === letter.name;
  return (
    <section className="offers-card letter-card" aria-label={`A letter from ${from}`}>
      <h3><MailOpen size={15} aria-hidden="true" /> A letter from {from}
        <button type="button" className="link-button" aria-expanded={reading} onClick={() => setOpen(reading ? "" : letter.name)}>{reading ? "Put it away" : "Read it"}</button>
        {letter.more > 0 && <small>and {letter.more} more</small>}</h3>
      {reading && <>
        <blockquote>{letter.says}</blockquote>
        <ul aria-label="Your answer">
          {letter.answers.map((one) => <li key={one.key}>
            <button type="button" className="secondary" disabled={disabled || busy || !one.can} onClick={() => void answer(one.key)}>{one.label}</button>
            <span>{one.what}{!one.can && " You don't have that much with you."}</span>
          </li>)}
        </ul>
      </>}
      {error && <p role="alert" className="error-text">{error}</p>}
    </section>
  );
}
