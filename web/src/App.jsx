// Page layout and shared state. Data flow (each arrow is one call in api.js):
//   filters change      -> rankNeighbourhoods(filters)           -> RankTable + NeighbourhoodMap
//   pick a neighborhood -> getComplaints(id), searchListings(...) -> ComplaintChart + ListingCards
//   pick a listing      -> getListing(id)                        -> ListingDetail
//   page load           -> getPipelineStatus(), getMapFeatures()  -> StatusBadge, map shapes
//   ask a question      -> ask(question)                         -> AskPanel
//
// Skeleton: the layout and state are in place; components show what they must do.
// Owners: Pinrui Chen and Jinglin Zhu (work package H, docs/architecture.md §10).
import { useEffect, useState } from "react";
import { DEFAULT_FILTERS, rankNeighbourhoods } from "./api.js";
import AskPanel from "./components/AskPanel.jsx";
import ComplaintChart from "./components/ComplaintChart.jsx";
import CreditsFooter from "./components/CreditsFooter.jsx";
import Filters from "./components/Filters.jsx";
import ListingCards from "./components/ListingCards.jsx";
import ListingDetail from "./components/ListingDetail.jsx";
import NeighbourhoodMap from "./components/NeighbourhoodMap.jsx";
import RankTable from "./components/RankTable.jsx";
import StatusBadge from "./components/StatusBadge.jsx";

export default function App() {
  const [filters, setFilters] = useState(DEFAULT_FILTERS);
  const [ranking, setRanking] = useState([]);
  const [rankError, setRankError] = useState("");
  const [loading, setLoading] = useState(true);
  const [selectedId, setSelectedId] = useState(null);
  const [listingId, setListingId] = useState(null);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setRankError("");
    rankNeighbourhoods(filters)
      .then((rows) => {
        if (!active) return;
        setRanking(rows);
        setSelectedId((current) =>
          rows.some((row) => row._id === current) ? current : rows[0]?._id ?? null);
      })
      .catch((err) => { if (active) { setRanking([]); setRankError(err.message); } })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [filters]);

  useEffect(() => setListingId(null), [selectedId]);

  return (
    <div className="app">
      <header>
        <strong>NYC Stay Lens</strong> <small>neighborhoods for stays of 30+ nights</small>
        <StatusBadge />
      </header>
      <Filters value={filters} onChange={setFilters} />
      {rankError && <p className="app-error" role="alert">Ranking unavailable: {rankError}</p>}
      {loading && <p className="app-notice" role="status">Loading neighborhoods…</p>}
      <main>
        <section className="left">
          <RankTable rows={ranking} selectedId={selectedId} onSelect={setSelectedId} />
        </section>
        <section className="right">
          <NeighbourhoodMap ranking={ranking} selectedId={selectedId} onSelect={setSelectedId} />
          <ComplaintChart neighbourhoodId={selectedId} />
          <ListingCards
            neighbourhoodId={selectedId}
            filters={filters}
            onSelect={setListingId}
          />
          <ListingDetail listingId={listingId} onClose={() => setListingId(null)} />
        </section>
      </main>
      <AskPanel />
      <CreditsFooter />
    </div>
  );
}
