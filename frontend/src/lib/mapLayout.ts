export type Point = { x: number; y: number };

const PAD = 30;

/**
 * Lays places out so roads pull them together and every place pushes the others away.
 * Deterministic: the same journey always gives the same map.
 */
export function layoutMap(count: number, routes: readonly (readonly [number, number])[], width: number, height: number): Point[] {
  if (count === 0) return [];
  if (count === 1) return [{ x: width / 2, y: height / 2 }];
  const ideal = Math.sqrt((width * height) / count);
  const points = Array.from({ length: count }, (_, index) => {
    const angle = index * 2.399963; // golden angle spiral, in visit order
    const radius = ideal * 0.6 * Math.sqrt(index + 1);
    return { x: Math.cos(angle) * radius, y: Math.sin(angle) * radius };
  });
  let temperature = ideal;
  for (let step = 0; step < 300; step++) {
    const moves = points.map(() => ({ x: 0, y: 0 }));
    const shove = (a: number, b: number, force: (length: number) => number) => {
      const p = points[a]!, q = points[b]!, mp = moves[a]!, mq = moves[b]!;
      const dx = p.x - q.x;
      const dy = p.y - q.y;
      const length = Math.max(Math.hypot(dx, dy), 0.01);
      const amount = force(length);
      mp.x += (dx / length) * amount;
      mp.y += (dy / length) * amount;
      mq.x -= (dx / length) * amount;
      mq.y -= (dy / length) * amount;
    };
    for (let a = 0; a < count; a++) {
      for (let b = a + 1; b < count; b++) shove(a, b, (length) => (ideal * ideal) / length);
    }
    for (const [a, b] of routes) {
      if (a < count && b < count) shove(a, b, (length) => -(length * length) / ideal);
    }
    points.forEach((point, index) => {
      const move = moves[index]!;
      const length = Math.max(Math.hypot(move.x, move.y), 0.01);
      const limited = Math.min(length, temperature);
      point.x += (move.x / length) * limited;
      point.y += (move.y / length) * limited;
    });
    temperature = Math.max(temperature * 0.97, 0.5);
  }
  const xs = points.map((point) => point.x);
  const ys = points.map((point) => point.y);
  const fit = (value: number, low: number, high: number, size: number) =>
    high - low < 1e-6 ? size / 2 : PAD + ((value - low) / (high - low)) * (size - 2 * PAD);
  const [minX, maxX, minY, maxY] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
  return points.map((point) => ({
    x: Math.round(fit(point.x, minX, maxX, width) * 10) / 10,
    y: Math.round(fit(point.y, minY, maxY, height) * 10) / 10
  }));
}
