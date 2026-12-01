// Budget, room type and the four weights (0-5) that drive the ranking (FR1).
// Props: value (the filters object, see DEFAULT_FILTERS in api.js), onChange(newFilters).
// Debounce slider changes (~300 ms) so dragging doesn't send a request per pixel.
import { useEffect, useState } from "react";
import { ROOM_TYPES } from "../api.js";

const WEIGHTS = [
  ["w_cost", "Low cost"],
  ["w_availability", "Availability"],
  ["w_reviews", "Reviews"],
  ["w_livability", "Quiet streets"],
];

export default function Filters({ value, onChange }) {
  const [draft, setDraft] = useState(value);
  useEffect(() => setDraft(value), [value]);
  useEffect(() => {
    if (JSON.stringify(draft) === JSON.stringify(value)) return;
    const timer = setTimeout(() => onChange(draft), 300);
    return () => clearTimeout(timer);
  }, [draft, value, onChange]);

  return (
    <section className="filters" aria-label="Ranking filters">
      <label>
        Room type
        <select value={draft.room_type}
          onChange={(event) => setDraft({ ...draft, room_type: event.target.value })}>
          {ROOM_TYPES.map((type) => <option key={type}>{type}</option>)}
        </select>
      </label>
      <label>
        Maximum nightly price ($)
        <input type="number" min="0" value={draft.max_price}
          onChange={(event) => setDraft({
            ...draft, max_price: Math.max(0, Number(event.target.value) || 0),
          })} />
      </label>
      {WEIGHTS.map(([key, label]) => (
        <label key={key}>
          <span>{label}: <strong>{draft[key]}</strong></span>
          <input type="range" min="0" max="5" value={draft[key]}
            onChange={(event) => setDraft({ ...draft, [key]: Number(event.target.value) })} />
        </label>
      ))}
    </section>
  );
}
