"""Bounded UI/UX review loop; external implementation and browser evidence are supplied by adapters."""
from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
from typing import Callable
import argparse
import json

from agents.registry import AgentRegistry
from runtime import Event, build_default_runtime

CRITERIA = (
    "offer_and_scope", "photo_assets", "before_after_screenshots",
    "responsive_browser_checks", "functional_interactions", "accessibility_checks",
)
MAX_ATTEMPTS = 3
STATES = {"pass", "fail", "unknown"}
METRICS = ("audit_submission_rate", "redesign_click_through", "mobile_task_completion")


def validate_review(review: dict) -> dict:
    result = {}
    for key in CRITERIA:
        item = review.get(key, {})
        status = item.get("status", "unknown")
        evidence = item.get("evidence", "")
        if status not in STATES:
            raise ValueError(f"Invalid status for {key}")
        if status != "unknown" and not evidence.strip():
            status = "unknown"
        result[key] = {"status": status, "evidence": evidence}
    return result


def run_loop(project: str, reviewer: Callable[[int, tuple[str, ...]], dict],
             revise: Callable[[tuple[str, ...]], bool] | None = None) -> dict:
    """Run a deterministic review. A reviewer supplies evidence; a revision adapter is optional.

    Never assume a handoff executes a model or that an unknown check passed.
    Unknown evidence escalates immediately. Failed criteria get at most 3 reviews.
    An absent revision adapter stops at an actionable handoff.
    """
    root = Path(__file__).resolve().parents[1]
    registry = AgentRegistry(root)
    registry.prompt("A14")
    rt = build_default_runtime()
    attempts = []
    pending = CRITERIA
    status = "blocked"
    next_action = "owner_review"
    def route(attempt: int, index: int, agent: str, action: str) -> None:
        receipt = rt.ingest(Event(project, "agent_handoff",
            {"to_agent": agent, "requested_action": action},
            idempotency_key=f"{project}:{attempt}:{index}", hop_count=index))
        if receipt.status != "executed":
            raise RuntimeError(f"Route failed: {receipt.status}")
    for attempt in range(1, MAX_ATTEMPTS + 1):
        route(attempt, 0, "AXIS_OMNI", "review_intake")
        route(attempt, 1, "DIRECTOR", "creative_brief")
        route(attempt, 2, "A14", "design_and_review_failed_criteria")
        route(attempt, 3, "AXIS", "implementation_evidence")
        raw = reviewer(attempt, pending)
        checks = validate_review(raw)
        route(attempt, 4, "VERITY", "validate_review_evidence")
        failed = tuple(k for k,v in checks.items() if v["status"] == "fail")
        unknown = tuple(k for k,v in checks.items() if v["status"] == "unknown")
        route(attempt, 5, "BEACON", "measure_or_mark_unknown")
        route(attempt, 6, "AXIS_OMNI", "decide_next_state")
        attempts.append({"attempt": attempt, "checks": checks,
                         "failed": list(failed), "unknown": list(unknown)})
        if not failed and not unknown:
            status, next_action = "review_passed", "owner_release_decision"
            break
        if unknown:
            status, next_action = "blocked_missing_evidence", "collect_missing_evidence"
            break
        if attempt == MAX_ATTEMPTS:
            status, next_action = "blocked_attempt_limit", "owner_review"
            break
        if revise is None or not revise(failed):
            status, next_action = "revision_required", "route_failed_criteria_to_A14_AXIS"
            break
        pending = failed
    return {"objective": project, "status_or_bottleneck": status,
            "evidence_or_output": attempts, "confidence": "limited_to_supplied_evidence",
            "next_action": next_action, "dependencies": attempts[-1]["unknown"],
            "metrics": {metric: None for metric in METRICS},
            "receipts": [asdict(r) for r in rt.receipts],
            "external_actions_performed": False}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project")
    parser.add_argument("evidence", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    evidence = json.loads(args.evidence.read_text(encoding="utf-8"))
    report = run_loop(args.project, lambda attempt, pending: evidence)
    content = json.dumps(report, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(content, encoding="utf-8")
    print(content, end="")


if __name__ == "__main__":
    main()
