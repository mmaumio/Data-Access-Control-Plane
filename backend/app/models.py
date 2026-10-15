"""Relational data model for the control plane.

Datasets form a lineage graph (upstream -> downstream). Access requests are reviewed by the
agent, then either auto-approved, denied, or routed to the dataset owner. Every state change
writes an append-only audit event.
"""

from __future__ import annotations

import enum
from datetime import UTC, datetime

from sqlalchemy import JSON, Boolean, DateTime, Enum, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


def utcnow() -> datetime:
    return datetime.now(UTC)


class Role(enum.StrEnum):
    analyst = "analyst"
    data_owner = "data_owner"
    admin = "admin"


class Classification(enum.StrEnum):
    public = "public"
    internal = "internal"
    confidential = "confidential"
    restricted = "restricted"

    @property
    def rank(self) -> int:
        return list(Classification).index(self)


class AccessLevel(enum.StrEnum):
    read = "read"
    write = "write"


class RequestStatus(enum.StrEnum):
    auto_approved = "auto_approved"
    pending_owner = "pending_owner"
    approved = "approved"
    denied = "denied"


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(120))
    department: Mapped[str] = mapped_column(String(80))
    role: Mapped[Role] = mapped_column(Enum(Role, native_enum=False))
    password_hash: Mapped[str] = mapped_column(String(255))


class DatasetLineage(Base):
    __tablename__ = "dataset_lineage"

    upstream_id: Mapped[int] = mapped_column(ForeignKey("datasets.id"), primary_key=True)
    downstream_id: Mapped[int] = mapped_column(ForeignKey("datasets.id"), primary_key=True)


class Dataset(Base):
    __tablename__ = "datasets"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    description: Mapped[str] = mapped_column(Text, default="")
    domain: Mapped[str] = mapped_column(String(80))
    classification: Mapped[Classification] = mapped_column(Enum(Classification, native_enum=False))
    contains_pii: Mapped[bool] = mapped_column(Boolean, default=False)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"))

    owner: Mapped[User] = relationship()
    upstreams: Mapped[list[Dataset]] = relationship(
        secondary="dataset_lineage",
        primaryjoin="Dataset.id == DatasetLineage.downstream_id",
        secondaryjoin="Dataset.id == DatasetLineage.upstream_id",
    )


class AccessRequest(Base):
    __tablename__ = "access_requests"

    id: Mapped[int] = mapped_column(primary_key=True)
    requester_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id"), index=True)
    access_level: Mapped[AccessLevel] = mapped_column(Enum(AccessLevel, native_enum=False))
    purpose: Mapped[str] = mapped_column(Text)
    duration_days: Mapped[int] = mapped_column(Integer)
    status: Mapped[RequestStatus] = mapped_column(
        Enum(RequestStatus, native_enum=False), index=True
    )

    # Agent review output
    risk_score: Mapped[int] = mapped_column(Integer, default=0)
    effective_classification: Mapped[Classification] = mapped_column(
        Enum(Classification, native_enum=False)
    )
    findings: Mapped[list] = mapped_column(JSON, default=list)
    rationale: Mapped[str] = mapped_column(Text, default="")

    decided_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    decision_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    requester: Mapped[User] = relationship(foreign_keys=[requester_id])
    dataset: Mapped[Dataset] = relationship()
    decided_by: Mapped[User | None] = relationship(foreign_keys=[decided_by_id])


class AuditEvent(Base):
    __tablename__ = "audit_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    action: Mapped[str] = mapped_column(String(80), index=True)
    entity_type: Mapped[str] = mapped_column(String(40))
    entity_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    details: Mapped[dict] = mapped_column(JSON, default=dict)

    actor: Mapped[User | None] = relationship()
