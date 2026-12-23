/** Milestones needed for each level (matches the server's LEVEL_THRESHOLDS). */
const LEVEL_AT: [number, number][] = [[2, 1], [3, 2], [4, 4], [5, 6], [6, 8], [7, 10], [8, 12], [9, 14], [10, 16]];

export function milestoneLabel(points: number): string {
  const next = LEVEL_AT.find(([, needed]) => points < needed);
  if (!next) return `Top level reached (${points} milestones)`;
  const left = next[1] - points;
  return `${left} ${left === 1 ? "milestone" : "milestones"} to level ${next[0]} (${points} earned)`;
}
