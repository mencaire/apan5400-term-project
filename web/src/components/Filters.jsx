// Budget, room type and the four weights (0-5) that drive the ranking (FR1).
// Props: value (the filters object, see DEFAULT_FILTERS in api.js), onChange(newFilters).
// Debounce slider changes (~300 ms) so dragging doesn't send a request per pixel.
import { ROOM_TYPES } from "../api.js";
import Todo from "./Todo.jsx";

// TODO(Pinrui Chen, package H): build Filters; replace the <Todo> placeholder.
export default function Filters({ value }) {
  return (
    <Todo title="TODO: filters">
      max price (now ${value.max_price}), room type ({ROOM_TYPES.join(", ")}), and sliders for
      quiet, low cost, reviews, availability
    </Todo>
  );
}
