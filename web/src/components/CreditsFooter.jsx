// Data and map credits required by the licenses (proposal slide 8).
export default function CreditsFooter() {
  return (
    <footer className="credits">
      Listings: <a href="https://insideairbnb.com/">Inside Airbnb</a> (CC BY 4.0), snapshot
      2026-09-14. Complaints:{" "}
      <a href="https://data.cityofnewyork.us/Social-Services/311-Service-Requests-from-2010-to-Present/erm2-nwe9">
        NYC Open Data, 311 Service Requests
      </a>
      . Map: © <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>{" "}
      contributors, © <a href="https://carto.com/attributions">CARTO</a>.
    </footer>
  );
}
