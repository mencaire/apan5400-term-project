// FR8. Small badge in the header: when the pipeline last ran and whether its checks passed.
// Data: getPipelineStatus() -> [{notebook, status, started_at, finished_at, ...}]
// Show "data as of <finished_at of 03_load_databases>" and a red dot if any run failed.
import Todo from "./Todo.jsx";

// TODO(Pinrui Chen, package H): build StatusBadge; replace the <Todo> placeholder.
export default function StatusBadge() {
  return <Todo title="TODO: pipeline status (FR8)">getPipelineStatus()</Todo>;
}
