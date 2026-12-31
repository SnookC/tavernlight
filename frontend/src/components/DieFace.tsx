const PIPS: Record<number, [number, number][]> = {
  1: [[2, 2]], 2: [[1, 1], [3, 3]], 3: [[1, 1], [2, 2], [3, 3]], 4: [[1, 1], [1, 3], [3, 1], [3, 3]],
  5: [[1, 1], [1, 3], [2, 2], [3, 1], [3, 3]], 6: [[1, 1], [1, 2], [1, 3], [3, 1], [3, 2], [3, 3]]
};

/** One six-sided die, lying on the table. Without a face it's under the cup. */
export function DieFace({ face, fresh = false }: { face: number | null; fresh?: boolean }) {
  return (
    <svg className="die-face" data-hidden={face === null || undefined} data-fresh={fresh || undefined} viewBox="0 0 40 40" width="40" height="40" aria-hidden="true">
      <rect x="2" y="2" width="36" height="36" rx="8" />
      {face === null ? <text x="20" y="27" textAnchor="middle">?</text>
        : (PIPS[face] ?? []).map(([x, y]) => <circle key={`${x}${y}`} cx={x * 10} cy={y * 10} r="3.6" />)}
    </svg>
  );
}
