import { Maximize, Minimize } from "lucide-react";
import { useEffect, useState } from "react";

/** Fill the whole screen with the game, and back. Not shown where the browser can't. */
export function FullScreenButton() {
  const [full, setFull] = useState(() => Boolean(document.fullscreenElement));
  useEffect(() => {
    const follow = () => setFull(Boolean(document.fullscreenElement));
    document.addEventListener("fullscreenchange", follow);
    return () => document.removeEventListener("fullscreenchange", follow);
  }, []);
  if (!document.fullscreenEnabled) return null;
  const label = full ? "Leave full screen" : "Full screen";
  return (
    <button type="button" className="icon-button settings-button full-screen" aria-label={label} title={label}
      onClick={() => void (full ? document.exitFullscreen() : document.documentElement.requestFullscreen()).catch(() => undefined)}>
      {full ? <Minimize size={17} /> : <Maximize size={17} />}
    </button>
  );
}
