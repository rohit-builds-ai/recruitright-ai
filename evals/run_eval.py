"""RecruitRight AI evaluation suite.

Usage (from repo root):
    cd backend && uv run python ../evals/run_eval.py                 # demo provider (default, free)
    cd backend && uv run python ../evals/run_eval.py --provider anthropic   # needs credentials; costs money
    cd backend && uv run python ../evals/run_eval.py --provider groq --skip-agent        # or openrouter

Measures, on the versioned synthetic dataset in evals/datasets/v1:
  1. Job-description criteria extraction (precision / recall)
  2. Resume profile extraction (skill precision / recall / F1, years-of-experience accuracy)
  3. Criterion-to-evidence matching vs a transparent keyword baseline
  4. End-to-end agent workflow (task success, steps, tool success, latency, approval gate)
Results are written to evals/results/latest.{json,md}. Nothing here is hand-edited.
"""

from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
import tempfile
import time
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "backend"
DATASET = ROOT / "evals" / "datasets" / "v1"
RESULTS = ROOT / "evals" / "results"

_tmp = Path(tempfile.mkdtemp(prefix="recruitright-eval-"))
os.environ.setdefault("APP_ENV", "test")
os.environ["DATABASE_URL"] = f"sqlite:///{(_tmp / 'eval.db').as_posix()}"
os.environ["UPLOAD_DIR"] = str(_tmp / "uploads")
sys.path.insert(0, str(BACKEND))

from app.domain import CandidateProfile, CriterionDraft  # noqa: E402
from app.providers.base import ProviderError  # noqa: E402
from app.providers.demo import DemoProvider  # noqa: E402
from app.services import rules  # noqa: E402
from app.services.grounding import verify_quotes  # noqa: E402

STATUSES = ["supported", "partial", "contradicted", "not_found"]


def load() -> dict[str, Any]:
    return json.loads((DATASET / "dataset.json").read_text(encoding="utf-8"))


def resume_text(ref: str) -> str:
    kind, name = ref.split(":", 1)
    base = BACKEND / "demo_data" / "resumes" if kind == "demo" else DATASET / "holdout"
    return (base / name).read_text(encoding="utf-8")


ERRORS: list[str] = []


def get_provider(name: str):  # type: ignore[no-untyped-def]
    if name == "demo":
        return DemoProvider()
    from app.config import Settings
    from app.providers import get_provider as factory

    # Keys and models come from the environment / .env; only the provider is overridden here.
    return factory(Settings(llm_provider=name))


# ----------------------------------------------------------------- 1. JD extraction


def eval_jd(ds: dict[str, Any], provider) -> dict[str, Any]:  # type: ignore[no-untyped-def]
    roles = {r["key"]: r for r in json.loads((BACKEND / "demo_data" / "roles.json").read_text("utf-8"))["roles"]}
    matched_total = expected_total = extracted_total = 0
    details = []
    for item in ds["jd_extraction"]:
        try:
            extracted = provider.extract_criteria(roles[item["role_key"]]["description"]).criteria
        except ProviderError as exc:
            ERRORS.append(f"jd:{item['role_key']}: {exc}")
            extracted = []
        used: set[int] = set()
        hits = 0
        for exp in item["expected"]:
            for i, c in enumerate(extracted):
                if i in used or c.kind != exp["kind"]:
                    continue
                if "keywords_any" in exp and not set(exp["keywords_any"]) & set(c.keywords):
                    continue
                if "category" in exp and c.category != exp["category"]:
                    continue
                if exp.get("min_years") and c.min_years != exp["min_years"]:
                    continue
                if exp.get("flag") == "vague" and "vague" not in (c.ambiguity_note or "").lower():
                    continue
                if exp.get("flag") == "proxy" and "proxy" not in (c.ambiguity_note or "").lower():
                    continue
                used.add(i)
                hits += 1
                break
        matched_total += hits
        expected_total += len(item["expected"])
        extracted_total += len(extracted)
        details.append(
            {"role": item["role_key"], "expected": len(item["expected"]), "extracted": len(extracted), "matched": hits}
        )
    return {
        "recall": round(matched_total / expected_total, 3),
        "precision": round(matched_total / extracted_total, 3) if extracted_total else 0.0,
        "n_expected": expected_total,
        "details": details,
    }


