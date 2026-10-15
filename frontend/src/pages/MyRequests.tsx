import { api } from "../api";
import { RiskMeter } from "../components/RiskMeter";
import { StatusTag } from "../components/StatusTag";
import { formatDate, useResource } from "../hooks";

const loadMine = () => api.requests("mine");

export function MyRequests() {
  const { data, error, loading } = useResource(loadMine);
  return (
    <section className="panel">
      <header className="page-head">
        <h1>My requests</h1>
      </header>
      {loading && <p className="muted">Loading…</p>}
      {error && <p className="form-errors">{error}</p>}
      {data && data.length === 0 && (
        <p className="empty">You haven't requested access yet. Start from the catalogue.</p>
      )}
      {data && data.length > 0 && (
        <table className="table">
          <thead>
            <tr>
              <th scope="col">Dataset</th>
              <th scope="col">Access</th>
              <th scope="col">Status</th>
              <th scope="col">Risk</th>
              <th scope="col">Outcome</th>
              <th scope="col">Requested</th>
            </tr>
          </thead>
          <tbody>
            {data.map((r) => (
              <tr key={r.id}>
                <th scope="row">{r.dataset.name}</th>
                <td>
                  {r.access_level}, {r.duration_days}d
                </td>
                <td>
                  <StatusTag status={r.status} />
                </td>
                <td>
                  <RiskMeter score={r.risk_score} />
                </td>
                <td className="cell-wrap">
                  {r.decision_note ?? r.rationale}
                  {r.decided_by && <span className="muted"> ({r.decided_by.name})</span>}
                </td>
                <td className="nowrap">{formatDate(r.created_at)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  );
}
