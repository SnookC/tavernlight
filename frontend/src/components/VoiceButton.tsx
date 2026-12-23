import { LoaderCircle, RotateCcw, Volume2, VolumeX } from "lucide-react";
import type { VoiceControls } from "../hooks/useVoice";

export function VoiceButton({ voice, onNotice }: { voice: VoiceControls; onNotice: (message: string) => void }) {
  const state = voice.status?.state;
  if (state === "missing_package" && !voice.status?.can_install) {
    return <button type="button" className="icon-button settings-button" aria-label="Voice not installed"
      title="Voice not installed" onClick={() => onNotice(voice.status?.message ?? "The voice add-on isn't installed.")}>
      <VolumeX size={17} /></button>;
  }
  const downloading = state === "downloading" || state === "installing";
  const shown = state === "installing" ? "Installing voice" : downloading ? `Voice ${Math.round((voice.status?.progress ?? 0) * 100)}%` : voice.enabled ? (voice.speaking ? "Speaking" : "Voice on") : "Voice off";
  // The spoken name starts with the words on the button (they hide on narrow windows).
  const label = `${shown}: ${voice.enabled ? "turn voice off" : "turn voice on"}`;
  return <>
    {voice.enabled && state === "ready" && <button type="button" className="icon-button settings-button"
      aria-label="Read the scene aloud" title="Read the scene aloud" onClick={voice.readLatest}>
      <RotateCcw size={17} /></button>}
    <button type="button" className={voice.enabled ? "voice-on" : undefined} aria-label={label} aria-pressed={voice.enabled}
      title={downloading ? "Downloading the voice…" : state === "error" ? voice.status?.message : label}
      onClick={async () => { const message = await voice.toggle(); if (message) onNotice(message); }}>
      {downloading ? <LoaderCircle size={17} className="spin" /> : voice.enabled ? <Volume2 size={17} /> : <VolumeX size={17} />}
      <span>{shown}</span>
    </button>
  </>;
}
