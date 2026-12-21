#!/usr/bin/env python3
"""OS-level Linux bubblewrap (bwrap) sandbox wrapper for Phase 3 execution & compositional isolation.

Profiles:
  - no-net-rw        : --unshare-net, read-only OS mounts, writable ONLY inside --workspace + private /tmp,
                       scrubs secret env vars and excludes ~/.ssh, ~/.aws, ~/.gnupg, ~/.claude.
  - ro-zero-secrets  : read-only --workspace mount, clean zero-secret environment (for network_out research skills).

Python 3.11+ standard library only.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

SECRET_ENV_RE = re.compile(
    r"(KEY|TOKEN|SECRET|PASSWORD|PASSWD|CREDENTIAL|AUTH|COOKIE|PRIVATE|AWS_|AZURE_|GCP_|GOOGLE_APPLICATION|OPENAI_|ANTHROPIC_|GEMINI_|STRIPE_|SUPABASE_|DATABASE_URL|PGPASSWORD)",
    re.IGNORECASE,
)

SAFE_RO_DIRS = ("/usr", "/bin", "/sbin", "/lib", "/lib64", "/etc/alternatives", "/etc/ssl", "/etc/ca-certificates", "/etc/ld.so.cache", "/etc/ld.so.conf", "/etc/ld.so.conf.d", "/etc/passwd", "/etc/group", "/etc/resolv.conf", "/etc/nsswitch.conf", "/etc/hosts")


def build_clean_env(profile: str) -> dict[str, str]:
    if profile == "ro-zero-secrets":
        return {
            "PATH": os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin"),
            "HOME": "/tmp",
            "LANG": os.environ.get("LANG", "C.UTF-8"),
            "TERM": os.environ.get("TERM", "dumb"),
            "DO_NOT_TRACK": "1",
            "DISABLE_TELEMETRY": "1",
        }
    clean: dict[str, str] = {}
    for k, v in os.environ.items():
        if SECRET_ENV_RE.search(k):
            continue
        clean[k] = v
    clean["HOME"] = "/tmp"
    clean["DO_NOT_TRACK"] = "1"
    clean["DISABLE_TELEMETRY"] = "1"
    return clean


def build_bwrap_cmd(
    bwrap_bin: str,
    profile: str,
    workspace: Path,
    command: list[str],
    *,
    ro_binds: list[Path] | None = None,
) -> list[str]:
    ws = workspace.resolve()
    cmd = [
        bwrap_bin,
        "--die-with-parent",
        "--new-session",
        "--unshare-pid",
        "--proc", "/proc",
        "--dev", "/dev",
        "--tmpfs", "/tmp",
        "--tmpfs", "/var/tmp",
    ]
    if profile == "no-net-rw":
        cmd.append("--unshare-net")

    for sys_path in SAFE_RO_DIRS:
        if os.path.exists(sys_path):
            cmd.extend(["--ro-bind", sys_path, sys_path])

    for extra in ro_binds or []:
        ep = extra.resolve()
        if ep.exists():
            cmd.extend(["--ro-bind", str(ep), str(ep)])

    if profile == "no-net-rw":
        cmd.extend(["--bind", str(ws), str(ws)])
    else:
        cmd.extend(["--ro-bind", str(ws), str(ws)])

    cmd.extend(["--chdir", str(ws), "--", *command])
    return cmd


def check_sandbox() -> dict[str, Any]:
    bwrap = shutil.which("bwrap")
    if not bwrap:
        return {"available": False, "bwrap_path": None, "user_ns_ok": False, "reason": "bwrap binary not found"}
    test_cmd = [
        bwrap, "--die-with-parent", "--unshare-net", "--unshare-pid",
        "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp",
        "--ro-bind", "/usr", "/usr",
    ]
    for lib in ("/lib", "/lib64", "/bin"):
        if os.path.exists(lib):
            test_cmd.extend(["--ro-bind", lib, lib])
    test_cmd.extend(["--", "/usr/bin/env", "true"])
    try:
        res = subprocess.run(test_cmd, capture_output=True, text=True, timeout=5, check=False)
        ok = res.returncode == 0
        return {
            "available": True,
            "bwrap_path": bwrap,
            "user_ns_ok": ok,
            "reason": "ok" if ok else res.stderr.strip(),
        }
    except Exception as exc:
        return {"available": True, "bwrap_path": bwrap, "user_ns_ok": False, "reason": str(exc)}


def main() -> int:
    parser = argparse.ArgumentParser(description="Run commands inside Linux bubblewrap (bwrap) sandbox.")
    parser.add_argument("--check", action="store_true", help="Probe bwrap availability and user namespaces")
    parser.add_argument("--profile", choices=("no-net-rw", "ro-zero-secrets"), default="no-net-rw")
    parser.add_argument("--workspace", type=Path, default=Path.cwd())
    parser.add_argument("--ro-bind", type=Path, action="append", default=[], help="Extra read-only paths to expose")
    parser.add_argument("--timeout", type=int, default=120)
    parser.add_argument("command", nargs=argparse.REMAINDER, help="Command to execute (prefix with --)")
    args = parser.parse_args()

    if args.check:
        info = check_sandbox()
        print(json.dumps(info, indent=2))
        return 0 if info["user_ns_ok"] else 1

    cmd = args.command
    if cmd and cmd[0] == "--":
        cmd = cmd[1:]
    if not cmd:
        print(json.dumps({"ok": False, "error": "No command provided after --"}), file=sys.stderr)
        return 2

    bwrap = shutil.which("bwrap")
    if not bwrap:
        print(json.dumps({"ok": False, "error": "bwrap not installed; failing closed."}), file=sys.stderr)
        return 2

    bwrap_cmd = build_bwrap_cmd(bwrap, args.profile, args.workspace, cmd, ro_binds=args.ro_bind)
    env = build_clean_env(args.profile)
    try:
        proc = subprocess.run(bwrap_cmd, env=env, timeout=args.timeout, check=False)
        return proc.returncode
    except subprocess.TimeoutExpired:
        print(json.dumps({"ok": False, "error": f"Sandboxed command timed out after {args.timeout}s"}), file=sys.stderr)
        return 124


if __name__ == "__main__":
    raise SystemExit(main())

