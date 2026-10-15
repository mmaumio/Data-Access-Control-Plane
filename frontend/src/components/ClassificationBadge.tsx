import type { Classification } from "../types";

const LABELS: Record<Classification, string> = {
  public: "Public",
  internal: "Internal",
  confidential: "Confidential",
  restricted: "Restricted",
};

interface Props {
  level: Classification;
  /** When set and higher than `level`, shows the inherited level next to the own level. */
  effective?: Classification;
}

export function ClassificationBadge({ level, effective }: Props) {
  const raised = effective !== undefined && effective !== level;
  return (
    <span className="cls-group">
      <span className={`cls cls-${level}`} title={raised ? "Own classification" : undefined}>
        {LABELS[level]}
      </span>
      {raised && (
        <span
          className={`cls cls-${effective} cls-inherited`}
          title="Effective classification, inherited from upstream lineage"
        >
          <span aria-hidden="true">↑ </span>
          {LABELS[effective]}
          <span className="sr-only"> (inherited)</span>
        </span>
      )}
    </span>
  );
}

export function classificationLabel(level: Classification): string {
  return LABELS[level];
}
