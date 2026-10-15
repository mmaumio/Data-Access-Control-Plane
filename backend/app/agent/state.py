"""Typed state passed between LangGraph nodes.

The graph is deliberately decoupled from the database: the service layer resolves the request,
requester, dataset and upstream lineage into plain data, so the agent is easy to test and eval.
"""

from __future__ import annotations

from typing import Literal, TypedDict

Classification = Literal["public", "internal", "confidential", "restricted"]
Decision = Literal["auto_approve", "route_to_owner", "deny"]
Severity = Literal["info", "review", "block"]

CLASSIFICATION_ORDER: list[str] = ["public", "internal", "confidential", "restricted"]


class DatasetInfo(TypedDict):
    name: str
    domain: str
    classification: Classification
    contains_pii: bool


class UpstreamInfo(DatasetInfo):
    depth: int


class RequesterInfo(TypedDict):
    name: str
    department: str
    role: str


class RequestInfo(TypedDict):
    access_level: Literal["read", "write"]
    purpose: str
    duration_days: int


class Finding(TypedDict):
    code: str
    severity: Severity
    message: str


class ReviewState(TypedDict, total=False):
    # Inputs
    request: RequestInfo
    requester: RequesterInfo
    dataset: DatasetInfo
    upstreams: list[UpstreamInfo]

    # Derived by the graph
    effective_classification: Classification
    effective_pii: bool
    inherited_from: list[str]
    findings: list[Finding]
    risk_score: int
    decision: Decision
    rationale: str
    rationale_source: Literal["llm", "template"]
