// FR2 · Monthly 311 complaints for the selected neighbourhood, stacked by category (recharts).
// Props: neighbourhoodId (null = nothing selected).
// getComplaints(id) -> [{month: "YYYY-MM", noise, sanitation, heat_hot_water, rodents_pests,
// other}, ...], oldest month first (the API formats and orders the months).
import { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { getComplaints } from "../api.js";

const CATEGORIES = [
  { key: "noise", label: "Noise", color: "#176c65" },
  { key: "sanitation", label: "Sanitation", color: "#6fae9f" },
  { key: "heat_hot_water", label: "Heat / hot water", color: "#d08c3c" },
  { key: "rodents_pests", label: "Rodents / pests", color: "#a85d5d" },
  { key: "other", label: "Other", color: "#b8b8b8" },
];

const total = (row) => CATEGORIES.reduce((sum, c) => sum + (Number(row[c.key]) || 0), 0);

export default function ComplaintChart({ neighbourhoodId }) {
  const [rows, setRows] = useState([]);
  const [status, setStatus] = useState("idle"); // idle | loading | error | done
  const [error, setError] = useState("");

  useEffect(() => {
    if (!neighbourhoodId) {
      setRows([]);
      setStatus("idle");
      return;
    }
    let active = true;
    setStatus("loading");
    getComplaints(neighbourhoodId)
      .then((data) => {
        if (!active) return;
        setRows(data ?? []);
        setStatus("done");
      })
      .catch((err) => {
        if (!active) return;
        setError(err.message);
        setStatus("error");
      });
    return () => {
      active = false;
    };
  }, [neighbourhoodId]);

  let body;
  if (!neighbourhoodId) body = <p className="muted">Select a neighborhood.</p>;
  else if (status === "loading") body = <p className="muted">Loading…</p>;
  else if (status === "error") body = <p className="app-error" role="alert">Complaints unavailable: {error}</p>;
  else if (rows.length === 0) body = <p className="muted">No complaint data for this neighborhood.</p>;
  else {
    const latest = rows[rows.length - 1];
    body = (
      <>
        <p className="muted">
          Latest month ({latest.month}): {total(latest).toLocaleString()} complaints
        </p>
        <ResponsiveContainer width="100%" height={240}>
          <BarChart data={rows} margin={{ top: 8, right: 8, bottom: 0, left: 0 }}>
            <CartesianGrid strokeDasharray="3 3" vertical={false} />
            <XAxis dataKey="month" tick={{ fontSize: 11 }} minTickGap={20} />
            <YAxis tick={{ fontSize: 11 }} width={44} allowDecimals={false} />
            <Tooltip />
            <Legend wrapperStyle={{ fontSize: 12 }} itemSorter={null} />
            {CATEGORIES.map((c) => (
              <Bar key={c.key} dataKey={c.key} name={c.label} stackId="complaints" fill={c.color} />
            ))}
          </BarChart>
        </ResponsiveContainer>
      </>
    );
  }

  return (
    <section className="panel">
      <h2>Complaint trend</h2>
      {body}
    </section>
  );
}
