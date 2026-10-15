from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.db import get_db
from app.models import AccessRequest, Dataset, RequestStatus, Role, User
from app.schemas import AccessRequestIn, AccessRequestOut, DecisionIn
from app.services import can_decide, decide_request, submit_request

router = APIRouter(prefix="/api/requests", tags=["requests"])


@router.post("", response_model=AccessRequestOut, status_code=status.HTTP_201_CREATED)
def create_request(
    body: AccessRequestIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> AccessRequest:
    return submit_request(db, user, body)


@router.get("", response_model=list[AccessRequestOut])
def list_requests(
    scope: Literal["mine", "review", "all"] = Query("mine"),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[AccessRequest]:
    query = select(AccessRequest).order_by(AccessRequest.created_at.desc())
    if scope == "mine":
        query = query.where(AccessRequest.requester_id == user.id)
    elif scope == "review":
        query = query.where(AccessRequest.status == RequestStatus.pending_owner)
        if user.role == Role.data_owner:
            query = query.join(Dataset).where(Dataset.owner_id == user.id)
        elif user.role != Role.admin:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Reviewers only")
    elif user.role != Role.admin:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Admins only")
    rows = db.scalars(query).all()
    return [r for r in rows if scope != "review" or can_decide(user, r)]


@router.get("/{request_id}", response_model=AccessRequestOut)
def get_request(
    request_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)
) -> AccessRequest:
    req = db.get(AccessRequest, request_id)
    if req is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Request not found")
    if req.requester_id != user.id and not can_decide(user, req):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Request not found")  # don't leak existence
    return req


@router.post("/{request_id}/decision", response_model=AccessRequestOut)
def decide(
    request_id: int,
    body: DecisionIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> AccessRequest:
    req = db.get(AccessRequest, request_id)
    if req is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Request not found")
    return decide_request(db, user, req, body.decision == "approve", body.note)
