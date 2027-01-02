import { useCallback, useEffect, useRef, useState } from "react";
import { API_BASE, getJson, postJson } from "../lib/api";
import { roundForTheEar } from "../lib/forTheEar";
import type { Turn } from "../types";

export type VoiceStatus = {
  state: "missing_package" | "installing" | "needs_download" | "downloading" | "ready" | "error";
  can_install?: boolean;
  message?: string;
  progress?: number;
  download_mb?: number;
};
/** `pause`: seconds of silence before it. */
type Segment = { text: string; speaker: string; voice: string; speed?: number; volume?: number; pause?: number };
const STORAGE_KEY = "tavernlight.voice";

function storedOn(): boolean {
  try { return window.localStorage.getItem(STORAGE_KEY) === "on"; } catch { return false; }
}
function store(on: boolean) {
  try { window.localStorage.setItem(STORAGE_KEY, on ? "on" : "off"); } catch { /* not important */ }
}

async function fetchClip(segment: Segment, signal: AbortSignal): Promise<string> {
  const response = await fetch(`${API_BASE}/voice/speak`, {
    method: "POST", signal,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text: segment.text, voice: segment.voice, speed: segment.speed ?? 1 })
  });
  if (!response.ok) throw new Error(`Voice failed (${response.status})`);
  return URL.createObjectURL(await response.blob());
}

/** The speaking Game Master: reads each new GM turn aloud when switched on. In a fight that's played by ear, `fight`
 *  says whose turn is next ("" when it's over): then its blows are read out too. */
