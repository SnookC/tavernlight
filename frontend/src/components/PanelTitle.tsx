import { ChevronDown } from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";

const KEY = "tavernlight.folded";
const UNFOLD = "tavernlight:unfold";

function read(): Record<string, boolean> {
  try {
    const kept: unknown = JSON.parse(window.localStorage.getItem(KEY) ?? "{}");
    return kept && typeof kept === "object" ? kept as Record<string, boolean> : {};
  } catch { return {}; }
}

/** Opens a folded panel, before scrolling to it. */
export function unfold(id: string): void {
  window.dispatchEvent(new CustomEvent(UNFOLD, { detail: id }));
}

/** Opens a panel and brings it into view. */
export function showPanel(id: string): void {
  unfold(id);
  const title = document.querySelector(`[data-panel="${id}"]`);
  window.setTimeout(() => {
    title?.scrollIntoView?.({ block: "start", behavior: "smooth" });
    title?.querySelector("button")?.focus({ preventScroll: true });
  }, 0);
}

/** A Journal panel's heading. Clicking it folds the panel away; the choice is kept on this PC. The
 * panel itself (`.rail-panel`) hides the rest of its contents while the heading says it's folded. */
export function PanelTitle({ id, icon, folded: atFirst = false, children }: {
  id: string;
  icon: ReactNode;
  /** Folded until the player opens it: long lists few people read every day. */
  folded?: boolean;
  children: ReactNode;
}) {
  const [folded, setFolded] = useState(() => read()[id] ?? atFirst);
  const keep = (next: boolean) => {
    setFolded(next);
    try { window.localStorage.setItem(KEY, JSON.stringify({ ...read(), [id]: next })); } catch { /* storage unavailable */ }
  };
  useEffect(() => {
    const open = (event: Event) => { if ((event as CustomEvent<string>).detail === id) setFolded(false); };
    window.addEventListener(UNFOLD, open);
    return () => window.removeEventListener(UNFOLD, open);
  }, [id]);
  return (
    <div className="rail-title" data-panel={id} data-folded={folded || undefined}>
      <button type="button" className="rail-fold" aria-expanded={!folded} onClick={() => keep(!folded)}>
        {icon}<span>{children}</span><ChevronDown size={16} aria-hidden="true" className="rail-chevron" />
      </button>
    </div>
  );
}
