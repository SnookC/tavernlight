import { useEffect, useState } from "react";
import { Lightbulb } from "lucide-react";
import type { Encounter } from "../../types";

const IDEAS = [
  "I throw sand in its eyes",
  "I offer them 20 gold to walk away",
  "I kick the table over in front of me",
  "I cut the rope that holds the chandelier",
  "I toss it something to eat"
];

/** A fight isn't a list of buttons: whatever the player thinks of, the GM judges and the dice settle. */
export function TryAnything({ encounter, disabled, targetId, onTry }: {
  encounter: Encounter;
  disabled: boolean;
  targetId: number | null;
  onTry: (encounterId: number, targetId: number | null, words: string) => Promise<void>;
}) {
  const [words, setWords] = useState("");
  // Said and done: the next turn starts empty. What was refused stays, to be put another way.
  useEffect(() => { setWords(""); }, [encounter.id, encounter.round_number]);
  const ready = words.trim().length > 2;
  return (
    <form className="try-anything" onSubmit={(event) => {
      event.preventDefault();
      if (ready && !disabled) void onTry(encounter.id, targetId, words.trim());
    }}>
      <label htmlFor="try-anything"><Lightbulb size={15} aria-hidden="true" />Try anything</label>
      <input id="try-anything" value={words} maxLength={300} disabled={disabled} autoComplete="off"
        placeholder={`${IDEAS[(encounter.round_number + encounter.id) % IDEAS.length]}…`}
        onChange={(event) => setWords(event.target.value)} />
      <button type="submit" disabled={disabled || !ready}>Try it</button>
      <small>In your own words: a trick, a trap, an offer. The GM picks the check. It takes your action.</small>
    </form>
  );
}
