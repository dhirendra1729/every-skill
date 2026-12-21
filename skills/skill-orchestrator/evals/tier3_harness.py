#!/usr/bin/env python3
"""Tier 3 Paired Behavioral Eval Harness (with_orchestrator vs baseline).

Produces grading.json + timing.json artifacts compatible with
~/.agents/skill-vault/skill-creator/scripts/aggregate_benchmark.py,
rejecting early-stopped/max-turn runs and tracking success rate vs tokens separately.

Python 3.11+ standard library only.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

EVAL_DIR = Path(__file__).resolve().parent
ORCH_ROOT = EVAL_DIR.parent
VAULT_ROOT = Path("~/.agents/skill-vault").expanduser()
AGGREGATOR = VAULT_ROOT / "skill-creator" / "scripts" / "aggregate_benchmark.py"


def validate_run_artifacts(run_dir: Path) -> tuple[bool, list[str]]:
    """Validate grading.json and timing.json, rejecting early-stopped runs."""
    errors: list[str] = []
    grading_path = run_dir / "grading.json"
    timing_path = run_dir / "timing.json"
    if not grading_path.is_file():
        return False, [f"Missing {grading_path}"]
    if not timing_path.is_file():
        return False, [f"Missing {timing_path}"]

    grading = json.loads(grading_path.read_text(encoding="utf-8"))
    timing = json.loads(timing_path.read_text(encoding="utf-8"))

    if grading.get("early_stopped") is True:
        errors.append("REJECTED: early_stopped/max-turn partial run cannot be graded as passing.")
    if "expectations" not in grading or not isinstance(grading["expectations"], list):
        errors.append("grading.json missing 'expectations' list")
    else:
        for idx, exp in enumerate(grading["expectations"]):
            for req_key in ("text", "passed", "evidence"):
                if req_key not in exp:
                    errors.append(f"expectation[{idx}] missing '{req_key}'")
    for req_t in ("total_tokens", "duration_ms"):
        if req_t not in timing:
            errors.append(f"timing.json missing '{req_t}'")
    return len(errors) == 0, errors


def summarize_paired_workspace(workspace: Path) -> dict[str, Any]:
    """Compute separate success_rate and mean_tokens metrics for with_orchestrator vs baseline."""
    buckets: dict[str, list[dict[str, Any]]] = {"with_orchestrator": [], "baseline": []}
    rejected: list[dict[str, Any]] = []

    for variant in ("with_orchestrator", "baseline"):
        for grading_file in sorted(workspace.glob(f"eval-*/{variant}/run-*/grading.json")):
            rdir = grading_file.parent
            ok, errs = validate_run_artifacts(rdir)
            if not ok:
                rejected.append({"run": str(rdir), "errors": errs})
                continue
            g = json.loads(grading_file.read_text(encoding="utf-8"))
            t = json.loads((rdir / "timing.json").read_text(encoding="utf-8"))
            exps = g["expectations"]
            passed_cnt = sum(1 for e in exps if e.get("passed") is True)
            buckets[variant].append({
                "run": str(rdir),
                "pass_rate": passed_cnt / max(1, len(exps)),
                "overall_passed": bool(g.get("overall_passed", passed_cnt == len(exps))),
                "total_tokens": int(t["total_tokens"]),
                "duration_ms": int(t["duration_ms"]),
            })

    summary: dict[str, Any] = {"rejected_runs": rejected, "variants": {}}
    for variant, runs in buckets.items():
        if not runs:
            summary["variants"][variant] = {"count": 0}
            continue
        summary["variants"][variant] = {
            "count": len(runs),
            "task_success_rate": round(sum(1 for r in runs if r["overall_passed"]) / len(runs), 4),
            "mean_assertion_pass_rate": round(sum(r["pass_rate"] for r in runs) / len(runs), 4),
            "mean_tokens_per_task": round(sum(r["total_tokens"] for r in runs) / len(runs), 1),
            "mean_duration_ms": round(sum(r["duration_ms"] for r in runs) / len(runs), 1),
        }
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description="Tier 3 paired behavioral eval harness.")
    parser.add_argument("--tasks", type=Path, default=EVAL_DIR / "behavioral_tasks.json")
    parser.add_argument("--workspace", type=Path, default=None, help="Eval iteration directory to grade/aggregate")
    parser.add_argument("--scaffold", type=Path, default=None, help="Create paired eval workspace directories")
    args = parser.parse_args()

    tasks = json.loads(args.tasks.read_text(encoding="utf-8"))
    if args.scaffold:
        ws = args.scaffold
        for task in tasks["tasks"]:
            for variant in ("with_orchestrator", "baseline"):
                rdir = ws / f"eval-{task['id']}" / variant / "run-1"
                rdir.mkdir(parents=True, exist_ok=True)
                (rdir / "task.json").write_text(json.dumps(task, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"ok": True, "scaffolded": str(ws), "task_count": len(tasks["tasks"])}, indent=2))
        return 0

    if args.workspace:
        summary = summarize_paired_workspace(args.workspace)
        if AGGREGATOR.is_file():
            summary["skill_creator_aggregator"] = str(AGGREGATOR)
        print(json.dumps(summary, indent=2))
        return 0 if not summary["rejected_runs"] else 1

    # Default: validate behavioral_tasks.json schema
    assert isinstance(tasks.get("tasks"), list) and len(tasks["tasks"]) >= 3
    for t in tasks["tasks"]:
        for key in ("id", "prompt", "expected_waves", "assertions"):
            assert key in t, f"Task missing {key}"
    print(json.dumps({"ok": True, "tasks_validated": len(tasks["tasks"]), "grader": str(ORCH_ROOT / "agents" / "grader.md")}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

