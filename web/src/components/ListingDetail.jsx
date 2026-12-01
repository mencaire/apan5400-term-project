// FR4 · One listing: price, minimum nights, registration, amenities, 5 newest reviews
import { useEffect, useState } from "react";
import { getListing } from "../api.js";

export default function ListingDetail({ listingId, onClose }) {
  const [listing, setListing] = useState(null);
  const [status, setStatus] = useState("idle");

  useEffect(() => {
    if (!listingId) {
      setListing(null);
      return;
    }
    let cancelled = false;
    setStatus("loading");
    getListing(listingId)
      .then((data) => {
        if (cancelled) return;
        setListing(data);
        setStatus("done");
      })
      .catch(() => !cancelled && setStatus("error"));
    return () => {
      cancelled = true;
    };
  }, [listingId]);

  useEffect(() => {
    const onKey = (e) => e.key === "Escape" && onClose?.();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  if (!listingId) return null; // null = hidden

  // Local Law 18: is_registered (bool) plus the licence text when the host gave one.
  const registration = listing?.license
    ? `Registered (${listing.license})`
    : listing?.is_registered
      ? "Registered"
      : "Not registered";
  const rating =
    listing?.review_scores_rating != null
      ? `${listing.review_scores_rating} ★ · ${listing.number_of_reviews ?? 0} reviews`
      : `${listing?.number_of_reviews ?? 0} reviews`;
  const reviews = [...(listing?.recent_reviews || [])]
    .sort((a, b) => String(b.date ?? "").localeCompare(String(a.date ?? "")))
    .slice(0, 5);

  return (
    <div
      onClick={onClose}
      style={{
        position: "fixed", inset: 0, background: "rgba(0,0,0,0.35)",
        display: "flex", alignItems: "center", justifyContent: "center", zIndex: 1000,
      }}
    >
      <div
        onClick={(e) => e.stopPropagation()}
        role="dialog"
        aria-modal="true"
        style={{
          background: "#fff", borderRadius: 10, padding: 24, width: "min(640px, 92vw)",
          maxHeight: "85vh", overflowY: "auto", position: "relative",
        }}
      >
        <button
          type="button"
          onClick={onClose}
          aria-label="Close"
          style={{ position: "absolute", top: 12, right: 14, border: "none", background: "none", fontSize: 22, cursor: "pointer" }}
        >
          ×
        </button>

        {status === "loading" && <p>Loading…</p>}
        {status === "error" && <p>Could not load this listing.</p>}

        {status === "done" && listing && (
          <>
            <h2 style={{ marginTop: 0, paddingRight: 24 }}>{listing.name}</h2>
            <dl style={{ display: "grid", gridTemplateColumns: "140px 1fr", rowGap: 6, margin: 0 }}>
              <dt>Price</dt>
              <dd style={{ margin: 0 }}>{listing.price != null ? `$${Math.round(listing.price)} / night` : "—"}</dd>
              <dt>Minimum nights</dt>
              <dd style={{ margin: 0 }}>{listing.minimum_nights || "—"}</dd>
              <dt>Registration</dt>
              <dd style={{ margin: 0 }}>{registration}</dd>
              <dt>Reviews</dt>
              <dd style={{ margin: 0 }}>{rating}</dd>
            </dl>

            <h3>Amenities</h3>
            {listing.amenities?.length ? (
              <ul style={{ columns: 2, paddingLeft: 18, margin: 0 }}>
                {listing.amenities.map((a) => (
                  <li key={a}>{a}</li>
                ))}
              </ul>
            ) : (
              <p>None listed.</p>
            )}

            <h3>Recent reviews</h3>
            {reviews.length ? (
              reviews.map((r, i) => (
                <blockquote key={r._id ?? i} style={{ margin: "0 0 12px", paddingLeft: 12, borderLeft: "3px solid #2f7d6d" }}>
                  <div style={{ fontSize: 12, color: "#666" }}>
                    {[r.date, r.reviewer_name].filter(Boolean).join(" · ")}
                  </div>
                  <div>{r.comments ?? r.text ?? ""}</div>
                </blockquote>
              ))
            ) : (
              <p>No reviews yet.</p>
            )}
          </>
        )}
      </div>
    </div>
  );
}
