// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { act, cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { VoiceButton } from "../components/VoiceButton";
import type { Turn } from "../types";
import { useVoice } from "./useVoice";

class FakeAudio {
  static instances: FakeAudio[] = [];
  src: string;
  volume = 1;
  paused = true;
  onended: (() => void) | null = null;
  onerror: (() => void) | null = null;
  constructor(src: string) { this.src = src; FakeAudio.instances.push(this); }
  play() { this.paused = false; return Promise.resolve(); }
  pause() { this.paused = true; }
  finish() { this.paused = true; this.onended?.(); }
}

let voiceState = "ready";
let canInstall = false;
let fetchCalls: string[] = [];
let spoken: { text: string; speed: number }[] = [];

beforeEach(() => {
  FakeAudio.instances = [];
  fetchCalls = [];
  spoken = [];
  voiceState = "ready";
  canInstall = false;
  window.localStorage.clear();
  vi.stubGlobal("Audio", FakeAudio);
  vi.stubGlobal("URL", { ...URL, createObjectURL: () => "blob:clip", revokeObjectURL: () => undefined });
  vi.stubGlobal("fetch", vi.fn(async (input: string, init?: RequestInit) => {
    const url = String(input);
    fetchCalls.push(`${init?.method ?? "GET"} ${url}`);
    if (url.endsWith("/voice/status")) return Response.json({ state: voiceState, download_mb: 120, can_install: canInstall });
    if (url.endsWith("/voice/install")) { voiceState = "needs_download"; return Response.json({ state: "installing" }, { status: 202 }); }
    if (url.endsWith("/voice/download")) { voiceState = "downloading"; return Response.json({ state: "downloading" }, { status: 202 }); }
    if (url.endsWith("/voice/segments")) {
      return Response.json({ segments: [
        { text: "The gate creaks.", speaker: "Narrator", voice: "bm_george" },
        { text: "Who goes there?", speaker: "Mara", voice: "bf_emma", speed: 0.93, volume: 0.6, pause: 0.01 }] });
    }
    if (url.endsWith("/voice/speak")) spoken.push(JSON.parse(String(init?.body)));
    if (url.endsWith("/voice/speak")) return new Response("RIFF", { headers: { "Content-Type": "audio/wav" } });
    return new Response("{}", { status: 404 });
  }));
});

afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

const dm = (id: number, content: string) => ({ id, speaker: "DM", content, created_at: "2026-12-18T00:00:00Z" }) as Turn;

function Harness({ turns, fight }: { turns: Turn[]; fight?: string | null }) {
  const voice = useVoice(7, turns, fight);
  return <VoiceButton voice={voice} onNotice={() => undefined} />;
}

test("turning voice on reads each new GM turn aloud, segment by segment", async () => {
  const { rerender } = render(<Harness turns={[dm(1, "Old scene.")]} />);
  const toggle = await screen.findByRole("button", { name: /turn voice on/i });
  await userEvent.click(toggle);
  expect(screen.getByRole("button", { name: /turn voice off/i })).toBeInTheDocument();
  // The scene already on screen is not read again on its own.
  expect(fetchCalls.some((call) => call.includes("/voice/segments"))).toBe(false);

  rerender(<Harness turns={[dm(1, "Old scene."), dm(2, 'The gate creaks. "Who goes there?"')]} />);
  await waitFor(() => expect(FakeAudio.instances).toHaveLength(1));
  expect(fetchCalls.filter((call) => call.includes("/voice/speak")).length).toBeGreaterThanOrEqual(1);
  await act(async () => { FakeAudio.instances[0]?.finish(); });
  await waitFor(() => expect(FakeAudio.instances).toHaveLength(2));
});

test("stops talking when turned off", async () => {
  window.localStorage.setItem("tavernlight.voice", "on");
  const { rerender } = render(<Harness turns={[dm(1, "Old.")]} />);
  await screen.findByRole("button", { name: /turn voice off/i });
  rerender(<Harness turns={[dm(1, "Old."), dm(2, "New scene.")]} />);
  await waitFor(() => expect(FakeAudio.instances).toHaveLength(1));
  await userEvent.click(screen.getByRole("button", { name: /turn voice off/i }));
  expect(FakeAudio.instances[0]?.paused).toBe(true);
  await act(async () => { FakeAudio.instances[0]?.finish(); });
  expect(FakeAudio.instances).toHaveLength(1);
});

