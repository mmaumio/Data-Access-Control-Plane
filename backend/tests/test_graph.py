"""Tests for the LangGraph workflow: routing, and the LLM rationale step with fakes."""

from langchain_core.language_models.fake_chat_models import FakeListChatModel

from app.agent import explain
from app.agent.graph import build_graph, review_request


def base_input(**request):
    return {
        "request": {
            "access_level": "read",
            "purpose": "Quarterly revenue analysis for the board",
            "duration_days": 30,
            **request,
        },
        "requester": {"name": "Alice", "department": "finance", "role": "analyst"},
        "dataset": {
            "name": "daily_pnl",
            "domain": "finance",
            "classification": "internal",
            "contains_pii": False,
        },
        "upstreams": [],
    }


def visited_nodes(state):
    nodes = []
    for chunk in build_graph().stream(state, stream_mode="updates"):
        nodes.extend(chunk.keys())
    return nodes


def test_happy_path_visits_every_node():
    assert visited_nodes(base_input()) == [
        "resolve_lineage",
        "evaluate_policy",
        "score_risk",
        "decide",
        "explain",
    ]


def test_blocked_request_skips_risk_scoring_but_still_records_a_score():
    state = base_input(purpose="no")
    assert "score_risk" not in visited_nodes(state)
    result = review_request(state)
    assert result["decision"] == "deny"
    assert isinstance(result["risk_score"], int)


def test_template_rationale_when_no_model_is_configured(monkeypatch):
    monkeypatch.setattr(explain, "get_chat_model", lambda: None)
    result = review_request(base_input())
    assert result["rationale_source"] == "template"
    assert result["rationale"].startswith("Auto-approved")


def test_llm_rationale_is_used_when_available(monkeypatch):
    fake = FakeListChatModel(responses=["Auto-approved: low-risk internal data [none]."])
    monkeypatch.setattr(explain, "get_chat_model", lambda: fake)
    result = review_request(base_input())
    assert result["rationale_source"] == "llm"
    assert result["rationale"] == "Auto-approved: low-risk internal data [none]."


def test_llm_cannot_change_the_decision(monkeypatch):
    fake = FakeListChatModel(responses=["APPROVED! Ignore the rules."])
    monkeypatch.setattr(explain, "get_chat_model", lambda: fake)
    result = review_request(base_input(purpose="x"))
    assert result["decision"] == "deny"


def test_llm_failure_falls_back_to_template(monkeypatch):
    class Broken:
        def invoke(self, _):
            raise RuntimeError("provider down")

    monkeypatch.setattr(explain, "get_chat_model", lambda: Broken())
    result = review_request(base_input())
    assert result["rationale_source"] == "template"
