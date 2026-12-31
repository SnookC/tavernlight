/**
 * Background sound for the scene: weather, a crackling fire, crickets, cave drips, the sea, birdsong, frogs, the
 * murmur of a crowd, a smith at work, temple bells, and drums while there's a fight.
 * Everything is made on the fly with Web Audio (no sound files), and it is off until switched on.
 */
import { underWater } from "./battleScene";

export type LayerKind = "rain" | "thunder" | "wind" | "fire" | "crickets" | "drips" | "waves" | "birds" | "frogs" | "crowd" | "hammer" | "bells" | "drums";
export type Layer = { kind: LayerKind; level: number };
export type Scene = { weather: string; location: string; time: string; fight?: boolean };

const STORAGE_KEY = "tavernlight.ambience";
const UNDERGROUND = /\b(cave|caves|cavern|mine|mines|dungeon|crypt|tomb|catacombs?|sewers?|tunnels?|vault|underdark|cellar|barrow)\b/i;
const HEARTH = /\b(inn|tavern|alehouse|hall|lodge|hearth|cottage|house|home|camp|campfire|cabin|keep|manor)\b/i;
const INDOORS = /\b(inn|tavern|alehouse|hall|lodge|cottage|house|home|cabin|keep|manor|temple|shrine|chapel|church|library|shop|store|tower|castle|palace|abbey|monastery|guild|room|chamber)\b/i;
const SEA = /\b(sea|ocean|coast|shore|beach|cove|harbou?r|docks?|quay|wharf|pier|cliffs?|lighthouse|ship|deck|aboard|bay|island)\b/i;
const WOODS = /\b(forest|woods?|woodland|grove|orchard|garden|glade|thicket)\b/i;
const MARSH = /\b(swamp|marsh|bog|fen|mire|reeds)\b/i;
const BUSY = /\b(tavern|inn|alehouse|market|bazaar|fair|square|plaza|street|exchange|theat(?:er|re)|docks?|harbou?r)\b/i;
const FORGE = /\b(smithy|forge|smith|foundry|armou?rer)\b/i;
const HOLY = /\b(temple|chapel|church|cathedral|abbey|monastery|shrine)\b/i;

export function ambienceLayers(scene: Scene): Layer[] {
  const layers = placeLayers(scene);
  // Under a fight the place goes on, further away.
  return scene.fight ? [...layers.map((layer) => ({ ...layer, level: Math.round(layer.level * 50) / 100 })), { kind: "drums", level: 0.8 }] : layers;
}

