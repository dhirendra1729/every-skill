#!/usr/bin/env python3
"""Project Doctor (/improve) & Phase 4 Diff-Scoped Repository Fingerprinter.

Features:
  - Bounded read-only manifest & archetype scanning (skips .git, node_modules, .venv, dist, build)
  - --diff-only mode for fast Phase 4 Auto-Route follow-ups (capped at 2-3 moves)
  - --full mode for Project Doctor (/improve) severity-by-effort backlog
  - Git-timestamp documentation drift detection
  - .orchestrator-ignore.json false-positive suppression
  - Cross-referenced strictly against references/registry.json

Python 3.11+ standard library only.
"""
from __future__ import annotations

import argparse
import datetime
import fnmatch
import json
import os
import subprocess
import tempfile
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
ORCH_ROOT = SCRIPT_DIR.parent
DEFAULT_REGISTRY = ORCH_ROOT / "references" / "registry.json"

SKIP_DIRS: frozenset[str] = frozenset({
    ".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build",
    "target", ".next", ".nuxt", ".turbo", ".cache", "coverage", ".orchestrator",
})
MAX_SCAN_FILES = 2000


def atomic_write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=2, ensure_ascii=False)
            fh.write("\n")
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_name, path)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


def run_git(repo: Path, args: list[str]) -> tuple[int, str]:
    try:
        res = subprocess.run(
            ["git", "-C", str(repo), *args],
            capture_output=True, text=True, timeout=8, check=False,
        )
        return res.returncode, res.stdout.strip()
    except Exception:
        return 1, ""


def load_ignore_config(repo: Path) -> tuple[set[str], list[str]]:
    cfg = repo / ".orchestrator-ignore.json"
    if not cfg.is_file():
        return set(), []
    try:
        data = json.loads(cfg.read_text(encoding="utf-8"))
        rules = {str(r) for r in data.get("ignore_rules", [])}
        paths = [str(p) for p in data.get("ignore_paths", [])]
        return rules, paths
    except Exception:
        return set(), []


def is_ignored_path(rel_path: str, ignore_globs: list[str]) -> bool:
    return any(fnmatch.fnmatch(rel_path, pat) for pat in ignore_globs)


def scan_files(repo: Path, ignore_globs: list[str]) -> tuple[list[str], bool]:
    files_rel: list[str] = []
    truncated = False
    for root, dirs, files in os.walk(repo, followlinks=False):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        root_p = Path(root)
        for f in sorted(files):
            fp = root_p / f
            rel = fp.relative_to(repo).as_posix()
            if is_ignored_path(rel, ignore_globs):
                continue
            files_rel.append(rel)
            if len(files_rel) >= MAX_SCAN_FILES:
                truncated = True
                return files_rel, truncated
    return files_rel, truncated


