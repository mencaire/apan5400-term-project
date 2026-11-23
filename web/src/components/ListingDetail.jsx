// FR4. One listing: price, minimum nights, registration, amenities, 5 newest reviews.
// Props: listingId (null = hidden), onClose(). Data: getListing(id).
import Todo from "./Todo.jsx";

// TODO(Jinglin Zhu, package H): build ListingDetail; replace the <Todo> placeholder.
export default function ListingDetail({ listingId }) {
  if (!listingId) return null;
  return <Todo title="TODO: listing detail (FR4)">{listingId}</Todo>;
}
