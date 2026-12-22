import { useEffect, useState } from "react";
import { getJson } from "./api";

export type ActionHelp = Record<string, { label: string; summary: string }>;

let cached: Promise<ActionHelp> | null = null;

/** Plain-words help for every action and spell, fetched once per app session. */
export function useActionHelp(): ActionHelp {
  const [help, setHelp] = useState<ActionHelp>({});
  useEffect(() => {
    let live = true;
    cached ??= getJson<ActionHelp>("/actions").catch(() => {
      cached = null; // try again next time
      return {};
    });
    void cached.then((value) => { if (live) setHelp(value); });
    return () => { live = false; };
  }, []);
  return help;
}

export function readActionIds(json: string): string[] {
  try {
    const parsed: unknown = JSON.parse(json);
    const actions = parsed && typeof parsed === "object" ? (parsed as { class_actions?: unknown }).class_actions : null;
    return Array.isArray(actions) ? actions.filter((item): item is string => typeof item === "string") : [];
  } catch {
    return [];
  }
}
