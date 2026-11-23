// The only file that knows the API's URLs. Components call these functions and never
// use fetch directly, so a route change is a one-line fix here.
//
// The contract (parameters, response fields, error shape) is published by FastAPI at
// http://localhost:8000/api/docs and defined in src/nycstay/api/schemas.py.
// Every error comes back as {"error": "..."}; request() turns it into an ApiError.

export class ApiError extends Error {
  constructor(status, message) {
    super(message);
    this.status = status;
  }
}

async function request(path, { params, method = "GET", body } = {}) {
  const query = params
    ? "?" +
      new URLSearchParams(
        Object.entries(params).filter(([, v]) => v !== undefined && v !== null && v !== ""),
      )
    : "";
  const response = await fetch(`/api${path}${query}`, {
    method,
    headers: body ? { "Content-Type": "application/json" } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new ApiError(response.status, data.error ?? response.statusText);
  return data;
}

const enc = encodeURIComponent;

// FR1. filters: {room_type, max_price, w_cost, w_availability, w_reviews, w_livability, limit}
export const rankNeighbourhoods = (filters) => request("/neighbourhoods", { params: filters });
export const getNeighbourhood = (id) => request(`/neighbourhoods/${enc(id)}`);
// FR2. [{month, noise, sanitation, heat_hot_water, rodents_pests, other}, ...]
export const getComplaints = (id) => request(`/neighbourhoods/${enc(id)}/complaints`);
// Map. GeoJSON FeatureCollection; each feature's properties have id and name.
export const getMapFeatures = () => request("/map/neighbourhoods");
// FR3. filters: {neighbourhood, room_type, max_price, max_min_nights, limit}
export const searchListings = (filters) => request("/listings", { params: filters });
// FR4.
export const getListing = (id) => request(`/listings/${enc(id)}`);
// FR5.
export const getCompliance = () => request("/compliance");
// FR7. {answer, tool_calls}
export const ask = (question) => request("/ask", { method: "POST", body: { question } });
// FR8.
export const getPipelineStatus = () => request("/pipeline/status");
export const getHealth = () => request("/health");

export const ROOM_TYPES = ["Entire home/apt", "Private room", "Shared room", "Hotel room"];
export const DEFAULT_FILTERS = {
  room_type: "Entire home/apt",
  max_price: 250,
  w_cost: 3,
  w_availability: 2,
  w_reviews: 2,
  w_livability: 4,
  limit: 20,
};
