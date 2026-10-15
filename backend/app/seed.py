"""Demo users and a small dataset catalogue with lineage. Every demo password is "demo"."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import hash_password
from app.models import Classification, Dataset, DatasetLineage, Role, User

USERS = [
    ("alice@example.com", "Alice Patel", "finance", Role.analyst),
    ("dan@example.com", "Dan Morgan", "marketing", Role.analyst),
    ("bob@example.com", "Bob Chen", "trading", Role.data_owner),
    ("erin@example.com", "Erin Walsh", "markets", Role.data_owner),
    ("fiona@example.com", "Fiona Reid", "finance", Role.data_owner),
    ("carol@example.com", "Carol Singh", "governance", Role.admin),
]

# name, description, domain, classification, pii, owner email
DATASETS = [
    (
        "client_master",
        "Golden record of clients, KYC attributes and contacts.",
        "trading",
        Classification.restricted,
        True,
        "bob@example.com",
    ),
    (
        "trade_executions",
        "Every executed trade with venue, size and price.",
        "trading",
        Classification.confidential,
        False,
        "bob@example.com",
    ),
    (
        "market_prices",
        "End-of-day prices for listed instruments.",
        "markets",
        Classification.public,
        False,
        "erin@example.com",
    ),
    (
        "fx_rates",
        "Daily reference FX rates.",
        "markets",
        Classification.public,
        False,
        "erin@example.com",
    ),
    (
        "daily_pnl",
        "Daily profit and loss by desk.",
        "finance",
        Classification.internal,
        False,
        "fiona@example.com",
    ),
    (
        "client_revenue_report",
        "Revenue by client and product, built for management.",
        "finance",
        Classification.internal,
        False,
        "fiona@example.com",
    ),
    (
        "finance_calendar",
        "Reporting deadlines and month-end calendar.",
        "finance",
        Classification.internal,
        False,
        "fiona@example.com",
    ),
]

# upstream -> downstream
LINEAGE = [
    ("trade_executions", "daily_pnl"),
    ("market_prices", "daily_pnl"),
    ("fx_rates", "daily_pnl"),
    ("daily_pnl", "client_revenue_report"),
    ("client_master", "client_revenue_report"),
]


def seed(db: Session) -> None:
    if db.scalar(select(User).limit(1)) is not None:
        return
    pw = hash_password("demo")
    users = {}
    for email, name, dept, role in USERS:
        users[email] = User(email=email, name=name, department=dept, role=role, password_hash=pw)
        db.add(users[email])
    db.flush()

    datasets = {}
    for name, desc, domain, cls, pii, owner in DATASETS:
        datasets[name] = Dataset(
            name=name,
            description=desc,
            domain=domain,
            classification=cls,
            contains_pii=pii,
            owner_id=users[owner].id,
        )
        db.add(datasets[name])
    db.flush()

    for up, down in LINEAGE:
        db.add(DatasetLineage(upstream_id=datasets[up].id, downstream_id=datasets[down].id))
    db.commit()
