#!/usr/bin/env python3
"""check_process.py - Host-enforced completion gate for deep-problem-research runs.

Parses a research workspace's process records and refuses to let a run be
marked successful when required execution evidence is missing, deviations are
undisclosed, or blocking findings are unresolved.

Usage:
    python scripts/check_process.py ./research_workspace/<problem-slug>/

Exit code 0 = PASS (job may be finalized). Exit code 1 = FAIL (do not
finalize; fix the records or complete the missing work). A JSON verdict is
always printed to stdout.

Honesty limit: this script enforces the package's own records. It cannot
prove a separate model actually ran; hosts with real subagent support should
treat orchestrator run records as the authoritative run_ref and call this
checker from the job runner, not from the drafting prompt.
"""

import argparse
import json
import re
import sys
from pathlib import Path

STAGES_REQUIRED = (1, 2, 3, 4, 5, 6)
SEPARATE_VERIFIER_MODES = ("isolated_subagent", "fresh_session")


def load_events(workspace: Path, failures: list) -> list:
    log_path = workspace / "execution_log.md"
    if not log_path.is_file():
        failures.append({
            "code": "LOG_MISSING",
            "message": "execution_log.md not found; no process evidence recorded.",
        })
        return []
    text = log_path.read_text(encoding="utf-8")
    match = re.search(r"```events\s*\n(.*?)```", text, re.DOTALL)
    if not match:
        failures.append({
            "code": "LOG_NO_EVENTS_BLOCK",
            "message": "execution_log.md has no fenced ```events block.",
        })
        return []
    events = []
    for lineno, line in enumerate(match.group(1).splitlines(), start=1):
        line = line.strip()
        if not line:
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError as exc:
            failures.append({
                "code": "LOG_BAD_JSON",
                "message": f"events block line {lineno} is not valid JSON: {exc}",
            })
            continue
        if not isinstance(event, dict) or "kind" not in event:
            failures.append({
                "code": "LOG_BAD_EVENT",
                "message": f"events block line {lineno} lacks a 'kind' field.",
            })
            continue
        events.append(event)
    return events


def read_tier(workspace: Path) -> int:
    brief = workspace / "00_research_brief.md"
    if not brief.is_file():
        return 0
    match = re.search(r"Tier\s*([123])", brief.read_text(encoding="utf-8"))
    return int(match.group(1)) if match else 2


def completed_checklist_stages(workspace: Path) -> set:
    todos = workspace / "todos.md"
    if not todos.is_file():
        return set()
    done = set()
    for line in todos.read_text(encoding="utf-8").splitlines():
        m = re.search(r"Stage\s*([1-6])", line)
        if m and "[COMPLETE]" in line:
            done.add(int(m.group(1)))
    return done


def summary_deviation_section(workspace: Path):
    summary = workspace / "07_executive_summary.md"
    if not summary.is_file():
        return None, None
    text = summary.read_text(encoding="utf-8")
    m = re.search(
        r"^#{1,6}\s*Process Deviations\s*\n(.*?)(?=^#{1,6}\s|\Z)",
        text, re.DOTALL | re.MULTILINE | re.IGNORECASE,
    )
    return text, (m.group(1) if m else None)


