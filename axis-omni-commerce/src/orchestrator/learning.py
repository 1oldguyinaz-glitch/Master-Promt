"""Bounded, auditable collaboration for all registered agents.

Adapter results are claims until an independent verifier validates evidence.
No tool invocation, permission grant or automatic policy change occurs here.
"""
from dataclasses import dataclass
from typing import Callable
from orchestrator.state import RunStatus


@dataclass(frozen=True)
class CycleReport:
    action: str
    outcome: str
    metric: str
    learning: str
    confidence: float
    evidence_refs: tuple[str, ...]
    next_action: str
    dependencies: tuple[str, ...] = ()


def improve(engine, state, agent: str, execute: Callable, verify: Callable,
            resolve: Callable, *, max_cycles: int = 3):
    """Run authorized adapter cycles; dependency requests always go to AXIS OMNI.

    resolve(requests) returns authorized, scoped resource references, not credentials.
    verify(report) returns True only after independent acceptance checks.
    """
    if not 1 <= max_cycles <= 20:
        raise ValueError("Cycle budget must be 1–20")
    agent = engine.registry.get(agent).agent_id
    if state.status != RunStatus.RUNNING:
        raise ValueError("Only active runs may improve")
    resources = ()
    prior = None
    for cycle in range(1, max_cycles + 1):
        engine.route(state, agent, "IMPROVEMENT")
        report = execute(agent, state.objective, prior, resources)
        if state.status != RunStatus.RUNNING:
            return state
        if not isinstance(report, CycleReport) or not 0 <= report.confidence <= 1:
            raise ValueError("Invalid cycle report")
        engine.route(state, "AXIS_OMNI", "CYCLE_REPORT")
        payload = {"agent": agent, "cycle": cycle, "action": report.action,
                   "outcome": report.outcome, "metric": report.metric,
                   "learning": report.learning, "confidence": report.confidence,
                   "evidence_refs": list(report.evidence_refs),
                   "next_action": report.next_action, "dependencies": list(report.dependencies)}
        state.record("cycle_report", **payload)
        engine.db.save_run(state)
        engine._audit(state, "cycle_report", "AXIS_OMNI", payload)
        if report.dependencies:
            resources = tuple(resolve(report.dependencies) or ())
            if not resources:
                state.status = RunStatus.BLOCKED
                state.record("resource_blocked", dependencies=list(report.dependencies))
                break
            state.record("resources_routed", dependencies=list(report.dependencies))
        else:
            engine.route(state, "VERITY", "VERIFY_CYCLE")
            accepted = bool(report.evidence_refs) and verify(report) is True
            state.record("cycle_verified", accepted=accepted, agent=agent)
            engine._audit(state, "cycle_verified", "VERITY", {"accepted": accepted, "agent": agent})
            engine.route(state, "AXIS_OMNI", "NEXT_DECISION")
            if accepted and not report.next_action:
                return engine.complete(state)
        prior = report
    if state.status == RunStatus.RUNNING:
        state.status = RunStatus.BLOCKED
        state.record("retry_budget_exhausted", budget=max_cycles)
    engine.route(state, "AXIS_OMNI", "BLOCKED")
    return state
