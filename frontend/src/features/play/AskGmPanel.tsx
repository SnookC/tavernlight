import { useState } from "react";
import { MessageCircleQuestion } from "lucide-react";
import type { TableTalk } from "../../types";
import { PanelTitle } from "../../components/PanelTitle";
import { RulesSaid } from "./AcrossTheTable";

/** Out-of-character questions for the GM: the story, the clock and the dice don't move. */
export function AskGmPanel({ talk, onAsk, onClear }: {
  talk?: TableTalk[];
  onAsk?: (question: string) => Promise<unknown>;
  onClear?: () => Promise<void>;
}) {
  const [question, setQuestion] = useState("");
  const [asking, setAsking] = useState(false);
  if (!onAsk) return null;
  const submit = async () => {
    const text = question.trim();
    if (!text || asking) return;
    setAsking(true);
    try {
      await onAsk(text);
      setQuestion("");
    } finally {
      setAsking(false);
    }
  };
  return (
    <section className="rail-panel ask-gm-panel">
      <PanelTitle id="ask" icon={<MessageCircleQuestion size={16} aria-hidden="true" />}>Ask the GM</PanelTitle>
      <small>Out of character: what your hero would know, or how a rule works. The story won't move on.</small>
      {(talk ?? []).length > 0 && <ul className="table-talk" aria-label="Questions you've asked the GM">
        {(talk ?? []).map((entry, index) => (
          <li key={`${index}-${entry.question}`}><strong>{entry.question}</strong><p>{entry.answer}</p><RulesSaid rules={entry.rules} /></li>
        ))}
      </ul>}
      {(talk ?? []).length > 0 && onClear && <button type="button" className="link-button" onClick={() => void onClear()}>Clear these</button>}
      <textarea aria-label="Ask the GM" value={question} maxLength={400} rows={2}
        placeholder="e.g. Would my hero know who runs this town?" onChange={(event) => setQuestion(event.target.value)}
        onKeyDown={(event) => { if (event.key === "Enter" && !event.shiftKey) { event.preventDefault(); void submit(); } }} />
      <button type="button" disabled={!question.trim() || asking} onClick={() => void submit()}>
        {asking ? "Asking..." : "Ask"}
      </button>
    </section>
  );
}
