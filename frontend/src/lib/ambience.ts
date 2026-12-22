/**
 * Background sound for the scene: rain, thunder, wind, a crackling fire, crickets, cave drips.
 * Everything is made on the fly with Web Audio (no sound files), and it is off until switched on.
 */

export type LayerKind = "rain" | "thunder" | "wind" | "fire" | "crickets" | "drips";
export type Layer = { kind: LayerKind; level: number };
export type Scene = { weather: string; location: string; time: string };

const STORAGE_KEY = "tavernlight.ambience";
const UNDERGROUND = /\b(cave|caves|cavern|mine|mines|dungeon|crypt|tomb|catacombs?|sewers?|tunnels?|vault|underdark|cellar|barrow)\b/i;
const HEARTH = /\b(inn|tavern|alehouse|hall|lodge|hearth|cottage|house|home|camp|campfire|cabin|keep|manor)\b/i;
const INDOORS = /\b(inn|tavern|alehouse|hall|lodge|cottage|house|home|cabin|keep|manor|temple|shrine|chapel|church|library|shop|store|tower|castle|palace|abbey|monastery|guild|room|chamber)\b/i;

export function ambienceLayers({ weather, location, time }: Scene): Layer[] {
  const sky = weather.toLowerCase();
  if (!sky && !location) return [];
  if (UNDERGROUND.test(location)) return [{ kind: "drips", level: 0.6 }];
  const inside = INDOORS.test(location);
  const layers: Layer[] = [];
  if (/rain|storm|drizzle/.test(sky)) layers.push({ kind: "rain", level: inside ? 0.35 : /heavy|storm/.test(sky) ? 1 : 0.7 });
  if (/storm|thunder/.test(sky) && !inside) layers.push({ kind: "thunder", level: 1 });
  if (!inside && /wind|gale/.test(sky)) layers.push({ kind: "wind", level: /cold|biting|gale|strong/.test(sky) ? 1 : 0.6 });
  if (!inside && /breeze/.test(sky)) layers.push({ kind: "wind", level: 0.4 });
  if (!inside && /night|evening|dusk/.test(time) && !layers.length) layers.push({ kind: "crickets", level: 0.6 });
  if (HEARTH.test(location)) layers.push({ kind: "fire", level: inside ? 0.7 : 0.5 });
  return layers;
}

export function ambienceOn(): boolean {
  try { return localStorage.getItem(STORAGE_KEY) === "on"; } catch { return false; }
}

export function setAmbience(on: boolean): void {
  try { localStorage.setItem(STORAGE_KEY, on ? "on" : "off"); } catch { /* private mode: keep it for this visit */ }
  window.dispatchEvent(new CustomEvent("tavernlight-ambience", { detail: on }));
}

type Voice = { gain: GainNode; stop: () => void };

/** Plays the layers for a scene and fades between scenes. */
export class AmbiencePlayer {
  private context: AudioContext | null = null;
  private master: GainNode | null = null;
  private noise: AudioBuffer | null = null;
  private voices = new Map<LayerKind, Voice>();
  private timers: number[] = [];

