import type { Finding } from "../types";

const SEVERITY_LABEL = { block: "Blocks", review: "Needs review", info: "Note" } as const;
const ORDER = { block: 0, review: 1, info: 2 } as const;

export function Findings({ findings }: { findings: Finding[] }) {
  if (findings.length === 0) {
    return <p className="muted">No policy findings.</p>;
  }
  const sorted = [...findings].sort((a, b) => ORDER[a.severity] - ORDER[b.severity]);
  return (
    <ul className="findings">
      {sorted.map((f) => (
        <li key={f.code} className={`finding finding-${f.severity}`}>
          <span className="finding-sev">{SEVERITY_LABEL[f.severity]}</span>
          <span>{f.message}</span>
          <code className="finding-code">{f.code}</code>
        </li>
      ))}
    </ul>
  );
}
