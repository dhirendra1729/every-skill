#!/usr/bin/env python3
"""Download and install modular, commit-SHA-pinned skill profiles into ~/.agents/skill-vault/.

Uses zero external packages (Python 3.11+ stdlib + git).
Always disables telemetry (DO_NOT_TRACK=1, DISABLE_TELEMETRY=1) and passes `--` before git args.
Supports exact 40-char Git commit SHA checkout and writes `.source-commit` markers for lockfile provenance.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
ORCH_ROOT = SCRIPT_DIR.parent
DEFAULT_VAULT = Path(os.environ.get("SKILL_VAULT_ROOT", "~/.agents/skill-vault")).expanduser()
IGNORE_NAMES = {".git", "node_modules", "__pycache__"}
HEX40_RE = re.compile(r"^[0-9a-f]{40}$")


def resolve_default_manifest() -> Path:
    candidates = (
        ORCH_ROOT.parent.parent / "catalog-manifest.json",
        ORCH_ROOT / "references" / "catalog-manifest.json",
        Path.cwd() / "catalog-manifest.json",
    )
    for c in candidates:
        if c.is_file():
            return c
    return candidates[0]


def _ignore(_dir: str, files: list[str]) -> list[str]:
    return [f for f in files if f in IGNORE_NAMES]


def _copy_extracted(src: Path, dst: Path, force: bool, commit: str | None = None) -> str:
    if dst.exists() and not force:
        return f"exists:{dst.name}"
    if not src.exists():
        return f"missing_src:{dst.name}"
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst, ignore=_ignore, symlinks=True)
    if commit and HEX40_RE.match(commit) and dst.is_dir():
        (dst / ".source-commit").write_text(f"{commit}\n", encoding="utf-8")
    return f"ok:{dst.name}"


def _checkout_repo(
    url: str,
    clone_dir: Path,
    *,
    commit: str | None,
    sparse_paths: list[str] | None,
    env: dict[str, str],
) -> tuple[bool, str | None, str | None]:
    """Checkout an exact 40-char commit SHA (with optional sparse paths), or shallow HEAD if unpinned."""
    pinned = bool(commit and HEX40_RE.match(commit))
    if pinned:
        clone_dir.mkdir(parents=True, exist_ok=True)
        for init_cmd in (
            ["git", "-C", str(clone_dir), "init", "--quiet"],
            ["git", "-C", str(clone_dir), "remote", "add", "origin", "--", url],
        ):
            r = subprocess.run(init_cmd, capture_output=True, text=True, timeout=30, env=env, check=False)
            if r.returncode != 0:
                return False, None, (r.stderr.strip()[:240] or "git init/remote failed")

        if sparse_paths:
            sp_set = subprocess.run(
                ["git", "-C", str(clone_dir), "sparse-checkout", "set", "--", *sparse_paths],
                capture_output=True, text=True, timeout=60, env=env, check=False,
            )
            if sp_set.returncode != 0:
                return False, None, (sp_set.stderr.strip()[:240] or "git sparse-checkout set failed")
            fetch_cmd = [
                "git", "-C", str(clone_dir), "fetch", "--depth", "1",
                "--filter=blob:none", "--quiet", "origin", commit,
            ]
        else:
            fetch_cmd = ["git", "-C", str(clone_dir), "fetch", "--depth", "1", "--quiet", "origin", commit]

        res = subprocess.run(fetch_cmd, capture_output=True, text=True, timeout=240, env=env, check=False)
        if res.returncode != 0 and sparse_paths:
            # Retry pinned fetch without --filter=blob:none on older git/hosts
            res = subprocess.run(
                ["git", "-C", str(clone_dir), "fetch", "--depth", "1", "--quiet", "origin", commit],
                capture_output=True, text=True, timeout=240, env=env, check=False,
            )
        if res.returncode != 0:
            return False, None, (res.stderr.strip()[:240] or f"git pinned fetch failed for {commit[:12]}")

        co = subprocess.run(
            ["git", "-C", str(clone_dir), "checkout", "--quiet", "FETCH_HEAD"],
            capture_output=True, text=True, timeout=180, env=env, check=False,
        )
        if co.returncode != 0:
            return False, None, (co.stderr.strip()[:240] or "git checkout FETCH_HEAD failed")
        return True, commit, None

    # Fallback for unpinned entries
    if sparse_paths:
        cmd = ["git", "clone", "--depth", "1", "--quiet", "--filter=blob:none", "--sparse", "--", url, str(clone_dir)]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=180, env=env, check=False)
        if res.returncode != 0:
            return False, None, (res.stderr.strip()[:240] or "git sparse clone failed")
        sp_cmd = ["git", "-C", str(clone_dir), "sparse-checkout", "set", "--", *sparse_paths]
        sp_res = subprocess.run(sp_cmd, capture_output=True, text=True, timeout=120, env=env, check=False)
        if sp_res.returncode != 0:
            return False, None, (sp_res.stderr.strip()[:240] or "sparse-checkout failed")
    else:
        cmd = ["git", "clone", "--depth", "1", "--quiet", "--", url, str(clone_dir)]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=240, env=env, check=False)
        if res.returncode != 0:
            return False, None, (res.stderr.strip()[:240] or "git clone failed")

    rev = subprocess.run(
        ["git", "-C", str(clone_dir), "rev-parse", "HEAD"],
        capture_output=True, text=True, timeout=15, env=env, check=False,
    )
    resolved_sha = rev.stdout.strip() if rev.returncode == 0 and HEX40_RE.match(rev.stdout.strip()) else None
    return True, resolved_sha, None


def fetch_repo_entry(
    entry: dict[str, Any],
    stage_dir: Path,
    vault_dir: Path,
    *,
    force: bool = False,
) -> tuple[str, list[str], str | None]:
    repo = entry["repo"]
    extracts: list[dict[str, str]] = entry.get("extract", [])
    needed = [ex for ex in extracts if force or not (vault_dir / ex["dest"]).exists()]
    if not needed:
        return repo, [f"exists:{ex['dest']}" for ex in extracts], None

    safe_name = repo.replace("/", "__")
    clone_dir = stage_dir / safe_name
    url = f"https://github.com/{repo}.git"
    env = os.environ.copy()
    env["GIT_TERMINAL_PROMPT"] = "0"
    env["DO_NOT_TRACK"] = "1"
    env["DISABLE_TELEMETRY"] = "1"

    try:
        ok, resolved_sha, err = _checkout_repo(
            url,
            clone_dir,
            commit=entry.get("commit"),
            sparse_paths=entry.get("sparse_paths"),
            env=env,
        )
        if not ok:
            return repo, [], err

        statuses: list[str] = []
        for ex in extracts:
            src = clone_dir if ex["src"] == "." else clone_dir / ex["src"]
            dst = vault_dir / ex["dest"]
            statuses.append(_copy_extracted(src, dst, force, commit=resolved_sha))
        return repo, statuses, None
    except subprocess.TimeoutExpired:
        return repo, [], "clone timed out"
    except Exception as exc:
        return repo, [], str(exc)[:240]
    finally:
        if clone_dir.exists():
            shutil.rmtree(clone_dir, ignore_errors=True)


def fetch_raw_entry(entry: dict[str, Any], vault_dir: Path, *, force: bool = False) -> tuple[str, str | None]:
    dest_dir = vault_dir / entry["dest"]
    if dest_dir.exists() and not force:
        return f"exists:{entry['dest']}", None
    dest_dir.mkdir(parents=True, exist_ok=True)
    try:
        for fobj in entry["files"]:
            target = dest_dir / fobj["path"]
            target.parent.mkdir(parents=True, exist_ok=True)
            req = urllib.request.Request(fobj["url"], headers={"User-Agent": "skill-orchestrator-setup"})
            with urllib.request.urlopen(req, timeout=20) as resp:
                target.write_bytes(resp.read())
        return f"ok:{entry['dest']}", None
    except Exception as exc:
        return f"err:{entry['dest']}", str(exc)[:240]


def summarize_profiles(manifest: dict[str, Any]) -> dict[str, Any]:
    profiles_meta: dict[str, Any] = manifest.get("profiles", {})
    repos: list[dict[str, Any]] = manifest.get("repos", [])
    raw_entries: list[dict[str, Any]] = manifest.get("raw_files", [])
    result: dict[str, Any] = {}
    for pname, meta in profiles_meta.items():
        if pname == "byos":
            result[pname] = {
                "description": meta.get("description", ""),
                "est_size_mb": 0,
                "repos_count": 0,
                "extracts_count": 0,
            }
            continue
        matched_repos = [r for r in repos if pname in r.get("profiles", [])]
        matched_raw = [r for r in raw_entries if pname in r.get("profiles", ["core"])]
        result[pname] = {
            "description": meta.get("description", ""),
            "est_size_mb": meta.get("est_size_mb", 0),
            "repos_count": len(matched_repos),
            "extracts_count": sum(len(r.get("extract", [])) for r in matched_repos) + len(matched_raw),
        }
    return {
        "schema_version": manifest.get("schema_version", "1.0.0"),
        "default_profile": manifest.get("default_profile", "core"),
        "total_repos": len(repos),
        "total_extracts": sum(len(r.get("extract", [])) for r in repos) + len(raw_entries),
        "pinned_repos": sum(1 for r in repos if HEX40_RE.match(str(r.get("commit", "")))),
        "profiles": result,
    }


def select_entries(
    manifest: dict[str, Any],
    *,
    profile_arg: str | None,
    primary_only: bool,
    no_hubs: bool,
) -> tuple[list[str], list[dict[str, Any]], list[dict[str, Any]]]:
    repos: list[dict[str, Any]] = manifest.get("repos", [])
    raw_entries: list[dict[str, Any]] = manifest.get("raw_files", [])
    known_profiles = set(manifest.get("profiles", {}).keys()) | {"all"}

    if profile_arg:
        requested = [p.strip() for p in profile_arg.split(",") if p.strip()]
    elif primary_only or no_hubs:
        requested = ["all"]
    else:
        requested = [manifest.get("default_profile", "core")]

    unknown = [p for p in requested if p not in known_profiles]
    if unknown:
        raise ValueError(
            f"Unknown profile(s): {', '.join(unknown)}. "
            f"Valid profiles: {', '.join(sorted(known_profiles))}"
        )

    req_set = set(requested)
    if req_set == {"byos"}:
        return requested, [], []

    if "all" not in req_set:
        repos = [r for r in repos if set(r.get("profiles", [])) & req_set]
        raw_entries = [r for r in raw_entries if set(r.get("profiles", ["core"])) & req_set]

    if primary_only:
        repos = [r for r in repos if r.get("category") == "primary"]
    elif no_hubs:
        repos = [r for r in repos if r.get("category") != "hub"]

    return requested, repos, raw_entries


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch modular, SHA-pinned skill profiles into the local vault.")
    parser.add_argument("--manifest", type=Path, default=None, help="Path to catalog-manifest.json")
    parser.add_argument("--vault", type=Path, default=DEFAULT_VAULT, help="Destination vault directory")
    parser.add_argument(
        "--profile",
        type=str,
        default=None,
        help="Comma-separated profiles to install (default: core). Use 'all' for full catalog or 'byos' for 0 MB.",
    )
    parser.add_argument("--list-profiles", action="store_true", help="List available catalog profiles and exit")
    parser.add_argument("--workers", type=int, default=6, help="Parallel git clone workers")
    parser.add_argument("--no-hubs", action="store_true", help="Skip large ecosystem hub repos")
    parser.add_argument("--primary-only", action="store_true", help="Fetch only primary individual skills + compact core packs")
    parser.add_argument("--force", action="store_true", help="Overwrite existing skill folders in vault")
    parser.add_argument("--allow-partial", action="store_true", help="Exit 0 even if some upstream repos fail to clone")
    parser.add_argument("--dry-run", action="store_true", help="List what would be downloaded without cloning")
    args = parser.parse_args()

    manifest_path = (args.manifest or resolve_default_manifest()).expanduser()
    if not manifest_path.is_file():
        print(json.dumps({"ok": False, "error": f"Manifest not found: {manifest_path}"}), file=sys.stderr)
        return 2
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    if args.list_profiles:
        print(json.dumps(summarize_profiles(manifest), indent=2))
        return 0

    try:
        profiles_used, repos, raw_entries = select_entries(
            manifest,
            profile_arg=args.profile,
            primary_only=args.primary_only,
            no_hubs=args.no_hubs,
        )
    except ValueError as exc:
        print(json.dumps({"ok": False, "error": str(exc)}), file=sys.stderr)
        return 2

    vault_dir = args.vault.expanduser()
    total_skills = sum(len(r.get("extract", [])) for r in repos) + len(raw_entries)
    pinned_count = sum(1 for r in repos if HEX40_RE.match(str(r.get("commit", ""))))

    if args.dry_run:
        print(json.dumps({
            "dry_run": True,
            "profiles": profiles_used,
            "vault": str(vault_dir),
            "repos_count": len(repos),
            "pinned_repos_count": pinned_count,
            "skills_count": total_skills,
            "repos": [r["repo"] for r in repos],
        }, indent=2))
        return 0

    if not repos and not raw_entries:
        vault_dir.mkdir(parents=True, exist_ok=True)
        print(json.dumps({
            "ok": True,
            "profiles": profiles_used,
            "installed_new": 0,
            "already_present": 0,
            "missing_subpaths": 0,
            "failed_repos": 0,
            "failures": [],
            "note": "BYOS / empty selection — zero upstream downloads performed.",
        }, indent=2))
        return 0

    vault_dir.mkdir(parents=True, exist_ok=True)
    ok_count = 0
    exists_count = 0
    missing_count = 0
    failures: list[dict[str, str]] = []

    print(
        f"Fetching profile(s) [{','.join(profiles_used)}]: {total_skills} catalog entries "
        f"from {len(repos)} GitHub repos ({pinned_count}/{len(repos)} SHA-pinned) into {vault_dir}..."
    )
    with tempfile.TemporaryDirectory(prefix="skill-vault-stage-") as td:
        stage_dir = Path(td)
        with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, args.workers)) as ex:
            future_map = {
                ex.submit(fetch_repo_entry, entry, stage_dir, vault_dir, force=args.force): entry["repo"]
                for entry in repos
            }
            done = 0
            for fut in concurrent.futures.as_completed(future_map):
                done += 1
                repo, statuses, err = fut.result()
                if err:
                    failures.append({"repo": repo, "error": err})
                    print(f"  [{done}/{len(repos)}] FAIL {repo}: {err}", flush=True)
                else:
                    added = sum(1 for s in statuses if s.startswith("ok:"))
                    existed = sum(1 for s in statuses if s.startswith("exists:"))
                    missed = sum(1 for s in statuses if s.startswith("missing_src:"))
                    ok_count += added
                    exists_count += existed
                    missing_count += missed
                    tag = f"+{added} new" if added else f"{existed} existing"
                    if missed:
                        tag += f", {missed} missing subpath"
                    print(f"  [{done}/{len(repos)}] OK   {repo} ({tag})", flush=True)

    for raw in raw_entries:
        status, err = fetch_raw_entry(raw, vault_dir, force=args.force)
        if err:
            failures.append({"repo": raw["dest"], "error": err})
            print(f"  [raw] FAIL {raw['dest']}: {err}", flush=True)
        elif status.startswith("ok:"):
            ok_count += 1
            print(f"  [raw] OK   {raw['dest']} (+1 new)", flush=True)
        else:
            exists_count += 1
            print(f"  [raw] OK   {raw['dest']} (existing)", flush=True)

    summary = {
        "ok": len(failures) == 0,
        "profiles": profiles_used,
        "installed_new": ok_count,
        "already_present": exists_count,
        "missing_subpaths": missing_count,
        "failed_repos": len(failures),
        "failures": failures,
    }
    print(json.dumps(summary, indent=2))
    if failures and not args.allow_partial:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
