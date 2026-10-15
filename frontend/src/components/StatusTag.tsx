import type { RequestStatus } from "../types";

const LABEL: Record<RequestStatus, string> = {
  auto_approved: "Auto-approved",
  pending_owner: "Awaiting owner",
  approved: "Approved",
  denied: "Denied",
};

export function StatusTag({ status }: { status: RequestStatus }) {
  return <span className={`status status-${status}`}>{LABEL[status]}</span>;
}
