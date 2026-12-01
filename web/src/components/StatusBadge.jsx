// FR8. Small badge in the header: when the pipeline last ran and whether its checks passed.
// Data: getPipelineStatus() -> [{notebook, status, started_at, finished_at, ...}]
// Show "data as of <finished_at of 03_load_databases>" and a red dot if any run failed.
import { useEffect, useState } from "react";
import { getPipelineStatus } from "../api.js";

export default function StatusBadge() {
  const [runs, setRuns] = useState(null);
  const [error, setError] = useState("");
  useEffect(() => {
    let active = true;
    getPipelineStatus()
      .then((data) => { if (active) setRuns(data); })
      .catch((err) => { if (active) setError(err.message); });
    return () => { active = false; };
  }, []);
  const failed = runs?.some((run) => run.status === "failed" || run.n_failed > 0);
  const loaded = runs?.find((run) => run.notebook === "03_load_databases");
  const date = loaded?.finished_at ? new Date(loaded.finished_at).toLocaleDateString() : null;
  const message = error ? "Pipeline status unavailable"
    : !runs ? "Checking data…"
      : failed ? "Pipeline check failed"
        : date ? `Data loaded ${date}` : "No completed load";
  return <span className={`status-badge ${error || failed ? "bad" : "good"}`}
    title={error || message} role="status">{message}</span>;
}
