import { useEffect, useRef } from "react";

const READY = "● Your turn · Tavernlight";

/** The local GM can take a while: if you switched windows, the title tells you when it's your move. */
export function useTurnReadyTitle(busy: boolean) {
  const wasBusy = useRef(busy);
  const original = useRef<string | null>(null);

  useEffect(() => {
    const restore = () => {
      if (!document.hidden && original.current !== null) {
        document.title = original.current;
        original.current = null;
      }
    };
    document.addEventListener("visibilitychange", restore);
    window.addEventListener("focus", restore);
    return () => {
      document.removeEventListener("visibilitychange", restore);
      window.removeEventListener("focus", restore);
    };
  }, []);

  useEffect(() => {
    if (wasBusy.current && !busy && document.hidden && original.current === null) {
      original.current = document.title;
      document.title = READY;
    }
    wasBusy.current = busy;
  }, [busy]);
}
