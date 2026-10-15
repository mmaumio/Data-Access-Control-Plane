import { useState } from "react";

import { api } from "../api";
import { ClassificationBadge } from "../components/ClassificationBadge";
import { Findings } from "../components/Findings";
import { LineageStrip } from "../components/LineageStrip";
import { RequestForm } from "../components/RequestForm";
import { RiskMeter } from "../components/RiskMeter";
import { StatusTag } from "../components/StatusTag";
import { useResource } from "../hooks";
import type { AccessRequest, Dataset, User } from "../types";

const loadDatasets = () => api.datasets();

export function Catalogue({ user }: { user: User }) {
  const { data, error, loading } = useResource(loadDatasets);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [result, setResult] = useState<AccessRequest | null>(null);
  const selected = data?.find((d) => d.id === selectedId) ?? null;

  function select(ds: Dataset) {
    setSelectedId(ds.id);
    setResult(null);
  }

  return (
    <div className="split">
      <section className="panel">
        <header className="page-head">
          <h1>Catalogue</h1>
          <p className="muted">Choose a dataset to see its lineage and request access.</p>
        </header>
        {loading && <p className="muted">Loading datasets…</p>}
        {error && <p className="form-errors">{error}</p>}
        {data && (
          <table className="table">
            <thead>
              <tr>
                <th scope="col">Dataset</th>
                <th scope="col">Domain</th>
                <th scope="col">Classification</th>
                <th scope="col">Owner</th>
              </tr>
            </thead>
            <tbody>
              {data.map((ds) => (
                <tr key={ds.id} className={ds.id === selectedId ? "is-selected" : undefined}>
                  <th scope="row">
                    <button className="row-link" onClick={() => select(ds)}>
                      {ds.name}
                    </button>
                    {ds.contains_pii && <span className="pii">PII</span>}
                  </th>
                  <td>{ds.domain}</td>
                  <td>
                    <ClassificationBadge
                      level={ds.classification}
                      effective={ds.effective_classification}
                    />
                  </td>
                  <td>{ds.owner.name}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>

      <aside className="panel detail" aria-live="polite">
        {!selected && (
          <div className="empty">
            <p>Select a dataset to see where its data comes from and to request access.</p>
          </div>
        )}
        {selected && (
          <>
            <header className="detail-head">
              <h2>{selected.name}</h2>
              <p>{selected.description}</p>
            </header>
            <h3>Lineage</h3>
            <LineageStrip dataset={selected} />

            <h3>Request access</h3>
            {selected.owner.id === user.id ? (
              <p className="muted">You own this dataset.</p>
            ) : result ? (
              <ReviewResult request={result} onAgain={() => setResult(null)} />
            ) : (
              <RequestForm
                dataset={selected}
                onSubmit={async (body) => setResult(await api.createRequest(body))}
              />
            )}
          </>
        )}
      </aside>
    </div>
  );
}

function ReviewResult({ request, onAgain }: { request: AccessRequest; onAgain: () => void }) {
  return (
    <div className="review-result">
      <div className="review-result-head">
        <StatusTag status={request.status} />
        <RiskMeter score={request.risk_score} />
      </div>
      <p className="rationale">{request.rationale}</p>
      <Findings findings={request.findings} />
      <button className="btn" onClick={onAgain}>
        New request
      </button>
    </div>
  );
}