  private ready(): AudioContext | null {
    if (this.context) return this.context;
    const Context = window.AudioContext ?? (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
    if (!Context) return null;
    const context = new Context();
    this.context = context;
    this.master = context.createGain();
    this.master.gain.value = 0.22;
    this.master.connect(context.destination);
    const buffer = context.createBuffer(1, context.sampleRate * 2, context.sampleRate);
    const data = buffer.getChannelData(0);
    for (let index = 0; index < data.length; index += 1) data[index] = Math.random() * 2 - 1;
    this.noise = buffer;
    return context;
  }

  resume(): void {
    void this.context?.resume();
  }

  play(layers: Layer[]): void {
    const context = this.ready();
    if (!context || !this.master) return;
    const wanted = new Map(layers.map((layer) => [layer.kind, layer.level]));
    for (const [kind, voice] of this.voices) {
      if (!wanted.has(kind)) {
        voice.gain.gain.linearRampToValueAtTime(0, context.currentTime + 1.5);
        window.setTimeout(() => voice.stop(), 1700);
        this.voices.delete(kind);
      }
    }
    for (const [kind, level] of wanted) {
      const voice = this.voices.get(kind) ?? this.start(kind);
      if (!voice) continue;
      this.voices.set(kind, voice);
      voice.gain.gain.cancelScheduledValues(context.currentTime);
      voice.gain.gain.setValueAtTime(voice.gain.gain.value, context.currentTime);
      voice.gain.gain.linearRampToValueAtTime(level, context.currentTime + 1.5);
    }
  }

  stop(): void {
    for (const voice of this.voices.values()) voice.stop();
    this.voices.clear();
    for (const timer of this.timers) window.clearInterval(timer);
    this.timers = [];
    void this.context?.close();
    this.context = null;
    this.master = null;
  }

  private noiseSource(): AudioBufferSourceNode {
    const source = this.context!.createBufferSource();
    source.buffer = this.noise;
    source.loop = true;
    source.loopStart = Math.random();
    return source;
  }

  private start(kind: LayerKind): Voice | null {
    const context = this.context!;
    const gain = context.createGain();
    gain.gain.value = 0;
    gain.connect(this.master!);
    const sources: AudioScheduledSourceNode[] = [];
    let timer: number | null = null;
    const every = (ms: number, tick: () => void) => {
      timer = window.setInterval(tick, ms);
      this.timers.push(timer);
    };
    const burst = (filterType: BiquadFilterType, frequency: number, peak: number, attack: number, decay: number) => {
      const source = this.noiseSource();
      const filter = context.createBiquadFilter();
      filter.type = filterType;
      filter.frequency.value = frequency;
      const envelope = context.createGain();
      const now = context.currentTime;
      envelope.gain.setValueAtTime(0, now);
      envelope.gain.linearRampToValueAtTime(peak, now + attack);
      envelope.gain.exponentialRampToValueAtTime(0.0001, now + attack + decay);
      source.connect(filter).connect(envelope).connect(gain);
      source.start(now);
      source.stop(now + attack + decay + 0.1);
    };
    const tone = (frequency: number, peak: number, length: number) => {
      const oscillator = context.createOscillator();
      oscillator.frequency.value = frequency;
      const envelope = context.createGain();
      const now = context.currentTime;
      envelope.gain.setValueAtTime(0, now);
      envelope.gain.linearRampToValueAtTime(peak, now + 0.005);
      envelope.gain.exponentialRampToValueAtTime(0.0001, now + length);
      oscillator.connect(envelope).connect(gain);
      oscillator.start(now);
      oscillator.stop(now + length + 0.05);
    };
    if (kind === "rain" || kind === "wind") {
      const source = this.noiseSource();
      const filter = context.createBiquadFilter();
      filter.type = kind === "rain" ? "lowpass" : "bandpass";
      filter.frequency.value = kind === "rain" ? 3500 : 450;
      filter.Q.value = kind === "rain" ? 0.4 : 0.9;
      const body = context.createGain();
      body.gain.value = kind === "rain" ? 0.55 : 0.8;
      source.connect(filter).connect(body).connect(gain);
      if (kind === "wind") {
        const lfo = context.createOscillator();
        lfo.frequency.value = 0.09;
        const depth = context.createGain();
        depth.gain.value = 220;
        lfo.connect(depth).connect(filter.frequency);
        const swell = context.createGain();
        swell.gain.value = 0.35;
        lfo.connect(swell).connect(body.gain);
        lfo.start();
        sources.push(lfo);
      }
      source.start();
      sources.push(source);
    } else if (kind === "thunder") {
      every(1000, () => { if (Math.random() < 0.07) burst("lowpass", 110, 1.6, 0.25, 3.5); });
    } else if (kind === "fire") {
      const rumble = this.noiseSource();
      const low = context.createBiquadFilter();
      low.type = "lowpass";
      low.frequency.value = 260;
      const bed = context.createGain();
      bed.gain.value = 0.35;
      rumble.connect(low).connect(bed).connect(gain);
      rumble.start();
      sources.push(rumble);
      every(90, () => { if (Math.random() < 0.35) burst("highpass", 1800 + Math.random() * 2500, 0.5 * Math.random() + 0.1, 0.002, 0.02 + Math.random() * 0.04); });
    } else if (kind === "crickets") {
      every(1100, () => {
        if (Math.random() < 0.8) for (let pulse = 0; pulse < 3; pulse += 1) window.setTimeout(() => tone(4300 + Math.random() * 300, 0.08, 0.04), pulse * 70);
      });
    } else if (kind === "drips") {
      every(400, () => { if (Math.random() < 0.3) tone(700 + Math.random() * 900, 0.18, 0.18); });
      const hum = this.noiseSource();
      const low = context.createBiquadFilter();
      low.type = "lowpass";
      low.frequency.value = 120;
      const bed = context.createGain();
      bed.gain.value = 0.25;
      hum.connect(low).connect(bed).connect(gain);
      hum.start();
      sources.push(hum);
    }
    return {
      gain,
      stop: () => {
        for (const source of sources) { try { source.stop(); } catch { /* already stopped */ } }
        if (timer !== null) { window.clearInterval(timer); this.timers = this.timers.filter((t) => t !== timer); }
        gain.disconnect();
      }
    };
  }
}
