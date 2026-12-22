#!/usr/bin/env python3
"""Zero-dependency Python 3.11+ stdio MCP server for skill-orchestrator.

Exposes 5 deterministic local tools over JSON-RPC 2.0 stdio transport:
  1. route_skills     — Hybrid BM25+TF-IDF skill router + conflict-matrix Kahn DAG planner
  2. project_doctor   — Deterministic codebase health diagnostic (JSON or SARIF 2.1.0)
  3. verify_vault     — SHA-256 lockfile verification for local skill vault integrity
  4. checkpoint_state — Atomic dual-artifact (.orchestrator/contract.json + state.md) manager
  5. list_profiles    — Catalog profile discovery across all 11 SHA-pinned skill profiles

Supports both MCP standard newline-delimited JSON-RPC and Content-Length framed stdio.
Never writes non-protocol text to stdout (diagnostics go strictly to stderr).
"""
from __future__ import annotations

import argparse
import collections
import datetime
import json
import os
import sys
import time
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
ORCH_ROOT = SCRIPT_DIR.parent
REFS_DIR = ORCH_ROOT / "references"
sys.path.insert(0, str(SCRIPT_DIR))

from build_registry import DEFAULT_LOCK_OUT, DEFAULT_PRIMARY_OUT, DEFAULT_SECONDARY_OUT, DEFAULT_VAULT, verify_lock  # noqa: E402
from checkpoint import load_contract, save_dual, utc_now  # noqa: E402
from fetch_vault import resolve_default_manifest, select_entries, summarize_profiles  # noqa: E402
from fingerprint_repo import (  # noqa: E402
    build_backlog,
    check_doc_drift,
    detect_stack,
    get_diff_files,
    load_ignore_config,
    scan_files,
    to_sarif,
)
from match_skills import DEFAULT_CONFLICT_MATRIX, load_conflict_matrix, resolve_dag, score_skills  # noqa: E402

SERVER_NAME = "skill-orchestrator"
SERVER_VERSION = "2.0.0"
PROTOCOL_VERSION = "2024-11-05"

TOOLS_SCHEMA: list[dict[str, Any]] = [
    {
        "name": "route_skills",
        "description": (
            "Route an engineering task prompt through the sub-2ms BM25+TF-IDF skill index "
            "and Kahn DAG conflict-matrix scheduler, returning selected skills, wave order, "
            "and compositional risk warnings."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Engineering task objective or prompt."},
                "stack": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Optional detected repo stack hints (e.g. ['postgres', 'nextjs']).",
                },
                "top_k": {"type": "integer", "minimum": 1, "maximum": 20, "default": 8},
                "max_selected": {"type": "integer", "minimum": 1, "maximum": 8, "default": 4},
                "include_packs": {"type": "boolean", "default": False, "description": "Search opt-in secondary packs too."},
                "worktree": {"type": "boolean", "default": False, "description": "Allow parallel write skills in git worktrees."},
            },
            "required": ["query"],
        },
    },
    {
        "name": "project_doctor",
        "description": (
            "Run deterministic read-only Project Doctor (/improve) or Phase 4 diff-only scan "
            "to detect tech stack, missing tests/CI, doc drift, and prioritized vault skill recommendations."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "repo": {"type": "string", "description": "Path to repository to scan (default: current working directory)."},
                "mode": {"type": "string", "enum": ["full", "diff_only"], "default": "full"},
                "sarif": {"type": "boolean", "default": False, "description": "Emit SARIF 2.1.0 format."},
            },
        },
    },
    {
        "name": "verify_vault",
        "description": (
            "Cryptographically verify SHA-256 directory/file hashes of the unlinked local skill vault "
            "against skills-lock.json before reading or executing vault skills."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "skill_id": {"type": "string", "description": "Optional single skill ID to verify; omit for all primary skills."},
                "include_secondary": {"type": "boolean", "default": False, "description": "Also verify secondary packs & hubs."},
                "vault": {"type": "string", "description": "Optional custom vault directory override."},
            },
        },
    },
    {
        "name": "checkpoint_state",
        "description": (
            "Read or update atomic dual-artifact orchestrator checkpoints (.orchestrator/contract.json + state.md). "
            "Supports status, init, decision, and veto actions (never self-grades verification criteria)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "action": {"type": "string", "enum": ["status", "init", "decision", "veto"]},
                "orch_dir": {"type": "string", "default": ".orchestrator", "description": "Checkpoint directory path."},
                "task_id": {"type": "string", "description": "Required for action=init."},
                "objective": {"type": "string", "description": "Required for action=init."},
                "criteria": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Default-FAIL acceptance criteria strings (for action=init).",
                },
                "note": {"type": "string", "description": "Architectural decision note (for action=decision)."},
                "reason": {"type": "string", "description": "Rejected approach / user veto reason (for action=veto)."},
            },
            "required": ["action"],
        },
    },
    {
        "name": "list_profiles",
        "description": (
            "List all modular, 40-char commit-SHA-pinned catalog profiles with estimated download sizes, "
            "repo counts, and skill counts; optionally inspect repos inside a specific profile."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "profile": {
                    "type": "string",
                    "description": "Optional comma-separated profile name(s) to preview included repos (e.g. 'core,web-fullstack').",
                },
            },
        },
    },
]


