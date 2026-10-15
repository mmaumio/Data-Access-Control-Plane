import { useState } from "react";

import { api } from "../api";
import { ClassificationBadge } from "../components/ClassificationBadge";
import { Findings } from "../components/Findings";
import { RiskMeter } from "../components/RiskMeter";
import { formatDate, useResource } from "../hooks";
import type { AccessRequest } from "../types";

const loadQueue = () => api.requests("review");

export function ReviewQueue() {
  const { data, error, loading, reload } = useResource(loadQueue);
  return (
    <section className="panel">
      <header className="page-head">
        <h1>Review queue</h1>
        <p className="muted">
          Requests the agent routed to you. Highest risk first, with its reasoning.
        </p>
      </header>
      {loading && <p className="muted">Loading…</p>}
      {error && <p className="form-errors">{error}</p>}
      {data && data.length === 0 && <p className="empty">Nothing waiting for your review.</p>}
      <ol className="queue">
        {data
          ?.slice()
          .sort((a, b) => b.risk_score - a.risk_score)
          .map((r) => (
            <ReviewCard key={r.id} request={r} onDecided={reload} />
          ))}
      </ol>
    </section>
  );
}

function ReviewCard({ request, onDecided }: { request: AccessRequest; onDecided: () => void }) {
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function decide(decision: "approve" | "deny") {
    setBusy(true);
    setError(null);
    try {
      await api.decide(request.id, decision, note);
      onDecided();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Decision failed");
      setBusy(false);
    }
  }

  return (
    <li className="queue-item">
      <div className="queue-main">
        <h2>
          {request.requester.name} wants {request.access_level} access to{" "}
          <strong>{request.dataset.name}</strong> for {request.duration_days} days
        </h2>
        <p className="muted">
          From {request.requester.department}, requested {formatDate(request.created_at)}
        </p>
        <blockquote className="purpose">{request.purpose}</blockquote>
        <p className="rationale">{request.rationale}</p>
        <Findings findings={request.findings} />
      </div>
      <div className="queue-side">
        <RiskMeter score={request.risk_score} />
        <ClassificationBadge
          level={request.dataset.classification}
          effective={request.effective_classification}
        />
        <label className="field">
          <span>Note to requester</span>
          <textarea rows={2} value={note} onChange={(e) => setNote(e.target.value)} />
        </label>
        {error && (
          <p className="form-errors" role="alert">
            {error}
          </p>
        )}
        <div className="actions">
          <button className="btn btn-primary" disabled={busy} onClick={() => void decide("approve")}>
            Approve
          </button>
          <button className="btn btn-danger" disabled={busy} onClick={() => void decide("deny")}>
            Deny
          </button>
        </div>
      </div>
    </li>
  );
}
