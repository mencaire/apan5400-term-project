// FR3. Listings in the selected neighborhood that fit the filters, cheapest first.
// Props: neighbourhoodId, filters (room_type, max_price), onSelect(listingId).
// Data: searchListings({neighbourhood, room_type, max_price, limit: 12}).
import Todo from "./Todo.jsx";

// TODO(Jinglin Zhu, package H): build ListingCards; replace the <Todo> placeholder.
export default function ListingCards({ neighbourhoodId }) {
  return (
    <Todo title="TODO: listings that fit (FR3)">
      {neighbourhoodId ?? "pick a neighborhood"}
    </Todo>
  );
}
