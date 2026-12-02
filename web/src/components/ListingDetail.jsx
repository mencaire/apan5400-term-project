// FR4 · One listing: price, minimum nights, registration, amenities, 5 newest reviews
// Props: listingId (null = hidden), onClose(). Data: getListing(id).
import { useEffect, useRef, useState } from "react";
import { getListing } from "../api.js";

// Local Law 18. is_registered (set in the pipeline: license starts with OSE-STRREG) decides;
// the license text is only shown as detail. "Exempt" is common for 30+ night stays, which
// the law does not cover, so it gets its own label instead of "Not registered".
function registrationLabel(listing) {
  if (listing.is_registered) return `Registered (${listing.license})`;
  if (listing.license?.trim() === "Exempt") return "Exempt (host says no registration needed)";
  return "Not registered";
}

// Inside Airbnb review text contains <br/> tags; show them as line breaks, never as HTML.
const reviewText = (comments) => (comments ?? "").replace(/<br\s*\/?>/gi, "\n").trim();

export default function ListingDetail({ listingId, onClose }) {
  const [listing, setListing] = useState(null);
  const [error, setError] = useState("");
  const closeButton = useRef(null);

  useEffect(() => {
    if (!listingId) return;
    let cancelled = false;
    setError("");
    getListing(listingId)
      .then((data) => { if (!cancelled) setListing(data); })
      .catch((err) => { if (!cancelled) setError(err.message); });
    return () => {
      cancelled = true;
    };
  }, [listingId]);

  useEffect(() => {
    if (!listingId) return;
    closeButton.current?.focus();
    const onKey = (e) => e.key === "Escape" && onClose?.();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [listingId, onClose]);

  if (!listingId) return null;

  // The listing in state may be the previous one until the new request returns.
  const current = listing?._id === listingId ? listing : null;

  let body;
  if (error) body = <p role="alert">Could not load this listing: {error}</p>;
  else if (!current) body = <p>Loading…</p>;
  else {
    const rating = current.review_scores_rating != null
      ? `${current.review_scores_rating} ★ · ${current.number_of_reviews ?? 0} reviews`
      : `${current.number_of_reviews ?? 0} reviews`;
    // recent_reviews arrive as the 5 newest, newest first (pipeline).
    const reviews = current.recent_reviews ?? [];
    body = (
      <>
        <h2 id="listing-detail-title">{current.name || "Untitled listing"}</h2>
        <dl className="listing-facts">
          <dt>Price</dt>
          <dd>{current.price != null ? `$${Math.round(current.price)} / night` : "—"}</dd>
          <dt>Minimum nights</dt>
          <dd>{current.minimum_nights || "—"}</dd>
          <dt>Registration</dt>
          <dd>{registrationLabel(current)}</dd>
          <dt>Reviews</dt>
          <dd>{rating}</dd>
        </dl>

        <h3>Amenities</h3>
        {current.amenities?.length ? (
          <ul className="listing-amenities">
            {current.amenities.map((a) => <li key={a}>{a}</li>)}
          </ul>
        ) : (
          <p>None listed.</p>
        )}

        <h3>Recent reviews</h3>
        {reviews.length ? (
          reviews.map((r, i) => (
            <blockquote key={i} className="listing-review">
              <div className="muted">{String(r.date ?? "").slice(0, 10)}</div>
              <div className="listing-review-text">{reviewText(r.comments)}</div>
            </blockquote>
          ))
        ) : (
          <p>No reviews yet.</p>
        )}
      </>
    );
  }

  return (
    <div className="listing-backdrop" onClick={onClose}>
      <div
        className="listing-dialog"
        onClick={(e) => e.stopPropagation()}
        role="dialog"
        aria-modal="true"
        aria-labelledby={current ? "listing-detail-title" : undefined}
        aria-label={current ? undefined : "Listing detail"}
      >
        <button
          ref={closeButton}
          type="button"
          className="listing-close"
          onClick={onClose}
          aria-label="Close"
        >
          ×
        </button>
        {body}
      </div>
    </div>
  );
}