def detect_stack(repo: Path, files_rel: list[str]) -> tuple[list[str], dict[str, Any]]:
    stacks: set[str] = set()
    signals: dict[str, Any] = {
        "has_tests": False,
        "has_ci": False,
        "has_docs": False,
        "has_playwright": False,
        "has_lockfile": False,
        "has_dockerfile": False,
        "large_source_files": [],
        "agent_workflows": [],
    }
    file_set = set(files_rel)

    if "package.json" in file_set:
        stacks.add("javascript")
        try:
            pkg = json.loads((repo / "package.json").read_text(encoding="utf-8", errors="ignore"))
            deps = {**pkg.get("dependencies", {}), **pkg.get("devDependencies", {})}
            if "typescript" in deps:
                stacks.add("typescript")
            if "react" in deps:
                stacks.add("react")
            if "next" in deps:
                stacks.add("nextjs")
            if "tailwindcss" in deps:
                stacks.add("css-ui")
            if "@playwright/test" in deps or "playwright" in deps:
                stacks.add("playwright")
                signals["has_playwright"] = True
            if "@supabase/supabase-js" in deps or "@supabase/ssr" in deps:
                stacks.update({"supabase", "postgres"})
            if "stripe" in deps or "@stripe/stripe-js" in deps:
                stacks.add("stripe")
            if "pg" in deps or "prisma" in deps or "drizzle-orm" in deps:
                stacks.add("postgres")
            if "wrangler" in deps or "@cloudflare/workers-types" in deps:
                stacks.add("cloudflare")
            if "convex" in deps:
                stacks.add("convex")
        except Exception:
            pass

    if any(f in file_set for f in ("package-lock.json", "pnpm-lock.yaml", "yarn.lock", "bun.lock", "poetry.lock", "uv.lock", "Cargo.lock", "go.sum")):
        signals["has_lockfile"] = True
    if any(f in file_set for f in ("pyproject.toml", "requirements.txt", "setup.py")) or any(f.endswith(".py") for f in files_rel):
        stacks.add("python")
    if "Cargo.toml" in file_set or any(f.endswith(".rs") for f in files_rel):
        stacks.add("rust")
    if "go.mod" in file_set or any(f.endswith(".go") for f in files_rel):
        stacks.add("golang")
    if any(f.endswith((".ts", ".tsx")) for f in files_rel):
        stacks.add("typescript")
    if any(f.endswith((".js", ".jsx", ".mjs")) for f in files_rel):
        stacks.add("javascript")
    if any(f.endswith(".csproj") or f.endswith(".sln") for f in files_rel):
        stacks.add("dotnet")
    if any(f.endswith((".kt", ".kts")) for f in files_rel):
        stacks.add("kotlin")
    if any(f.endswith(".tf") for f in files_rel):
        stacks.add("terraform")
    if any(f.endswith(".sol") for f in files_rel):
        stacks.add("web3")
    if any(f.endswith((".c", ".cpp", ".cc", ".h", ".hpp")) for f in files_rel):
        stacks.add("c-cpp")
    if any(f.startswith("supabase/") for f in files_rel):
        stacks.update({"supabase", "postgres"})
    if any("playwright.config" in f for f in files_rel):
        stacks.add("playwright")
        signals["has_playwright"] = True
    if any(f.endswith("Dockerfile") or f.endswith("docker-compose.yml") for f in files_rel):
        signals["has_dockerfile"] = True
    if any(f.startswith(".github/workflows/") and f.endswith((".yml", ".yaml")) for f in files_rel):
        stacks.add("github-actions")
        signals["has_ci"] = True
        for wf in files_rel:
            if wf.startswith(".github/workflows/") and wf.endswith((".yml", ".yaml")):
                try:
                    txt = (repo / wf).read_text(encoding="utf-8", errors="ignore").lower()
                    if any(k in txt for k in ("claude-code-action", "gemini-cli", "codex", "ai-inference", "anthropic")):
                        signals["agent_workflows"].append(wf)
                except Exception:
                    pass
    if any(f in file_set for f in ("README.md", "CLAUDE.md", "AGENTS.md")) or any(f.startswith("docs/") for f in files_rel):
        signals["has_docs"] = True
    if any(
        ("/test" in "/" + f.lower() or "spec." in f.lower() or "_test." in f.lower() or "tests/" in f.lower())
        for f in files_rel
    ):
        signals["has_tests"] = True

    # Spot oversized source files (>600 lines) for architecture deepening
    src_exts = (".py", ".ts", ".tsx", ".js", ".jsx", ".go", ".rs", ".kt", ".cs")
    for rel in files_rel:
        if rel.endswith(src_exts):
            fp = repo / rel
            try:
                if fp.stat().st_size > 18_000:
                    line_count = fp.read_text(encoding="utf-8", errors="ignore").count("\n") + 1
                    if line_count > 600:
                        signals["large_source_files"].append({"path": rel, "lines": line_count})
            except Exception:
                pass
    signals["large_source_files"].sort(key=lambda x: -x["lines"])
    signals["large_source_files"] = signals["large_source_files"][:5]

    return sorted(stacks), signals


def check_doc_drift(repo: Path) -> dict[str, Any] | None:
    rc, _ = run_git(repo, ["rev-parse", "--is-inside-work-tree"])
    if rc != 0:
        return None
    src_candidates = [d for d in ("src", "app", "lib", "packages", "skills", "scripts", "cmd", "internal", "bin") if (repo / d).exists()]
    if not src_candidates:
        return None
    rc_src, ts_src = run_git(repo, ["log", "-1", "--format=%ct", "--", *src_candidates])
    rc_doc, ts_doc = run_git(repo, ["log", "-1", "--format=%ct", "--", "README.md", "CLAUDE.md", "AGENTS.md", "docs"])
    if rc_src != 0 or not ts_src or rc_doc != 0 or not ts_doc:
        return None
    try:
        drift_days = (int(ts_src) - int(ts_doc)) / 86400.0
    except ValueError:
        return None
    if drift_days > 14.0:
        return {"drift_days": round(drift_days, 1), "src_ts": int(ts_src), "doc_ts": int(ts_doc)}
    return None