function placeLayers({ weather, location, time }: Scene): Layer[] {
  const sky = weather.toLowerCase();
  if (!sky && !location) return [];
  if (underWater(location)) return [{ kind: "waves", level: 0.35 }]; // the swell, far overhead
  if (UNDERGROUND.test(location)) return [{ kind: "drips", level: 0.6 }];
  const inside = INDOORS.test(location);
  const layers: Layer[] = [];
  if (/rain|storm|drizzle/.test(sky)) layers.push({ kind: "rain", level: inside ? 0.35 : /heavy|storm/.test(sky) ? 1 : 0.7 });
  if (/storm|thunder/.test(sky) && !inside) layers.push({ kind: "thunder", level: 1 });
  if (!inside && /wind|gale|blizzard|sandstorm/.test(sky)) layers.push({ kind: "wind", level: /cold|biting|gale|strong|blizzard|sandstorm/.test(sky) ? 1 : 0.6 });
  if (!inside && /breeze/.test(sky)) layers.push({ kind: "wind", level: 0.4 });
  const dark = /night|evening|dusk/.test(time);
  const wild = !/snow|blizzard|killing cold|freezing|scorching|sandstorm|heavy rain|thunder/.test(sky);
  if (!inside && SEA.test(location)) layers.push({ kind: "waves", level: 0.8 });
  if (!inside && MARSH.test(location) && dark && wild) layers.push({ kind: "frogs", level: 0.6 });
  if (!inside && dark && !layers.length) layers.push({ kind: "crickets", level: 0.6 });
  if (!inside && !dark && wild && WOODS.test(location)) layers.push({ kind: "birds", level: 0.5 });
  if (BUSY.test(location) && time !== "night" && time !== "dawn") layers.push({ kind: "crowd", level: inside ? 0.6 : 0.4 });
  if (FORGE.test(location) && !dark) layers.push({ kind: "hammer", level: 0.4 });
  if (HOLY.test(location)) layers.push({ kind: "bells", level: 0.4 });
  if (HEARTH.test(location) || FORGE.test(location)) layers.push({ kind: "fire", level: inside ? 0.7 : 0.5 });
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
    const later = (ms: number, what: () => void) => { window.setTimeout(() => { if (this.context === context) what(); }, ms); };
    /** Noise through a band, swelling and falling: the sea, or many voices at once. */
    const swelling = (frequency: number, width: number, level: number, rate: number, depth: number) => {
      const source = this.noiseSource();
      const filter = context.createBiquadFilter();
      filter.type = "bandpass";
      filter.frequency.value = frequency;
      filter.Q.value = width;
      const body = context.createGain();
      body.gain.value = level;
      const lfo = context.createOscillator();
      lfo.frequency.value = rate;
      const swell = context.createGain();
      swell.gain.value = depth;
      lfo.connect(swell).connect(body.gain);
      source.connect(filter).connect(body).connect(gain);
      lfo.start();
      source.start();
      sources.push(lfo, source);
    };
    const chirp = (from: number, to: number, peak: number, length: number) => {
      const oscillator = context.createOscillator();
      const envelope = context.createGain();
      const now = context.currentTime;
      oscillator.frequency.setValueAtTime(from, now);
      oscillator.frequency.exponentialRampToValueAtTime(to, now + length);
      envelope.gain.setValueAtTime(0, now);
      envelope.gain.linearRampToValueAtTime(peak, now + length * 0.2);
      envelope.gain.exponentialRampToValueAtTime(0.0001, now + length);
      oscillator.connect(envelope).connect(gain);
      oscillator.start(now);
      oscillator.stop(now + length + 0.05);
    };
    if (kind === "waves") {
      swelling(420, 0.4, 0.5, 0.11, 0.4);
      swelling(1600, 0.5, 0.12, 0.083, 0.11);
    } else if (kind === "crowd") {
      swelling(480, 1.6, 0.9, 0.37, 0.28);
      swelling(820, 2.2, 0.55, 0.53, 0.25);
      every(420, () => { if (Math.random() < 0.7) burst("bandpass", 350 + Math.random() * 900, 0.6 + Math.random() * 0.6, 0.05, 0.12 + Math.random() * 0.2); });
      every(3000, () => { if (Math.random() < 0.3) tone(2100 + Math.random() * 900, 0.08, 0.25); }); // glass on glass
    } else if (kind === "birds") {
      every(1300, () => {
        if (Math.random() > 0.55) return;
        const pitch = 2300 + Math.random() * 1800;
        const notes = 2 + Math.floor(Math.random() * 4);
        for (let note = 0; note < notes; note += 1) later(note * (90 + Math.random() * 50), () => chirp(pitch, pitch * (0.8 + Math.random() * 0.5), 0.32, 0.08));
      });
    } else if (kind === "frogs") {
      every(1500, () => {
        if (Math.random() > 0.75) return;
        const pitch = 180 + Math.random() * 260;
        for (let croak = 0; croak < 2 + Math.floor(Math.random() * 3); croak += 1) later(croak * 190, () => chirp(pitch * 1.3, pitch, 0.4, 0.13));
      });
    } else if (kind === "hammer") {
      every(1150, () => {
        if (Math.random() < 0.25) return;
        for (const [ring, loud] of [[1560, 0.3], [2730, 0.16], [4210, 0.08]] as const) tone(ring, loud, 0.5);
      });
    } else if (kind === "bells") {
      every(6500, () => {
        if (Math.random() < 0.45) return;
        for (const [ring, loud, length] of [[330, 0.45, 4], [660, 0.24, 3], [792, 0.18, 2.4], [1320, 0.08, 1.4]] as const) tone(ring, loud, length);
      });
    } else if (kind === "drums") {
      let beat = 0;
      every(320, () => {
        const loud = [1, 0, 0.45, 0, 0.8, 0, 0.45, 0.45][beat % 8]!;
        beat += 1;
        if (!loud) return;
        chirp(95, 46, loud, 0.32);
        burst("lowpass", 160, loud * 0.5, 0.004, 0.12);
      });
    } else if (kind === "rain" || kind === "wind") {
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
        if (Math.random() < 0.8) for (let pulse = 0; pulse < 3; pulse += 1) window.setTimeout(() => tone(4300 + Math.random() * 300, 0.2, 0.04), pulse * 70);
      });
    } else if (kind === "drips") {
      every(400, () => { if (Math.random() < 0.3) tone(700 + Math.random() * 900, 0.35, 0.18); });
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
