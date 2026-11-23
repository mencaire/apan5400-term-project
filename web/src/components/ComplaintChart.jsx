// FR2. Monthly 311 complaints for the selected neighborhood, one line or stacked area per
// group (noise, sanitation, heat_hot_water, rodents_pests, other). Use recharts.
// Props: neighbourhoodId (null = nothing selected). Data: getComplaints(id).
import Todo from "./Todo.jsx";

// TODO(Jinglin Zhu, package H): build ComplaintChart; replace the <Todo> placeholder.
export default function ComplaintChart({ neighbourhoodId }) {
  return (
    <Todo title="TODO: complaint trend (FR2)">
      {neighbourhoodId ?? "pick a neighborhood"}
    </Todo>
  );
}
