"""Run the golden eval set as part of the regression suite."""

import pytest

from evals.run_evals import EVALUATORS, load_cases, run_agent

CASES = load_cases()


@pytest.mark.parametrize("case", CASES, ids=[c["id"] for c in CASES])
def test_golden_case(case):
    out = run_agent(case["inputs"])
    failed = [e.__name__ for e in EVALUATORS if not e(out, case["expected"])]
    assert not failed, f"{failed}: got {out['decision']} {out['codes']}"


def test_rationale_check_catches_a_contradicting_llm():
    from evals.run_evals import rationale_consistent

    out = {"decision": "deny", "rationale": "Approved. The request looks fine."}
    assert rationale_consistent(out, {}) is False
