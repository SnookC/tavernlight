import { useEffect, useRef, useState } from "react";
import { diceNotation, rollHeadline, type RollHeadline } from "../lib/dice";
import type { RollResult } from "../types";

export type DiceBoxLike = { roll: (notation: string) => Promise<unknown>; clearDice: () => void; volume?: number };

const SOUND_KEY = "tavernlight.diceSound";

export function diceSoundOn(): boolean {
  try { return localStorage.getItem(SOUND_KEY) !== "off"; } catch { return true; }
}

export function setDiceSound(on: boolean): void {
  try {
    if (on) localStorage.removeItem(SOUND_KEY);
    else localStorage.setItem(SOUND_KEY, "off");
  } catch { /* storage unavailable */ }
}
type CreateBox = (container: HTMLElement) => Promise<DiceBoxLike>;

/** Gold dice that match Tavernlight's d20 icon. No table surface: the dice roll over the game. */
export const DICE_CONFIG = {
  assetPath: "/dice/",
  sounds: true,
  volume: 60,
  shadows: true,
  theme_customColorset: {
    name: "tavernlight-gold", foreground: "#2b1606", background: ["#ffd98a", "#f0b552", "#d9993b"],
    outline: "#4a2a0c", texture: "none", material: "metal"
  },
  theme_material: "metal",
  light_intensity: 1.4,
  gravity_multiplier: 400,
  baseScale: 110,
  strength: 1.3
};

async function createThreeDiceBox(container: HTMLElement): Promise<DiceBoxLike> {
  const { default: DiceBox } = await import("@3d-dice/dice-box-threejs");
  container.id = container.id || "tavernlight-dice";
  const box = new DiceBox(`#${container.id}`, DICE_CONFIG);
  await box.initialize();
  return box as DiceBoxLike;
}

const BANNER_MS = 3200;
/** Longest a throw may take before the result is shown anyway, so a stuck throw never hides the story. */
const MAX_THROW_MS = 6000;

/**
 * Throws real 3D dice when the player's roll comes back. The server already rolled;
 * the dice are forced to land on its numbers, so the animation can't change a result.
 */
export function DiceTray({ roll, createBox = createThreeDiceBox, onLanded }: {
  roll: RollResult | null; createBox?: CreateBox; onLanded?: (rollId: number) => void;
}) {
  const container = useRef<HTMLDivElement>(null);
  const box = useRef<Promise<DiceBoxLike> | null>(null);
  const seen = useRef<number | null | undefined>(undefined);
  const [headline, setHeadline] = useState<RollHeadline | null>(null);
  const [throwing, setThrowing] = useState(false);

  useEffect(() => {
    const id = roll?.id ?? null;
    if (seen.current === undefined) { seen.current = id; return; } // never re-throw the roll already on screen
    if (!roll || id === seen.current) return;
    seen.current = id;
    let cancelled = false;
    let hideTimer = 0;
    setHeadline(null);
    setThrowing(true);
    void (async () => {
      const notation = diceNotation(roll);
      if (notation && container.current) {
        try {
          box.current ??= createBox(container.current);
          const dice = await box.current;
          dice.volume = diceSoundOn() ? DICE_CONFIG.volume : 0;
          dice.clearDice();
          await Promise.race([
            dice.roll(notation),
            new Promise((resolve) => { window.setTimeout(resolve, MAX_THROW_MS); })
          ]);
        } catch {
          box.current = null; // no 3D (e.g. WebGL off): the banner still tells the result
        }
      }
      if (cancelled) return;
      setThrowing(false);
      setHeadline(rollHeadline(roll));
      onLanded?.(roll.id);
      hideTimer = window.setTimeout(() => {
        setHeadline(null);
        void box.current?.then((dice) => dice.clearDice()).catch(() => undefined);
      }, BANNER_MS);
    })();
    return () => { cancelled = true; window.clearTimeout(hideTimer); };
  }, [roll, createBox]); // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <div className={`dice-tray${throwing || headline ? " active" : ""}`} aria-hidden={!headline}>
      <div ref={container} className="dice-stage" />
      {headline && (
        <div role="status" className={`dice-banner ${headline.tone}`}>
          <strong>{headline.title}</strong>
          <span>{headline.math}</span>
        </div>
      )}
    </div>
  );
}
