"""LangGraph workflow for reviewing a data-access request.

    START -> resolve_lineage -> evaluate_policy --(blocking finding)--> decide -> explain -> END
                                                \\--(otherwise)------> score_risk -> decide

Every node is traced automatically in LangSmith when LANGSMITH_TRACING=true.
"""

from __future__ import annotations

from functools import lru_cache

from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from app.agent import policy
from app.agent.explain import generate_rationale
from app.agent.state import ReviewState


def resolve_lineage(state: ReviewState) -> ReviewState:
    effective, pii, raised_by = policy.resolve_lineage(state["dataset"], state.get("upstreams", []))
    return {
        "effective_classification": effective,
        "effective_pii": pii,
        "inherited_from": raised_by,
    }


def evaluate_policy(state: ReviewState) -> ReviewState:
    return {"findings": policy.evaluate_rules(state)}


def route_after_policy(state: ReviewState) -> str:
    if any(f["severity"] == "block" for f in state["findings"]):
        return "blocked"
    return "continue"


def score_risk(state: ReviewState) -> ReviewState:
    return {"risk_score": policy.score_risk(state)}


def decide(state: ReviewState) -> ReviewState:
    risk = state.get("risk_score")
    if risk is None:  # blocked path skips scoring; still record a score for the audit trail
        risk = policy.score_risk(state)
    return {"risk_score": risk, "decision": policy.decide(state["findings"], risk)}


def explain(state: ReviewState) -> ReviewState:
    text, source = generate_rationale(state)
    return {"rationale": text, "rationale_source": source}


def build_graph() -> CompiledStateGraph:
    graph = StateGraph(ReviewState)
    graph.add_node("resolve_lineage", resolve_lineage)
    graph.add_node("evaluate_policy", evaluate_policy)
    graph.add_node("score_risk", score_risk)
    graph.add_node("decide", decide)
    graph.add_node("explain", explain)

    graph.add_edge(START, "resolve_lineage")
    graph.add_edge("resolve_lineage", "evaluate_policy")
    graph.add_conditional_edges(
        "evaluate_policy", route_after_policy, {"blocked": "decide", "continue": "score_risk"}
    )
    graph.add_edge("score_risk", "decide")
    graph.add_edge("decide", "explain")
    graph.add_edge("explain", END)
    return graph.compile()


@lru_cache
def get_review_graph() -> CompiledStateGraph:
    return build_graph()


def review_request(state: ReviewState) -> ReviewState:
    """Run the full review. Input needs request, requester, dataset and upstreams."""
    return get_review_graph().invoke(
        state, config={"run_name": "access-review", "tags": ["access-control-plane"]}
    )
