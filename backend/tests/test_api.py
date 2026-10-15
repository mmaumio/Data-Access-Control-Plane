"""API tests covering authentication, role-based access and the request lifecycle."""

from conftest import GOOD_PURPOSE


def request_access(client, headers, dataset_id, **body):
    payload = {
        "dataset_id": dataset_id,
        "access_level": "read",
        "purpose": GOOD_PURPOSE,
        "duration_days": 30,
        **body,
    }
    return client.post("/api/requests", headers=headers, json=payload)


class TestAuth:
    def test_health_is_public(self, client):
        assert client.get("/api/health").json() == {"status": "ok"}

    def test_wrong_password_is_rejected(self, client):
        r = client.post("/api/auth/login", json={"email": "alice@example.com", "password": "x"})
        assert r.status_code == 401

    def test_protected_routes_need_a_token(self, client):
        assert client.get("/api/datasets").status_code == 401
        bad = {"Authorization": "Bearer not-a-jwt"}
        assert client.get("/api/datasets", headers=bad).status_code == 401

    def test_me_returns_the_logged_in_user(self, client, login):
        me = client.get("/api/auth/me", headers=login("bob")).json()
        assert me["email"] == "bob@example.com"
        assert me["role"] == "data_owner"


class TestCatalog:
    def test_effective_classification_follows_lineage(self, client, login):
        rows = {d["name"]: d for d in client.get("/api/datasets", headers=login("alice")).json()}
        assert rows["daily_pnl"]["classification"] == "internal"
        assert rows["daily_pnl"]["effective_classification"] == "confidential"
        assert rows["client_revenue_report"]["effective_classification"] == "restricted"


class TestRequestLifecycle:
    def test_low_risk_request_is_auto_approved(self, client, login, dataset_id):
        r = request_access(client, login("alice"), dataset_id("finance_calendar"))
        assert r.status_code == 201
        assert r.json()["status"] == "auto_approved"

    def test_sensitive_request_goes_to_owner_who_approves(self, client, login, dataset_id):
        created = request_access(client, login("alice"), dataset_id("trade_executions")).json()
        assert created["status"] == "pending_owner"

        queue = client.get("/api/requests?scope=review", headers=login("bob")).json()
        assert [q["id"] for q in queue] == [created["id"]]

        decided = client.post(
            f"/api/requests/{created['id']}/decision",
            headers=login("bob"),
            json={"decision": "approve", "note": "Approved for close"},
        )
        assert decided.status_code == 200
        assert decided.json()["status"] == "approved"
        assert decided.json()["decided_by"]["email"] == "bob@example.com"

    def test_vague_purpose_is_denied(self, client, login, dataset_id):
        r = request_access(client, login("alice"), dataset_id("finance_calendar"), purpose="data")
        assert r.json()["status"] == "denied"

    def test_cannot_request_own_dataset(self, client, login, dataset_id):
        r = request_access(client, login("bob"), dataset_id("client_master"))
        assert r.status_code == 400

    def test_cannot_decide_twice(self, client, login, dataset_id):
        rid = request_access(client, login("alice"), dataset_id("trade_executions")).json()["id"]
        url = f"/api/requests/{rid}/decision"
        assert client.post(url, headers=login("bob"), json={"decision": "deny"}).status_code == 200
        assert (
            client.post(url, headers=login("bob"), json={"decision": "approve"}).status_code == 409
        )


class TestAuthorization:
    def test_analyst_cannot_decide(self, client, login, dataset_id):
        rid = request_access(client, login("alice"), dataset_id("trade_executions")).json()["id"]
        r = client.post(
            f"/api/requests/{rid}/decision", headers=login("dan"), json={"decision": "approve"}
        )
        assert r.status_code == 403

    def test_owner_cannot_decide_other_owners_requests(self, client, login, dataset_id):
        rid = request_access(client, login("alice"), dataset_id("trade_executions")).json()["id"]
        r = client.post(
            f"/api/requests/{rid}/decision", headers=login("erin"), json={"decision": "approve"}
        )
        assert r.status_code == 403
        assert client.get("/api/requests?scope=review", headers=login("erin")).json() == []

    def test_admin_cannot_approve_own_request(self, client, login, dataset_id):
        rid = request_access(client, login("carol"), dataset_id("trade_executions")).json()["id"]
        r = client.post(
            f"/api/requests/{rid}/decision", headers=login("carol"), json={"decision": "approve"}
        )
        assert r.status_code == 403

    def test_requests_are_private_to_requester_and_reviewers(self, client, login, dataset_id):
        rid = request_access(client, login("alice"), dataset_id("trade_executions")).json()["id"]
        assert client.get(f"/api/requests/{rid}", headers=login("dan")).status_code == 404
        assert client.get(f"/api/requests/{rid}", headers=login("bob")).status_code == 200

    def test_review_queue_and_all_scope_are_role_gated(self, client, login):
        assert client.get("/api/requests?scope=review", headers=login("alice")).status_code == 403
        assert client.get("/api/requests?scope=all", headers=login("bob")).status_code == 403
        assert client.get("/api/requests?scope=all", headers=login("carol")).status_code == 200


class TestAudit:
    def test_only_admin_reads_audit_and_refusals_are_logged(self, client, login):
        assert client.get("/api/audit", headers=login("alice")).status_code == 403
        events = client.get("/api/audit?action=authz", headers=login("carol")).json()
        assert events[0]["action"] == "authz.denied"
        assert events[0]["actor"]["email"] == "alice@example.com"

    def test_request_lifecycle_is_fully_audited(self, client, login, dataset_id):
        rid = request_access(client, login("alice"), dataset_id("trade_executions")).json()["id"]
        client.post(
            f"/api/requests/{rid}/decision",
            headers=login("bob"),
            json={"decision": "deny", "note": "Use daily_pnl instead"},
        )
        events = client.get("/api/audit?limit=500", headers=login("carol")).json()
        actions = [
            e["action"]
            for e in events
            if e["entity_id"] == rid and e["entity_type"] == "access_request"
        ]
        assert actions == ["request.denied", "agent.reviewed", "request.created"]
