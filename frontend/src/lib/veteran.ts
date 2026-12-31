function sheet(resourcesJson: string): Record<string, unknown> {
  try {
    const parsed: unknown = JSON.parse(resourcesJson || "{}");
    return parsed && typeof parsed === "object" ? (parsed as Record<string, unknown>) : {};
  } catch {
    return {};
  }
}

/** The campaign a hero in the library comes from, or "": they keep their level, gear and gold. */
export function veteranOf(resourcesJson: string): string {
  return String((sheet(resourcesJson).veteran as { of?: string } | undefined)?.of ?? "");
}

/** Whether somebody in the party works for a wage. */
export const isHired = (resourcesJson: string): boolean => Boolean(sheet(resourcesJson).hired);
