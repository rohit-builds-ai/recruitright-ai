"""LangGraph analysis workflow for one candidate.

    START -> ensure_criteria -> parse_resume -> match_candidate
          -> generate_questions -> draft_email -> finalize -> END

Every node can route straight to `finalize` when the run is halted (fatal tool
failure or step budget exhausted). The graph is acyclic, and `recursion_limit`
plus the ToolRunner step budget give two independent loop guards. The graph
never sends anything: the final state of a run is "completed" with a draft
awaiting human approval.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph
from sqlalchemy.orm import Session

from app.agent import tools
from app.agent.runner import StepLimitExceeded, ToolFailed, ToolRunner
from app.models import Run
from app.providers.base import Provider
from app.services import audit

log = logging.getLogger("recruitright.agent")

NODE_ORDER = ["ensure_criteria", "parse_resume", "match_candidate", "generate_questions", "draft_email"]


class RunState(TypedDict, total=False):
    run_id: str
    role_id: str
    candidate_id: str
    completed: list[str]
    warnings: list[str]
    halted: str | None
    draft_id: str | None
    match_counts: dict[str, int]


@dataclass
class RunContext:
    db: Session
    provider: Provider
    runner: ToolRunner
    as_of: date
    run: Run


def build_graph(ctx: RunContext):  # type: ignore[no-untyped-def]
    def guarded(name: str, fn):  # type: ignore[no-untyped-def]
        def node(state: RunState) -> RunState:
            try:
                update = fn(state)
            except StepLimitExceeded as exc:
                return {"halted": f"Step budget exhausted at {name}: {exc}"}
            except ToolFailed as exc:
                return {"halted": f"{name} failed: {exc.message}"}
            done = list(state.get("completed", [])) + [name]
            return {**update, "completed": done}

        return node

    def ensure_criteria(state: RunState) -> RunState:
        n = tools.extract_role_criteria(ctx.db, ctx.runner, ctx.provider, tools.RoleInput(role_id=state["role_id"]))
        if n == 0:
            raise ToolFailed("extract_role_criteria", "The role has no criteria; add at least one.")
        return {}

    def parse_resume(state: RunState) -> RunState:
        profile = tools.parse_resume(
            ctx.db,
            ctx.runner,
            ctx.provider,
            tools.CandidateInput(candidate_id=state["candidate_id"]),
            ctx.as_of,
            force=True,  # every run is an explicit recruiter request; never reuse a stale profile
        )
        return {"warnings": list(state.get("warnings", [])) + profile.warnings}

    def match_candidate(state: RunState) -> RunState:
        result = tools.match_candidate(
            ctx.db,
            ctx.runner,
            ctx.provider,
            tools.RoleCandidateInput(role_id=state["role_id"], candidate_id=state["candidate_id"]),
            ctx.as_of,
            ctx.run.id,
        )
        warnings = list(state.get("warnings", []))
        if result["failed_criteria"]:
            warnings.append(f"{len(result['failed_criteria'])} criterion assessment(s) failed and were skipped.")
        if result["dropped_claims"]:
            warnings.append(f"{result['dropped_claims']} unverifiable quote(s) were discarded.")
        return {"match_counts": result["counts"], "warnings": warnings}

    def generate_questions(state: RunState) -> RunState:
        tools.generate_interview_questions(
            ctx.db,
            ctx.runner,
            ctx.provider,
            tools.RoleCandidateInput(role_id=state["role_id"], candidate_id=state["candidate_id"]),
        )
        return {}

    def draft_email(state: RunState) -> RunState:
        draft_id = tools.draft_followup_email(
            ctx.db, ctx.runner, ctx.provider, tools.DraftInput(candidate_id=state["candidate_id"])
        )
        return {"draft_id": draft_id}

    def finalize(state: RunState) -> RunState:
        return {}

    g = StateGraph(RunState)
    impls = {
        "ensure_criteria": ensure_criteria,
        "parse_resume": parse_resume,
        "match_candidate": match_candidate,
        "generate_questions": generate_questions,
        "draft_email": draft_email,
    }
    for name in NODE_ORDER:
        g.add_node(name, guarded(name, impls[name]))
    g.add_node("finalize", finalize)
    g.add_edge(START, NODE_ORDER[0])
    for cur, nxt in zip(NODE_ORDER, NODE_ORDER[1:] + ["finalize"], strict=True):
        g.add_conditional_edges(
            cur,
            lambda s, nxt=nxt: "finalize" if s.get("halted") else nxt,
            {nxt: nxt, "finalize": "finalize"} if nxt != "finalize" else {"finalize": "finalize"},
        )
    g.add_edge("finalize", END)
    return g.compile()


def execute_run(
    db: Session,
    run: Run,
    provider: Provider,
    *,
    timeout_s: float,
    max_retries: int,
    as_of: date | None = None,
    actor: str = "system",
) -> Run:
    """Run the graph synchronously and persist the final status. Never raises for tool failures."""
    runner = ToolRunner(db, run, timeout_s=timeout_s, max_retries=max_retries)
    ctx = RunContext(db=db, provider=provider, runner=runner, as_of=as_of or date.today(), run=run)
    run.status = "running"
    db.commit()
    initial: RunState = {
        "run_id": run.id,
        "role_id": run.role_id,
        "candidate_id": run.candidate_id,
        "completed": [],
        "warnings": [],
        "halted": None,
    }
    try:
        graph = build_graph(ctx)
        final: dict[str, Any] = graph.invoke(initial, config={"recursion_limit": len(NODE_ORDER) + 4})
    except Exception as exc:  # noqa: BLE001 - graph-level failure is recorded, not raised
        log.exception("run_crashed", extra={"run_id": run.id})
        final = {**initial, "halted": f"Workflow error: {type(exc).__name__}"}

    halted = final.get("halted")
    completed = final.get("completed", [])
    warnings = final.get("warnings", [])
    if halted:
        run.status = "partial" if "match_candidate" in completed else "failed"
        run.error = str(halted)[:500]
    else:
        run.status = "partial" if any("failed" in w for w in warnings) else "completed"
    run.summary = {
        "completed_nodes": completed,
        "warnings": warnings[:20],
        "match_counts": final.get("match_counts"),
        "draft_id": final.get("draft_id"),
        "usage": {
            "input_tokens": provider.usage.input_tokens,
            "output_tokens": provider.usage.output_tokens,
            "model_calls": provider.usage.calls,
        },
    }
    run.finished_at = datetime.now(UTC)
    runner.note(
        "finalize",
        "ok" if run.status == "completed" else "error",
        {"status": run.status, "steps": run.steps},
        run.error,
    )
    audit.record(db, actor, f"run.{run.status}", "run", run.id, candidate_id=run.candidate_id, steps=run.steps)
    db.commit()
    db.refresh(run)
    return run
