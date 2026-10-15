"""Business logic shared by the API routes. Routes stay thin; this layer owns transactions."""

from __future__ import annotations

from collections import deque
from datetime import UTC, datetime

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agent import review_request
from app.agent.policy import resolve_lineage
from app.agent.state import ReviewState, UpstreamInfo
from app.audit import record
from app.models import (
    AccessRequest,
    Classification,
    Dataset,
    DatasetLineage,
    RequestStatus,
    Role,
    User,
)
from app.schemas import AccessRequestIn

DECISION_TO_STATUS = {
    "auto_approve": RequestStatus.auto_approved,
    "route_to_owner": RequestStatus.pending_owner,
    "deny": RequestStatus.denied,
}


def dataset_info(ds: Dataset) -> dict:
    return {
        "name": ds.name,
        "domain": ds.domain,
        "classification": ds.classification.value,
        "contains_pii": ds.contains_pii,
    }


def upstream_lineage(db: Session, dataset_id: int, max_depth: int = 10) -> list[UpstreamInfo]:
    """Breadth-first walk up the lineage graph. Guards against cycles and runaway depth."""
    edges = db.execute(select(DatasetLineage.downstream_id, DatasetLineage.upstream_id)).all()
    parents: dict[int, list[int]] = {}
    for down, up in edges:
        parents.setdefault(down, []).append(up)

    seen: set[int] = {dataset_id}
    queue: deque[tuple[int, int]] = deque((p, 1) for p in parents.get(dataset_id, []))
    result: list[UpstreamInfo] = []
    while queue:
        node, depth = queue.popleft()
        if node in seen or depth > max_depth:
            continue
        seen.add(node)
        ds = db.get(Dataset, node)
        if ds is None:
            continue
        result.append({**dataset_info(ds), "depth": depth})
        queue.extend((p, depth + 1) for p in parents.get(node, []))
    return result


def effective_classification(db: Session, ds: Dataset) -> Classification:
    effective, _, _ = resolve_lineage(dataset_info(ds), upstream_lineage(db, ds.id))
    return Classification(effective)


def submit_request(db: Session, user: User, body: AccessRequestIn) -> AccessRequest:
    dataset = db.get(Dataset, body.dataset_id)
    if dataset is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Dataset not found")
    if dataset.owner_id == user.id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Owners already have access")

    state: ReviewState = {
        "request": {
            "access_level": body.access_level.value,
            "purpose": body.purpose,
            "duration_days": body.duration_days,
        },
        "requester": {"name": user.name, "department": user.department, "role": user.role.value},
        "dataset": dataset_info(dataset),
        "upstreams": upstream_lineage(db, dataset.id),
    }
    review = review_request(state)

    req = AccessRequest(
        requester_id=user.id,
        dataset_id=dataset.id,
        access_level=body.access_level,
        purpose=body.purpose,
        duration_days=body.duration_days,
        status=DECISION_TO_STATUS[review["decision"]],
        risk_score=review["risk_score"],
        effective_classification=Classification(review["effective_classification"]),
        findings=review["findings"],
        rationale=review["rationale"],
    )
    if req.status in (RequestStatus.auto_approved, RequestStatus.denied):
        req.decided_at = datetime.now(UTC)
    db.add(req)
    db.flush()

    record(
        db,
        actor=user,
        action="request.created",
        entity_type="access_request",
        entity_id=req.id,
        details={"dataset": dataset.name, "access": body.access_level.value},
    )
    record(
        db,
        actor=None,
        action="agent.reviewed",
        entity_type="access_request",
        entity_id=req.id,
        details={
            "decision": review["decision"],
            "risk_score": review["risk_score"],
            "finding_codes": [f["code"] for f in review["findings"]],
            "rationale_source": review.get("rationale_source", "template"),
        },
    )
    db.commit()
    return req


def can_decide(user: User, req: AccessRequest) -> bool:
    if req.requester_id == user.id:
        return False  # no self-approval, even for admins
    if user.role == Role.admin:
        return True
    return user.role == Role.data_owner and req.dataset.owner_id == user.id


def decide_request(db: Session, user: User, req: AccessRequest, approve: bool, note: str):
    if not can_decide(user, req):
        record(
            db,
            actor=user,
            action="authz.denied",
            entity_type="access_request",
            entity_id=req.id,
            details={"reason": "not owner, admin, or is requester"},
        )
        db.commit()
        raise HTTPException(status.HTTP_403_FORBIDDEN, "You cannot decide this request")
    if req.status != RequestStatus.pending_owner:
        raise HTTPException(status.HTTP_409_CONFLICT, f"Request is already {req.status.value}")

    req.status = RequestStatus.approved if approve else RequestStatus.denied
    req.decided_by_id = user.id
    req.decision_note = note or None
    req.decided_at = datetime.now(UTC)
    record(
        db,
        actor=user,
        action=f"request.{req.status.value}",
        entity_type="access_request",
        entity_id=req.id,
        details={"note": note, "risk_score": req.risk_score},
    )
    db.commit()
    db.refresh(req)
    return req
