// Map of NYC neighborhoods colored by match score (promised on proposal slide 6).
// Build with react-map-gl/maplibre: <Map> + <Source type="geojson" data={features}> +
// a "fill" <Layer> whose color comes from each neighborhood's match_score in `ranking`.
// Data: getMapFeatures() once on load; join to ranking by feature.properties.id.
// Base map: CARTO Positron, no API key:
//   https://basemaps.cartocdn.com/gl/positron-gl-style/style.json
// Credit shown by CreditsFooter (© OpenStreetMap contributors, © CARTO).
import { useEffect, useMemo, useState } from "react";
import { setWorkerUrl } from "maplibre-gl";
import mapWorkerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?url";
import Map, { Layer, NavigationControl, Source } from "react-map-gl/maplibre";
import "maplibre-gl/dist/maplibre-gl.css";
import { getMapFeatures } from "../api.js";

// Vite gives the worker a hashed asset name; point MapLibre to that bundled URL.
setWorkerUrl(mapWorkerUrl);

const FILL_ID = "neighbourhood-fills";
const fillLayer = {
  id: FILL_ID,
  type: "fill",
  paint: {
    "fill-color": [
      "case", ["<", ["get", "match_score"], 0], "#d9d9d5",
      ["interpolate", ["linear"], ["get", "match_score"],
        0, "#edf3e9", 50, "#91c8b6", 100, "#176c65"],
    ],
    "fill-opacity": ["case", ["boolean", ["get", "selected"], false], 0.9, 0.65],
    "fill-outline-color": "#506b6b",
  },
};

export default function NeighbourhoodMap({ ranking, selectedId, onSelect }) {
  const [shapes, setShapes] = useState(null);
  const [error, setError] = useState("");
  useEffect(() => {
    let active = true;
    getMapFeatures()
      .then((data) => { if (active) setShapes(data); })
      .catch((err) => { if (active) setError(err.message); });
    return () => { active = false; };
  }, []);

  const features = useMemo(() => {
    if (!shapes) return { type: "FeatureCollection", features: [] };
    const scores = new globalThis.Map(ranking.map((row) => [row._id, row.match_score]));
    return {
      type: "FeatureCollection",
      features: shapes.features.map((feature) => ({
        ...feature,
        properties: {
          ...feature.properties,
          match_score: scores.get(feature.properties.id) ?? -1,
          selected: feature.properties.id === selectedId,
        },
      })),
    };
  }, [shapes, ranking, selectedId]);

  return (
    <section className="panel">
      <h2>Neighborhood map</h2>
      {error && <p role="alert">Map data unavailable: {error}</p>}
      {!shapes && !error && <p className="muted">Loading map…</p>}
      <div className="map-container">
        <Map
          initialViewState={{ longitude: -73.94, latitude: 40.72, zoom: 9.5 }}
          mapStyle="https://basemaps.cartocdn.com/gl/positron-gl-style/style.json"
          interactiveLayerIds={[FILL_ID]}
          onClick={(event) => {
            const id = event.features?.[0]?.properties?.id;
            if (id) onSelect(id);
          }}
        >
          <NavigationControl position="top-right" />
          <Source id="neighbourhoods" type="geojson" data={features}>
            <Layer {...fillLayer} />
          </Source>
        </Map>
      </div>
      <p className="muted">Green: higher match · Gray: no eligible score for these filters</p>
    </section>
  );
}
