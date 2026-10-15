import { type FormEvent, useId, useState } from "react";

import { type AccessLevel, type Dataset, type NewAccessRequest, POLICY } from "../types";

interface Props {
  dataset: Dataset;
  onSubmit: (body: NewAccessRequest) => Promise<void>;
}

export function validate(purpose: string, duration: number): string[] {
  const errors: string[] = [];
  if (purpose.trim().length < POLICY.minPurposeChars) {
    errors.push(`Describe the business purpose in at least ${POLICY.minPurposeChars} characters.`);
  }
  if (!Number.isInteger(duration) || duration < 1 || duration > POLICY.maxDurationDays) {
    errors.push(`Choose a duration between 1 and ${POLICY.maxDurationDays} days.`);
  }
  return errors;
}

export function RequestForm({ dataset, onSubmit }: Props) {
  const [level, setLevel] = useState<AccessLevel>("read");
  const [purpose, setPurpose] = useState("");
  const [duration, setDuration] = useState(30);
  const [errors, setErrors] = useState<string[]>([]);
  const [submitting, setSubmitting] = useState(false);
  const id = useId();

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    const found = validate(purpose, duration);
    setErrors(found);
    if (found.length > 0) return;
    setSubmitting(true);
    try {
      await onSubmit({
        dataset_id: dataset.id,
        access_level: level,
        purpose: purpose.trim(),
        duration_days: duration,
      });
    } catch (err) {
      setErrors([err instanceof Error ? err.message : "Request failed"]);
    } finally {
      setSubmitting(false);
    }
  }

  const remaining = POLICY.minPurposeChars - purpose.trim().length;

  return (
    <form className="request-form" onSubmit={handleSubmit} noValidate>
      <fieldset className="segmented">
        <legend>Access</legend>
        {(["read", "write"] as const).map((value) => (
          <label key={value} className={level === value ? "is-selected" : undefined}>
            <input
              type="radio"
              name="access_level"
              value={value}
              checked={level === value}
              onChange={() => setLevel(value)}
            />
            {value === "read" ? "Read" : "Write"}
          </label>
        ))}
      </fieldset>

      <div className="field">
        <label htmlFor={`${id}-purpose`}>Business purpose</label>
        <textarea
          id={`${id}-purpose`}
          value={purpose}
          onChange={(e) => setPurpose(e.target.value)}
          rows={3}
          placeholder="What will you use this data for, and for which report or process?"
          aria-describedby={`${id}-hint`}
        />
        <small id={`${id}-hint`} className="muted">
          {remaining > 0 ? `${remaining} more characters needed` : "Looks specific enough"}
        </small>
      </div>

      <label className="field field-inline">
        <span>Duration</span>
        <input
          type="number"
          min={1}
          max={POLICY.maxDurationDays}
          value={duration}
          onChange={(e) => setDuration(Number(e.target.value))}
        />
        <span className="muted">days</span>
      </label>
      {duration > POLICY.reviewDurationDays && duration <= POLICY.maxDurationDays && (
        <p className="hint">Access over {POLICY.reviewDurationDays} days goes to the owner.</p>
      )}

      {errors.length > 0 && (
        <ul className="form-errors" role="alert">
          {errors.map((err) => (
            <li key={err}>{err}</li>
          ))}
        </ul>
      )}

      <button type="submit" className="btn btn-primary" disabled={submitting}>
        {submitting ? "Submitting…" : "Submit request"}
      </button>
    </form>
  );
}
