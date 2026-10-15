"""API contracts (request and response bodies)."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.models import AccessLevel, Classification, RequestStatus, Role


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class LoginIn(BaseModel):
    email: str
    password: str


class UserOut(ORM):
    id: int
    email: str
    name: str
    department: str
    role: Role


class TokenOut(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    user: UserOut


class DatasetRef(ORM):
    id: int
    name: str
    classification: Classification


class DatasetOut(ORM):
    id: int
    name: str
    description: str
    domain: str
    classification: Classification
    effective_classification: Classification
    contains_pii: bool
    owner: UserOut
    upstreams: list[DatasetRef]


class AccessRequestIn(BaseModel):
    dataset_id: int
    access_level: AccessLevel = AccessLevel.read
    purpose: str = Field(min_length=1, max_length=2000)
    duration_days: int = Field(ge=1, le=730)


class Finding(BaseModel):
    code: str
    severity: Literal["info", "review", "block"]
    message: str


class AccessRequestOut(ORM):
    id: int
    dataset: DatasetRef
    requester: UserOut
    access_level: AccessLevel
    purpose: str
    duration_days: int
    status: RequestStatus
    risk_score: int
    effective_classification: Classification
    findings: list[Finding]
    rationale: str
    decided_by: UserOut | None
    decision_note: str | None
    created_at: datetime
    decided_at: datetime | None


class DecisionIn(BaseModel):
    decision: Literal["approve", "deny"]
    note: str = Field(default="", max_length=1000)


class AuditEventOut(ORM):
    id: int
    at: datetime
    actor: UserOut | None
    action: str
    entity_type: str
    entity_id: int | None
    details: dict
