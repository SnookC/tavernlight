import { useEffect, useRef, useState } from "react";
import { BookOpenText, MessageCircleQuestion, X } from "lucide-react";
import type { TableTalk } from "../../types";

/** A question that was typed where the moves go: who's it for? */
export type HeldQuestion = { words: string; say: () => void };

/** The rule as it stands, under whatever the GM made of it. */
export function RulesSaid({ rules }: { rules?: TableTalk["rules"] }) {
  if (!rules?.length) return null;
  return (
    <ul className="rules-said" aria-label="The rule itself">
      {rules.map((rule) => <li key={rule.title}><strong>{rule.title}.</strong> {rule.text}</li>)}
    </ul>
  );
}

/** What's said between the player and the GM without the story hearing it: the choice of whom a question is for,
 *  and the answer, where the player is looking. */
export function AcrossTheTable({ held, talk, onAsk, onSettled, onGuide, disabled = false }: {
  held: HeldQuestion | null;
  talk?: TableTalk[];
  onAsk: (question: string) => Promise<unknown>;
  /** The question has gone one way or the other; `asked` when it went to the GM. */
  onSettled: (asked: boolean) => void;
  onGuide?: () => void;
  disabled?: boolean;
}) {
  const [asking, setAsking] = useState("");
  const [answered, setAnswered] = useState("");
  const first = useRef<HTMLButtonElement>(null);
  const words = held?.words ?? "";
  useEffect(() => { if (words) first.current?.focus(); }, [words]);
  const last = talk?.at(-1);

  if (asking) {
    return <div className="across-the-table" role="status"><MessageCircleQuestion size={16} aria-hidden="true" /><p>The GM thinks about it…</p></div>;
  }
  if (held) {
    const ask = async () => {
      setAnswered("");
      setAsking(held.words);
      try {
        if (await onAsk(held.words) === "") return; // there was trouble, and it's told elsewhere
        setAnswered(held.words);
        onSettled(true);
      } finally {
        setAsking("");
      }
    };
    return (
      <div className="across-the-table" role="group" aria-label="Who is this question for?">
        <MessageCircleQuestion size={16} aria-hidden="true" />
        <p>That sounds like a question for me, not for somebody in the story.</p>
        <button ref={first} type="button" className="ask-it" disabled={disabled} onClick={() => void ask()}>Ask the GM</button>
        <button type="button" className="secondary" disabled={disabled} onClick={() => { onSettled(false); held.say(); }}>Say it in the story</button>
      </div>
    );
  }
  // What the question was is compared loosely: the game tidies the spaces in it.
  if (!answered || !last || last.question !== answered.split(/\s+/).join(" ").trim()) return null;
  return (
    <section className="across-the-table answered" aria-label="The GM's answer" aria-live="polite">
      <MessageCircleQuestion size={16} aria-hidden="true" />
      <div>
        <strong>{last.question}</strong>
        <p>{last.answer}</p>
        <RulesSaid rules={last.rules} />
        {onGuide && <button type="button" className="link-button" onClick={onGuide}><BookOpenText size={14} aria-hidden="true" />Look up another rule</button>}
      </div>
      <button type="button" className="icon-button" aria-label="Put the answer away" title="It stays in the Journal, under Ask the GM" onClick={() => setAnswered("")}><X size={16} aria-hidden="true" /></button>
    </section>
  );
}
