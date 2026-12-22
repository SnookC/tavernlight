import { describe, expect, test } from "vitest";
import { layoutMap } from "./mapLayout";

const W = 400;
const H = 260;
const PAD = 30;
const distance = (a?: { x: number; y: number }, b?: { x: number; y: number }) => (a && b ? Math.hypot(a.x - b.x, a.y - b.y) : NaN);

describe("layoutMap", () => {
  test("a single place sits in the middle", () => {
    expect(layoutMap(1, [], W, H)).toEqual([{ x: W / 2, y: H / 2 }]);
  });

  test("every place stays inside the frame", () => {
    const points = layoutMap(12, [[0, 1], [1, 2], [2, 3], [3, 4], [4, 5], [5, 6], [6, 7], [2, 8], [8, 9], [9, 10], [10, 11]], W, H);
    expect(points).toHaveLength(12);
    for (const point of points) {
      expect(point.x).toBeGreaterThanOrEqual(PAD);
      expect(point.x).toBeLessThanOrEqual(W - PAD);
      expect(point.y).toBeGreaterThanOrEqual(PAD);
      expect(point.y).toBeLessThanOrEqual(H - PAD);
    }
  });

  test("the same journey always draws the same map", () => {
    const routes: [number, number][] = [[0, 1], [1, 2], [0, 3]];
    expect(layoutMap(4, routes, W, H)).toEqual(layoutMap(4, routes, W, H));
  });

  test("places on a road are drawn closer than places far along the trail, and never on top of each other", () => {
    const points = layoutMap(5, [[0, 1], [1, 2], [2, 3], [3, 4]], W, H);
    expect(distance(points[0], points[1])).toBeLessThan(distance(points[0], points[4]));
    for (let a = 0; a < points.length; a++) {
      for (let b = a + 1; b < points.length; b++) expect(distance(points[a], points[b])).toBeGreaterThan(40);
    }
  });
});
