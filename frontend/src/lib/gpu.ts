export type GpuNote = { short: string; detail: string };

/** Ollama reports how much of each loaded model sits on the graphics card. Anything less than
 *  all of it means the Game Master answers many times slower than it could. */
export function gpuNote(share: Record<string, number> | undefined): GpuNote | null {
  const entries = Object.entries(share ?? {});
  if (!entries.length) return null;
  const [name, percent] = entries.reduce((low, next) => (next[1] < low[1] ? next : low));
  if (percent >= 100) return null;
  if (percent <= 0) {
    return {
      short: "Running on processor (slow)",
      detail: `${name} is running on your processor, not your graphics card, so replies are much slower. On newer AMD cards, turn on Ollama's Vulkan option, or pick a smaller model.`,
    };
  }
  return {
    short: "Model partly on processor",
    detail: `Only ${percent}% of ${name} fits on your graphics card; the rest runs on the processor, which slows replies. A smaller model would fit fully.`,
  };
}