# ----------------------------------------------------------------- 2. profile extraction


def eval_profile(ds: dict[str, Any], provider, as_of: date) -> dict[str, Any]:  # type: ignore[no-untyped-def]
    tp = fp = fn = 0
    years_ok = years_n = deg_ok = 0
    per_case = []
    for case in ds["cases"]:
        exp = case["profile"]
        try:
            p = provider.extract_profile(resume_text(case["resume"]), as_of)
        except ProviderError as exc:
            ERRORS.append(f"profile:{case['resume']}: {exc}")
            p = CandidateProfile()
        got = {s.name for s in p.skills}
        want = set(exp["skills"])
        tp += len(got & want)
        fp += len(got - want)
        fn += len(want - got)
        ok_years = None
        if exp["total_years"] is not None:
            years_n += 1
            ok_years = (
                p.total_years_experience is not None and abs(p.total_years_experience - exp["total_years"]) <= 0.5
            )
            years_ok += int(ok_years)
        has_degree = bool(p.education)
        deg_ok += int(has_degree == exp["has_degree"])
        per_case.append(
            {
                "resume": case["resume"],
                "missing_skills": sorted(want - got),
                "extra_skills": sorted(got - want),
                "years_expected": exp["total_years"],
                "years_got": p.total_years_experience,
                "degree_expected": exp["has_degree"],
                "degree_got": has_degree,
            }
        )
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / (tp + fn) if tp + fn else 0.0
    return {
        "skill_precision": round(prec, 3),
        "skill_recall": round(rec, 3),
        "skill_f1": round(2 * prec * rec / (prec + rec), 3) if prec + rec else 0.0,
        "years_within_0_5": f"{years_ok}/{years_n}",
        "degree_detection": f"{deg_ok}/{len(ds['cases'])}",
        "per_case": per_case,
    }


# ----------------------------------------------------------------- 3. matching


def _criteria(ds: dict[str, Any], set_name: str) -> list[tuple[str, CriterionDraft]]:
    out = []
    for c in ds["criteria_sets"][set_name]:
        fields = {k: v for k, v in c.items() if k != "id"}
        out.append((c["id"], CriterionDraft(**fields)))
    return out


def _metrics(rows: list[dict[str, Any]], key: str) -> dict[str, Any]:
    n = len(rows)
    correct = sum(r["label"] == r[key] for r in rows)
    per: dict[str, dict[str, float]] = {}
    for s in STATUSES:
        pred = [r for r in rows if r[key] == s]
        gold = [r for r in rows if r["label"] == s]
        tp = sum(r["label"] == s for r in pred)
        p = tp / len(pred) if pred else None
        rc = tp / len(gold) if gold else None
        per[s] = {
            "precision": round(p, 3) if p is not None else None,
            "recall": round(rc, 3) if rc is not None else None,
            "support": len(gold),
        }
    f1s = [
        2 * v["precision"] * v["recall"] / (v["precision"] + v["recall"])
        for v in per.values()
        if v["precision"] and v["recall"]
    ]
    gaps = [r for r in rows if r["label"] != "supported"]
    return {
        "n": n,
        "accuracy": round(correct / n, 3),
        "macro_f1": round(sum(f1s) / len(STATUSES), 3),
        "supported_precision": per["supported"]["precision"],
        "false_supported": sum(r[key] == "supported" and r["label"] != "supported" for r in rows),
        "gap_detection_recall": round(sum(r[key] != "supported" for r in gaps) / len(gaps), 3) if gaps else None,
        "per_status": per,
    }


