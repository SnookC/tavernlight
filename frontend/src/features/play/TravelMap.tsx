import { Map as MapIcon } from "lucide-react";
import { useMemo } from "react";
import { layoutMap } from "../../lib/mapLayout";
import type { TravelMapData } from "../../types";

const WIDTH = 400;
const HEIGHT = 260;

/** The places you've been and the roads between them, with you marked in gold. */
export function TravelMap({ map }: { map: TravelMapData | undefined }) {
  const places = map?.places ?? [];
  const routes = map?.routes ?? [];
  const points = useMemo(() => layoutMap(places.length, routes, WIDTH, HEIGHT), [places.length, routes]);
  if (places.length === 0) return null;
  const here = places.find((place) => place.current);
  const label = `Map of places you've visited.${here ? ` You are at ${here.name}.` : ""}`;
  return (
    <section className="rail-panel">
      <div className="rail-title">
        <MapIcon size={16} aria-hidden="true" />
        <span>Map</span>
      </div>
      <svg className="travel-map" viewBox={`0 0 ${WIDTH} ${HEIGHT}`} role="img" aria-label={label}>
        {routes.map(([a, b]) => {
          const from = points[a];
          const to = points[b];
          return from && to ? <line key={`${a}-${b}`} x1={from.x} y1={from.y} x2={to.x} y2={to.y} /> : null;
        })}
        {places.map((place, index) => {
          const point = points[index] ?? { x: WIDTH / 2, y: HEIGHT / 2 };
          return (
            <g key={place.name} className={place.current ? "map-place current" : "map-place"}>
              <circle cx={point.x} cy={point.y} r={Math.min(5 + place.visits * 1.5, 11)} />
              <text x={point.x} y={point.y + 22} textAnchor="middle">{place.name}</text>
            </g>
          );
        })}
      </svg>
    </section>
  );
}
