#!/usr/bin/env python3
"""Tier 2 Deterministic Routing Eval Suite (<5s, zero LLM cost).

Assertions:
  - >= 95.0% Rank-1 accuracy across 100+ messy developer prompts
  - 0% false triggers on destructive skills & near-miss stays-quiet negative cases
  - Mean query latency < 5.0 ms (target < 2.0 ms)

Python 3.11+ standard library only.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

EVAL_DIR = Path(__file__).resolve().parent
ORCH_ROOT = EVAL_DIR.parent
SCRIPTS_DIR = ORCH_ROOT / "scripts"
REFS_DIR = ORCH_ROOT / "references"
sys.path.insert(0, str(SCRIPTS_DIR))

from match_skills import load_conflict_matrix, resolve_dag, score_skills  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Tier 2 deterministic routing benchmark.")
    parser.add_argument("--cases", type=Path, default=EVAL_DIR / "routing_cases.json")
    parser.add_argument("--registry", type=Path, default=REFS_DIR / "registry.json")
    parser.add_argument("--conflict-matrix", type=Path, default=REFS_DIR / "conflict-matrix.md")
    parser.add_argument("--min-rank1", type=float, default=0.95)
    parser.add_argument("--max-latency-ms", type=float, default=5.0)
    args = parser.parse_args()

    registry = json.loads(args.registry.read_text(encoding="utf-8"))
    reg_by_id = {s["id"]: s for s in registry["skills"]}
    matrix = load_conflict_matrix(args.conflict_matrix)
    cases_data = json.loads(args.cases.read_text(encoding="utf-8"))

    positives = cases_data["positive_cases"]
    negatives = cases_data["negative_cases"]

    pos_pass = 0
    pos_failures = []
    latencies_ms: list[float] = []

    for case in positives:
        q = case["query"]
        stack = set(case.get("stack", [])) or None
        expected = case["expected"]
        expected_set = set(expected) if isinstance(expected, list) else {expected}

        t0 = time.perf_counter()
        cands = score_skills(q, registry, repo_stacks=stack, top_k=5)
        elapsed = (time.perf_counter() - t0) * 1000.0
        latencies_ms.append(elapsed)

        top1 = cands[0]["id"] if cands else None
        if top1 in expected_set:
            pos_pass += 1
        else:
            pos_failures.append({
                "query": q,
                "expected": sorted(expected_set),
                "got_top3": [(c["id"], c["score"], c["tfidf"]) for c in cands[:3]],
            })

    neg_pass = 0
    destructive_fp = 0
    neg_failures = []
    for case in negatives:
        q = case["query"]
        stack = set(case.get("stack", [])) or None
        forbidden = set(case.get("must_not_trigger", []))

        t0 = time.perf_counter()
        cands = score_skills(q, registry, repo_stacks=stack, top_k=5)
        dag = resolve_dag(cands, reg_by_id, matrix)
        latencies_ms.append((time.perf_counter() - t0) * 1000.0)

        selected = set(dag["selected"])
        bad_destructive = [
            sid for sid in selected
            if reg_by_id.get(sid, {}).get("invocation_policy") == "destructive"
        ]
        if bad_destructive:
            destructive_fp += 1

        if case.get("expect_quiet"):
            ok = len(selected) == 0 and not bad_destructive
        else:
            ok = not selected.intersection(forbidden) and not bad_destructive

        if ok:
            neg_pass += 1
        else:
            neg_failures.append({
                "query": q,
                "selected": sorted(selected),
                "forbidden": sorted(forbidden),
                "bad_destructive": bad_destructive,
                "top2": [(c["id"], c["score"], c["tfidf"]) for c in cands[:2]],
            })

    rank1_acc = pos_pass / max(1, len(positives))
    mean_ms = sum(latencies_ms) / max(1, len(latencies_ms))
    p95_ms = sorted(latencies_ms)[int(0.95 * (len(latencies_ms) - 1))] if latencies_ms else 0.0

    report = {
        "positive_total": len(positives),
        "positive_rank1_passed": pos_pass,
        "rank1_accuracy": round(rank1_acc, 4),
        "negative_total": len(negatives),
        "negative_passed": neg_pass,
        "destructive_false_triggers": destructive_fp,
        "mean_latency_ms": round(mean_ms, 3),
        "p95_latency_ms": round(p95_ms, 3),
        "pos_failures": pos_failures[:15],
        "neg_failures": neg_failures[:15],
    }
    print(json.dumps(report, indent=2))

    ok_all = (
        rank1_acc >= args.min_rank1
        and destructive_fp == 0
        and len(neg_failures) == 0
        and mean_ms <= args.max_latency_ms
    )
    return 0 if ok_all else 1


if __name__ == "__main__":
    raise SystemExit(main())

