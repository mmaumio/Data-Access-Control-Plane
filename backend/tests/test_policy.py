"""Unit tests for the deterministic policy rules."""

import pytest

from app.agent import policy


def make_state(**overrides):
    state = {
        "request": {
            "access_level": "read",
            "purpose": "A clear and specific business purpose",
            "duration_days": 30,
        },
        "requester": {"name": "A", "department": "finance", "role": "analyst"},
        "dataset": {
            "name": "ds",
            "domain": "finance",
            "classification": "internal",
            "contains_pii": False,
        },
        "upstreams": [],
    }
    for key, value in overrides.items():
        state[key] = {**state[key], **value} if isinstance(value, dict) else value
    eff, pii, raised = policy.resolve_lineage(state["dataset"], state["upstreams"])
    state.update(effective_classification=eff, effective_pii=pii, inherited_from=raised)
    return state


def codes(state):
    return {f["code"] for f in policy.evaluate_rules(state)}


def up(name, cls, pii=False, depth=1):
    return {"name": name, "domain": "x", "classification": cls, "contains_pii": pii, "depth": depth}


class TestLineage:
    def test_no_upstreams_keeps_own_classification(self):
        assert policy.resolve_lineage(
            {"classification": "internal", "contains_pii": False}, []
        ) == ("internal", False, [])

    def test_inherits_highest_upstream_classification(self):
        eff, _, raised = policy.resolve_lineage(
            {"classification": "internal", "contains_pii": False},
            [up("a", "public"), up("b", "confidential"), up("c", "internal")],
        )
        assert eff == "confidential"
        assert raised == ["b"]

    def test_pii_is_inherited(self):
        _, pii, _ = policy.resolve_lineage(
            {"classification": "public", "contains_pii": False}, [up("a", "public", pii=True)]
        )
        assert pii is True

    def test_never_lowers_classification(self):
        eff, _, raised = policy.resolve_lineage(
            {"classification": "restricted", "contains_pii": False}, [up("a", "public")]
        )
        assert eff == "restricted"
        assert raised == []


class TestRules:
    def test_clean_request_has_no_findings(self):
        assert codes(make_state()) == set()

    @pytest.mark.parametrize("purpose", ["", "short", "  needs data   "])
    def test_short_purpose_blocks(self, purpose):
        assert "PURPOSE_INSUFFICIENT" in codes(make_state(request={"purpose": purpose}))

    def test_duration_thresholds(self):
        assert "LONG_DURATION" in codes(make_state(request={"duration_days": 91}))
        assert "LONG_DURATION" not in codes(make_state(request={"duration_days": 90}))
        assert "DURATION_EXCEEDS_MAX" in codes(make_state(request={"duration_days": 366}))

    def test_write_outside_domain_blocks(self):
        state = make_state(request={"access_level": "write"}, requester={"department": "marketing"})
        assert "WRITE_OUTSIDE_DOMAIN" in codes(state)

    def test_write_to_confidential_needs_review(self):
        state = make_state(
            request={"access_level": "write"}, dataset={"classification": "confidential"}
        )
        assert "WRITE_SENSITIVE" in codes(state)

    def test_restricted_and_pii_need_review(self):
        state = make_state(dataset={"classification": "restricted", "contains_pii": True})
        assert {"RESTRICTED_DATA", "CONTAINS_PII"} <= codes(state)

    def test_inherited_sensitivity_is_reported(self):
        state = make_state(upstreams=[up("raw_trades", "confidential")])
        assert "INHERITED_SENSITIVITY" in codes(state)


class TestRiskAndDecision:
    def test_risk_is_bounded(self):
        state = make_state(
            request={"access_level": "write", "duration_days": 365},
            requester={"department": "marketing"},
            dataset={"classification": "restricted", "contains_pii": True},
            upstreams=[up("u", "restricted")],
        )
        assert 0 <= policy.score_risk(state) <= 100

    def test_risk_increases_with_sensitivity(self):
        low = policy.score_risk(make_state())
        high = policy.score_risk(make_state(dataset={"classification": "confidential"}))
        assert high > low

    @pytest.mark.parametrize(
        ("severities", "risk", "expected"),
        [
            ([], 10, "auto_approve"),
            ([], 31, "route_to_owner"),
            (["info"], 10, "auto_approve"),
            (["review"], 10, "route_to_owner"),
            (["review", "block"], 10, "deny"),
        ],
    )
    def test_decision_matrix(self, severities, risk, expected):
        findings = [{"code": "X", "severity": s, "message": ""} for s in severities]
        assert policy.decide(findings, risk) == expected
