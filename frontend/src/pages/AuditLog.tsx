import { useMemo, useState } from "react";

import { api } from "../api";
import { formatDate, useResource } from "../hooks";

const loadAudit = () => api.audit(500);

export function AuditLog() {
  const { data, error, loading } = useResource(loadAudit);
  const [filter, setFilter] = useState("");

  const actions = useMemo(
    () => Array.from(new Set(data?.map((e) => e.action.split(".")[0]) ?? [])).sort(),
    [data],
  );
  const rows = data?.filter((e) => !filter || e.action.startsWith(filter)) ?? [];

  return (
    <section className="panel">
      <header className="page-head page-head-row">
        <div>
          <h1>Audit log</h1>
          <p className="muted">Every sign-in, request, agent review, decision and refusal.</p>
        </div>
        <label className="field field-inline">
          <span>Show</span>
          <select value={filter} onChange={(e) => setFilter(e.target.value)}>
            <option value="">All events</option>
            {actions.map((a) => (
              <option key={a} value={a}>
                {a}
              </option>
            ))}
          </select>
        </label>
      </header>
      {loading && <p className="muted">Loading…</p>}
      {error && <p className="form-errors">{error}</p>}
      {data && (
        <table className="table table-dense">
          <thead>
            <tr>
              <th scope="col">When</th>
              <th scope="col">Actor</th>
              <th scope="col">Event</th>
              <th scope="col">Target</th>
              <th scope="col">Details</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((e) => (
              <tr key={e.id} className={e.action.startsWith("authz") ? "is-alert" : undefined}>
                <td className="nowrap">{formatDate(e.at)}</td>
                <td>{e.actor?.name ?? (e.action.startsWith("agent") ? "Review agent" : "System")}</td>
                <td>
                  <code>{e.action}</code>
                </td>
                <td className="nowrap">
                  {e.entity_type}
                  {e.entity_id !== null && ` #${e.entity_id}`}
                </td>
                <td className="cell-wrap details">{summarise(e.details)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  );
}

function summarise(details: Record<string, unknown>): string {
  return Object.entries(details)
    .filter(([, v]) => v !== "" && v !== null)
    .map(([k, v]) => `${k.replace(/_/g, " ")}: ${Array.isArray(v) ? v.join(", ") : String(v)}`)
    .join("; ");
}
