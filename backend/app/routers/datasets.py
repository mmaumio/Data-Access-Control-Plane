from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.auth import get_current_user
from app.db import get_db
from app.models import Dataset, User
from app.schemas import DatasetOut, DatasetRef, UserOut
from app.services import effective_classification

router = APIRouter(prefix="/api/datasets", tags=["datasets"])


def to_out(db: Session, ds: Dataset) -> DatasetOut:
    return DatasetOut(
        id=ds.id,
        name=ds.name,
        description=ds.description,
        domain=ds.domain,
        classification=ds.classification,
        effective_classification=effective_classification(db, ds),
        contains_pii=ds.contains_pii,
        owner=UserOut.model_validate(ds.owner),
        upstreams=[DatasetRef.model_validate(u) for u in ds.upstreams],
    )


@router.get("", response_model=list[DatasetOut])
def list_datasets(
    db: Session = Depends(get_db), _: User = Depends(get_current_user)
) -> list[DatasetOut]:
    rows = db.scalars(
        select(Dataset)
        .options(selectinload(Dataset.owner), selectinload(Dataset.upstreams))
        .order_by(Dataset.name)
    ).all()
    return [to_out(db, ds) for ds in rows]


@router.get("/{dataset_id}", response_model=DatasetOut)
def get_dataset(
    dataset_id: int, db: Session = Depends(get_db), _: User = Depends(get_current_user)
) -> DatasetOut:
    ds = db.get(Dataset, dataset_id)
    if ds is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Dataset not found")
    return to_out(db, ds)