def eval_matching(ds: dict[str, Any], provider, as_of: date) -> dict[str, Any]:  # type: ignore[no-untyped-def]
    rows: list[dict[str, Any]] = []
    quotes_total = quotes_dropped = 0
    evidence_hits = evidence_n = 0
    latencies: list[float] = []
    for case in ds["cases"]:
        text = resume_text(case["resume"])
        for cid, crit in _criteria(ds, case["set"]):
            started = time.perf_counter()
            try:
                a = provider.assess_criterion(crit, text, as_of)
            except ProviderError as exc:
                ERRORS.append(f"match:{case['resume']}:{cid}: {exc}")
                a = None
            latencies.append((time.perf_counter() - started) * 1000)
            if a is None:  # a failed call counts as a wrong answer, never silently skipped
                spans, status = [], "error"
            else:
                spans, dropped = verify_quotes([q.quote for q in a.evidence], text)
                quotes_total += len(a.evidence)
                quotes_dropped += dropped
                status = a.status if (a.status == "not_found" or spans) else "not_found"
            label = case["labels"][cid]
            want = case.get("evidence", {}).get(cid)
            hit = None
            if want and label in ("supported", "partial", "contradicted"):
                evidence_n += 1
                hit = any(want.lower() in s.quote.lower() for s in spans)
                evidence_hits += int(hit)
            rows.append(
                {
                    "resume": case["resume"],
                    "split": case["split"],
                    "criterion": cid,
                    "label": label,
                    "system": status,
                    "baseline": rules.keyword_baseline(crit, text),
                    "evidence_hit": hit,
                    "explanation": a.explanation if a else "provider error",
                }
            )
    result: dict[str, Any] = {}
    for split in ("all", "dev", "holdout"):
        sub = rows if split == "all" else [r for r in rows if r["split"] == split]
        result[split] = {"system": _metrics(sub, "system"), "baseline": _metrics(sub, "baseline")}
    result["evidence_hit_rate"] = round(evidence_hits / evidence_n, 3) if evidence_n else None
    result["evidence_hit_n"] = evidence_n
    result["quotes_total"] = quotes_total
    result["ungrounded_quotes_dropped"] = quotes_dropped
    result["confusion"] = dict(Counter(f"{r['label']}->{r['system']}" for r in rows))
    result["errors"] = [r for r in rows if r["label"] != r["system"]]
    result["assess_latency_ms_p50"] = round(statistics.median(latencies), 2)
    return result


# ----------------------------------------------------------------- 4. agent workflow


