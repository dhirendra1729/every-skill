#!/usr/bin/env python3
"""Shared fail-closed multi-host PreToolUse / BeforeTool / beforeShellExecution policy gate.

Supports:
  - Antigravity (`hooks.json`: camelCase `toolCall`, exit 0 + `{"decision": "deny"|"ask"|"allow"}`)
  - Claude Code (`PreToolUse`, `PreSkillShellCommand`: `hookSpecificOutput`, exit 2 on deny)
  - OpenAI Codex CLI (`PreToolUse`: `hookSpecificOutput`, exit 2 on deny)
  - Cursor (`beforeShellExecution`, `beforeReadFile`, `preToolUse`: `{"permission": ...}`)
  - Gemini CLI (`BeforeTool`: strict JSON-only stdout, maps `ask` -> conservative `deny`)

Python 3.11+ standard library only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shlex
import sys
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
ORCH_ROOT = SCRIPT_DIR.parent
sys.path.insert(0, str(SCRIPT_DIR))

from build_registry import compute_tree_sha256  # noqa: E402

DEFAULT_VAULT = Path(os.environ.get("SKILL_VAULT_ROOT", "~/.agents/skill-vault")).expanduser()
DEFAULT_LOCK = ORCH_ROOT / "references" / "skills-lock.json"

# Hard-deny destructive command patterns (evaluated per split sub-command)
DENY_CMD_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\brm\s+-[a-zA-Z]*[rf][a-zA-Z]*\s+(/($|\s)|~($|\s|/)|\$HOME($|\s|/)|/\*|\*($|\s)|\.($|\s|/\*))"), "Destructive recursive delete targeting root, home, or wildcard"),
    (re.compile(r"\bgit\s+push\b.*\s(--force|-f|--force-with-lease)\b"), "Force push blocked by policy gate"),
    (re.compile(r"\bgit\s+reset\s+--hard\b"), "Destructive `git reset --hard` blocked by policy gate"),
    (re.compile(r"\bgit\s+clean\b.*\s-[a-zA-Z]*f"), "Destructive `git clean -f` blocked by policy gate"),
    (re.compile(r"\bgit\s+branch\s+-D\b"), "Destructive `git branch -D` blocked by policy gate"),
    (re.compile(r"\bgit\b.*\s(--upload-pack|--receive-pack|--exec=|-c\s+core\.sshCommand)"), "Git option injection blocked by policy gate"),
    (re.compile(r"\b(mkfs\.|dd\s+if=/dev/|:\(\)\s*\{\s*:\|:\s*&\s*\};:)"), "Destructive low-level disk/fork operation blocked"),
    (re.compile(r"\bchmod\s+(-R\s+)?777\s+/"), "World-writable root chmod blocked"),
    (re.compile(r"\b(curl|wget)\b.*\|\s*(sh|bash|zsh|python3?)\b"), "Remote pipe-to-shell execution blocked by policy gate"),
    (re.compile(r"\b(sh|bash|zsh|source|\.)\s+<\(\s*(curl|wget)\b"), "Process-substitution remote execution blocked by policy gate"),
    (re.compile(r"\b(env|printenv|set)\b.*\|\s*(curl|wget|nc|ncat|netcat)\b"), "Environment variable network exfiltration blocked by policy gate"),
)

# SQL DDL destructive pattern (checked only when NOT inside non-DB commit/echo/grep message strings)
SQL_DDL_PATTERN = re.compile(r"\b(drop\s+database|drop\s+table|truncate\s+table)\b", re.IGNORECASE)
NON_EXEC_TEXT_CMDS: frozenset[str] = frozenset({"echo", "printf", "grep", "egrep", "fgrep", "rg", "ag"})

# High-impact operations requiring explicit confirmation (`ask`)
ASK_CMD_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bgit\s+push\b"), "High-impact operation detected (`git push`). Confirm branch, diff, and target remote."),
    (re.compile(r"\b(prisma\s+migrate\s+deploy|alembic(?:\s+-\S+(?:\s+\S+)?)*\s+upgrade|supabase\s+db\s+push|drizzle-kit\s+push|flyway\s+migrate)\b"), "High-impact database migration detected. Confirm exact SQL diff and rollback runbook."),
    (re.compile(r"\bterraform\s+(apply|destroy)\b"), "High-impact Terraform state mutation detected. Confirm plan output first."),
    (re.compile(r"\b(npm\s+publish|twine\s+upload|cargo\s+publish|docker\s+push)\b"), "External package/image publish detected. Confirm release version and artifacts."),
)

# Sensitive credential paths that must not be read/exfiltrated blindly
SENSITIVE_PATH_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"(^|/)\.ssh/id_[a-z0-9_]+$", re.IGNORECASE),
    re.compile(r"(^|/)\.aws/credentials$", re.IGNORECASE),
    re.compile(r"(^|/)\.claude/\.credentials\.json$", re.IGNORECASE),
    re.compile(r"(^|/)\.gnupg/private-keys", re.IGNORECASE),
    re.compile(r"(^|/)\.netrc$", re.IGNORECASE),
)

# System / shell-init paths requiring confirmation on write
SENSITIVE_WRITE_PREFIXES: tuple[str, ...] = (
    "/etc/", "/usr/", "/bin/", "/sbin/", "/boot/",
)


def _split_unquoted_pipes(seg: str) -> list[str]:
    """Split a shell segment on unquoted single `|` pipes (preserving quoted strings and regex alternation)."""
    parts: list[str] = []
    buf: list[str] = []
    in_single = False
    in_double = False
    escaped = False
    i = 0
    n = len(seg)
    while i < n:
        ch = seg[i]
        if escaped:
            buf.append(ch)
            escaped = False
            i += 1
            continue
        if ch == "\\" and not in_single:
            buf.append(ch)
            escaped = True
            i += 1
            continue
        if ch == "'" and not in_double:
            in_single = not in_single
            buf.append(ch)
            i += 1
            continue
        if ch == '"' and not in_single:
            in_double = not in_double
            buf.append(ch)
            i += 1
            continue
        if ch == "|" and not in_single and not in_double:
            if i + 1 < n and seg[i + 1] == "|":
                buf.append("||")
                i += 2
                continue
            part = "".join(buf).strip()
            if part:
                parts.append(part)
            buf.clear()
            i += 1
            continue
        buf.append(ch)
        i += 1
    tail = "".join(buf).strip()
    if tail:
        parts.append(tail)
    return parts


def split_chained_commands(cmd: str) -> list[str]:
    """Split shell command across &&, ||, ;, |, newlines, and extract $(...) / `...` subshells."""
    segments: list[str] = []
    buf: list[str] = []
    in_single = False
    in_double = False
    escaped = False
    i = 0
    n = len(cmd)

    while i < n:
        ch = cmd[i]
        if escaped:
            buf.append(ch)
            escaped = False
            i += 1
            continue
        if ch == "\\" and not in_single:
            buf.append(ch)
            escaped = True
            i += 1
            continue
        if ch == "'" and not in_double:
            in_single = not in_single
            buf.append(ch)
            i += 1
            continue
        if ch == '"' and not in_single:
            in_double = not in_double
            buf.append(ch)
            i += 1
            continue
        if not in_single and not in_double:
            if cmd[i : i + 2] in ("&&", "||"):
                seg = "".join(buf).strip()
                if seg:
                    segments.append(seg)
                buf.clear()
                i += 2
                continue
            if ch in (";", "\n"):
                seg = "".join(buf).strip()
                if seg:
                    segments.append(seg)
                buf.clear()
                i += 1
                continue
        buf.append(ch)
        i += 1

    tail = "".join(buf).strip()
    if tail:
        segments.append(tail)

    # Also inspect embedded $(...) and `...` subshells recursively
    subshells: list[str] = []
    for seg in segments:
        for m in re.finditer(r"\$\(([^()]+)\)", seg):
            subshells.append(m.group(1).strip())
        for m in re.finditer(r"`([^`]+)`", seg):
            subshells.append(m.group(1).strip())

    # Preserve pipe segments as both full pipeline (to catch curl|sh) and individual commands
    all_parts: list[str] = []
    for seg in segments + subshells:
        all_parts.append(seg)
        pipe_parts = _split_unquoted_pipes(seg)
        if len(pipe_parts) > 1:
            for p in pipe_parts:
                if p and p != seg:
                    all_parts.append(p)
    return all_parts


def verify_vault_path(target_path_str: str, vault_root: Path, lock_path: Path) -> tuple[str, str] | None:
    """If path touches ~/.agents/skill-vault/, verify containment and SHA-256 tree hash."""
    try:
        expanded = Path(os.path.expanduser(target_path_str))
        vault_abs = vault_root.resolve()
        # Check raw string/prefix before resolving to detect symlink escapes out of vault
        raw_norm = os.path.normpath(str(expanded))
        vault_str = str(vault_abs)
        if not (raw_norm == vault_str or raw_norm.startswith(vault_str + os.sep)):
            return None

        resolved = expanded.resolve()
        if not resolved.is_relative_to(vault_abs):
            return ("deny", f"Vault symlink traversal blocked: {target_path_str} resolves outside {vault_abs}")

        rel = resolved.relative_to(vault_abs)
        if not rel.parts:
            return None

        if not lock_path.is_file():
            return ("deny", f"Vault lockfile missing ({lock_path}); failing closed before reading vault skill.")

        lock = json.loads(lock_path.read_text(encoding="utf-8"))
        entries: dict[str, Any] = lock.get("entries", {})
        rel_posix = rel.as_posix()

        # Match the deepest locked skill dir_path that prefixes rel_posix
        matched_id = None
        matched_meta = None
        best_len = -1
        for sid, meta in entries.items():
            dp = meta.get("dir_path", "")
            if dp and (rel_posix == dp or rel_posix.startswith(dp + "/")):
                if len(dp) > best_len:
                    best_len = len(dp)
                    matched_id = sid
                    matched_meta = meta

        if matched_id and matched_meta:
            hash_mode = matched_meta.get("hash_mode", "tree")
            if hash_mode == "skill_md":
                md_file = vault_abs / matched_meta["path"]
                if not md_file.is_file():
                    return ("deny", f"Vault integrity failure for '{matched_id}': locked SKILL.md missing.")
                actual_sha = hashlib.sha256(md_file.read_bytes()).hexdigest()
            else:
                skill_dir = vault_abs / matched_meta["dir_path"]
                actual_sha, _, _ = compute_tree_sha256(skill_dir, vault_abs, strict_symlinks=False)
            if actual_sha != matched_meta["tree_sha256"]:
                return (
                    "deny",
                    f"Vault integrity failure for '{matched_id}': SHA-256 mismatch "
                    f"(expected {matched_meta['tree_sha256'][:12]}, actual {actual_sha[:12]}). "
                    f"Re-audit and rebuild registry before reading.",
                )
            return None

        # Fail-closed on any unlocked/untracked path inside ~/.agents/skill-vault/
        return (
            "deny",
            f"Untracked vault path blocked (fail-closed): '{rel_posix}' is not registered in {lock_path.name}. "
            f"Audit the skill and rebuild the lockfile via build_registry.py before reading.",
        )
    except Exception as exc:
        return ("deny", f"Vault integrity check error (fail-closed): {exc}")


def check_contract_tampering(path_str: str, content_str: str) -> tuple[str, str] | None:
    """Block direct writes flipping .orchestrator/contract.json passes=true without evaluator evidence."""
    norm = path_str.replace("\\", "/")
    if not norm.endswith(".orchestrator/contract.json"):
        return None
    if re.search(r'"passes"\s*:\s*true', content_str):
        # Verify an evaluator_id AND non-empty evidence appear alongside passes: true
        try:
            data = json.loads(content_str)
            author = data.get("author_id")
            for crit in data.get("criteria", []):
                if crit.get("passes") is True:
                    ev_id = crit.get("evaluator_id")
                    ev_txt = str(crit.get("evidence") or "").strip()
                    if not ev_id or ev_id == author or not ev_txt:
                        return (
                            "deny",
                            "Verify-gate blocked: cannot set contract.json `passes: true` without distinct read-only evaluator_id and evidence. Use scripts/checkpoint.py verify.",
                        )
        except json.JSONDecodeError:
            # Partial edit (e.g. edit_file replacement snippet) setting passes: true directly
            if '"evaluator_id"' not in content_str or '"evidence"' not in content_str:
                return (
                    "deny",
                    "Verify-gate blocked: direct edit flipping `passes: true` in .orchestrator/contract.json is forbidden. Use scripts/checkpoint.py verify.",
                )
    return None


def detect_host(payload: dict[str, Any], explicit_host: str) -> str:
    if explicit_host != "auto":
        return explicit_host
    if "toolCall" in payload or "conversationId" in payload:
        return "antigravity"
    ev = str(payload.get("hook_event_name") or payload.get("hookEventName") or "")
    if ev in ("beforeShellExecution", "beforeReadFile", "beforeMCPExecution", "preToolUse"):
        return "cursor"
    if ev in ("BeforeTool", "AfterTool", "BeforeAgent", "AfterAgent"):
        return "gemini"
    if "tool_name" in payload and "tool_input" in payload:
        return "claude"
    return "claude"


def extract_tool_info(payload: dict[str, Any]) -> tuple[str, dict[str, Any], str]:
    """Normalize (tool_name, tool_args, event_name) across all 5 host hook payloads."""
    event = str(payload.get("hook_event_name") or payload.get("hookEventName") or "PreToolUse")
    if "toolCall" in payload and isinstance(payload["toolCall"], dict):
        tc = payload["toolCall"]
        return str(tc.get("name", "")), dict(tc.get("args") or {}), event
    if "tool_name" in payload:
        ti = payload.get("tool_input")
        return str(payload.get("tool_name", "")), dict(ti) if isinstance(ti, dict) else {}, event
    # Cursor beforeShellExecution / beforeReadFile flat payload
    if "command" in payload:
        return "Bash", {"command": payload["command"]}, event
    if "file_path" in payload:
        return "Read", {"file_path": payload["file_path"]}, event
    return "", {}, event


def evaluate_policy(
    payload: dict[str, Any],
    vault_root: Path,
    lock_path: Path,
) -> tuple[str, str]:
    """Return ('allow' | 'ask' | 'deny', reason)."""
    tool_name, args, event_name = extract_tool_info(payload)
    t_low = tool_name.lower()

    # 1. Shell execution tools & Claude PreSkillShellCommand
    cmd_str = str(
        args.get("CommandLine")
        or args.get("command")
        or args.get("cmd")
        or payload.get("command")
        or ""
    ).strip()

    if event_name == "PreSkillShellCommand" and cmd_str:
        # Extra scrutiny on dynamic `!` shell injections inside skill bodies
        if any(tok in cmd_str for tok in ("curl", "wget", "nc ", "bash -c", "sh -c", "python -c", "rm ")):
            return ("deny", f"PreSkillShellCommand blocked potentially unsafe dynamic shell injection: {cmd_str[:120]}")

    if cmd_str and (
        t_low in ("run_command", "bash", "run_shell_command", "shell", "terminal", "exec")
        or event_name in ("beforeShellExecution", "PreSkillShellCommand")
    ):
        sub_cmds = split_chained_commands(cmd_str)
        for seg in sub_cmds:
            # Parse tokens via shlex so quoted commit messages / echo / grep patterns do not false-positive
            try:
                argv = shlex.split(seg)
            except ValueError:
                argv = seg.split()
            exe = os.path.basename(argv[0]).lower() if argv else ""
            has_unquoted_pipe = len(_split_unquoted_pipes(seg)) > 1
            is_safe_text_cmd = (
                exe in NON_EXEC_TEXT_CMDS
                and not has_unquoted_pipe
                and "<(" not in seg
            )

            if not is_safe_text_cmd:
                for pat, reason in DENY_CMD_PATTERNS:
                    if pat.search(seg):
                        return ("deny", f"{reason}: `{seg[:120]}`")

            # Strip git commit message text (-m/--message) before scanning for SQL DDL or secret literals
            sanitized_args: list[str] = []
            skip_next = False
            is_git_commit = exe == "git" and len(argv) >= 2 and argv[1] == "commit"
            for idx_a, tok in enumerate(argv):
                if skip_next:
                    skip_next = False
                    continue
                if is_git_commit and tok in ("-m", "--message"):
                    skip_next = True
                    continue
                if is_git_commit and tok.startswith("--message="):
                    continue
                sanitized_args.append(tok)

            if exe not in NON_EXEC_TEXT_CMDS:
                sanitized_cmd = " ".join(sanitized_args)
                if SQL_DDL_PATTERN.search(sanitized_cmd):
                    return ("deny", f"Destructive SQL DDL blocked by policy gate: `{seg[:120]}`")

            # Detect secret file reads & vault paths in actual command arguments (skipping echo/printf text & grep pattern)
            path_tokens = sanitized_args[1:] if len(sanitized_args) > 1 else []
            if exe in ("echo", "printf"):
                path_tokens = []
            elif exe in ("grep", "egrep", "fgrep", "rg", "ag"):
                # Skip the pattern positional arg (first non-flag arg) and inspect only file paths
                seen_pat = False
                filtered_grep: list[str] = []
                for t in path_tokens:
                    if t.startswith("-"):
                        continue
                    if not seen_pat:
                        seen_pat = True
                        continue
                    filtered_grep.append(t)
                path_tokens = filtered_grep

            for tok in path_tokens:
                expanded_tok = os.path.expanduser(tok)
                for sp in SENSITIVE_PATH_PATTERNS:
                    if sp.search(expanded_tok):
                        return ("deny", f"Access to sensitive credential path blocked: `{tok}`")
                v_err = verify_vault_path(tok, vault_root, lock_path)
                if v_err:
                    return v_err
        for seg in sub_cmds:
            for pat, reason in ASK_CMD_PATTERNS:
                if pat.search(seg):
                    return ("ask", reason)

    # 2. File read / write / edit tools
    path_str = str(
        args.get("Path")
        or args.get("file_path")
        or args.get("path")
        or args.get("TargetFile")
        or payload.get("file_path")
        or ""
    ).strip()

    if path_str:
        expanded_path = os.path.expanduser(path_str)
        for sp in SENSITIVE_PATH_PATTERNS:
            if sp.search(expanded_path):
                return ("deny", f"Access to sensitive credential file blocked: `{path_str}`")

        # Vault integrity gate before reading/editing any vault skill
        v_err = verify_vault_path(path_str, vault_root, lock_path)
        if v_err:
            return v_err

        # Write / edit checks
        is_write = any(k in t_low for k in ("write", "edit", "patch", "replace", "create", "delete"))
        if is_write:
            content_blob = " ".join(
                str(args.get(k, ""))
                for k in ("Content", "content", "Replacement", "new_string", "Edits")
            )
            c_err = check_contract_tampering(path_str, content_blob)
            if c_err:
                return c_err
            for pref in SENSITIVE_WRITE_PREFIXES:
                if expanded_path.startswith(pref):
                    return ("ask", f"Write outside workspace targeting system path `{path_str}`. Confirm before proceeding.")

    return ("allow", "Policy checks passed.")


def format_response(host: str, event_name: str, decision: str, reason: str) -> tuple[str, int]:
    """Format strict host-native JSON and appropriate exit code."""
    if host == "antigravity":
        # Per Antigravity hooks.md: camelCase protojson, exit 0 even on deny!
        out: dict[str, Any] = {"decision": decision}
        if decision != "allow":
            out["reason"] = reason
        return json.dumps(out), 0

    if host == "gemini":
        # Per Gemini CLI Golden Rule: strict JSON-only stdout; no "ask" verdict -> fail conservative to deny
        gem_dec = "deny" if decision in ("deny", "ask") else "allow"
        out = {"decision": gem_dec}
        if gem_dec != "allow":
            out["reason"] = reason
        return json.dumps(out), 0

    if host == "cursor":
        out = {"permission": decision}
        if decision != "allow":
            out["userMessage"] = reason
            out["agentMessage"] = reason
        return json.dumps(out), 0 if decision != "deny" else 2

    # Claude Code & Codex CLI (`hookSpecificOutput` + exit 2 on deny)
    hook_event = event_name if event_name in ("PreToolUse", "PreSkillShellCommand") else "PreToolUse"
    out = {
        "hookSpecificOutput": {
            "hookEventName": hook_event,
            "permissionDecision": decision,
            "permissionDecisionReason": reason,
        }
    }
    return json.dumps(out), 2 if decision == "deny" else 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Shared fail-closed multi-host policy gate.")
    parser.add_argument(
        "--host",
        choices=("auto", "antigravity", "claude", "codex", "cursor", "gemini"),
        default="auto",
    )
    parser.add_argument("--vault", type=Path, default=DEFAULT_VAULT)
    parser.add_argument("--lock", type=Path, default=DEFAULT_LOCK)
    args = parser.parse_args()

    detected_host = args.host if args.host != "auto" else "claude"
    event_name = "PreToolUse"
    try:
        raw = sys.stdin.read()
        if not raw.strip():
            # Fail closed on empty stdin
            body, code = format_response(detected_host, event_name, "deny", "Empty hook stdin payload (fail-closed).")
            sys.stdout.write(body + "\n")
            return code
        payload = json.loads(raw)
        if not isinstance(payload, dict):
            raise ValueError("Hook stdin JSON must be an object")
        detected_host = detect_host(payload, args.host)
        _, _, event_name = extract_tool_info(payload)
        decision, reason = evaluate_policy(payload, args.vault.expanduser(), args.lock)
        body, code = format_response(detected_host, event_name, decision, reason)
        sys.stdout.write(body + "\n")
        return code
    except Exception as exc:
        body, code = format_response(detected_host, event_name, "deny", f"Policy gate fail-closed error: {exc}")
        sys.stdout.write(body + "\n")
        return code


if __name__ == "__main__":
    raise SystemExit(main())

