import { PanelRightClose } from "lucide-react";
import { useId, type ReactNode } from "react";

/** A panel that stays beside the story on a wide screen, where a smaller one opens a drawer. */
export function Dock({ title, eyebrow, side, onHide, children }: {
  title: string;
  eyebrow: string;
  side: "left" | "right";
  onHide: () => void;
  children: ReactNode;
}) {
  const titleId = useId();
  return (
    <aside className={`dock ${side}`} aria-labelledby={titleId}>
      <header className="drawer-header">
        <div><span className="eyebrow">{eyebrow}</span><h2 id={titleId}>{title}</h2></div>
        <button type="button" className="icon-button" onClick={onHide} aria-label={`Hide ${title}`} title={`Hide ${title}`}>
          <PanelRightClose size={18} aria-hidden="true" />
        </button>
      </header>
      <div className="drawer-content" tabIndex={0} role="group" aria-label={title}>{children}</div>
    </aside>
  );
}
