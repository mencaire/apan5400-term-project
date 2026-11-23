// Page layout and shared state. Data flow (each arrow is one call in api.js):
//   filters change      -> rankNeighbourhoods(filters)           -> RankTable + NeighbourhoodMap
//   pick a neighborhood -> getComplaints(id), searchListings(...) -> ComplaintChart + ListingCards
//   pick a listing      -> getListing(id)                        -> ListingDetail
//   page load           -> getPipelineStatus(), getMapFeatures()  -> StatusBadge, map shapes
//   ask a question      -> ask(question)                         -> AskPanel
//
// Skeleton: the layout and state are in place; components show what they must do.
// Owners: Pinrui Chen and Jinglin Zhu (work package H, docs/architecture.md §10).
import { useState } from "react";
import { DEFAULT_FILTERS } from "./api.js";
import AskPanel from "./components/AskPanel.jsx";
import ComplaintChart from "./components/ComplaintChart.jsx";
import CreditsFooter from "./components/CreditsFooter.jsx";
import Filters from "./components/Filters.jsx";
import ListingCards from "./components/ListingCards.jsx";
import ListingDetail from "./components/ListingDetail.jsx";
import NeighbourhoodMap from "./components/NeighbourhoodMap.jsx";
import RankTable from "./components/RankTable.jsx";
import StatusBadge from "./components/StatusBadge.jsx";

// TODO(Pinrui Chen, package H): load the data into this state (see the data flow above).
export default function App() {
  const [filters, setFilters] = useState(DEFAULT_FILTERS);
  // TODO: add setRanking and load it in a useEffect with rankNeighbourhoods(filters).
  const [ranking] = useState([]);
  const [selectedId, setSelectedId] = useState(null);
  const [listingId, setListingId] = useState(null);

  return (
    <div className="app">
      <header>
        <strong>NYC Stay Lens</strong> <small>neighborhoods for stays of 30+ nights</small>
        <StatusBadge />
      </header>
      <Filters value={filters} onChange={setFilters} />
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
