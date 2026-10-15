"""Deterministic access policy.

In a regulated environment the approve/deny decision must be reproducible and auditable, so it
is made by these rules. The LLM is only used afterwards to explain the outcome in plain English.
"""

from __future__ import annotations

from app.agent.state import CLASSIFICATION_ORDER, Finding, ReviewState, UpstreamInfo

MIN_PURPOSE_CHARS = 25
MAX_DURATION_DAYS = 365
REVIEW_DURATION_DAYS = 90
AUTO_APPROVE_MAX_RISK = 30

BASE_RISK = {"public": 0, "internal": 10, "confidential": 40, "restricted": 70}


def rank(classification: str) -> int:
    return CLASSIFICATION_ORDER.index(classification)


def resolve_lineage(dataset: dict, upstreams: list[UpstreamInfo]) -> tuple[str, bool, list[str]]:
    """Return (effective classification, effective PII flag, names that raised the level).

    A derived dataset is at least as sensitive as anything it is built from, so sensitivity is
    inherited down the lineage graph.
    """
    effective = dataset["classification"]
    pii = dataset["contains_pii"]
    raised_by: list[str] = []
    for up in upstreams:
        if rank(up["classification"]) > rank(effective):
            effective = up["classification"]
        if up["contains_pii"]:
            pii = True
    if effective != dataset["classification"]:
        raised_by = [u["name"] for u in upstreams if u["classification"] == effective]
    return effective, pii, raised_by


def evaluate_rules(state: ReviewState) -> list[Finding]:
    request = state["request"]
    requester = state["requester"]
    dataset = state["dataset"]
    effective = state["effective_classification"]
    findings: list[Finding] = []

    purpose = request["purpose"].strip()
    if len(purpose) < MIN_PURPOSE_CHARS:
        findings.append(
            {
                "code": "PURPOSE_INSUFFICIENT",
                "severity": "block",
                "message": f"Business purpose must be at least {MIN_PURPOSE_CHARS} characters.",
            }
        )

    days = request["duration_days"]
    if days > MAX_DURATION_DAYS:
        findings.append(
            {
                "code": "DURATION_EXCEEDS_MAX",
                "severity": "block",
                "message": f"Access longer than {MAX_DURATION_DAYS} days is not permitted.",
            }
        )
    elif days > REVIEW_DURATION_DAYS:
        findings.append(
            {
                "code": "LONG_DURATION",
                "severity": "review",
                "message": f"Access longer than {REVIEW_DURATION_DAYS} days needs owner review.",
            }
        )

    if effective == "restricted":
        findings.append(
            {
                "code": "RESTRICTED_DATA",
                "severity": "review",
                "message": "Restricted data always requires owner approval.",
            }
        )

    if request["access_level"] == "write":
        if rank(effective) >= rank("confidential"):
            findings.append(
                {
                    "code": "WRITE_SENSITIVE",
                    "severity": "review",
                    "message": "Write access to confidential or restricted data needs review.",
                }
            )
        if requester["department"] != dataset["domain"]:
            findings.append(
                {
                    "code": "WRITE_OUTSIDE_DOMAIN",
                    "severity": "block",
                    "message": "Write access is limited to members of the owning domain.",
                }
            )

    if state["effective_pii"]:
        findings.append(
            {
                "code": "CONTAINS_PII",
                "severity": "review",
                "message": "Dataset contains or inherits personal data.",
            }
        )

    if state.get("inherited_from"):
        sources = ", ".join(state["inherited_from"])
        findings.append(
            {
                "code": "INHERITED_SENSITIVITY",
                "severity": "info",
                "message": f"Classification raised to {effective} by upstream lineage ({sources}).",
            }
        )

    if requester["department"] != dataset["domain"] and request["access_level"] == "read":
        findings.append(
            {
                "code": "CROSS_DOMAIN",
                "severity": "info",
                "message": f"Requester's department ({requester['department']}) differs from "
                f"dataset domain ({dataset['domain']}).",
            }
        )

    return findings


def score_risk(state: ReviewState) -> int:
    request = state["request"]
    score = BASE_RISK[state["effective_classification"]]
    if request["access_level"] == "write":
        score += 15
    if state["effective_pii"]:
        score += 10
    if state["requester"]["department"] != state["dataset"]["domain"]:
        score += 10
    if state.get("inherited_from"):
        score += 10
    score += min(request["duration_days"] // 30 * 5, 15)
    return max(0, min(score, 100))


def decide(findings: list[Finding], risk_score: int) -> str:
    severities = {f["severity"] for f in findings}
    if "block" in severities:
        return "deny"
    if "review" in severities or risk_score > AUTO_APPROVE_MAX_RISK:
        return "route_to_owner"
    return "auto_approve"
