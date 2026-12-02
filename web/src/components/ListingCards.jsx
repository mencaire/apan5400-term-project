// FR3 · Listings in the selected neighbourhood that fit the filters, cheapest first
// Props: neighbourhoodId, filters (room_type, max_price), onSelect(listingId).
// Data: searchListings({neighbourhood, room_type, max_price, limit: 12}); the API sorts by price.
import { useEffect, useState } from "react";
import { searchListings } from "../api.js";

export default function ListingCards({ neighbourhoodId, filters, onSelect }) {
  const [listings, setListings] = useState([]);
  const [status, setStatus] = useState("idle");
  const [error, setError] = useState("");

  const roomType = filters?.room_type;
  const maxPrice = filters?.max_price;

  useEffect(() => {
    if (!neighbourhoodId) {
      setListings([]);
      setStatus("idle");
      return;
    }
    let cancelled = false;
    setStatus("loading");
    searchListings({ neighbourhood: neighbourhoodId, room_type: roomType, max_price: maxPrice, limit: 12 })
      .then((rows) => {
        if (cancelled) return;
        setListings(rows ?? []);
        setStatus("done");
      })
      .catch((err) => { if (!cancelled) { setError(err.message); setStatus("error"); } });
    return () => {
      cancelled = true;
    };
  }, [neighbourhoodId, roomType, maxPrice]);

  let body;
  if (!neighbourhoodId) body = <p className="muted">Select a neighborhood.</p>;
  else if (status === "loading") body = <p className="muted">Loading…</p>;
  else if (status === "error") body = <p className="app-error" role="alert">Listings unavailable: {error}</p>;
  else if (listings.length === 0) body = <p className="muted">No listings fit these filters.</p>;
  else
    body = (
      <div className="listing-grid">
        {listings.map((l) => (
          <button key={l._id} type="button" className="listing-card" onClick={() => onSelect?.(l._id)}>
            <strong>{l.name || "Untitled listing"}</strong>
            <span className="listing-price">
              {l.price != null ? `$${Math.round(l.price)}` : "—"}
              <small> / night</small>
            </span>
            <small>
              {l.room_type}
              {l.minimum_nights ? ` · min ${l.minimum_nights} nights` : ""}
            </small>
          </button>
        ))}
      </div>
    );

  return (
    <section className="panel">
      <h2>Listings that fit</h2>
      {body}
    </section>
  );
}
