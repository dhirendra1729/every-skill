#!/usr/bin/env python3
"""Audit and refresh 40-char commit SHA pins in catalog-manifest.json.

Uses Python 3.11+ stdlib and git only (zero third-party dependencies).
Always disables interactive git prompts and telemetry:
  GIT_TERMINAL_PROMPT=0, DO_NOT_TRACK=1, DISABLE_TELEMETRY=1
Always passes `--` before remote URLs and strictly validates every remote SHA
against ^[0-9a-f]{40}$ before accepting or writing it.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import re
import stat
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
ORCH_ROOT = SCRIPT_DIR.parent
HEX40_RE = re.compile(r"^[0-9a-f]{40}$")
REPO_SLUG_RE = re.compile(r"^[A-Za-z0-9._-]+/[A-Za-z0-9._-]+$")
SAFE_DEST_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")


@dataclass(frozen=True)
class QueryResult:
    index: int
    repo: str
    profiles: tuple[str, ...]
    old_commit: str
    new_commit: str | None
    error: str | None

    @property
    def ok(self) -> bool:
        return self.new_commit is not None and self.error is None

    @property
    def changed(self) -> bool:
        return self.ok and self.new_commit != self.old_commit

    @property
    def compare_url(self) -> str | None:
        if not self.changed or not self.new_commit:
            return None
        return f"https://github.com/{self.repo}/compare/{self.old_commit}...{self.new_commit}"


def resolve_default_manifest() -> Path:
    candidates = (
        ORCH_ROOT.parent.parent / "catalog-manifest.json",
        ORCH_ROOT / "references" / "catalog-manifest.json",
        Path.cwd() / "catalog-manifest.json",
    )
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return candidates[0]


def _atomic_write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    existing_mode: int | None = None
    if path.exists():
        existing_mode = stat.S_IMODE(path.stat().st_mode)

    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as handle:
            tmp_path = Path(handle.name)
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        if existing_mode is not None:
            os.chmod(tmp_path, existing_mode)
        os.replace(tmp_path, path)
    except Exception:
        if tmp_path is not None and tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass
        raise


def _load_manifest(manifest_path: Path) -> tuple[dict[str, Any] | None, str | None]:
    if not manifest_path.is_file():
        return None, f"Manifest file not found: {manifest_path}"
    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return None, f"Failed to read/parse manifest JSON: {exc}"
    if not isinstance(data, dict):
        return None, "Manifest root must be a JSON object."
    return data, None


def _parse_profile_filter(raw_profile: str | None, valid_profiles: set[str]) -> tuple[set[str] | None, str | None]:
    if raw_profile is None or not raw_profile.strip():
        return None, None
    requested = [item.strip() for item in raw_profile.split(",") if item.strip()]
    if not requested:
        return None, None
    unknown = sorted(set(requested) - valid_profiles)
    if unknown:
        valid_list = ", ".join(sorted(valid_profiles))
        return None, f"Unknown profile(s): {', '.join(unknown)}. Valid profiles: {valid_list}"
    return set(requested), None


def validate_manifest(
    manifest: dict[str, Any],
    profile_filter: set[str] | None = None,
) -> dict[str, Any]:
    """Offline structural validation of catalog-manifest.json."""
    errors: list[str] = []

    schema_version = manifest.get("schema_version")
    if not isinstance(schema_version, str) or not schema_version.strip():
        errors.append("Missing or invalid 'schema_version' string.")

    profiles = manifest.get("profiles")
    if not isinstance(profiles, dict) or not profiles:
        errors.append("Missing or empty 'profiles' object.")
        valid_profiles: set[str] = set()
    else:
        valid_profiles = {str(k) for k in profiles.keys()}

    default_profile = manifest.get("default_profile")
    if not isinstance(default_profile, str) or default_profile not in valid_profiles:
        errors.append(
            f"Invalid 'default_profile': {default_profile!r} is not defined in 'profiles'."
        )

    repos = manifest.get("repos")
    if not isinstance(repos, list) or not repos:
        errors.append("Missing or empty 'repos' array.")
        repos = []

    seen_repos: dict[str, int] = {}
    seen_dests: dict[str, str] = {}
    valid_sha_count = 0
    selected_count = 0

    for idx, entry in enumerate(repos):
        prefix = f"repos[{idx}]"
        if not isinstance(entry, dict):
            errors.append(f"{prefix}: entry must be an object.")
            continue

        repo = entry.get("repo")
        if not isinstance(repo, str) or not REPO_SLUG_RE.fullmatch(repo) or ".." in repo:
            errors.append(f"{prefix}: invalid 'repo' slug {repo!r}.")
            repo_label = f"{prefix}"
        else:
            repo_label = repo
            norm_repo = repo.lower()
            if norm_repo in seen_repos:
                errors.append(
                    f"{prefix} ({repo}): duplicate repo (first seen at repos[{seen_repos[norm_repo]}])."
                )
            else:
                seen_repos[norm_repo] = idx

        commit = entry.get("commit")
        if isinstance(commit, str) and HEX40_RE.fullmatch(commit):
            valid_sha_count += 1
        else:
            errors.append(
                f"{prefix} ({repo_label}): invalid or missing 40-hex 'commit' SHA ({commit!r})."
            )

        entry_profiles = entry.get("profiles")
        if not isinstance(entry_profiles, list) or not entry_profiles:
            errors.append(f"{prefix} ({repo_label}): 'profiles' must be a non-empty array.")
            entry_profile_set: set[str] = set()
        else:
            entry_profile_set = set()
            for prof in entry_profiles:
                if not isinstance(prof, str) or prof not in valid_profiles:
                    errors.append(f"{prefix} ({repo_label}): unknown profile {prof!r}.")
                elif prof in entry_profile_set:
                    errors.append(f"{prefix} ({repo_label}): duplicate profile {prof!r}.")
                else:
                    entry_profile_set.add(prof)

        if profile_filter is None or (entry_profile_set & profile_filter):
            selected_count += 1

        extracts = entry.get("extract")
        if not isinstance(extracts, list) or not extracts:
            errors.append(f"{prefix} ({repo_label}): 'extract' must be a non-empty array.")
        else:
            for e_idx, ext in enumerate(extracts):
                if not isinstance(ext, dict):
                    errors.append(f"{prefix} ({repo_label}): extract[{e_idx}] must be an object.")
                    continue
                src = ext.get("src")
                dest = ext.get("dest")
                if not isinstance(src, str) or not src.strip():
                    errors.append(f"{prefix} ({repo_label}): extract[{e_idx}] missing 'src'.")
                if not isinstance(dest, str) or not SAFE_DEST_RE.fullmatch(dest) or ".." in dest:
                    errors.append(
                        f"{prefix} ({repo_label}): extract[{e_idx}] invalid 'dest' {dest!r}."
                    )
                else:
                    if dest in seen_dests:
                        errors.append(
                            f"{prefix} ({repo_label}): duplicate dest {dest!r} "
                            f"(already claimed by {seen_dests[dest]})."
                        )
                    else:
                        seen_dests[dest] = repo_label

    raw_files = manifest.get("raw_files", [])
    if raw_files is not None:
        if not isinstance(raw_files, list):
            errors.append("'raw_files' must be an array when present.")
        else:
            for r_idx, raw_entry in enumerate(raw_files):
                r_prefix = f"raw_files[{r_idx}]"
                if not isinstance(raw_entry, dict):
                    errors.append(f"{r_prefix}: entry must be an object.")
                    continue
                dest = raw_entry.get("dest")
                if not isinstance(dest, str) or not SAFE_DEST_RE.fullmatch(dest) or ".." in dest:
                    errors.append(f"{r_prefix}: invalid 'dest' {dest!r}.")
                elif dest in seen_dests:
                    errors.append(
                        f"{r_prefix}: duplicate dest {dest!r} (already claimed by {seen_dests[dest]})."
                    )
                else:
                    seen_dests[dest] = r_prefix

                commit = raw_entry.get("commit")
                if not isinstance(commit, str) or not HEX40_RE.fullmatch(commit):
                    errors.append(f"{r_prefix}: invalid or missing 40-hex 'commit' SHA ({commit!r}).")

                r_profiles = raw_entry.get("profiles")
                if not isinstance(r_profiles, list) or not r_profiles:
                    errors.append(f"{r_prefix}: 'profiles' must be a non-empty array.")
                else:
                    for prof in r_profiles:
                        if not isinstance(prof, str) or prof not in valid_profiles:
                            errors.append(f"{r_prefix}: unknown profile {prof!r}.")

                files = raw_entry.get("files")
                if not isinstance(files, list) or not files:
                    errors.append(f"{r_prefix}: 'files' must be a non-empty array.")

    return {
        "mode": "check",
        "status": "ok" if not errors else "failed",
        "schema_version": schema_version,
        "profiles_count": len(valid_profiles),
        "total_repos": len(repos),
        "selected_repos": selected_count,
        "valid_sha_repos": valid_sha_count,
        "unique_dests": len(seen_dests),
        "raw_files_count": len(raw_files) if isinstance(raw_files, list) else 0,
        "errors_count": len(errors),
        "errors": errors,
    }


def _git_env() -> dict[str, str]:
    env = os.environ.copy()
    env["GIT_TERMINAL_PROMPT"] = "0"
    env["DO_NOT_TRACK"] = "1"
    env["DISABLE_TELEMETRY"] = "1"
    return env


def _parse_ls_remote_head(stdout: str) -> tuple[str | None, str | None]:
    for line in stdout.splitlines():
        if "\t" not in line:
            continue
        sha_part, ref_part = line.split("\t", 1)
        if ref_part.strip() == "HEAD":
            sha = sha_part.strip()
            if HEX40_RE.fullmatch(sha):
                return sha, None
            return None, f"Remote HEAD returned invalid SHA: {sha!r}"
    return None, "Remote did not return a HEAD ref"


def query_repo_head(
    index: int,
    entry: dict[str, Any],
    *,
    timeout: int,
    env: dict[str, str],
) -> QueryResult:
    repo = str(entry.get("repo", ""))
    profiles = tuple(str(p) for p in entry.get("profiles", []) if isinstance(p, str))
    old_commit = str(entry.get("commit", ""))

    if not REPO_SLUG_RE.fullmatch(repo) or ".." in repo:
        return QueryResult(index, repo, profiles, old_commit, None, f"Invalid repo slug: {repo!r}")

    url = f"https://github.com/{repo}.git"
    cmd = ["git", "ls-remote", "--", url, "HEAD"]
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            env=env,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return QueryResult(index, repo, profiles, old_commit, None, f"Timed out after {timeout}s")
    except OSError as exc:
        return QueryResult(index, repo, profiles, old_commit, None, f"git execution failed: {exc}")

    if proc.returncode != 0:
        stderr = " ".join(proc.stderr.strip().splitlines())[:200]
        reason = stderr or f"git ls-remote exited with code {proc.returncode}"
        return QueryResult(index, repo, profiles, old_commit, None, reason)

    sha, parse_err = _parse_ls_remote_head(proc.stdout)
    if parse_err or not sha:
        return QueryResult(index, repo, profiles, old_commit, None, parse_err or "Missing HEAD SHA")

    return QueryResult(index, repo, profiles, old_commit, sha, None)


def render_summary_markdown(
    *,
    manifest_label: str,
    profile_filter: set[str] | None,
    total_repos: int,
    selected_repos: int,
    results: list[QueryResult],
    wrote: bool,
) -> str:
    checked = [r for r in results if r.ok]
    updates = [r for r in results if r.changed]
    unchanged = [r for r in checked if not r.changed]
    failures = [r for r in results if not r.ok]

    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    scope = ", ".join(sorted(profile_filter)) if profile_filter else "all profiles"
    mode_label = "applied to manifest" if wrote else "dry-run preview"

    lines: list[str] = [
        "## Upstream Skill Commit SHA Pin Refresh",
        "",
        f"- **Generated**: {timestamp}",
        f"- **Manifest**: `{manifest_label}` ({mode_label})",
        f"- **Profile scope**: `{scope}`",
        "",
        "### Coverage Summary",
        "",
        "| Metric | Count |",
        "| --- | ---: |",
        f"| Total manifest repositories | {total_repos} |",
        f"| Selected in scope | {selected_repos} |",
        f"| Resolved via `git ls-remote` | {len(checked)} |",
        f"| Outdated pins updated | {len(updates)} |",
        f"| Already up to date | {len(unchanged)} |",
        f"| Unreachable (preserved untouched) | {len(failures)} |",
        "",
    ]

    if updates:
        lines.extend(
            [
                "### Updated Commit Pins",
                "",
                "| Repository | Profiles | Commit Diff |",
                "| --- | --- | --- |",
            ]
        )
        for item in updates:
            assert item.new_commit is not None and item.compare_url is not None
            profs = ", ".join(f"`{p}`" for p in item.profiles)
            short_old = item.old_commit[:12]
            short_new = item.new_commit[:12]
            lines.append(
                f"| `{item.repo}` | {profs} | [`{short_old}..{short_new}`]({item.compare_url}) |"
            )
        lines.append("")
    else:
        lines.extend(
            [
                "### Updated Commit Pins",
                "",
                "No upstream commit pin changes detected among resolved repositories.",
                "",
            ]
        )

    if failures:
        lines.extend(
            [
                "### Unreachable Upstreams (Preserved Untouched)",
                "",
                "| Repository | Preserved Commit | Reason |",
                "| --- | --- | --- |",
            ]
        )
        for item in failures:
            reason = (item.error or "unknown error").replace("|", "\\|")
            lines.append(f"| `{item.repo}` | `{item.old_commit[:12]}` | {reason} |")
        lines.append("")

    lines.extend(
        [
            "### Verification Gates",
            "",
            "- Offline 40-hex SHA & schema check: `python3 skills/skill-orchestrator/scripts/refresh_pins.py --check`",
            "- Tier 1 structural suite: `python3 skills/skill-orchestrator/evals/tier1_structural.py --fixture`",
            "",
        ]
    )
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Audit and refresh 40-char commit SHA pins in catalog-manifest.json."
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        default=None,
        help="Path to catalog-manifest.json (defaults to repo root or references/catalog-manifest.json).",
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        "--check",
        action="store_true",
        help="Offline structural validation: verify 40-hex SHAs, profiles, and duplicate repos/dests.",
    )
    mode.add_argument(
        "--dry-run",
        action="store_true",
        help="Query live upstream HEAD SHAs via git ls-remote and print JSON diff without modifying manifest.",
    )
    mode.add_argument(
        "--write",
        action="store_true",
        help="Query live upstream HEAD SHAs and atomically update catalog-manifest.json for verified 40-hex SHAs.",
    )
    parser.add_argument(
        "--profile",
        type=str,
        default=None,
        help="Optional comma-separated profile filter (e.g. 'core,security').",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Optional maximum number of selected repositories to query (for fast smoke tests).",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=8,
        help="Parallel git ls-remote worker threads (default: 8).",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=20,
        help="Per-repository git ls-remote timeout in seconds (default: 20).",
    )
    parser.add_argument(
        "--summary-md",
        type=Path,
        default=None,
        help="Optional path to write a Markdown PR summary with GitHub compare links.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.workers < 1:
        print("Error: --workers must be >= 1.", file=sys.stderr)
        return 1
    if args.timeout < 1:
        print("Error: --timeout must be >= 1.", file=sys.stderr)
        return 1
    if args.limit is not None and args.limit < 1:
        print("Error: --limit must be >= 1.", file=sys.stderr)
        return 1

    manifest_path = (args.manifest or resolve_default_manifest()).resolve()
    manifest, load_err = _load_manifest(manifest_path)
    if load_err or manifest is None:
        print(json.dumps({"status": "failed", "error": load_err}, indent=2))
        return 1

    profiles_obj = manifest.get("profiles")
    valid_profiles = {str(k) for k in profiles_obj.keys()} if isinstance(profiles_obj, dict) else set()
    profile_filter, prof_err = _parse_profile_filter(args.profile, valid_profiles)
    if prof_err:
        print(json.dumps({"status": "failed", "error": prof_err}, indent=2))
        return 1

    if args.check:
        report = validate_manifest(manifest, profile_filter=profile_filter)
        report["manifest"] = manifest_path.name
        print(json.dumps(report, indent=2))
        return 0 if report["status"] == "ok" else 1

    # Always run offline structural pre-check before live refresh
    precheck = validate_manifest(manifest, profile_filter=profile_filter)
    if precheck["status"] != "ok":
        precheck["manifest"] = manifest_path.name
        print(json.dumps(precheck, indent=2))
        return 1

    repos: list[dict[str, Any]] = manifest["repos"]
    selected_indices: list[int] = []
    for idx, entry in enumerate(repos):
        entry_profiles = set(entry.get("profiles", []))
        if profile_filter is None or (entry_profiles & profile_filter):
            selected_indices.append(idx)

    if args.limit is not None:
        selected_indices = selected_indices[: args.limit]

    env = _git_env()
    results_by_index: dict[int, QueryResult] = {}

    if selected_indices:
        max_workers = min(args.workers, len(selected_indices))
        with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = {
                executor.submit(
                    query_repo_head,
                    idx,
                    repos[idx],
                    timeout=args.timeout,
                    env=env,
                ): idx
                for idx in selected_indices
            }
            for fut in concurrent.futures.as_completed(futures):
                res = fut.result()
                results_by_index[res.index] = res

    ordered_results = [results_by_index[idx] for idx in selected_indices]
    checked = [r for r in ordered_results if r.ok]
    updates = [r for r in ordered_results if r.changed]
    unchanged = [r for r in checked if not r.changed]
    failures = [r for r in ordered_results if not r.ok]

    # An absent measurement is never a clean verdict: if repos were selected and zero resolved, fail.
    if selected_indices and not checked:
        payload = {
            "mode": "write" if args.write else "dry-run",
            "status": "failed",
            "error": "All upstream git ls-remote queries failed; manifest left untouched.",
            "manifest": manifest_path.name,
            "total_repos": len(repos),
            "selected_repos": len(selected_indices),
            "checked": 0,
            "outdated": 0,
            "unchanged": 0,
            "errors": len(failures),
            "updates": [],
            "failures": [
                {
                    "repo": r.repo,
                    "profiles": list(r.profiles),
                    "current_commit": r.old_commit,
                    "error": r.error,
                }
                for r in failures
            ],
        }
        print(json.dumps(payload, indent=2))
        return 1

    wrote = False
    if args.write and updates:
        for item in updates:
            if item.new_commit and HEX40_RE.fullmatch(item.new_commit):
                repos[item.index]["commit"] = item.new_commit
        serialized = json.dumps(manifest, indent=2, ensure_ascii=False) + "\n"
        _atomic_write_text(manifest_path, serialized)
        wrote = True

    if args.summary_md is not None:
        summary_md = render_summary_markdown(
            manifest_label=manifest_path.name,
            profile_filter=profile_filter,
            total_repos=len(repos),
            selected_repos=len(selected_indices),
            results=ordered_results,
            wrote=wrote,
        )
        _atomic_write_text(args.summary_md, summary_md)

    payload = {
        "mode": "write" if args.write else "dry-run",
        "status": "ok",
        "manifest": manifest_path.name,
        "wrote": wrote,
        "total_repos": len(repos),
        "selected_repos": len(selected_indices),
        "checked": len(checked),
        "outdated": len(updates),
        "unchanged": len(unchanged),
        "errors": len(failures),
        "updates": [
            {
                "repo": r.repo,
                "profiles": list(r.profiles),
                "old_commit": r.old_commit,
                "new_commit": r.new_commit,
                "compare_url": r.compare_url,
            }
            for r in updates
        ],
        "failures": [
            {
                "repo": r.repo,
                "profiles": list(r.profiles),
                "current_commit": r.old_commit,
                "error": r.error,
            }
            for r in failures
        ],
    }
    print(json.dumps(payload, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
