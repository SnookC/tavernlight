import { useEffect, useMemo, useRef, useState, type CSSProperties } from "react";
import { healthShare, sceneTheme, skyOver, tokenSpots } from "../../lib/battleScene";
import { conditionName, describeCondition } from "../../lib/conditions";
import { tokenArt } from "../../lib/tokenArt";
import type { Combatant, Encounter } from "../../types";
import { BattleGround } from "./BattleGround";

export type BattleScene = { place: string; time: string; weather: string };
type Float = { key: string; id: number; text: string; good: boolean };

const FLOAT_MS = 1500;

/** The fight as a picture: the place it happens in, and a token for everyone in it. */
export function BattleMap({ encounter, scene, classes, portraits, selectedId, onSelect, label }: {
  encounter: Encounter;
  scene: BattleScene;
  classes: Record<number, string>;
  portraits: Record<number, string>;
  selectedId: number | null;
  onSelect: (combatant: Combatant) => void;
  label: (combatant: Combatant, acting: boolean) => string;
}) {
  const theme = sceneTheme(scene.place);
  const sky = skyOver(theme, scene.time, scene.weather);
  const spots = useMemo(() => tokenSpots(encounter.combatants), [encounter.combatants]);
  const floats = useFloats(encounter);
  return (
    <div className="battle-map" data-theme={theme}>
      <BattleGround theme={theme} place={scene.place} dark={sky.dark} weather={sky.weather} />
      {encounter.combatants.map((combatant) => {
        const spot = spots[combatant.id]!;
        const [icon, tint, size] = tokenArt(combatant.kind ?? undefined,
          combatant.character_id ? classes[combatant.character_id] ?? "Fighter" : undefined);
        const portrait = combatant.character_id ? portraits[combatant.character_id] : undefined;
        const acting = encounter.current_combatant_id === combatant.id;
        const selected = selectedId === combatant.id;
        const down = combatant.defeated || combatant.current_hp <= 0;
        const mine = floats.filter((float) => float.id === combatant.id);
        const mask = `url(/icons/tokens/${icon}.svg)`;
        return (
          <button type="button" key={combatant.id} disabled={combatant.defeated}
            className={["token", combatant.side, `size-${size}`, selected && "selected", acting && "acting", down && "down",
              mine.some((float) => !float.good) && "struck", combatant.conditions.includes("hidden") && "unseen",
              combatant.conditions.includes("prone") && "prone"].filter(Boolean).join(" ")}
            style={{ left: `${spot.x}%`, top: `${spot.y}%`, zIndex: Math.round(spot.y), "--tint": tint,
              "--life": `${healthShare(combatant)}%` } as CSSProperties}
            aria-label={spokenAs(label(combatant, acting), combatant)} aria-pressed={selected} aria-current={acting ? "true" : undefined}
            onClick={() => onSelect(combatant)}>
            <span className="token-disc" aria-hidden="true">
              {portrait ? <img src={portrait} alt="" />
                : <span className="token-art" data-icon={icon} style={{ WebkitMaskImage: mask, maskImage: mask }} />}
            </span>
            <span className="token-name" aria-hidden="true">{combatant.name}</span>{" "}
            {combatant.conditions.length > 0 && !combatant.defeated && (
              <span className="token-marks" aria-hidden="true">
                {combatant.conditions.slice(0, 2).map((condition) => (
                  <i key={condition} title={describeCondition(condition)}>{conditionName(condition)}{" "}</i>
                ))}
                {combatant.conditions.length > 2 && <i data-more={`+${combatant.conditions.length - 2}`} />}
              </span>
            )}
            {mine.map((float) => (
              <span key={float.key} className={`token-float ${float.good ? "good" : "bad"}`} aria-hidden="true">{float.text}</span>
            ))}
          </button>
        );
      })}
    </div>
  );
}

/** The label with the fighter's conditions right after their name, as they show on the token. */
function spokenAs(label: string, combatant: Combatant): string {
  if (!combatant.conditions.length || combatant.defeated) return label;
  return label.replace(combatant.name, `${combatant.name}, ${combatant.conditions.map((condition) => conditionName(condition)).join(", ")}`);
}

/** The numbers that rise off a token when it is hurt or healed. */
function useFloats(encounter: Encounter): Float[] {
  const before = useRef<{ fight: number; hp: Map<number, number> } | null>(null);
  const [floats, setFloats] = useState<Float[]>([]);
  useEffect(() => {
    const hp = new Map(encounter.combatants.map((item) => [item.id, item.current_hp]));
    const last = before.current;
    before.current = { fight: encounter.id, hp };
    if (!last || last.fight !== encounter.id) return;
    const fresh = encounter.combatants.flatMap((item): Float[] => {
      const change = item.current_hp - (last.hp.get(item.id) ?? item.current_hp);
      return change ? [{ key: `${item.id}-${Date.now()}`, id: item.id, good: change > 0, text: change > 0 ? `+${change}` : `−${-change}` }] : [];
    });
    if (!fresh.length) return;
    setFloats((current) => [...current, ...fresh]);
    const done = new Set(fresh.map((float) => float.key));
    window.setTimeout(() => setFloats((current) => current.filter((float) => !done.has(float.key))), FLOAT_MS);
  }, [encounter]);
  return floats;
}
