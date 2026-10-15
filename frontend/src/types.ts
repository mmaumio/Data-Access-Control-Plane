// Mirrors the backend API contracts in backend/app/schemas.py.

export type Role = "analyst" | "data_owner" | "admin";
export type Classification = "public" | "internal" | "confidential" | "restricted";
export type AccessLevel = "read" | "write";
export type RequestStatus = "auto_approved" | "pending_owner" | "approved" | "denied";
export type Severity = "info" | "review" | "block";

export interface User {
  id: number;
  email: string;
  name: string;
  department: string;
  role: Role;
}

export interface DatasetRef {
  id: number;
  name: string;
  classification: Classification;
}

export interface Dataset {
  id: number;
  name: string;
  description: string;
  domain: string;
  classification: Classification;
  effective_classification: Classification;
  contains_pii: boolean;
  owner: User;
  upstreams: DatasetRef[];
}

export interface Finding {
  code: string;
  severity: Severity;
  message: string;
}

export interface AccessRequest {
  id: number;
  dataset: DatasetRef;
  requester: User;
  access_level: AccessLevel;
  purpose: string;
  duration_days: number;
  status: RequestStatus;
  risk_score: number;
  effective_classification: Classification;
  findings: Finding[];
  rationale: string;
  decided_by: User | null;
  decision_note: string | null;
  created_at: string;
  decided_at: string | null;
}

export interface NewAccessRequest {
  dataset_id: number;
  access_level: AccessLevel;
  purpose: string;
  duration_days: number;
}

export interface AuditEvent {
  id: number;
  at: string;
  actor: User | null;
  action: string;
  entity_type: string;
  entity_id: number | null;
  details: Record<string, unknown>;
}

export const CLASSIFICATIONS: Classification[] = ["public", "internal", "confidential", "restricted"];

// Kept in sync with backend/app/agent/policy.py so the form can warn before submitting.
export const POLICY = {
  minPurposeChars: 25,
  reviewDurationDays: 90,
  maxDurationDays: 365,
} as const;
