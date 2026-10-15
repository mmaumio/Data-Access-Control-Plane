import type { Dataset } from "../types";
import { classificationLabel } from "./ClassificationBadge";

/**
 * Shows direct upstream datasets flowing into this one. The colour of each source shows its
 * classification, so a reader sees at a glance where inherited sensitivity comes from.
 */
export function LineageStrip({ dataset }: { dataset: Dataset }) {
  if (dataset.upstreams.length === 0) {
    return <p className="muted">Source dataset with no upstream lineage.</p>;
  }
  const raised = dataset.effective_classification !== dataset.classification;
  return (
    <figure className="lineage" aria-label={`Lineage for ${dataset.name}`}>
      <ul className="lineage-sources">
        {dataset.upstreams.map((u) => (
          <li
            key={u.id}
            className={`lineage-node cls-edge-${u.classification}${
              u.classification === dataset.effective_classification && raised ? " is-source" : ""
            }`}
          >
            <span className="lineage-name">{u.name}</span>
            <span className="lineage-cls">{classificationLabel(u.classification)}</span>
          </li>
        ))}
      </ul>
      <div className="lineage-arrow" aria-hidden="true" />
      <div className={`lineage-node lineage-target cls-edge-${dataset.effective_classification}`}>
        <span className="lineage-name">{dataset.name}</span>
        <span className="lineage-cls">
          {raised
            ? `${classificationLabel(dataset.classification)}, treated as ${classificationLabel(
                dataset.effective_classification,
              ).toLowerCase()}`
            : classificationLabel(dataset.classification)}
        </span>
      </div>
      {raised && (
        <figcaption className="muted">
          Built from {dataset.effective_classification} data, so requests are reviewed at that
          level.
        </figcaption>
      )}
    </figure>
  );
}
