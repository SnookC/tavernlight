import { useCallback, useEffect, useState } from "react";
import { keepWay, keptWay, type WayKey, type Words } from "../lib/ways";

export function useWay(campaignId: number | null) {
  const [kept, setKept] = useState(() => keptWay(campaignId));
  useEffect(() => setKept(keptWay(campaignId)), [campaignId]);
  const choose = useCallback((change: { way?: WayKey; words?: Words }) => setKept((now) => {
    const next = { ...now, ...change };
    keepWay(campaignId, next.way, next.words);
    return next;
  }), [campaignId]);
  return { ...kept, choose };
}

export type WayControls = ReturnType<typeof useWay>;
