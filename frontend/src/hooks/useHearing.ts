import { useCallback, useEffect, useRef, useState } from "react";
import { API_BASE, errorMessage, getJson, postJson } from "../lib/api";
import { RATE, createEar, loudness, toWav } from "../lib/hearing";
import type { VoiceStatus } from "./useVoice";

/** As much of the sound as the other side needs: one channel, 16,000 times a second. */
async function asSamples(sound: Blob): Promise<Float32Array> {
  const reader = new AudioContext();
  try {
    const whole = await reader.decodeAudioData(await sound.arrayBuffer());
    const small = new OfflineAudioContext(1, Math.max(1, Math.ceil(whole.duration * RATE)), RATE);
    const source = small.createBufferSource();
    source.buffer = whole;
    source.connect(small.destination);
    source.start();
    return (await small.startRendering()).getChannelData(0);
  } finally { void reader.close(); }
}

/** One sentence into the microphone, and back comes what was said. Written down on this PC, and never kept. */
export function useHearing(campaignId: number | null, onNotice: (message: string) => void) {
  const [status, setStatus] = useState<VoiceStatus | null>(null);
  const [listening, setListening] = useState<"off" | "waiting" | "speaking" | "writing">("off");
  const meter = useRef<HTMLElement | null>(null); // shows how loud it is, without drawing everything anew
  const stopNow = useRef<((keep: boolean) => void) | null>(null);
  const wanted = useRef(false);

  const look = useCallback(async () => {
    try { setStatus(await getJson<VoiceStatus>("/voice/hearing")); } catch { /* busy */ }
  }, []);
  useEffect(() => { void look(); }, [look]);
  useEffect(() => {
    if (status?.state !== "downloading" && status?.state !== "installing") return;
    const timer = window.setInterval(() => void look(), 2000);
    return () => window.clearInterval(timer);
  }, [status?.state, look]);
  useEffect(() => { // the add-on's here: on with what it has to learn
    if (!wanted.current || status?.state !== "needs_download") return;
    postJson<VoiceStatus>("/voice/hearing/bring").then(setStatus).catch(() => undefined);
  }, [status?.state]);

  /** True when it can hear already. Otherwise it asks first, and brings it. */
  const ready = useCallback(async (): Promise<boolean> => {
    const now = status ?? await getJson<VoiceStatus>("/voice/hearing").catch(() => null);
    if (now?.state === "ready") return true;
    if (!now || now.state === "downloading" || now.state === "installing") {
      onNotice(now?.state === "downloading" ? `It's learning to listen: ${Math.round((now.progress ?? 0) * 100)}%.` : "It's learning to listen. One moment.");
      return false;
    }
    if (now.state === "missing_package" && !now.can_install) { onNotice(now.message ?? "Listening isn't installed."); return false; }
    if (!window.confirm(`Teach the Game Master to listen (about ${now.download_mb ?? 650} MB, once)? What you say is written down on this PC, never sent anywhere, and never kept.`)) return false;
    wanted.current = true;
    try { setStatus(await postJson<VoiceStatus>("/voice/hearing/bring")); } catch (failure) { onNotice(errorMessage(failure)); }
    return false;
  }, [status, onNotice]);

  const listen = useCallback(async (): Promise<string> => {
    if (stopNow.current || !(await ready())) return "";
    let stream: MediaStream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true } });
    } catch (failure) {
      onNotice((failure as DOMException)?.name === "NotAllowedError" ? "The microphone isn't allowed here. Click the lock or the microphone beside the address, or look in Windows under Privacy, Microphone." : "There's no microphone that the game can use.");
      throw failure;
    }
    setListening("waiting");
    const context = new AudioContext();
    const watch = context.createAnalyser();
    watch.fftSize = 1024;
    context.createMediaStreamSource(stream).connect(watch);
    const recorder = new MediaRecorder(stream);
    const pieces: Blob[] = [];
    recorder.ondataavailable = (event) => { if (event.data.size) pieces.push(event.data); };
    const wave = new Float32Array(watch.fftSize);
    try {
      const heard = await new Promise<boolean>((resolve) => {
        const ear = createEar(performance.now());
        const timer = window.setInterval(() => {
          watch.getFloatTimeDomainData(wave);
          const level = loudness(wave);
          meter.current?.style.setProperty("--loud", String(Math.min(1, level * 6)));
          const state = ear(level, performance.now());
          if (state === "done" || state === "nobody") end(state === "done");
          else setListening(state);
        }, 50);
        const end = (keep: boolean) => {
          window.clearInterval(timer);
          stopNow.current = null;
          recorder.onstop = () => resolve(keep);
          if (recorder.state === "inactive") resolve(keep); else recorder.stop();
        };
        stopNow.current = end;
        recorder.start();
      });
      if (!heard || !pieces.length) return "";
      setListening("writing");
      const samples = await asSamples(new Blob(pieces, { type: recorder.mimeType }));
      const reply = await fetch(`${API_BASE}/voice/hear${campaignId ? `?campaign_id=${campaignId}` : ""}`, { method: "POST", headers: { "Content-Type": "audio/wav" }, body: toWav(samples) });
      if (!reply.ok) throw new Error(`That couldn't be written down (${reply.status}).`);
      return ((await reply.json()) as { text: string }).text;
    } catch (failure) {
      onNotice(errorMessage(failure));
      return "";
    } finally {
      for (const track of stream.getTracks()) track.stop();
      void context.close();
      meter.current?.style.setProperty("--loud", "0");
      setListening("off");
    }
  }, [campaignId, onNotice, ready]);

  /** "I've finished" takes what was said so far, "never mind" throws it away. */
  const finish = useCallback((keep = true) => stopNow.current?.(keep), []);
  useEffect(() => () => stopNow.current?.(false), []);

  return { status, listening, listen, finish, meter, ready };
}

export type HearingControls = ReturnType<typeof useHearing>;
