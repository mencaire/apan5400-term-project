// Map of NYC neighborhoods colored by match score (promised on proposal slide 6).
// Build with react-map-gl/maplibre: <Map> + <Source type="geojson" data={features}> +
// a "fill" <Layer> whose color comes from each neighborhood's match_score in `ranking`.
// Data: getMapFeatures() once on load; join to ranking by feature.properties.id.
// Base map: CARTO Positron, no API key:
//   https://basemaps.cartocdn.com/gl/positron-gl-style/style.json
// Credit shown by CreditsFooter (© OpenStreetMap contributors, © CARTO).
import Todo from "./Todo.jsx";

// TODO(Pinrui Chen, package H): build NeighbourhoodMap; replace the <Todo> placeholder.
export default function NeighbourhoodMap() {
  return <Todo title="TODO: map of ranked neighborhoods">react-map-gl/maplibre</Todo>;
}
