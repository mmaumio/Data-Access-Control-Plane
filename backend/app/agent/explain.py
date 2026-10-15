"""Rationale generation: an LLM when configured, a deterministic template otherwise.

The LLM never changes the decision. It receives the decision and findings and writes a short,
reviewer-friendly explanation. If the call fails, the template is used so reviews never block.
"""

from __future__ import annotations

import logging
from functools import lru_cache

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage

from app.agent.policy import AUTO_APPROVE_MAX_RISK
from app.agent.state import ReviewState
from app.config import get_settings

log = logging.getLogger(__name__)

DECISION_TEXT = {
    "auto_approve": "Auto-approved",
    "route_to_owner": "Routed to the data owner for review",
    "deny": "Denied",
}

SYSTEM_PROMPT = (
    "You explain data-access review outcomes to reviewers at a regulated financial firm. "
    "Write 2 to 3 plain sentences. State the outcome first, then the main reasons, citing the "
    "finding codes in brackets. Never contradict or soften the decision you are given, and do "
    "not invent facts that are not in the findings."
)


@lru_cache
def get_chat_model() -> BaseChatModel | None:
    spec = get_settings().llm_model
    if not spec:
        return None
    from langchain.chat_models import init_chat_model

    return init_chat_model(spec, temperature=0)


# Short reason phrases for the one-sentence summary. Full detail lives in the findings list.
REASONS = {
    "PURPOSE_INSUFFICIENT": "the business purpose is too vague",
    "DURATION_EXCEEDS_MAX": "the requested duration is over one year",
    "WRITE_OUTSIDE_DOMAIN": "write access is limited to the owning domain",
    "LONG_DURATION": "the requested duration is long",
    "RESTRICTED_DATA": "the data is restricted",
    "WRITE_SENSITIVE": "it asks to write to sensitive data",
    "CONTAINS_PII": "it includes personal data",
    "INHERITED_SENSITIVITY": "upstream sources raise its sensitivity",
}


def _join(parts: list[str]) -> str:
    return parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1]


def template_rationale(state: ReviewState) -> str:
    """One-sentence summary of the outcome and its main reasons."""
    decision = state["decision"]
    findings = state.get("findings", [])
    head = f"{DECISION_TEXT[decision]} at risk {state['risk_score']}/100"
    severities = ("block",) if decision == "deny" else ("review", "info")
    reasons = [
        REASONS[f["code"]] for f in findings if f["severity"] in severities and f["code"] in REASONS
    ]
    if decision == "route_to_owner" and not any(f["severity"] == "review" for f in findings):
        reasons.insert(
            0, f"the risk score is above the auto-approval limit of {AUTO_APPROVE_MAX_RISK}"
        )
    if not reasons:
        return f"{head}: no policy concerns."
    return f"{head} because {_join(reasons)}."


def build_prompt(state: ReviewState) -> str:
    req, dataset = state["request"], state["dataset"]
    lines = [
        f"Decision: {DECISION_TEXT[state['decision']]}",
        f"Risk score: {state['risk_score']}/100",
        f"Dataset: {dataset['name']} (own classification {dataset['classification']}, "
        f"effective {state['effective_classification']})",
        f"Requester department: {state['requester']['department']}",
        f"Access: {req['access_level']} for {req['duration_days']} days",
        f"Stated purpose: {req['purpose']}",
        "Findings:",
    ]
    lines += [f"- [{f['code']}] ({f['severity']}) {f['message']}" for f in state["findings"]]
    return "\n".join(lines)


def generate_rationale(state: ReviewState) -> tuple[str, str]:
    model = get_chat_model()
    if model is None:
        return template_rationale(state), "template"
    try:
        reply = model.invoke([SystemMessage(SYSTEM_PROMPT), HumanMessage(build_prompt(state))])
        text = str(reply.content).strip()
        if text:
            return text, "llm"
    except Exception:  # noqa: BLE001 - any provider failure falls back to the template
        log.exception("LLM rationale failed; using template")
    return template_rationale(state), "template"