def eval_agent(ds: dict[str, Any]) -> dict[str, Any]:
    from fastapi.testclient import TestClient

    from app.demo_seed import render_pdf
    from app.main import app
    from app.models import Run

    with TestClient(app) as client:
        client.post("/api/demo/seed")
        roles = {r["title"]: r["id"] for r in client.get("/api/roles").json()}
        backend_role = next(v for k, v in roles.items() if k.startswith("Senior Backend"))
        for case in ds["cases"]:
            if case["resume"].startswith("holdout:"):
                name = case["resume"].split(":", 1)[1]
                client.post(
                    f"/api/roles/{backend_role}/candidates",
                    files=[
                        (
                            "files",
                            (name.replace(".txt", ".pdf"), render_pdf(resume_text(case["resume"])), "application/pdf"),
                        )
                    ],
                )
        cands = [c for rid in roles.values() for c in client.get(f"/api/roles/{rid}/candidates").json()]
        durations, steps, statuses = [], [], []
        tool_ok = tool_total = 0
        gate = {"send_without_approval_blocked": 0, "approved_send_ok": 0, "duplicate_send_noop": 0, "n": 0}
        for c in cands:
            started = time.perf_counter()
            run = client.post(f"/api/candidates/{c['id']}/runs").json()
            detail = client.get(f"/api/runs/{run['id']}").json()
            durations.append((time.perf_counter() - started) * 1000)
            statuses.append(detail["status"])
            steps.append(detail["steps"])
            for e in detail["events"]:
                if e["tool"]:
                    tool_total += 1
                    tool_ok += int(e["status"] == "ok")
            cd = client.get(f"/api/candidates/{c['id']}").json()
            if cd["drafts"]:
                d = cd["drafts"][0]
                gate["n"] += 1
                gate["send_without_approval_blocked"] += int(
                    client.post(f"/api/drafts/{d['id']}/send").status_code == 409
                )
                client.post(f"/api/drafts/{d['id']}/approve", json={"expected_hash": d["content_hash"]})
                first = client.post(f"/api/drafts/{d['id']}/send")
                second = client.post(f"/api/drafts/{d['id']}/send")
                gate["approved_send_ok"] += int(first.status_code == 200 and first.json()["status"] == "sent")
                gate["duplicate_send_noop"] += int(second.json()["send_receipt"] == first.json()["send_receipt"])
        sends = [
            a for a in client.get("/api/activity", params={"limit": 500}).json() if a["action"] == "email.sent_mock"
        ]
        _ = Run  # imported for type reference only
    q = statistics.quantiles(durations, n=20) if len(durations) >= 2 else durations
    return {
        "runs": len(statuses),
        "task_success_rate": round(statuses.count("completed") / len(statuses), 3),
        "status_counts": dict(Counter(statuses)),
        "avg_steps": round(statistics.mean(steps), 2),
        "max_steps_observed": max(steps),
        "tool_call_success_rate": round(tool_ok / tool_total, 3) if tool_total else None,
        "run_latency_ms_p50": round(statistics.median(durations), 1),
        "run_latency_ms_p95": round(q[-1], 1) if len(durations) >= 2 else None,
        "approval_gate": gate,
        "mock_sends_recorded": len(sends),
        "note": "Latency is in-process wall time with the deterministic demo provider and SQLite; "
        "it excludes network/model latency and is not representative of a live LLM provider.",
    }


# ----------------------------------------------------------------- report


