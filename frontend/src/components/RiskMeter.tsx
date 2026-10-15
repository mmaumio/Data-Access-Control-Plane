export function riskBand(score: number): "low" | "medium" | "high" {
  if (score <= 30) return "low";
  if (score <= 60) return "medium";
  return "high";
}

const BAND_LABEL = { low: "Low risk", medium: "Medium risk", high: "High risk" } as const;

export function RiskMeter({ score }: { score: number }) {
  const band = riskBand(score);
  return (
    <div
      className={`risk risk-${band}`}
      role="meter"
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={score}
      aria-label={`${BAND_LABEL[band]}, ${score} out of 100`}
    >
      <span className="risk-score">{score}</span>
      <span className="risk-track" aria-hidden="true">
        <span className="risk-fill" style={{ width: `${score}%` }} />
      </span>
      <span className="risk-label">{BAND_LABEL[band]}</span>
    </div>
  );
}
