#!/usr/bin/env python3
"""Download and install the full 139-entry developer skill catalog into ~/.agents/skill-vault/.

Uses zero external packages (Python 3.11+ stdlib + git).
Always disables telemetry (DO_NOT_TRACK=1, DISABLE_TELEMETRY=1) and passes `--` before git args.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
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


def _ignore(_dir: str, files: list[str]) -> list[str]:
    return [f for f in files if f in IGNORE_NAMES]


def _copy_extracted(src: Path, dst: Path, force: bool) -> str:
    if dst.exists() and not force:
        return f"exists:{dst.name}"
    if not src.exists():
        return f"missing_src:{dst.name}"
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst, ignore=_ignore, symlinks=True)
    return f"ok:{dst.name}"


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
        sparse_paths = entry.get("sparse_paths")
        if sparse_paths:
            cmd = ["git", "clone", "--depth", "1", "--quiet", "--filter=blob:none", "--sparse", "--", url, str(clone_dir)]
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=180, env=env, check=False)
            if res.returncode != 0:
                return repo, [], (res.stderr.strip()[:240] or "git sparse clone failed")
            sp_cmd = ["git", "-C", str(clone_dir), "sparse-checkout", "set", "--", *sparse_paths]
            sp_res = subprocess.run(sp_cmd, capture_output=True, text=True, timeout=120, env=env, check=False)
            if sp_res.returncode != 0:
                return repo, [], (sp_res.stderr.strip()[:240] or "sparse-checkout failed")
        else:
            cmd = ["git", "clone", "--depth", "1", "--quiet", "--", url, str(clone_dir)]
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=240, env=env, check=False)
            if res.returncode != 0:
                return repo, [], (res.stderr.strip()[:240] or "git clone failed")

        statuses: list[str] = []
        for ex in extracts:
            src = clone_dir if ex["src"] == "." else clone_dir / ex["src"]
            dst = vault_dir / ex["dest"]
            statuses.append(_copy_extracted(src, dst, force))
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


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch the full developer skill catalog into the local vault.")
    parser.add_argument("--manifest", type=Path, required=True, help="Path to catalog-manifest.json")
    parser.add_argument("--vault", type=Path, default=DEFAULT_VAULT, help="Destination vault directory")
    parser.add_argument("--workers", type=int, default=6, help="Parallel git clone workers")
    parser.add_argument("--no-hubs", action="store_true", help="Skip the 5 large ecosystem hub repos")
    parser.add_argument("--primary-only", action="store_true", help="Fetch only primary individual skills + compact core packs")
    parser.add_argument("--force", action="store_true", help="Overwrite existing skill folders in vault")
    parser.add_argument("--allow-partial", action="store_true", help="Exit 0 even if some upstream repos fail to clone")
    parser.add_argument("--dry-run", action="store_true", help="List what would be downloaded without cloning")
    args = parser.parse_args()

    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    vault_dir = args.vault.expanduser()
    repos: list[dict[str, Any]] = manifest.get("repos", [])
    raw_entries: list[dict[str, Any]] = manifest.get("raw_files", [])

    if args.primary_only:
        repos = [r for r in repos if r.get("category") == "primary"]
    elif args.no_hubs:
        repos = [r for r in repos if r.get("category") != "hub"]

    total_skills = sum(len(r.get("extract", [])) for r in repos) + len(raw_entries)
    if args.dry_run:
        print(json.dumps({
            "dry_run": True,
            "vault": str(vault_dir),
            "repos_count": len(repos),
            "skills_count": total_skills,
            "repos": [r["repo"] for r in repos],
        }, indent=2))
        return 0

    vault_dir.mkdir(parents=True, exist_ok=True)
    ok_count = 0
    exists_count = 0
    missing_count = 0
    failures: list[dict[str, str]] = []

    print(f"Fetching {total_skills} catalog entries from {len(repos)} GitHub repositories into {vault_dir}...")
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

