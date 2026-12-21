#!/usr/bin/env python3
"""Atomic dual-artifact checkpoint manager (.orchestrator/state.md + contract.json)
and disposable-branch git rollback helper.

Python 3.11+ standard library only.
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def atomic_write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(content)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_name, path)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


def atomic_write_json(path: Path, payload: Any) -> None:
    atomic_write_text(path, json.dumps(payload, indent=2, ensure_ascii=False) + "\n")


def render_state_md(contract: dict[str, Any]) -> str:
    lines: list[str] = [
        f"# Orchestrator State: `{contract['task_id']}`",
        "",
        f"- **Updated**: {contract['updated_at']}",
        f"- **Current Wave**: {contract.get('current_wave', 0)}",
        f"- **Status**: `{contract.get('status', 'initialized')}`",
        f"- **Branch**: `{contract.get('git_branch') or 'untracked'}`",
        f"- **Last Commit**: `{contract.get('last_commit') or 'none'}`",
        "",
        "## Objective (Original Spec — Re-read Every Wave)",
        contract["objective"],
        "",
        "## Criteria Status (Default-FAIL — Authoritative Source: `contract.json`)",
    ]
    for c in contract.get("criteria", []):
        mark = "x" if c["passes"] else " "
        ev = f" — evidence: `{c['evidence']}` (by `{c['evaluator_id']}`)" if c.get("evidence") else ""
        lines.append(f"- [{mark}] `{c['id']}` ({c['status']}): {c['text']}{ev}")

    lines.extend(["", "## Active / Completed Waves"])
    for w in contract.get("waves", []):
        lines.append(
            f"- Wave {w['wave']} (`{w['status']}`): skills={', '.join(w['skills'])} "
            f"(retries={w.get('retries', 0)}, updated={w['updated_at']})"
        )
    if not contract.get("waves"):
        lines.append("- None yet.")

    lines.extend(["", "## Architectural Decisions"])
    for d in contract.get("decisions", []):
        lines.append(f"- [{d['timestamp']}] {d['note']}")
    if not contract.get("decisions"):
        lines.append("- None recorded.")

    lines.extend(["", "## Rejected Approaches & Vetoes (Durable Across Compaction)"])
    for v in contract.get("rejected_approaches", []):
        lines.append(f"- [{v['timestamp']}] **VETO**: {v['reason']}")
    if not contract.get("rejected_approaches"):
        lines.append("- None recorded.")

    lines.extend(["", "## Open Blockers"])
    for b in contract.get("blockers", []):
        lines.append(f"- {b}")
    if not contract.get("blockers"):
        lines.append("- None.")

    lines.append("")
    return "\n".join(lines)


def load_contract(orch_dir: Path) -> dict[str, Any]:
    cpath = orch_dir / "contract.json"
    if not cpath.is_file():
        raise FileNotFoundError(f"Contract not initialized: {cpath}")
    return json.loads(cpath.read_text(encoding="utf-8"))


def save_dual(orch_dir: Path, contract: dict[str, Any]) -> None:
    contract["updated_at"] = utc_now()
    atomic_write_json(orch_dir / "contract.json", contract)
    atomic_write_text(orch_dir / "state.md", render_state_md(contract))


def cmd_init(args: argparse.Namespace) -> int:
    orch_dir = Path(args.dir)
    criteria = []
    for idx, text in enumerate(args.criterion or ["Executable verification check passes"], start=1):
        criteria.append({
            "id": f"c{idx}",
            "text": text,
            "passes": False,  # Strict Default-FAIL contract
            "status": "pending",
            "command": None,
            "exit_code": None,
            "evidence": None,
            "evaluator_id": None,
        })

    branch = None
    try:
        res = subprocess.run(
            ["git", "rev-parse", "--abbrev-ref", "HEAD"],
            capture_output=True, text=True, timeout=5, check=False,
        )
        if res.returncode == 0:
            branch = res.stdout.strip()
    except Exception:
        pass

    contract: dict[str, Any] = {
        "schema_version": "1.0.0",
        "task_id": re.sub(r"[^a-zA-Z0-9._-]+", "-", args.task_id).strip("-") or "task",
        "author_id": args.author_id,
        "objective": args.objective,
        "status": "initialized",
        "current_wave": 0,
        "max_retries": 3,
        "git_branch": branch,
        "last_commit": None,
        "created_at": utc_now(),
        "updated_at": utc_now(),
        "criteria": criteria,
        "waves": [],
        "decisions": [],
        "rejected_approaches": [],
        "blockers": [],
    }
    save_dual(orch_dir, contract)
    print(json.dumps({"ok": True, "contract": str(orch_dir / "contract.json"), "state": str(orch_dir / "state.md")}))
    return 0


def cmd_intent(args: argparse.Namespace) -> int:
    orch_dir = Path(args.dir)
    contract = load_contract(orch_dir)
    skills = [s.strip() for s in args.skills.split(",") if s.strip()]
    wave_num = int(args.wave)

    existing = next((w for w in contract["waves"] if w["wave"] == wave_num), None)
    if existing:
        existing["retries"] = int(existing.get("retries", 0)) + 1
        if existing["retries"] > int(contract.get("max_retries", 3)):
            print(
                json.dumps({
                    "ok": False,
                    "error": f"Wave {wave_num} exceeded max retries ({contract.get('max_retries', 3)}). Escalate to user.",
                }),
                file=sys.stderr,
            )
            return 2
        existing["status"] = "in_progress"
        existing["skills"] = skills or existing["skills"]
        existing["updated_at"] = utc_now()
    else:
        contract["waves"].append({
            "wave": wave_num,
            "skills": skills,
            "status": "in_progress",
            "retries": 0,
            "updated_at": utc_now(),
        })

    contract["current_wave"] = wave_num
    contract["status"] = "in_progress"
    save_dual(orch_dir, contract)
    print(json.dumps({"ok": True, "wave": wave_num, "status": "in_progress"}))
    return 0


def cmd_verify(args: argparse.Namespace) -> int:
    orch_dir = Path(args.dir)
    contract = load_contract(orch_dir)

    if args.evaluator_id == contract.get("author_id"):
        print(
            json.dumps({
                "ok": False,
                "error": "Self-grading forbidden: evaluator_id must differ from author_id.",
            }),
            file=sys.stderr,
        )
        return 2

    if int(args.exit_code) != 0 or not args.evidence.strip():
        print(
            json.dumps({
                "ok": False,
                "error": "Cannot flip passes=true without exit_code==0 and non-empty evidence.",
            }),
            file=sys.stderr,
        )
        return 2

    target = next((c for c in contract["criteria"] if c["id"] == args.criterion_id), None)
    if not target:
        print(json.dumps({"ok": False, "error": f"Criterion '{args.criterion_id}' not found."}), file=sys.stderr)
        return 1

    target["passes"] = True
    target["status"] = "verified"
    target["command"] = args.command
    target["exit_code"] = 0
    target["evidence"] = args.evidence.strip()
    target["evaluator_id"] = args.evaluator_id

    for w in contract.get("waves", []):
        if w["wave"] == contract.get("current_wave") and w["status"] == "in_progress":
            w["status"] = "verified"
            w["updated_at"] = utc_now()

    if all(c["passes"] for c in contract["criteria"]):
        contract["status"] = "verified"

    save_dual(orch_dir, contract)
    print(json.dumps({"ok": True, "criterion_id": args.criterion_id, "all_passed": contract["status"] == "verified"}))
    return 0


def cmd_veto(args: argparse.Namespace) -> int:
    orch_dir = Path(args.dir)
    contract = load_contract(orch_dir)
    contract.setdefault("rejected_approaches", []).append({
        "timestamp": utc_now(),
        "reason": args.reason.strip(),
    })
    save_dual(orch_dir, contract)
    print(json.dumps({"ok": True, "veto_count": len(contract["rejected_approaches"])}))
    return 0


def cmd_decision(args: argparse.Namespace) -> int:
    orch_dir = Path(args.dir)
    contract = load_contract(orch_dir)
    contract.setdefault("decisions", []).append({
        "timestamp": utc_now(),
        "note": args.note.strip(),
    })
    save_dual(orch_dir, contract)
    print(json.dumps({"ok": True, "decision_count": len(contract["decisions"])}))
    return 0


def cmd_git_commit(args: argparse.Namespace) -> int:
    orch_dir = Path(args.dir)
    contract = load_contract(orch_dir)

    if args.ensure_branch:
        target_branch = f"orchestrator/{contract['task_id']}"
        cur = subprocess.run(["git", "rev-parse", "--abbrev-ref", "HEAD"], capture_output=True, text=True, check=False)
        if cur.returncode == 0 and cur.stdout.strip() != target_branch:
            # Create or switch disposable branch without destroying work
            sw = subprocess.run(["git", "checkout", "-b", target_branch], capture_output=True, text=True, check=False)
            if sw.returncode != 0:
                subprocess.run(["git", "checkout", target_branch], capture_output=True, text=True, check=False)
            contract["git_branch"] = target_branch

    paths = args.paths or ["."]
    # Always pass `--` before path arguments to prevent git option injection
    add_res = subprocess.run(["git", "add", "--", *paths], capture_output=True, text=True, check=False)
    if add_res.returncode != 0:
        print(json.dumps({"ok": False, "error": add_res.stderr.strip()}), file=sys.stderr)
        return 1

    commit_res = subprocess.run(["git", "commit", "-m", args.message], capture_output=True, text=True, check=False)
    if commit_res.returncode != 0:
        print(json.dumps({"ok": False, "error": (commit_res.stderr or commit_res.stdout).strip()}), file=sys.stderr)
        return 1

    sha = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=False).stdout.strip()
    contract["last_commit"] = sha
    save_dual(orch_dir, contract)
    print(json.dumps({"ok": True, "commit": sha, "branch": contract.get("git_branch")}))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Atomic dual-artifact checkpoint manager for skill-orchestrator.")
    parser.add_argument("--dir", default=".orchestrator", help="Checkpoint directory (default: .orchestrator)")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_init = sub.add_parser("init", help="Initialize Default-FAIL contract.json and state.md")
    p_init.add_argument("--task-id", required=True)
    p_init.add_argument("--objective", required=True)
    p_init.add_argument("--author-id", default="agent-author")
    p_init.add_argument("--criterion", action="append", default=[])
    p_init.set_defaults(func=cmd_init)

    p_intent = sub.add_parser("intent", help="Log wave intent (status: in_progress) before action")
    p_intent.add_argument("--wave", type=int, required=True)
    p_intent.add_argument("--skills", required=True, help="Comma-separated skill IDs")
    p_intent.set_defaults(func=cmd_intent)

    p_verify = sub.add_parser("verify", help="Flip criterion passes=true only with read-only evaluator evidence")
    p_verify.add_argument("--criterion-id", required=True)
    p_verify.add_argument("--evaluator-id", required=True)
    p_verify.add_argument("--command", required=True)
    p_verify.add_argument("--exit-code", type=int, required=True)
    p_verify.add_argument("--evidence", required=True)
    p_verify.set_defaults(func=cmd_verify)

    p_veto = sub.add_parser("veto", help="Record rejected approach / veto durably")
    p_veto.add_argument("--reason", required=True)
    p_veto.set_defaults(func=cmd_veto)

    p_dec = sub.add_parser("decision", help="Record architectural decision")
    p_dec.add_argument("--note", required=True)
    p_dec.set_defaults(func=cmd_decision)

    p_git = sub.add_parser("git-commit", help="Create atomic wave commit on disposable branch")
    p_git.add_argument("--message", "-m", required=True)
    p_git.add_argument("--ensure-branch", action="store_true")
    p_git.add_argument("paths", nargs="*")
    p_git.set_defaults(func=cmd_git_commit)

    args = parser.parse_args()
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())

