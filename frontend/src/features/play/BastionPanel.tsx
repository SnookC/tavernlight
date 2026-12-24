import { Castle } from "lucide-react";
import { useState } from "react";
import type { BastionCard } from "../../types";
import { BastionDialog, type BastionHandlers } from "./BastionDialog";
import { PanelTitle } from "../../components/PanelTitle";

/** The hero's own place, in the Journal: how things stand there, and the way in. */
export function BastionPanel({ card, handlers, disabled = false, onGoHome }: {
  card: BastionCard;
  handlers: BastionHandlers;
  disabled?: boolean;
  /** Fills in the player's next move. */
  onGoHome: (move: string) => void;
}) {
  const [open, setOpen] = useState(false);
  const working = card.working ?? 0, idle = card.idle ?? 0;
  return (
    <section className="rail-panel bastion-panel">
      <PanelTitle id="bastion" icon={<Castle size={16} aria-hidden="true" />}>{card.can_found ? "A place of your own" : card.name}</PanelTitle>
      {card.can_found ? <p className="panel-help">You've made enough of a name to have a bastion: a house, an inn, a tower or whatever you like, with people who work for you.</p>
        : <>
          <p className="panel-help">
            {card.at_home ? "You're at home. " : `${card.kind} at ${card.place}. `}
            {working > 0 ? `${working} ${working === 1 ? "room is" : "rooms are"} at work; news on day ${card.next_day}.` : "Nobody has orders."}
            {idle > 0 && working > 0 ? ` ${idle} waiting for orders.` : ""}
          </p>
          {card.asks && <p className="bastion-asks" role="note">They need an answer from you.</p>}
          {(card.waiting ?? 0) > 0 && !card.at_home && <p className="panel-help">Something is waiting for you there.</p>}
          {(card.free_rooms ?? 0) > 0 && <p className="panel-help">There's space for {card.free_rooms} more special {card.free_rooms === 1 ? "room" : "rooms"}.</p>}
        </>}
      <div className="bastion-actions">
        <button type="button" className="secondary" disabled={disabled} onClick={() => setOpen(true)}>
          {card.can_found ? "Found your bastion" : "Look in"}</button>
        {!card.can_found && !card.at_home && <button type="button" className="secondary" disabled={disabled}
          onClick={() => onGoHome(`I go home to ${card.name}.`)}>Go home</button>}
      </div>
      {open && <BastionDialog handlers={handlers} onClose={() => { setOpen(false); void handlers.done(); }} />}
    </section>
  );
}
