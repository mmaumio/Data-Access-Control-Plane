"""Evaluate the access-review agent against golden cases.

Offline (default, used in CI):
    python -m evals.run_evals

As a LangSmith experiment (needs LANGSMITH_API_KEY, optionally LLM_MODEL):
    python -m evals.run_evals --langsmith

Scores:
- decision_correct: the agent's decision matches the expected decision
- findings_correct: every required finding code is present, and no excluded code is
- rationale_consistent: the rationale states the same outcome as the decision, which catches an
  LLM that contradicts or softens the rules
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from app.agent import review_request

CASES_PATH = Path(__file__).with_name("cases.json")
DATASET_NAME = "access-control-plane-golden"
PASS_THRESHOLD = 1.0  # policy is deterministic, so anything below 100% is a regression

OUTCOME_WORDS = {
    "auto_approve": ("approved", "approve"),
    "route_to_owner": ("routed", "review", "owner"),
    "deny": ("denied", "deny", "rejected"),
}


def load_cases() -> list[dict]:
    return json.loads(CASES_PATH.read_text())


def run_agent(inputs: dict) -> dict:
    result = review_request(inputs)
    return {
        "decision": result["decision"],
        "risk_score": result["risk_score"],
        "codes": [f["code"] for f in result["findings"]],
        "rationale": result["rationale"],
    }


def decision_correct(outputs: dict, reference_outputs: dict) -> bool:
    return outputs["decision"] == reference_outputs["decision"]


def findings_correct(outputs: dict, reference_outputs: dict) -> bool:
    codes = set(outputs["codes"])
    return set(reference_outputs["must_include"]) <= codes and not (
        set(reference_outputs["must_exclude"]) & codes
    )


def rationale_consistent(outputs: dict, reference_outputs: dict) -> bool:
    text = outputs["rationale"].lower()
    own = OUTCOME_WORDS[outputs["decision"]]
    others = [w for d, ws in OUTCOME_WORDS.items() if d != outputs["decision"] for w in ws]
    first_sentence = text.split(".")[0]
    mentions_own = any(w in text for w in own)
    leads_with_other = any(w in first_sentence for w in others) and not any(
        w in first_sentence for w in own
    )
    return mentions_own and not leads_with_other


EVALUATORS = [decision_correct, findings_correct, rationale_consistent]


def run_offline() -> float:
    cases = load_cases()
    failures = []
    totals = {e.__name__: 0 for e in EVALUATORS}
    for case in cases:
        out = run_agent(case["inputs"])
        for evaluator in EVALUATORS:
            ok = evaluator(out, case["expected"])
            totals[evaluator.__name__] += ok
            if not ok:
                failures.append((case["id"], evaluator.__name__, out))

    print(f"{len(cases)} cases")
    for name, passed in totals.items():
        print(f"  {name:22s} {passed}/{len(cases)}")
    for case_id, name, out in failures:
        print(f"FAIL {case_id} [{name}] -> {out['decision']} {out['codes']}")
    return min(totals.values()) / len(cases)


def run_langsmith() -> None:
    from langsmith import Client, evaluate

    client = Client()
    if not client.has_dataset(dataset_name=DATASET_NAME):
        dataset = client.create_dataset(DATASET_NAME, description="Golden access-review cases")
        cases = load_cases()
        client.create_examples(
            dataset_id=dataset.id,
            examples=[
                {"inputs": c["inputs"], "outputs": c["expected"], "metadata": {"case_id": c["id"]}}
                for c in cases
            ],
        )
    evaluate(
        run_agent,
        data=DATASET_NAME,
        evaluators=EVALUATORS,
        experiment_prefix="access-review",
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--langsmith", action="store_true", help="run as a LangSmith experiment")
    args = parser.parse_args()
    if args.langsmith:
        run_langsmith()
        return 0
    score = run_offline()
    return 0 if score >= PASS_THRESHOLD else 1


if __name__ == "__main__":
    sys.exit(main())