export function useVoice(campaignId: number | null, turns: Turn[] | null, fight: string | null = null) {
  const [status, setStatus] = useState<VoiceStatus | null>(null);
  const [enabled, setEnabled] = useState(storedOn);
  const [speaking, setSpeaking] = useState(false);
  const audio = useRef<HTMLAudioElement | null>(null);
  const run = useRef<AbortController | null>(null);
  const lastHeard = useRef<{ campaign: number | null; id: number; blow: number } | null>(null);
  const lastSaid = useRef("");

  const refreshStatus = useCallback(async () => {
    try { setStatus(await getJson<VoiceStatus>("/voice/status")); } catch { /* backend busy */ }
  }, []);

  useEffect(() => { void refreshStatus(); }, [refreshStatus]);
  const wantsDownload = useRef(false);
  useEffect(() => {
    if (status?.state !== "downloading" && status?.state !== "installing") return;
    const timer = window.setInterval(() => void refreshStatus(), 2000);
    return () => window.clearInterval(timer);
  }, [status?.state, refreshStatus]);

  const stop = useCallback(() => {
    run.current?.abort();
    run.current = null;
    if (audio.current) { audio.current.pause(); audio.current = null; }
    setSpeaking(false);
  }, []);

  const readAloud = useCallback(async (text: string) => {
    stop();
    if (!text.trim()) return;
    const controller = new AbortController();
    run.current = controller;
    setSpeaking(true);
    try {
      const { segments } = await postJson<{ segments: Segment[] }>(
        "/voice/segments", { campaign_id: campaignId, text }, controller.signal);
      const first = segments[0];
      let next = first ? fetchClip(first, controller.signal) : null;
      for (let index = 0; index < segments.length && next; index += 1) {
        const url = await next;
        // Fetch the following line while this one plays.
        const following = segments[index + 1];
        next = following ? fetchClip(following, controller.signal) : null;
        if (controller.signal.aborted) return;
        const line = segments[index]!;
        if (line.pause) await new Promise((resolve) => window.setTimeout(resolve, line.pause! * 1000));
        if (controller.signal.aborted) return;
        await new Promise<void>((resolve) => {
          const clip = new Audio(url);
          clip.volume = Math.min(1, Math.max(0, line.volume ?? 1));
          audio.current = clip;
          clip.onended = () => resolve();
          clip.onerror = () => resolve();
          controller.signal.addEventListener("abort", () => resolve(), { once: true });
          clip.play().catch(() => resolve());
        });
        URL.revokeObjectURL(url);
        if (controller.signal.aborted) return;
      }
    } catch {
      /* Silence is the fallback: a voice problem never blocks play. */
    } finally {
      if (run.current === controller) { run.current = null; audio.current = null; setSpeaking(false); }
    }
  }, [campaignId, stop]);

  // Read each new GM turn once it lands, never the ones already on screen.
  useEffect(() => {
    if (turns === null) return; // still loading
    const latest = [...turns].reverse().find((turn) => turn.speaker === "DM");
    const blow = [...turns].reverse().find((turn) => turn.speaker === "Roll");
    const seen = lastHeard.current;
    if (!seen || seen.campaign !== campaignId) {
      // First look at this campaign: remember where it stands. A brand-new campaign has no GM
      // turn yet, so its opening scene will count as new and be read.
      lastHeard.current = { campaign: campaignId, id: latest?.id ?? 0, blow: blow?.id ?? 0 };
      return;
    }
    const scene = latest && latest.id > seen.id ? latest.content : "";
    const blows = turns.filter((turn) => turn.speaker === "Roll" && turn.id > seen.blow).map((turn) => turn.content);
    if (!scene && !blows.length) return;
    lastHeard.current = { campaign: campaignId, id: Math.max(seen.id, latest?.id ?? 0), blow: Math.max(seen.blow, blow?.id ?? 0) };
    const words = fight !== null && blows.length ? roundForTheEar(scene, blows, fight) : scene;
    lastSaid.current = words || lastSaid.current;
    if (words && enabled && status?.state === "ready") void readAloud(words);
  }, [turns, campaignId, enabled, status?.state, readAloud, fight]);

  // Once the add-on is installed, carry straight on to the voice download the player agreed to.
  useEffect(() => {
    if (!wantsDownload.current || status?.state !== "needs_download") return;
    wantsDownload.current = false;
    postJson<VoiceStatus>("/voice/download").then(setStatus).catch(() => undefined);
  }, [status?.state]);

  useEffect(() => () => stop(), [stop]);

  const toggle = useCallback(async (): Promise<string | null> => {
    if (enabled) { stop(); setEnabled(false); store(false); return null; }
    const current = status ?? await getJson<VoiceStatus>("/voice/status").catch(() => null);
    if (current?.state === "missing_package" && current.can_install) {
      const megabytes = (current.download_mb ?? 120) + 40;
      if (!window.confirm(`Install the Game Master's voice (about ${megabytes} MB)? It's free, runs on your PC, and only installs once.`)) return null;
      try {
        setStatus(await postJson<VoiceStatus>("/voice/install"));
      } catch { return "The voice add-on couldn't start installing."; }
      wantsDownload.current = true;
      setEnabled(true);
      store(true);
      void refreshStatus();
      return null;
    }
    if (!current || current.state === "missing_package") {
      return current?.message ?? "The voice add-on isn't installed. Run Tavernlight setup again to add it.";
    }
    if (current.state === "needs_download" || current.state === "error") {
      const megabytes = current.download_mb ?? 120;
      if (!window.confirm(`Download the Game Master's voice (${megabytes} MB)? It's free, runs on your PC, and only downloads once.`)) return null;
      try { setStatus(await postJson<VoiceStatus>("/voice/download")); } catch { return "The voice download couldn't start."; }
    }
    setEnabled(true);
    store(true);
    return null;
  }, [enabled, status, stop]);

  const readLatest = useCallback(() => {
    const latest = [...(turns ?? [])].reverse().find((turn) => turn.speaker === "DM");
    const words = fight !== null && lastSaid.current ? lastSaid.current : latest?.content;
    if (words) void readAloud(words);
  }, [turns, readAloud, fight]);

  /** Read any text aloud, but only when the player has the voice switched on. */
  const speakIfOn = useCallback((text: string) => {
    if (enabled && status?.state === "ready") void readAloud(text);
  }, [enabled, status?.state, readAloud]);

  return { status, enabled, speaking, toggle, stop, readLatest, speakIfOn };
}

export type VoiceControls = ReturnType<typeof useVoice>;
