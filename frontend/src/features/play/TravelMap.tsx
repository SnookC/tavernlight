import { Map as MapIcon } from "lucide-react";
import { useMemo } from "react";
import { layoutMap } from "../../lib/mapLayout";
import type { TravelMapData } from "../../types";
import { PanelTitle } from "../../components/PanelTitle";

const WIDTH = 400;
const HEIGHT = 260;

// Names near an edge line up inward so they are never cut off.
const anchor = (x: number) => (x < WIDTH / 3 ? "start" : x > (WIDTH * 2) / 3 ? "end" : "middle");
const labelX = (x: number) => (x < WIDTH / 3 ? x - 10 : x > (WIDTH * 2) / 3 ? x + 10 : x);

/** The places you've been and the roads between them, with you marked in gold. */
export function TravelMap({ map, onTravel }: { map: TravelMapData | undefined; onTravel?: (move: string) => void }) {
  const places = map?.places ?? [];
  const routes = map?.routes ?? [];
  const points = useMemo(() => layoutMap(places.length, routes, WIDTH, HEIGHT), [places.length, routes]);
  if (places.length < 2) return null; // one place is not a map yet
  const here = places.find((place) => place.current);
  const label = `Map of places you've visited.${here ? ` You are at ${here.name}.` : ""}`;
  return (
    <section className="rail-panel">
      <PanelTitle id="map" icon={<MapIcon size={16} aria-hidden="true" />}>Map</PanelTitle>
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
              <text x={labelX(point.x)} y={point.y + 22} textAnchor={anchor(point.x)}>{place.name}</text>
            </g>
          );
        })}
      </svg>
      {onTravel && <div className="map-travel">
        <span>Head to</span>
        {places.filter((place) => !place.current).map((place) => (
          <button key={place.name} type="button" className="chip-button" onClick={() => onTravel(`I head to ${place.name}.`)}>{place.name}</button>
        ))}
      </div>}
    </section>
  );
}
