"""Regression tests: behaviour that must not change silently."""

from app.db import SessionLocal
from app.models import Dataset, DatasetLineage
from app.services import upstream_lineage


def test_lineage_cycle_does_not_loop_forever(dataset_id):
    a, b = dataset_id("daily_pnl"), dataset_id("client_revenue_report")
    with SessionLocal() as db:
        # client_revenue_report already depends on daily_pnl; add the reverse edge to make a cycle.
        db.add(DatasetLineage(upstream_id=b, downstream_id=a))
        db.commit()
        names = [u["name"] for u in upstream_lineage(db, a)]
    assert names.count("client_revenue_report") == 1
    assert "daily_pnl" not in names


def test_multi_hop_lineage_is_resolved(dataset_id):
    with SessionLocal() as db:
        ups = {
            u["name"]: u["depth"] for u in upstream_lineage(db, dataset_id("client_revenue_report"))
        }
    assert ups["daily_pnl"] == 1
    assert ups["client_master"] == 1
    assert ups["trade_executions"] == 2


def test_seed_catalogue_is_stable():
    with SessionLocal() as db:
        names = sorted(d.name for d in db.query(Dataset).all())
    assert names == [
        "client_master",
        "client_revenue_report",
        "daily_pnl",
        "finance_calendar",
        "fx_rates",
        "market_prices",
        "trade_executions",
    ]
