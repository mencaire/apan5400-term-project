// FR1. Ranked neighborhoods: name, borough, match score, median price, complaints/km².
// Props: rows (rankNeighbourhoods result), selectedId, onSelect(id).
// Clicking a row selects that neighborhood (highlights it on the map too).
const money = (value) => value == null ? "—" : `$${Math.round(value)}`;
const number = (value) => value == null ? "—" : Math.round(value).toLocaleString();

export default function RankTable({ rows, selectedId, onSelect }) {
  return (
    <section className="panel rank-panel">
      <h2>Best matches</h2>
      <p className="muted">Scores compare neighborhoods within the selected room type.</p>
      {rows.length === 0 ? (
        <p className="muted">No neighborhoods match this budget and room type.</p>
      ) : (
        <div className="table-scroll">
          <table className="rank-table">
            <thead><tr>
              <th>Neighborhood</th><th>Match</th><th>Median / night</th><th>311 / km²</th>
            </tr></thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row._id} className={selectedId === row._id ? "selected" : ""}>
                  <td><button type="button" onClick={() => onSelect(row._id)}>
                    {row.name}<small>{row.borough}</small>
                  </button></td>
                  <td><strong>{number(row.match_score)}</strong> / 100</td>
                  <td>{money(row.median_price)}</td>
                  <td>{number(row.complaints_per_km2)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