class OrchestratorMCPServer:
    def __init__(
        self,
        *,
        registry_path: Path,
        packs_path: Path,
        lock_path: Path,
        vault_path: Path,
        manifest_path: Path,
        conflict_matrix_path: Path,
    ) -> None:
        self.registry_path = registry_path
        self.packs_path = packs_path
        self.lock_path = lock_path
        self.vault_path = vault_path
        self.manifest_path = manifest_path
        self.conflict_matrix_path = conflict_matrix_path

    def _tool_route_skills(self, args: dict[str, Any]) -> tuple[dict[str, Any], bool]:
        query = str(args.get("query") or "").strip()
        if not query:
            return {"ok": False, "error": "Missing required argument: query"}, True
        if not self.registry_path.is_file():
            return {"ok": False, "error": f"Registry not found: {self.registry_path}"}, True

        t0 = time.perf_counter()
        registry = json.loads(self.registry_path.read_text(encoding="utf-8"))
        if args.get("include_packs") and self.packs_path.is_file():
            packs_reg = json.loads(self.packs_path.read_text(encoding="utf-8"))
            combined = registry["skills"] + packs_reg.get("skills", [])
            df = collections.Counter(registry["corpus_stats"]["df"])
            df.update(packs_reg.get("corpus_stats", {}).get("df", {}))
            registry = {
                "vault_root": registry.get("vault_root"),
                "corpus_stats": {
                    "skill_count": len(combined),
                    "avg_doc_len": registry["corpus_stats"]["avg_doc_len"],
                    "df": dict(df),
                },
                "skills": combined,
            }

        repo_stacks = {str(s).strip().lower() for s in (args.get("stack") or []) if str(s).strip()}
        top_k = max(1, min(20, int(args.get("top_k", 8))))
        max_selected = max(1, min(8, int(args.get("max_selected", 4))))
        matrix = load_conflict_matrix(self.conflict_matrix_path)

        candidates = score_skills(query, registry, repo_stacks=repo_stacks, top_k=top_k)
        reg_by_id = {s["id"]: s for s in registry["skills"]}
        dag = resolve_dag(
            candidates,
            reg_by_id,
            matrix,
            max_selected=max_selected,
            worktree_isolation=bool(args.get("worktree", False)),
        )
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        return {
            "ok": True,
            "query": query,
            "latency_ms": elapsed_ms,
            "detected_stack": sorted(repo_stacks),
            "candidates": candidates,
            **dag,
        }, False

    def _tool_project_doctor(self, args: dict[str, Any]) -> tuple[dict[str, Any], bool]:
        repo = Path(args.get("repo") or ".").expanduser().resolve()
        if not repo.is_dir():
            return {"ok": False, "error": f"Repository directory not found: {repo}"}, True
        mode = str(args.get("mode") or "full")
        if mode not in ("full", "diff_only"):
            return {"ok": False, "error": f"Invalid mode '{mode}'; expected 'full' or 'diff_only'"}, True

        reg = json.loads(self.registry_path.read_text(encoding="utf-8")) if self.registry_path.is_file() else {"skills": []}
        valid_skills = {s["id"] for s in reg.get("skills", [])}
        ignore_rules, ignore_globs = load_ignore_config(repo)
        files_rel, truncated = scan_files(repo, ignore_globs)
        stacks, signals = detect_stack(repo, files_rel)
        doc_drift = check_doc_drift(repo) if mode == "full" else None
        diff_files = get_diff_files(repo, ignore_globs) if mode == "diff_only" else None
        backlog = build_backlog(repo, stacks, signals, doc_drift, valid_skills, ignore_rules, diff_files=diff_files)

        grouped: dict[str, list[dict[str, Any]]] = {
            "Quick Wins (<2 hrs)": [],
            "Medium Refactors": [],
            "Architectural Upgrades": [],
        }
        for item in backlog:
            grouped.setdefault(item["effort_bucket"], []).append(item)

        result: dict[str, Any] = {
            "ok": True,
            "mode": "diff-only" if mode == "diff_only" else "full",
            "generated_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "repo": str(repo),
            "scanned_files": len(files_rel),
            "scan_truncated": truncated,
            "detected_stack": stacks,
            "doc_drift": doc_drift,
            "suppressed_rules": sorted(ignore_rules),
            "diff_files": diff_files,
            "recommendations_count": len(backlog),
            "backlog": grouped if mode == "full" else backlog,
        }
        if args.get("sarif"):
            return to_sarif(result, backlog), False
        return result, False

    def _tool_verify_vault(self, args: dict[str, Any]) -> tuple[dict[str, Any], bool]:
        vault = Path(args["vault"]).expanduser() if args.get("vault") else self.vault_path
        skill_id = args.get("skill_id")
        include_secondary = bool(args.get("include_secondary", False))
        ok, errors = verify_lock(vault, self.lock_path, skill_id=skill_id, include_secondary=include_secondary)
        return {
            "ok": ok,
            "vault": str(vault),
            "lockfile": str(self.lock_path),
            "skill_id": skill_id,
            "include_secondary": include_secondary,
            "error_count": len(errors),
            "errors": errors[:25],
        }, (not ok)

    def _tool_checkpoint_state(self, args: dict[str, Any]) -> tuple[dict[str, Any], bool]:
        action = str(args.get("action") or "")
        orch_dir = Path(args.get("orch_dir") or ".orchestrator").expanduser()

        if action == "status":
            try:
                contract = load_contract(orch_dir)
                return {"ok": True, "orch_dir": str(orch_dir), "contract": contract}, False
            except FileNotFoundError as exc:
                return {"ok": False, "error": str(exc)}, True

        if action == "init":
            task_id = str(args.get("task_id") or "").strip()
            objective = str(args.get("objective") or "").strip()
            if not task_id or not objective:
                return {"ok": False, "error": "action=init requires task_id and objective"}, True
            raw_criteria = args.get("criteria") or ["Executable verification check passes"]
            criteria = [
                {
                    "id": f"c{idx}",
                    "text": str(text),
                    "passes": False,
                    "status": "pending",
                    "command": None,
                    "exit_code": None,
                    "evidence": None,
                    "evaluator_id": None,
                }
                for idx, text in enumerate(raw_criteria, start=1)
            ]
            now = utc_now()
            contract: dict[str, Any] = {
                "schema_version": "1.0.0",
                "task_id": task_id,
                "author_id": "agent-author",
                "objective": objective,
                "status": "initialized",
                "current_wave": 0,
                "max_retries": 3,
                "git_branch": None,
                "last_commit": None,
                "created_at": now,
                "updated_at": now,
                "criteria": criteria,
                "waves": [],
                "decisions": [],
                "rejected_approaches": [],
                "blockers": [],
            }
            save_dual(orch_dir, contract)
            return {"ok": True, "action": "init", "orch_dir": str(orch_dir), "criteria_count": len(criteria)}, False

        if action == "decision":
            note = str(args.get("note") or "").strip()
            if not note:
                return {"ok": False, "error": "action=decision requires note"}, True
            try:
                contract = load_contract(orch_dir)
            except FileNotFoundError as exc:
                return {"ok": False, "error": str(exc)}, True
            contract.setdefault("decisions", []).append({"timestamp": utc_now(), "note": note})
            save_dual(orch_dir, contract)
            return {"ok": True, "action": "decision", "decisions_count": len(contract["decisions"])}, False

        if action == "veto":
            reason = str(args.get("reason") or "").strip()
            if not reason:
                return {"ok": False, "error": "action=veto requires reason"}, True
            try:
                contract = load_contract(orch_dir)
            except FileNotFoundError as exc:
                return {"ok": False, "error": str(exc)}, True
            contract.setdefault("rejected_approaches", []).append({"timestamp": utc_now(), "reason": reason})
            save_dual(orch_dir, contract)
            return {"ok": True, "action": "veto", "vetoes_count": len(contract["rejected_approaches"])}, False

        return {"ok": False, "error": f"Unsupported action '{action}'"}, True

    def _tool_list_profiles(self, args: dict[str, Any]) -> tuple[dict[str, Any], bool]:
        if not self.manifest_path.is_file():
            return {"ok": False, "error": f"Manifest not found: {self.manifest_path}"}, True
        manifest = json.loads(self.manifest_path.read_text(encoding="utf-8"))
        summary = summarize_profiles(manifest)
        profile_arg = args.get("profile")
        if profile_arg:
            try:
                profiles_used, repos, raw_entries = select_entries(
                    manifest, profile_arg=str(profile_arg), primary_only=False, no_hubs=False
                )
            except ValueError as exc:
                return {"ok": False, "error": str(exc)}, True
            summary["selection"] = {
                "profiles": profiles_used,
                "repos_count": len(repos),
                "extracts_count": sum(len(r.get("extract", [])) for r in repos) + len(raw_entries),
                "repos": [r["repo"] for r in repos],
            }
        summary["ok"] = True
        return summary, False

    def handle_request(self, msg: dict[str, Any]) -> dict[str, Any] | None:
        method = msg.get("method")
        req_id = msg.get("id")
        params = msg.get("params") or {}

        # Notifications have no id and expect no response
        if req_id is None and isinstance(method, str) and method.startswith("notifications/"):
            return None

        if method == "initialize":
            client_proto = params.get("protocolVersion") if isinstance(params, dict) else None
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "protocolVersion": client_proto or PROTOCOL_VERSION,
                    "capabilities": {"tools": {"listChanged": False}},
                    "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
                },
            }

        if method == "ping":
            return {"jsonrpc": "2.0", "id": req_id, "result": {}}

        if method == "tools/list":
            return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS_SCHEMA}}

        if method == "tools/call":
            if not isinstance(params, dict):
                return self._error(req_id, -32602, "Invalid params: expected object")
            tool_name = params.get("name")
            tool_args = params.get("arguments") or {}
            if not isinstance(tool_args, dict):
                return self._error(req_id, -32602, "Invalid tool arguments: expected object")

            dispatch = {
                "route_skills": self._tool_route_skills,
                "project_doctor": self._tool_project_doctor,
                "verify_vault": self._tool_verify_vault,
                "checkpoint_state": self._tool_checkpoint_state,
                "list_profiles": self._tool_list_profiles,
            }
            handler = dispatch.get(str(tool_name))
            if handler is None:
                return self._error(req_id, -32601, f"Unknown tool: {tool_name}")

            try:
                payload, is_err = handler(tool_args)
            except Exception as exc:
                payload, is_err = {"ok": False, "error": str(exc)}, True

            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(payload, ensure_ascii=False)}],
                    "isError": is_err,
                },
            }

        if req_id is None:
            return None
        return self._error(req_id, -32601, f"Method not found: {method}")

    @staticmethod
    def _error(req_id: Any, code: int, message: str) -> dict[str, Any]:
        return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}


