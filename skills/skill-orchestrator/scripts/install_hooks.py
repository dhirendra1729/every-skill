#!/usr/bin/env python3
"""Non-destructive multi-host hook installer for skill-orchestrator policy_gate.py.

Merges orchestrator hooks into live configs while preserving existing hooks (e.g. impeccable),
fixing ~/.codex/hooks.json impeccable vault path, and writing timestamped backups.

Python 3.11+ standard library only.
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import shutil
import tempfile
from pathlib import Path
from typing import Any

HOME = Path.home()
DEFAULT_ORCH_DIR = Path(__file__).resolve().parent.parent
DEFAULT_VAULT_DIR = HOME / ".agents" / "skill-vault"

MARKER = "scripts/policy_gate.py"


def atomic_write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2, ensure_ascii=False)
            fh.write("\n")
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_name, path)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


def backup_file(path: Path, stamp: str) -> Path | None:
    if not path.is_file():
        return None
    bak = path.with_name(f"{path.name}.bak.{stamp}")
    shutil.copy2(path, bak)
    return bak


def load_json_or_empty(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def strip_orchestrator_entries(hook_list: list[Any]) -> list[Any]:
    cleaned: list[Any] = []
    for group in hook_list:
        if not isinstance(group, dict):
            cleaned.append(group)
            continue
        inner = group.get("hooks")
        if isinstance(inner, list):
            kept = [h for h in inner if MARKER not in str(h.get("command", ""))]
            if kept:
                gcopy = dict(group)
                gcopy["hooks"] = kept
                cleaned.append(gcopy)
        else:
            if MARKER not in str(group.get("command", "")):
                cleaned.append(group)
    return cleaned


def plan_antigravity(uninstall: bool, policy_script: Path) -> tuple[Path, dict[str, Any]]:
    path = HOME / ".gemini" / "config" / "hooks.json"
    data = load_json_or_empty(path)
    if uninstall:
        data.pop("skill-orchestrator-policy-gate", None)
    else:
        data["skill-orchestrator-policy-gate"] = {
            "enabled": True,
            "PreToolUse": [
                {
                    "matcher": "run_command|read_file|write_file|edit_file",
                    "hooks": [
                        {
                            "type": "command",
                            "command": f"python3 '{policy_script}' --host antigravity",
                            "timeout": 10,
                        }
                    ],
                }
            ],
        }
    return path, data


def plan_claude(uninstall: bool, policy_script: Path) -> tuple[Path, dict[str, Any]]:
    path = HOME / ".claude" / "settings.json"
    data = load_json_or_empty(path)
    hooks = dict(data.get("hooks") or {})
    for ev in ("PreToolUse", "PreSkillShellCommand"):
        existing = strip_orchestrator_entries(list(hooks.get(ev) or []))
        if not uninstall:
            matcher = "Bash|Read|Edit|Write" if ev == "PreToolUse" else "*"
            existing.append({
                "matcher": matcher,
                "hooks": [
                    {
                        "type": "command",
                        "command": f"python3 '{policy_script}' --host claude",
                        "timeout": 10,
                        "onFailure": "block",
                        "statusMessage": "Orchestrator policy gate",
                    }
                ],
            })
        if existing:
            hooks[ev] = existing
        else:
            hooks.pop(ev, None)
    data["hooks"] = hooks
    return path, data


def plan_codex(uninstall: bool, policy_script: Path, vault_dir: Path) -> tuple[Path, dict[str, Any]]:
    path = HOME / ".codex" / "hooks.json"
    data = load_json_or_empty(path)
    hooks = dict(data.get("hooks") or {})

    # Fix moved impeccable path inside existing Codex hooks if present
    vault_impeccable = vault_dir / "impeccable" / "scripts" / "impeccable"
    raw_str = json.dumps(hooks)
    old_imp = str(HOME / ".agents" / "skills" / "impeccable" / "scripts" / "impeccable")
    if old_imp in raw_str and vault_impeccable.exists():
        hooks = json.loads(raw_str.replace(old_imp, str(vault_impeccable)))

    existing = strip_orchestrator_entries(list(hooks.get("PreToolUse") or []))
    if not uninstall:
        existing.append({
            "matcher": "Bash|Read|Edit|Write|apply_patch",
            "hooks": [
                {
                    "type": "command",
                    "command": f"python3 '{policy_script}' --host codex",
                    "timeout": 10,
                    "onFailure": "block",
                    "statusMessage": "Orchestrator policy gate",
                }
            ],
        })
    if existing:
        hooks["PreToolUse"] = existing
    else:
        hooks.pop("PreToolUse", None)
    data["hooks"] = hooks
    return path, data


def plan_gemini(uninstall: bool, policy_script: Path) -> tuple[Path, dict[str, Any]]:
    path = HOME / ".gemini" / "settings.json"
    data = load_json_or_empty(path)
    hooks = dict(data.get("hooks") or {})
    existing = strip_orchestrator_entries(list(hooks.get("BeforeTool") or []))
    if not uninstall:
        existing.append({
            "matcher": "^(run_shell_command|read_file|write_file|replace)$",
            "hooks": [
                {
                    "name": "skill-orchestrator-policy-gate",
                    "type": "command",
                    "command": f"python3 '{policy_script}' --host gemini",
                    "timeout": 10000,
                }
            ],
        })
    if existing:
        hooks["BeforeTool"] = existing
    else:
        hooks.pop("BeforeTool", None)
    data["hooks"] = hooks
    return path, data


def main() -> int:
    parser = argparse.ArgumentParser(description="Install or uninstall skill-orchestrator host hooks.")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run", action="store_true", help="Print planned changes without writing files")
    mode.add_argument("--apply", action="store_true", help="Backup existing configs and merge hooks atomically")
    mode.add_argument("--uninstall", action="store_true", help="Remove orchestrator hooks while keeping others")
    parser.add_argument("--orch-dir", type=Path, default=DEFAULT_ORCH_DIR, help="Installed skill-orchestrator directory")
    parser.add_argument("--vault-dir", type=Path, default=DEFAULT_VAULT_DIR, help="Local skill vault directory")
    args = parser.parse_args()

    orch_dir = args.orch_dir.expanduser().resolve()
    vault_dir = args.vault_dir.expanduser().resolve()
    policy_script = orch_dir / "scripts" / "policy_gate.py"

    stamp = datetime.datetime.now().strftime("%Y%m%d%H%M%S")
    plans = [
        ("antigravity", *plan_antigravity(args.uninstall, policy_script)),
        ("claude", *plan_claude(args.uninstall, policy_script)),
        ("codex", *plan_codex(args.uninstall, policy_script, vault_dir)),
        ("gemini", *plan_gemini(args.uninstall, policy_script)),
    ]

    report = []
    for host, path, payload in plans:
        if args.dry_run:
            report.append({"host": host, "path": str(path), "action": "dry-run", "keys": list(payload.keys())})
        else:
            bak = backup_file(path, stamp)
            atomic_write_json(path, payload)
            report.append({
                "host": host,
                "path": str(path),
                "action": "uninstalled" if args.uninstall else "applied",
                "backup": str(bak) if bak else None,
            })

    print(json.dumps({"ok": True, "targets": report}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