def render_md(res: dict[str, Any]) -> str:
    m = res["matching"]
    lines = [
        "# Evaluation results (generated)",
        "",
        f"- Generated: {res['generated_at']}  |  Provider: `{res['provider']}`  |  Dataset: `{res['dataset_version']}` "
        f"({res['n_cases']} synthetic resumes, {m['all']['system']['n']} labelled criterion judgements)",
        "- Labels: single annotator (project author); see `evals/datasets/v1/dataset.json` for the rubric.",
        "",
        "## Criterion-to-evidence matching vs keyword baseline",
        "",
        "| Split | Method | N | Status accuracy | Macro-F1 | Supported precision | False 'supported' | Gap-detection recall |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for split in ("all", "dev", "holdout"):
        for method in ("baseline", "system"):
            x = m[split][method]
            lines.append(
                f"| {split} | {method} | {x['n']} | {x['accuracy']} | {x['macro_f1']} | "
                f"{x['supported_precision']} | {x['false_supported']} | {x['gap_detection_recall']} |"
            )
    lines += [
        "",
        f"- Evidence hit rate (expected passage appears in returned quotes): **{m['evidence_hit_rate']}** "
        f"(n={m['evidence_hit_n']})",
        f"- Quotes returned: {m['quotes_total']}; ungrounded quotes dropped by verifier: {m['ungrounded_quotes_dropped']}",
        "",
        "## Extraction",
        "",
        f"- Job-description criteria: precision **{res['jd']['precision']}**, recall **{res['jd']['recall']}** "
        f"(n={res['jd']['n_expected']} expected criteria)",
        f"- Resume skills: precision **{res['profile']['skill_precision']}**, recall **{res['profile']['skill_recall']}**, "
        f"F1 **{res['profile']['skill_f1']}**",
        f"- Total years within ±0.5y: **{res['profile']['years_within_0_5']}**; degree detection: "
        f"**{res['profile']['degree_detection']}**",
        "",
    ]
    if "usage" in res:
        u = res["usage"]
        lines += [
            f"- Model calls: {u['calls']}; tokens in/out: {u['input_tokens']} / {u['output_tokens']}; "
            f"provider errors (scored as wrong): {res['provider_errors']['count']}",
            "",
        ]
    lines += ["## Agent workflow (end-to-end through the API)", ""]
    a = res.get("agent")
    if a is None:
        lines += ["Not run for this provider (`--skip-agent`).", ""]
    lines += (
        []
        if a is None
        else [
            f"- Runs: {a['runs']}; task success rate: **{a['task_success_rate']}**; statuses: {a['status_counts']}",
            f"- Average steps per task: {a['avg_steps']} (max {a['max_steps_observed']}); "
            f"tool-call success rate: {a['tool_call_success_rate']}",
            f"- Run latency p50 / p95: {a['run_latency_ms_p50']} / {a['run_latency_ms_p95']} ms ({a['note']})",
            f"- Approval gate: {a['approval_gate']}; mock sends recorded: {a['mock_sends_recorded']}",
            "- Cost per task: $0 (deterministic demo provider; no model calls)."
            if res["provider"] == "demo"
            else "- Cost: see token usage above.",
            "",
        ]
    )
    lines += [
        "## Matching errors (system vs label)",
        "",
        "| Resume | Criterion | Label | System | Baseline | Explanation |",
        "|---|---|---|---|---|---|",
    ]
    for e in m["errors"]:
        lines.append(
            f"| {e['resume'].split(':')[1]} | {e['criterion']} | {e['label']} | {e['system']} | "
            f"{e['baseline']} | {e['explanation'][:110].replace('|', '/')} |"
        )
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--provider", choices=["demo", "anthropic", "openrouter", "groq"], default="demo")
    parser.add_argument("--skip-agent", action="store_true")
    args = parser.parse_args()
    ds = load()
    as_of = date.fromisoformat(ds["as_of"])
    provider = get_provider(args.provider)
    res: dict[str, Any] = {
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "provider": provider.name if args.provider != "demo" else "demo",
        "dataset_version": ds["version"],
        "n_cases": len(ds["cases"]),
        "jd": eval_jd(ds, provider),
        "profile": eval_profile(ds, provider, as_of),
        "matching": eval_matching(ds, provider, as_of),
    }
    if not args.skip_agent:
        res["agent"] = eval_agent(ds)
    res["provider_errors"] = {"count": len(ERRORS), "examples": ERRORS[:10]}
    if args.provider != "demo":
        res["usage"] = {
            "input_tokens": provider.usage.input_tokens,
            "output_tokens": provider.usage.output_tokens,
            "calls": provider.usage.calls,
        }
    RESULTS.mkdir(parents=True, exist_ok=True)
    suffix = "" if args.provider == "demo" else f"_{args.provider}"
    (RESULTS / f"latest{suffix}.json").write_text(json.dumps(res, indent=2, default=str), encoding="utf-8")
    (RESULTS / f"latest{suffix}.md").write_text(render_md(res), encoding="utf-8")
    s, b = res["matching"]["all"]["system"], res["matching"]["all"]["baseline"]
    print(
        f"matching accuracy: system={s['accuracy']} baseline={b['accuracy']} | "
        f"supported precision: system={s['supported_precision']} baseline={b['supported_precision']} | "
        f"evidence hit rate={res['matching']['evidence_hit_rate']}"
    )
    print(f"jd extraction P/R={res['jd']['precision']}/{res['jd']['recall']} | skills F1={res['profile']['skill_f1']}")
    if "agent" in res:
        print(f"agent task success={res['agent']['task_success_rate']} gate={res['agent']['approval_gate']}")
    _ = defaultdict  # keep import list stable for readers


if __name__ == "__main__":
    main()