def _resolve_ref_file(filename: str) -> Path:
    local = REFS_DIR / filename
    if local.is_file():
        return local
    installed = Path(os.environ.get("SKILL_ORCHESTRATOR_HOME", "~/.agents/skills/skill-orchestrator")).expanduser() / "references" / filename
    if installed.is_file():
        return installed
    return local


def read_message(stream: Any) -> tuple[dict[str, Any] | None, str]:
    """Read one JSON-RPC message (auto-detecting LSP header framing or newline-delimited JSON)."""
    while True:
        line = stream.readline()
        if not line:
            return None, "jsonl"
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith((b"{", b"[")):
            return json.loads(stripped.decode("utf-8")), "jsonl"
        # HTTP / LSP header block (supports Content-Type before Content-Length, etc.)
        if b":" in stripped:
            headers: dict[str, str] = {}
            cur: bytes = stripped
            while cur:
                if b":" in cur:
                    k, v = cur.split(b":", 1)
                    headers[k.strip().lower().decode("ascii", errors="ignore")] = v.strip().decode("ascii", errors="ignore")
                nxt = stream.readline()
                if not nxt or nxt in (b"\r\n", b"\n"):
                    break
                cur = nxt.strip()
            cl_raw = headers.get("content-length")
            if cl_raw is None:
                raise json.JSONDecodeError("Missing Content-Length header", str(headers), 0)
            content_length = int(cl_raw)
            body = stream.read(content_length)
            if not body:
                return None, "lsp"
            return json.loads(body.decode("utf-8")), "lsp"
        return json.loads(stripped.decode("utf-8")), "jsonl"


