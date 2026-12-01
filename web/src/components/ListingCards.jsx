// FR3 · Listings in the selected neighbourhood that fit the filters, cheapest first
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
        const sorted = [...(rows || [])].sort((a, b) => (a.price ?? Infinity) - (b.price ?? Infinity));
        setListings(sorted);
        setStatus("done");
      })
      .catch((err) => { if (!cancelled) { setError(err.message); setStatus("error"); } });
    return () => {
      cancelled = true;
    };
  }, [neighbourhoodId, roomType, maxPrice]);

  let body;
  if (!neighbourhoodId) body = <p>Select a neighborhood.</p>;
  else if (status === "loading") body = <p>Loading…</p>;
  else if (status === "error") body = <p role="alert">Listings unavailable: {error}</p>;
  else if (listings.length === 0) body = <p>No listings fit these filters.</p>;
  else
    body = (
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(180px, 1fr))", gap: 10 }}>
        {listings.map((l) => (
          <button
            key={l._id}
            type="button"
            onClick={() => onSelect?.(l._id)}
            style={{
              textAlign: "left", padding: 12, border: "1px solid #e2e2e2", borderRadius: 8,
              background: "#fff", cursor: "pointer", font: "inherit",
            }}
          >
            <div style={{ fontWeight: 600, marginBottom: 4 }}>{l.name || "Untitled listing"}</div>
            <div style={{ fontSize: 20, color: "#2f7d6d" }}>
              {l.price != null ? `$${Math.round(l.price)}` : "—"}
              <span style={{ fontSize: 12, color: "#666" }}> / night</span>
            </div>
            <div style={{ fontSize: 12, color: "#666", marginTop: 4 }}>
              {l.room_type}
              {l.minimum_nights ? ` · min ${l.minimum_nights} nights` : ""}
            </div>
          </button>
        ))}
      </div>
    );

  return (
    <section className="card">
      <h2>Listings that fit</h2>
      {body}
    </section>
  );
}