def get_diff_files(repo: Path, ignore_globs: list[str]) -> list[str]:
    rc, _ = run_git(repo, ["rev-parse", "--is-inside-work-tree"])
    if rc != 0:
        return []
    touched: set[str] = set()
    for cmd in (
        ["diff", "--name-only", "HEAD"],
        ["diff", "--name-only", "--cached"],
        ["ls-files", "--others", "--exclude-standard"],
    ):
        r, out = run_git(repo, cmd)
        if r == 0 and out:
            for line in out.splitlines():
                rel = line.strip()
                if rel and not is_ignored_path(rel, ignore_globs):
                    touched.add(rel)
    return sorted(touched)


def build_backlog(
    repo: Path,
    stacks: list[str],
    signals: dict[str, Any],
    doc_drift: dict[str, Any] | None,
    valid_skills: set[str],
    ignore_rules: set[str],
    *,
    diff_files: list[str] | None = None,
) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []

    def add_item(
        rule_id: str,
        severity: str,
        bucket: str,
        title: str,
        evidence: str,
        vault_skill: str,
        verify_cmd: str,
    ) -> None:
        if rule_id in ignore_rules:
            return
        if valid_skills and vault_skill not in valid_skills:
            return
        items.append({
            "rule_id": rule_id,
            "severity": severity,
            "effort_bucket": bucket,
            "title": title,
            "evidence": evidence,
            "vault_skill": vault_skill,
            "verification_command": verify_cmd,
        })

    if diff_files is not None:
        # Fast Phase 4 diff-scoped checks (capped at 3)
        api_touched = [f for f in diff_files if any(k in f.lower() for k in ("route", "api/", "controller", "handler", "endpoint"))]
        test_touched = [f for f in diff_files if any(k in f.lower() for k in ("test", "spec."))]
        ui_touched = [f for f in diff_files if f.endswith((".tsx", ".jsx", ".css", ".scss", ".vue", ".svelte", ".html"))]
        sql_touched = [f for f in diff_files if f.endswith(".sql") or "migration" in f.lower() or "supabase/" in f.lower()]
        wf_touched = [f for f in diff_files if f.startswith(".github/workflows/")]
        dep_touched = [f for f in diff_files if os.path.basename(f) in ("package.json", "package-lock.json", "pyproject.toml", "requirements.txt", "go.mod", "Cargo.toml")]

        if api_touched and not test_touched:
            add_item(
                "diff-api-missing-tests", "high", "Quick Wins (<2 hrs)",
                "Add contract & regression tests for newly modified API routes",
                f"Touched API files without accompanying tests: {', '.join(api_touched[:3])}",
                "test-driven-development" if "playwright" not in stacks else "playwright-e2e-testing",
                "Run project test suite covering modified API endpoints",
            )
        if wf_touched:
            add_item(
                "diff-agentic-ci-audit", "high", "Quick Wins (<2 hrs)",
                "Audit modified GitHub Actions workflows for injection & sandbox risks",
                f"Modified CI workflows: {', '.join(wf_touched[:3])}",
                "agentic-actions-auditor",
                "Review workflow triggers, env var intermediaries, and token permissions",
            )
        if dep_touched:
            add_item(
                "diff-supply-chain-audit", "high", "Quick Wins (<2 hrs)",
                "Run supply-chain advisory & install-script audit on dependency changes",
                f"Modified dependency manifests: {', '.join(dep_touched[:3])}",
                "supply-chain-risk-auditor",
                "Verify lockfile advisories and postinstall scripts",
            )
        if sql_touched:
            add_item(
                "diff-postgres-rls-review", "medium", "Quick Wins (<2 hrs)",
                "Review modified SQL/migrations for RLS, indexing, and zero-downtime safety",
                f"Modified DB files: {', '.join(sql_touched[:3])}",
                "supabase-postgres-best-practices",
                "Validate EXPLAIN plans and RLS isolation policies",
            )
        if ui_touched:
            add_item(
                "diff-ui-polish-a11y", "medium", "Quick Wins (<2 hrs)",
                "Run final UI critique, accessibility, and anti-slop hardening pass",
                f"Modified UI files: {', '.join(ui_touched[:3])}",
                "impeccable-design-polish",
                "Verify WCAG contrast, responsive viewports, and keyboard navigation",
            )
        if diff_files and len(items) < 2:
            add_item(
                "diff-security-review", "medium", "Quick Wins (<2 hrs)",
                "Run security-focused differential review on current changes",
                f"{len(diff_files)} file(s) modified in working tree",
                "differential-review",
                "Inspect git diff blast radius and auth/input validation guards",
            )
        return items[:3]

    # Full Project Doctor (/improve) checks
    if signals["agent_workflows"]:
        add_item(
            "ci-agentic-workflows", "critical", "Quick Wins (<2 hrs)",
            "Audit AI-agent GitHub Actions workflows for prompt injection risks",
            f"Detected AI agent workflow(s): {', '.join(signals['agent_workflows'])}",
            "agentic-actions-auditor",
            "Verify untrusted PR inputs cannot reach agent prompts or elevated tokens",
        )
    if not signals["has_tests"] and stacks:
        add_item(
            "missing-test-suite", "high", "Medium Refactors",
            "Establish automated test suite with Red-Green-Refactor discipline",
            f"No test directories/specs detected across detected stack ({', '.join(stacks)})",
            "test-driven-development",
            "Run newly added unit/integration test suite with exit code 0",
        )
    if ("react" in stacks or "nextjs" in stacks) and not signals["has_playwright"]:
        add_item(
            "missing-e2e-playwright", "medium", "Medium Refactors",
            "Add versioned Playwright E2E tests for critical user flows",
            "React/Next.js frontend detected without Playwright E2E configuration",
            "playwright-e2e-testing",
            "npx playwright test",
        )
    if not signals["has_ci"] and stacks:
        add_item(
            "missing-ci-pipeline", "high", "Quick Wins (<2 hrs)",
            "Configure shift-left CI/CD quality gates (lint, typecheck, tests)",
            "No .github/workflows/*.yml detected",
            "ci-cd-and-automation",
            "Validate workflow YAML syntax and dry-run CI checks locally",
        )
    if signals["has_lockfile"]:
        add_item(
            "supply-chain-baseline", "medium", "Quick Wins (<2 hrs)",
            "Audit direct & transitive dependencies for CVEs and install scripts",
            "Lockfile present; periodic supply-chain audit recommended",
            "supply-chain-risk-auditor",
            "Review advisory report and lockfile script execution summary",
        )
    if "postgres" in stacks or "supabase" in stacks:
        add_item(
            "postgres-rls-indexing", "high", "Medium Refactors",
            "Audit Postgres/Supabase schema, indexes, and Row-Level Security policies",
            "Postgres/Supabase stack detected",
            "supabase-postgres-best-practices",
            "Verify RLS tests and EXPLAIN plans on hot queries",
        )
    if "stripe" in stacks:
        add_item(
            "stripe-webhook-idempotency", "high", "Quick Wins (<2 hrs)",
            "Verify Stripe webhook signature checks and idempotency keys",
            "Stripe SDK detected in package.json",
            "stripe-best-practices",
            "Run Stripe webhook verification and idempotency tests",
        )
    if "react" in stacks or "nextjs" in stacks or "css-ui" in stacks:
        add_item(
            "frontend-health-audit", "medium", "Medium Refactors",
            "Run no-diff frontend architecture, render performance & a11y audit",
            f"Frontend stack detected ({', '.join(s for s in stacks if s in ('react', 'nextjs', 'css-ui'))})",
            "frontend-audit",
            "Verify typecheck, bundle metrics, and accessibility checks",
        )
    if "rust" in stacks:
        add_item(
            "rust-unsafe-audit", "high", "Medium Refactors",
            "Audit Rust safe/unsafe boundaries, FFI, concurrency, and panic-DoS",
            "Cargo.toml detected",
            "rust-review",
            "cargo clippy --all-targets && cargo test",
        )
    if "terraform" in stacks:
        add_item(
            "terraform-style-tests", "medium", "Quick Wins (<2 hrs)",
            "Enforce HashiCorp Terraform conventions and automated module tests",
            ".tf files detected",
            "terraform-test",
            "terraform validate && terraform test",
        )
    if doc_drift:
        add_item(
            "stale-documentation-drift", "medium", "Quick Wins (<2 hrs)",
            "Reconcile stale documentation and ADRs against recent source changes",
            f"Source code commits are {doc_drift['drift_days']} days newer than README/CLAUDE/docs/",
            "documentation-and-adrs",
            "Verify documented commands, APIs, and architecture match current code",
        )
    if signals["large_source_files"]:
        top_big = signals["large_source_files"][0]
        add_item(
            "deepen-large-modules", "medium", "Architectural Upgrades",
            "Identify module-deepening & seam-refactoring opportunities",
            f"Oversized source file(s): {top_big['path']} ({top_big['lines']} lines)",
            "improve-codebase-architecture",
            "Run full test suite before and after extracting clean module seams",
        )
    if stacks:
        add_item(
            "insecure-defaults-sweep", "medium", "Architectural Upgrades",
            "Sweep codebase for fail-open insecure defaults and fallback secrets",
            f"Baseline hardening check for repo stack ({', '.join(stacks)})",
            "insecure-defaults",
            "Confirm zero fail-open auth/crypto fallbacks remain",
        )

    sev_rank = {"critical": 0, "high": 1, "medium": 2, "low": 3}
    items.sort(key=lambda x: (sev_rank.get(x["severity"], 9), x["effort_bucket"], x["rule_id"]))
    return items


