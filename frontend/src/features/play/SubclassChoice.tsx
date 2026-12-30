import { useState } from "react";

export interface PathFeature { level: number; name: string; text: string }
export interface PathOption { key: string; name: string; summary: string; features?: PathFeature[]; only_for?: string }
export type PathCatalog = Record<string, PathOption[]>;

/** The name of the path stored on a hero's sheet ("" when none chosen yet). */
export function pathName(catalog: PathCatalog, characterClass: string, resourcesJson: string): string {
  try {
    const key = (JSON.parse(resourcesJson || "{}") as { subclass?: string }).subclass;
    return catalog[characterClass]?.find((option) => option.key === key)?.name ?? "";
  } catch {
    return "";
  }
}

/** At level 3 the player picks a path for their hero. The one ticked opens up to show all it gives. */
export function SubclassChoice({ name, options, onChoose, legend, action = "Follow this path" }: {
  name: string;
  options: PathOption[];
  onChoose: (key: string) => Promise<void>;
  legend?: string;
  action?: string;
}) {
  const [picked, setPicked] = useState("");
  const [busy, setBusy] = useState(false);
  return (
    <fieldset className="path-choice">
      <legend>{legend ?? `Choose ${name}'s path`}</legend>
      {options.map((option) => (
        <label key={option.key}>
          <input type="radio" name={`${action}-${name}`} value={option.key} checked={picked === option.key}
            onChange={() => setPicked(option.key)} />
          <span><strong>{option.name}</strong> <small>{option.summary}</small></span>
        </label>
      ))}
      {(options.find((option) => option.key === picked)?.features?.length ?? 0) > 0 && (
        <ul className="path-features" aria-label="What this path gives">
          {options.find((option) => option.key === picked)!.features!.map((feature) => (
            <li key={feature.name}><strong>Level {feature.level}: {feature.name}</strong> <small>{feature.text}</small></li>
          ))}
        </ul>
      )}
      <button type="button" className="secondary" disabled={!picked || busy}
        onClick={async () => { setBusy(true); try { await onChoose(picked); } finally { setBusy(false); } }}>
        {action}
      </button>
    </fieldset>
  );
}
