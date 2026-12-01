// FR2 · Monthly 311 complaints for the selected neighbourhood, stacked by category (recharts).
// getComplaints(id) -> [{month, noise, sanitation, heat_hot_water, rodents_pests, other}, ...]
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
  { key: "noise", label: "Noise", color: "#2f7d6d" },
  { key: "sanitation", label: "Sanitation", color: "#6fae9f" },
  { key: "heat_hot_water", label: "Heat / hot water", color: "#d08c3c" },
  { key: "rodents_pests", label: "Rodents / pests", color: "#a85d5d" },
  { key: "other", label: "Other", color: "#b8b8b8" },
];

const monthLabel = (m) => String(m).slice(0, 7); // "2026-08-01" -> "2026-08"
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
        const sorted = [...(data || [])].sort((a, b) => String(a.month).localeCompare(String(b.month)));
        setRows(sorted.map((r) => ({ ...r, month: monthLabel(r.month) })));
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
  if (!neighbourhoodId) body = <p>Select a neighborhood.</p>;
  else if (status === "loading") body = <p>Loading…</p>;
  else if (status === "error") body = <p role="alert">Complaints unavailable: {error}</p>;
  else if (rows.length === 0) body = <p>No complaint data for this neighborhood.</p>;
  else {
    const latest = rows[rows.length - 1];
    body = (
      <>
        <p style={{ marginTop: 0, color: "#666", fontSize: 13 }}>
          Latest month ({latest.month}): {total(latest).toLocaleString()} complaints
        </p>
        <ResponsiveContainer width="100%" height={240}>
          <BarChart data={rows} margin={{ top: 8, right: 8, bottom: 0, left: 0 }}>
            <CartesianGrid strokeDasharray="3 3" vertical={false} />
            <XAxis dataKey="month" tick={{ fontSize: 11 }} minTickGap={20} />
            <YAxis tick={{ fontSize: 11 }} width={44} allowDecimals={false} />
            <Tooltip />
            <Legend wrapperStyle={{ fontSize: 12 }} />
            {CATEGORIES.map((c) => (
              <Bar key={c.key} dataKey={c.key} name={c.label} stackId="complaints" fill={c.color} />
            ))}
          </BarChart>
        </ResponsiveContainer>
      </>
    );
  }

  return (
    <section className="card">
      <h2>Complaint trend</h2>
      {body}
    </section>
  );
}