def to_sarif(result: dict[str, Any], backlog: list[dict[str, Any]]) -> dict[str, Any]:
    """Convert Project Doctor findings to SARIF 2.1.0 for GitHub Actions Code Scanning."""
    level_map = {"critical": "error", "high": "error", "medium": "warning", "low": "note"}
    rules: list[dict[str, Any]] = []
    results_sarif: list[dict[str, Any]] = []
    seen_rules: set[str] = set()
    for item in backlog:
        rid = item["rule_id"]
        if rid not in seen_rules:
            seen_rules.add(rid)
            rules.append({
                "id": rid,
                "name": rid,
                "shortDescription": {"text": item["title"]},
                "help": {
                    "text": f"Recommended vault skill: {item['vault_skill']}. Verification: {item['verification_command']}"
                },
                "properties": {"effort_bucket": item["effort_bucket"], "vault_skill": item["vault_skill"]},
            })
        results_sarif.append({
            "ruleId": rid,
            "level": level_map.get(item["severity"], "warning"),
            "message": {"text": f"{item['title']} — {item['evidence']} (skill: {item['vault_skill']})"},
            "locations": [{
                "physicalLocation": {
                    "artifactLocation": {"uri": "README.md"},
                    "region": {"startLine": 1},
                }
            }],
        })
    return {
        "version": "2.1.0",
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "runs": [{
            "tool": {
                "driver": {
                    "name": "skill-orchestrator-project-doctor",
                    "version": "1.2.0",
                    "rules": rules,
                }
            },
            "results": results_sarif,
        }],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Project Doctor (/improve) & Phase 4 diff-scoped repo scanner.")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--diff-only", action="store_true", help="Fast Phase 4 Auto-Route scan over git-modified files")
    mode.add_argument("--full", action="store_true", help="Project Doctor (/improve) full read-only codebase scan")
    parser.add_argument("--repo", type=Path, default=Path.cwd(), help="Target repository directory")
    parser.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY, help="Path to primary registry.json")
    parser.add_argument("--write-cache", action="store_true", help="Write .orchestrator/fingerprint.json cache")
    parser.add_argument("--sarif", action="store_true", help="Emit SARIF 2.1.0 output for GitHub Code Scanning")
    args = parser.parse_args()

    repo = args.repo.resolve()
    reg = json.loads(args.registry.read_text(encoding="utf-8")) if args.registry.is_file() else {"skills": []}
    valid_skills = {s["id"] for s in reg.get("skills", [])}

    ignore_rules, ignore_globs = load_ignore_config(repo)
    files_rel, truncated = scan_files(repo, ignore_globs)
    stacks, signals = detect_stack(repo, files_rel)
    doc_drift = check_doc_drift(repo) if args.full else None
    diff_files = get_diff_files(repo, ignore_globs) if args.diff_only else None

    backlog = build_backlog(
        repo, stacks, signals, doc_drift, valid_skills, ignore_rules,
        diff_files=diff_files,
    )

    grouped: dict[str, list[dict[str, Any]]] = {
        "Quick Wins (<2 hrs)": [],
        "Medium Refactors": [],
        "Architectural Upgrades": [],
    }
    for item in backlog:
        grouped.setdefault(item["effort_bucket"], []).append(item)

    result: dict[str, Any] = {
        "mode": "diff-only" if args.diff_only else "full",
        "generated_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "repo": str(repo),
        "scanned_files": len(files_rel),
        "scan_truncated": truncated,
        "detected_stack": stacks,
        "doc_drift": doc_drift,
        "suppressed_rules": sorted(ignore_rules),
        "diff_files": diff_files if args.diff_only else None,
        "recommendations_count": len(backlog),
        "backlog": grouped if args.full else backlog,
    }

    if args.write_cache:
        cache_path = repo / ".orchestrator" / "fingerprint.json"
        atomic_write_json(cache_path, {
            "generated_at": result["generated_at"],
            "repo": result["repo"],
            "detected_stack": stacks,
            "signals": signals,
        })

    if args.sarif:
        print(json.dumps(to_sarif(result, backlog), indent=2))
    else:
        print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