def check(workspace: Path) -> dict:
    failures = []
    warnings = []

    if not (workspace / "00_research_brief.md").is_file():
        failures.append({
            "code": "BRIEF_MISSING",
            "message": "00_research_brief.md not found; Stage 1 Gate 1 contract missing.",
        })
    elif not re.search(r"^#{1,6}\s*[^\n]*Execution Mode",
                       (workspace / "00_research_brief.md").read_text(encoding="utf-8"),
                       re.IGNORECASE | re.MULTILINE):
        failures.append({
            "code": "BRIEF_EXECUTION_MODE_MISSING",
            "message": "00_research_brief.md has no Execution Mode declaration; "
                       "Gate 1 requires the host's subagent support and each "
                       "delegated stage's mode to be recorded before retrieval.",
        })

    events = load_events(workspace, failures)
    by_kind = {}
    for e in events:
        by_kind.setdefault(e.get("kind"), []).append(e)

    # 1. Stage completion: todos.md and the log must agree, and every stage
    #    must be both ticked and logged before the job can finalize.
    logged_complete = {
        e.get("stage") for e in by_kind.get("stage_complete", [])
        if isinstance(e.get("stage"), int)
    }
    ticked = completed_checklist_stages(workspace)
    for stage in STAGES_REQUIRED:
        if stage in ticked and stage not in logged_complete:
            failures.append({
                "code": "STAGE_COMPLETE_UNLOGGED",
                "message": f"Stage {stage} is [COMPLETE] in todos.md but has no "
                           "stage_complete event in execution_log.md.",
            })
        if stage in logged_complete and stage not in ticked:
            failures.append({
                "code": "STAGE_LOGGED_NOT_TICKED",
                "message": f"Stage {stage} has a stage_complete event but is not "
                           "[COMPLETE] in todos.md.",
            })
        if stage not in ticked and stage not in logged_complete:
            failures.append({
                "code": "STAGE_INCOMPLETE",
                "message": f"Stage {stage} shows no completion in todos.md or "
                           "execution_log.md; the job cannot be marked successful.",
            })

    # 2. Worker evidence: every started worker finishes with a real artifact.
    worker_starts = {e.get("id") for e in by_kind.get("worker_start", [])}
    worker_completes = by_kind.get("worker_complete", [])
    completed_ids = set()
    for e in worker_completes:
        wid = e.get("id")
        completed_ids.add(wid)
        if e.get("status") != "success":
            failures.append({
                "code": "WORKER_FAILED",
                "message": f"Worker {wid} completed with status "
                           f"{e.get('status')!r}; repair or log a Deviation.",
            })
        artifact = e.get("artifact")
        if not artifact or not (workspace / artifact).is_file():
            failures.append({
                "code": "WORKER_ARTIFACT_MISSING",
                "message": f"Worker {wid} artifact {artifact!r} not found on disk; "
                           "a claimed worker output is not evidence.",
            })
    for wid in sorted(worker_starts - completed_ids):
        failures.append({
            "code": "WORKER_NEVER_FINISHED",
            "message": f"Worker {wid} has a worker_start but no worker_complete event.",
        })

    # 3. Tier 2-3 delegation: workers ran, or an approved Stage 2 deviation exists.
    tier = read_tier(workspace)
    deviations = by_kind.get("deviation", [])

    def approved_deviation(stage):
        return any(
            d.get("stage") == stage and d.get("user_approved") is True
            for d in deviations
        )

    if tier >= 2 and not any(
        e.get("status") == "success" for e in worker_completes
    ) and not approved_deviation(2):
        failures.append({
            "code": "DELEGATION_BYPASSED",
            "message": f"Tier {tier} run shows no successful worker and no "
                       "user-approved Stage 2 deviation; delegated tracks were "
                       "silently absorbed into the drafting thread.",
        })

    # 4. Stage 5: a separate verifier succeeded, or reduced assurance was approved.
    verifier_events = by_kind.get("verifier", [])
    separate_ok = any(
        e.get("mode") in SEPARATE_VERIFIER_MODES and e.get("status") == "success"
        for e in verifier_events
    )
    if not separate_ok:
        if approved_deviation(5):
            warnings.append({
                "code": "REDUCED_ASSURANCE_APPROVED",
                "message": "Stage 5 ran in user-approved reduced-assurance mode; "
                           "results are self-reviewed, not independently verified.",
            })
        else:
            failures.append({
                "code": "INDEPENDENT_VERIFICATION_BLOCKED",
                "message": "No successful isolated_subagent/fresh_session verifier "
                           "event and no user-approved Stage 5 deviation; the "
                           "drafting run must not approve its own work.",
            })

    # 5. Deviation disclosure in the executive summary.
    summary_text, section = summary_deviation_section(workspace)
    if summary_text is None:
        failures.append({
            "code": "SUMMARY_MISSING",
            "message": "07_executive_summary.md not found; cannot confirm "
                       "deviation disclosure.",
        })
    elif section is None:
        failures.append({
            "code": "DEVIATION_SECTION_MISSING",
            "message": "07_executive_summary.md has no 'Process Deviations' heading.",
        })
    else:
        for d in deviations:
            did = d.get("id")
            if did and did not in section:
                failures.append({
                    "code": "DEVIATION_UNDISCLOSED",
                    "message": f"Deviation {did} (stage {d.get('stage')}) is logged "
                               "but absent from the summary's Process Deviations "
                               "section.",
                })
        if not deviations and "none" not in section.lower():
            failures.append({
                "code": "DEVIATION_SECTION_AMBIGUOUS",
                "message": "No deviations are logged, but the Process Deviations "
                           "section does not state 'None'.",
            })

    # 6. Blocking findings must be resolved before finalization.
    resolved = {e.get("id") for e in by_kind.get("finding_resolved", [])}
    for f in by_kind.get("blocking_finding", []):
        if f.get("id") not in resolved:
            failures.append({
                "code": "BLOCKING_FINDING_UNRESOLVED",
                "message": f"Blocking finding {f.get('id')} (stage "
                           f"{f.get('stage')}): {f.get('summary', 'no summary')!r} "
                           "is unresolved; repair, downgrade, or stop.",
            })

    return {
        "verdict": "FAIL" if failures else "PASS",
        "tier": tier or None,
        "failures": failures,
        "warnings": warnings,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Completion gate for deep-problem-research runs.",
    )
    parser.add_argument("workspace", help="Path to research_workspace/<problem-slug>/")
    args = parser.parse_args()
    workspace = Path(args.workspace)
    if not workspace.is_dir():
        print(json.dumps({
            "verdict": "FAIL",
            "tier": None,
            "failures": [{
                "code": "WORKSPACE_MISSING",
                "message": f"{workspace} is not a directory.",
            }],
            "warnings": [],
        }, indent=2))
        return 1
    result = check(workspace)
    print(json.dumps(result, indent=2))
    return 0 if result["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