def write_message(stream: Any, payload: dict[str, Any], mode: str) -> None:
    encoded = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    if mode == "lsp":
        header = f"Content-Length: {len(encoded)}\r\n\r\n".encode("ascii")
        stream.write(header + encoded)
    else:
        stream.write(encoded + b"\n")
    stream.flush()


def main() -> int:
    parser = argparse.ArgumentParser(description="Zero-dependency stdio MCP server for skill-orchestrator.")
    parser.add_argument("--registry", type=Path, default=None)
    parser.add_argument("--packs", type=Path, default=None)
    parser.add_argument("--lock", type=Path, default=None)
    parser.add_argument("--vault", type=Path, default=DEFAULT_VAULT)
    parser.add_argument("--manifest", type=Path, default=None)
    parser.add_argument("--conflict-matrix", type=Path, default=DEFAULT_CONFLICT_MATRIX)
    args = parser.parse_args()

    registry_path = (args.registry or _resolve_ref_file("registry.json")).expanduser()
    packs_path = (args.packs or _resolve_ref_file("registry-packs.json")).expanduser()
    lock_path = (args.lock or _resolve_ref_file("skills-lock.json")).expanduser()
    manifest_path = (args.manifest or resolve_default_manifest()).expanduser()
    server = OrchestratorMCPServer(
        registry_path=registry_path,
        packs_path=packs_path,
        lock_path=lock_path,
        vault_path=args.vault.expanduser(),
        manifest_path=manifest_path,
        conflict_matrix_path=args.conflict_matrix.expanduser(),
    )

    in_stream = sys.stdin.buffer
    out_stream = sys.stdout.buffer

    while True:
        try:
            msg, mode = read_message(in_stream)
        except json.JSONDecodeError as exc:
            write_message(out_stream, server._error(None, -32700, f"Parse error: {exc}"), "jsonl")
            continue
        except Exception as exc:
            print(f"[mcp_server] fatal read error: {exc}", file=sys.stderr, flush=True)
            return 1

        if msg is None:
            return 0

        response = server.handle_request(msg)
        if response is not None:
            write_message(out_stream, response, mode)


if __name__ == "__main__":
    raise SystemExit(main())