test("asks before downloading the voice the first time", async () => {
  voiceState = "needs_download";
  const confirm = vi.fn(() => true);
  vi.stubGlobal("confirm", confirm);
  render(<Harness turns={[]} />);
  await userEvent.click(await screen.findByRole("button", { name: /turn voice on/i }));
  expect(confirm).toHaveBeenCalledWith(expect.stringContaining("120 MB"));
  expect(fetchCalls).toContain("POST /api/voice/download");
});

test("explains when the voice add-on is missing", async () => {
  voiceState = "missing_package";
  render(<Harness turns={[]} />);
  expect(await screen.findByRole("button", { name: /Voice not installed/ })).toBeInTheDocument();
});

test("offers to install the voice add-on, then downloads the voice", async () => {
  voiceState = "missing_package";
  canInstall = true;
  vi.stubGlobal("confirm", vi.fn(() => true));
  render(<Harness turns={[]} />);
  await userEvent.click(await screen.findByRole("button", { name: /turn voice on/i }));
  expect(fetchCalls).toContain("POST /api/voice/install");
  await waitFor(() => expect(fetchCalls).toContain("POST /api/voice/download"), { timeout: 4000 });
});

function CampaignHarness({ campaign, turns }: { campaign: number | null; turns: Turn[] | null }) {
  const voice = useVoice(campaign, turns);
  return <VoiceButton voice={voice} onNotice={() => undefined} />;
}

test("reads the opening scene of a new campaign", async () => {
  window.localStorage.setItem("tavernlight.voice", "on");
  const { rerender } = render(<CampaignHarness campaign={8} turns={null} />);
  await screen.findByRole("button", { name: /turn voice off/i });
  rerender(<CampaignHarness campaign={8} turns={[]} />);
  rerender(<CampaignHarness campaign={8} turns={[dm(10, "The opening scene.")]} />);
  await waitFor(() => expect(fetchCalls.some((call) => call.includes("/voice/segments"))).toBe(true));
});

test("opening an existing campaign doesn't re-read its last scene", async () => {
  window.localStorage.setItem("tavernlight.voice", "on");
  const { rerender } = render(<CampaignHarness campaign={8} turns={null} />);
  await screen.findByRole("button", { name: /turn voice off/i });
  rerender(<CampaignHarness campaign={9} turns={null} />);
  rerender(<CampaignHarness campaign={9} turns={[dm(3, "Old scene.")]} />);
  await new Promise((resolve) => setTimeout(resolve, 50));
  expect(fetchCalls.some((call) => call.includes("/voice/segments"))).toBe(false);
});

test("a fight that's played by ear is read out, blow by blow, and a fight on the screen isn't", async () => {
  const blow = (id: number, content: string) => ({ ...dm(id, content), speaker: "Roll" }) as Turn;
  const heard = () => vi.mocked(fetch).mock.calls.filter(([url]) => String(url).endsWith("/voice/segments")).map(([, init]) => JSON.parse(String(init?.body)).text);
  const first = [dm(1, "Old scene."), blow(2, "Mira misses Snag.")];
  const { rerender } = render(<Harness turns={first} fight={null} />);
  await userEvent.click(await screen.findByRole("button", { name: /turn voice on/i }));
  const second = [...first, blow(3, "Mira hits Snag for 4 damage.")];
  rerender(<Harness turns={second} fight={null} />);
  expect(heard()).toEqual([]);
  rerender(<Harness turns={[...second, blow(4, "Odo hits Snag for 9 damage (radiant).")]} fight="Mira, it's your turn." />);
  await waitFor(() => expect(heard()).toEqual(["Odo hits Snag for 9 damage.\n\nMira, it's your turn."]));
});

test("a whisper is spoken slowly and softly", async () => {
  const { rerender } = render(<Harness turns={[dm(1, "Old.")]} />);
  await userEvent.click(await screen.findByRole("button"));
  rerender(<Harness turns={[dm(1, "Old."), dm(2, "The gate creaks. “Who goes there?” Mara whispers.")]} />);
  await waitFor(() => expect(FakeAudio.instances).toHaveLength(1));
  expect(FakeAudio.instances[0]!.volume).toBe(1);
  act(() => FakeAudio.instances[0]!.finish());
  await waitFor(() => expect(FakeAudio.instances).toHaveLength(2));
  expect(FakeAudio.instances[1]!.volume).toBe(0.6);
  expect(spoken.map((one) => one.speed)).toEqual([1, 0.93]);
});
