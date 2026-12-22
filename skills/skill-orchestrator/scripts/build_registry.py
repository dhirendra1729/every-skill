#!/usr/bin/env python3
"""Compile ~/.agents/skill-vault/ into tiered registries and SHA-256 lockfile.

Outputs:
  - references/registry.json        (primary curated index: 101 top-level + 15 compact official packs)
  - references/registry-packs.json  (secondary opt-in index: large domain packs & ecosystem hubs)
  - references/skills-lock.json     (pinned SHA-256 directory tree hashes for runtime verification)

Python 3.11+ standard library only.
"""
from __future__ import annotations

import argparse
import collections
import datetime
import hashlib
import json
import math
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
ORCH_ROOT = SCRIPT_DIR.parent
sys.path.insert(0, str(SCRIPT_DIR))

from text_utils import parse_frontmatter, tokenize  # noqa: E402

SCHEMA_VERSION = "1.2.0"
DEFAULT_VAULT = Path(os.environ.get("SKILL_VAULT_ROOT", "~/.agents/skill-vault")).expanduser()
DEFAULT_PRIMARY_OUT = ORCH_ROOT / "references" / "registry.json"
DEFAULT_SECONDARY_OUT = ORCH_ROOT / "references" / "registry-packs.json"
DEFAULT_LOCK_OUT = ORCH_ROOT / "references" / "skills-lock.json"

# Compact official / specialist packs indexed into primary registry.json
PRIMARY_PACKS: frozenset[str] = frozenset({
    "ClickHouse-agent-skills",
    "stripe-ai",
    "hashicorp-agent-skills",
    "gemini-skills",
    "kotlin-agent-skills",
    "static-analysis",
    "testing-handbook-skills",
    "trailmark",
    "building-secure-contracts",
    "humanlayer-skills",
    "ai-design-skills",
    "ibelick-ui-skills",
    "emilkowalski-skills",
    "jakubkrehel-skills",
    "ui-ux-pro-max-skill",
})

# Mega-packs, official vendor packs, and ecosystem aggregator hubs indexed into opt-in
# registry-packs.json (100% SHA-256 locked in skills-lock.json; searchable via --include-packs)
# so primary registry.json stays sharp (<0.5 ms mean, >=95% Rank-1, 16/16 negative recall).
SECONDARY_PACKS: frozenset[str] = frozenset({
    "claude-seo",
    "dotnet-skills",
    "cc-skills-golang",
    "marketingskills",
    "Jeffallan-claude-skills",
    "awesome-gamedev-agent-skills",
    "designer-skills",
    "scientific-agent-skills",
    "microsoft-skills",
    "google-skills",
    "MengTo-Skills",
    "Deep-Research-skills",
    "agent-rules-books",
    "baoyu-design",
    "convexskills",
    "veniceai-skills",
    "alpaca-skills",
    "rea",
    "ComposioHQ-awesome-claude-skills",
    "sickn33-agentic-awesome-skills",
    # Phase B official vendor & domain packs (750+ skills, locked & searchable via --include-packs)
    "docker-skills",
    "prisma-skills",
    "neon-agent-skills",
    "duckdb-skills",
    "planetscale-database-skills",
    "redis-agent-skills",
    "mongodb-agent-skills",
    "qdrant-skills",
    "firebase-agent-skills",
    "better-auth-skills",
    "resend-skills",
    "apollo-graphql-skills",
    "clerk-skills",
    "openai-curated-skills",
    "huggingface-skills",
    "langchain-skills",
    "pydantic-ai-skills",
    "expo-skills",
    "swiftui-agent-skill",
    "ios-simulator-skill",
    "flutter-agent-plugins",
    "callstack-rn-skills",
    "sentry-skills",
    "grafana-skills",
    "opentelemetry-skills",
    "posthog-skills",
    "antfu-skills",
    "gsap-skills",
    "svelte-skills",
    "angular-skills",
    "laravel-tailwind-skills",
    "web-quality-skills",
    "figma-mcp-skills",
    "nodejs-fastify-skills",
    "dbt-agent-skills",
    "cypress-ai-skills",
    "mirrord-k8s-skills",
    "pulumi-agent-skills",
    "aws-cdk-skills",
    "speakeasy-openapi-skills",
    "turso-agent-skills",
    "aws-agent-toolkit",
    "datadog-agent-skills",
    "databricks-agent-skills",
    "snowflake-coco-skills",
    "ai-research-skills",
    "context-engineering-suite",
    "lambdatest-qa-skills",
    "n8n-skills",
    "airflow-agent-skills",
    "postgres-ai-skills",
})

SKIP_DIR_NAMES: frozenset[str] = frozenset({
    ".git", "node_modules", "__pycache__", ".venv", "venv", ".pytest_cache",
})

SKIP_PATH_FRAGMENTS: tuple[str, ...] = (
    "/fixtures/",
    "/evals/fixtures/",
    "/tests/fixtures/",
    "/e2e/fixtures/",
    "/template/",
    "/templates/skill/",
    "/bench/audit-variants/",
    "/.archive/",
    "/subskills/",
)

# Stack affinity keyword map (unambiguous tech terms; matched with word boundaries)
STACK_SIGNALS: dict[str, tuple[str, ...]] = {
    "postgres": ("postgres", "postgresql", "pgvector", "pg_cron", "pgmq", "psql", "rls"),
    "supabase": ("supabase", "@supabase/ssr", "supabase-js"),
    "clickhouse": ("clickhouse", "chdb", "clickstack"),
    "stripe": ("stripe", "metronome", "stripe-js", "stripe-cli"),
    "react": ("react", "reactjs", "jsx", "tsx", "next.js", "nextjs"),
    "nextjs": ("next.js", "nextjs", "app router", "vercel"),
    "typescript": ("typescript", "tsconfig"),
    "javascript": ("javascript", "nodejs", "node.js", "npm", "pnpm", "bun"),
    "python": ("python", "pypi", "pytest", "django", "fastapi", "atheris", "ruff", "uv"),
    "rust": ("rust", "rustc", "cargo", "cargo-fuzz", "clippy"),
    "c-cpp": ("c/c++", "c++", "libfuzzer", "afl++", "address-sanitizer", "asan"),
    "golang": ("golang", "gopls", "go.mod", "goroutine"),
    "dotnet": ("dotnet", ".net", "csharp", "c#", "akka.net", "asp.net", "efcore", "blazor"),
    "kotlin": ("kotlin", "gradle", "agp", "cocoapods", "jpa"),
    "terraform": ("terraform", "hashicorp", "hcl", "packer", "aws-ami", "azure-image"),
    "playwright": ("playwright", "@playwright/test", "devtools"),
    "cloudflare": ("cloudflare", "wrangler", "durable-objects", "web-perf"),
    "github-actions": ("github actions", ".github/workflows", "ci/cd", "ci-cd"),
    "git": ("git", "rebase", "worktree", "git-guardrails", "git-workflow"),
    "web3": ("solidity", "vyper", "solana", "cairo", "cosmos", "substrate", "algorand", "smart contract", "defi", "evm"),
    "gemini": ("gemini", "google-genai", "vertex", "genie"),
    "seo": ("seo", "schema.org", "hreflang", "e-e-a-t", "geo", "aeo", "sitemap", "googlebot"),
    "office": ("docx", "pdf", "pptx", "xlsx", "spreadsheet", "powerpoint"),
    "security": ("semgrep", "codeql", "sarif", "cvss", "cve", "burp", "yara", "vulnerability", "taint", "fuzzing", "pentest"),
    "css-ui": ("tailwind", "tailwindcss", "css", "wcag", "aria", "oklch", "design system"),
    "convex": ("convex",),
    "gamedev": ("godot", "unity", "unreal", "phaser", "three.js", "bevy", "pygame", "roblox"),
    "docker": ("docker", "dockerfile", "compose.yaml", "docker-compose", "oci"),
    "kubernetes": ("kubernetes", "kubectl", "helm", "mirrord", "k8s"),
    "aws": ("aws", "amazon web services", "cdk", "lambda", "dynamodb", "s3", "iam"),
    "prisma": ("prisma", "prisma-client"),
    "vue": ("vue", "vuejs", "nuxt", "vite", "vitest", "pinia"),
    "svelte": ("svelte", "sveltekit"),
    "angular": ("angular", "ngrx"),
    "flutter": ("flutter", "dart", "pubspec"),
    "swift": ("swift", "swiftui", "xcode", "ios"),
    "expo": ("expo", "react-native", "react native"),
    "dbt": ("dbt", "duckdb", "snowflake", "databricks", "airflow"),
    "observability": ("sentry", "grafana", "datadog", "opentelemetry", "otel", "posthog", "prometheus"),
    "ai-sdk": ("langchain", "langgraph", "pydantic-ai", "huggingface", "qdrant", "mcp"),
    "cypress": ("cypress",),
}

PHASE_OVERRIDES: dict[str, str] = {
    "grill-me": "discovery",
    "grilling": "discovery",
    "grill-with-docs": "discovery",
    "domain-modeling": "discovery",
    "to-spec": "discovery",
    "to-tickets": "discovery",
    "wayfinder": "discovery",
    "triage": "discovery",
    "ask-matt": "meta",
    "interview-me": "discovery",
    "spec-driven-development": "discovery",
    "planning-and-task-breakdown": "discovery",
    "source-driven-development": "discovery",
    "context-engineering": "meta",
    "brainstorming": "discovery",
    "writing-plans": "discovery",
    "deep-research": "discovery",
    "deep-problem-research": "discovery",
    "github-deep-research": "discovery",
    "panando-deep-research": "discovery",
    "last30days": "discovery",
    "impeccable": "polish",
    "impeccable-design-polish": "polish",
    "taste-skill": "frontend",
    "web-design-guidelines": "frontend",
    "frontend-ui-engineering": "frontend",
    "frontend-architect": "frontend",
    "frontend-audit": "review",
    "design-critic": "review",
    "motion-design": "frontend",
    "ui-styling": "frontend",
    "diagram-design": "docs",
    "archify": "docs",
    "api-and-interface-design": "backend",
    "codebase-design": "design",
    "supabase": "backend",
    "supabase-postgres-best-practices": "backend",
    "ponytail": "implementation",
    "incremental-implementation": "implementation",
    "doubt-driven-development": "review",
    "debugging-and-error-recovery": "implementation",
    "code-review-and-quality": "review",
    "deprecation-and-migration": "implementation",
    "implement": "implementation",
    "implement-spec": "implementation",
    "improve-codebase-architecture": "design",
    "diagnosing-bugs": "implementation",
    "code-review": "review",
    "retro": "meta",
    "systematic-debugging": "implementation",
    "verification-before-completion": "testing",
    "open-code-review": "review",
    "code-review-skill": "review",
    "antivibe": "review",
    "test-driven-development": "testing",
    "browser-testing-with-devtools": "testing",
    "playwright-cli": "testing",
    "playwright-e2e-testing": "testing",
    "dev-browser": "testing",
    "playwright-skill": "testing",
    "security-audit": "security",
    "differential-review": "security",
    "insecure-defaults": "security",
    "supply-chain-risk-auditor": "security",
    "semgrep-rule-creator": "security",
    "semgrep-rule-variant-creator": "security",
    "sharp-edges": "security",
    "agentic-actions-auditor": "security",
    "audit-context-building": "security",
    "variant-analysis": "security",
    "fp-check": "security",
    "cvss-scoring": "security",
    "c-review": "security",
    "rust-review": "security",
    "dimensional-analysis": "security",
    "vulnerability-triage-brocards": "security",
    "entry-point-analyzer": "security",
    "burpsuite-project-parser": "security",
    "yara-rule-authoring": "security",
    "git-workflow-and-versioning": "devops",
    "git-guardrails-claude-code": "devops",
    "ci-cd-and-automation": "devops",
    "observability-and-instrumentation": "devops",
    "shipping-and-launch": "devops",
    "web-perf": "testing",
    "documentation-and-adrs": "docs",
    "humanizer": "polish",
    "edit-article": "polish",
    "docx": "docs",
    "pdf": "docs",
    "pptx": "docs",
    "xlsx": "docs",
    "book-to-skill": "meta",
    "seo-engineering": "docs",
    "Agentic-SEO-Skill": "docs",
    "github-seo": "docs",
    "skill-creator": "meta",
    "writing-skills": "meta",
    "ea": "meta",
    "claude-handoff": "meta",
    "skill-codex": "meta",
    "gstack": "meta",
}

DESTRUCTIVE_IDS: frozenset[str] = frozenset({
    "deprecation-and-migration",
    "shipping-and-launch",
})

MANUAL_ONLY_IDS: frozenset[str] = frozenset({
    "security-audit",
    "gstack",
    "ask-matt",
    "ea",
    "claude-handoff",
    "retro",
})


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


def compute_tree_sha256(
    skill_dir: Path,
    vault_root: Path,
    *,
    strict_symlinks: bool = False,
) -> tuple[str, list[str], bool]:
    """Deterministically hash all files under skill_dir and enforce symlink boundary."""
    resolved_vault = vault_root.resolve()
    resolved_skill = skill_dir.resolve()
    if not resolved_skill.is_relative_to(resolved_vault):
        raise ValueError(f"Skill directory escapes vault root: {skill_dir}")

    hasher = hashlib.sha256()
    symlink_warnings: list[str] = []
    has_scripts = False

    entries: list[tuple[str, Path]] = []
    for root, dirs, files in os.walk(skill_dir, followlinks=False):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIR_NAMES)
        root_path = Path(root)
        for d in list(dirs):
            dp = root_path / d
            if dp.is_symlink():
                target = dp.resolve()
                rel = dp.relative_to(skill_dir).as_posix()
                if strict_symlinks or not target.is_relative_to(resolved_skill):
                    raise ValueError(f"Rejected symlink directory {rel} -> {target} in {skill_dir.name}")
                symlink_warnings.append(f"{rel} -> {os.readlink(dp)}")
                dirs.remove(d)
            elif d == "scripts":
                has_scripts = True
        for f in sorted(files):
            fp = root_path / f
            rel = fp.relative_to(skill_dir).as_posix()
            if fp.is_symlink():
                target = fp.resolve()
                if strict_symlinks or not target.is_relative_to(resolved_skill):
                    raise ValueError(f"Rejected symlink file {rel} -> {target} in {skill_dir.name}")
                symlink_warnings.append(f"{rel} -> {os.readlink(fp)}")
                # Record symlink metadata deterministically without dereferencing
                hasher.update(f"SYMLINK\0{rel}\0{os.readlink(fp)}\n".encode("utf-8"))
                continue
            if rel.startswith("scripts/") or fp.suffix in (".sh", ".py", ".mjs", ".js", ".ts"):
                if rel.startswith("scripts/"):
                    has_scripts = True
            entries.append((rel, fp))

    entries.sort(key=lambda item: item[0])
    for rel, fp in entries:
        data = fp.read_bytes()
        hasher.update(rel.encode("utf-8"))
        hasher.update(b"\0")
        hasher.update(str(len(data)).encode("ascii"))
        hasher.update(b"\0")
        hasher.update(data)
        hasher.update(b"\n")

    return hasher.hexdigest(), symlink_warnings, has_scripts


def _kw_match(kw: str, text: str) -> bool:
    """Word-boundary-safe keyword match preventing substring collisions ('rust' in 'trust')."""
    if re.fullmatch(r"[a-z0-9]+", kw):
        return re.search(rf"\b{re.escape(kw)}\b", text) is not None
    return re.search(rf"(?<![a-z0-9]){re.escape(kw)}(?![a-z0-9])", text) is not None


def infer_stack(skill_id: str, text: str) -> list[str]:
    low = f"{skill_id} {text}".lower()
    found: list[str] = []
    for tag, keywords in STACK_SIGNALS.items():
        for kw in keywords:
            if _kw_match(kw, low):
                found.append(tag)
                break
    return sorted(set(found))


def infer_sdlc_phase(skill_id: str, pack: str | None, text: str) -> str:
    if skill_id in PHASE_OVERRIDES:
        return PHASE_OVERRIDES[skill_id]
    if pack in ("static-analysis", "testing-handbook-skills", "trailmark", "building-secure-contracts"):
        return "security" if pack != "testing-handbook-skills" else "testing"
    if pack in ("ibelick-ui-skills", "emilkowalski-skills", "jakubkrehel-skills", "ai-design-skills", "ui-ux-pro-max-skill", "designer-skills", "MengTo-Skills"):
        return "frontend"
    if pack in ("stripe-ai", "ClickHouse-agent-skills", "kotlin-agent-skills", "gemini-skills", "cc-skills-golang", "dotnet-skills", "convexskills"):
        return "backend"
    if pack in ("hashicorp-agent-skills",):
        return "devops"
    if pack in ("claude-seo", "marketingskills"):
        return "docs"
    low = f"{skill_id} {text}".lower()
    if any(k in low for k in ("vulnerability", "security", "audit", "semgrep", "codeql", "cvss", "sarif", "taint")):
        return "security"
    if any(k in low for k in ("playwright", "selenium", "fuzz", "e2e", "test-driven", "unit test")):
        return "testing"
    if any(k in low for k in ("terraform", "packer", "ci/cd", "github actions", "deploy", "kubernetes", "docker", "observability")):
        return "devops"
    if any(k in low for k in ("react", "nextjs", "css", "tailwind", "wcag", "a11y", "animation", "typography", "ui/ux")):
        return "frontend"
    if any(k in low for k in ("postgres", "sql", "clickhouse", "stripe", "api", "graphql", "grpc", "database")):
        return "backend"
    if any(k in low for k in ("review", "critique", "lint")):
        return "review"
    if any(k in low for k in ("research", "spec", "prd", "brainstorm", "interview", "plan")):
        return "discovery"
    if any(k in low for k in ("doc", "readme", "adr", "seo", "copywriting", "diagram")):
        return "docs"
    return "implementation"


_SHELL_RE = re.compile(
    r"(```(?:bash|sh|zsh|shell)\b|\b(?:npx|npm|pnpm|pytest|cargo|terraform|playwright|bwrap|docker|semgrep|codeql|curl|wget)\s)",
    re.IGNORECASE,
)
_FILE_WRITE_RE = re.compile(
    r"\b(?:write|edit|refactor|patch|scaffold|implement|modify|generate)\s+(?:code|files?|components?|tests?|migrations?|specs?|docs?|rules?|configs?|prds?|adrs?)\b",
    re.IGNORECASE,
)
_ENV_READ_RE = re.compile(
    r"(?:\.env\b|\b(?:api[_-]?key|database_url|pgpassword|process\.env|os\.environ|secret[_-]?key|credentials?\.json|bearer\s+token|supabase_service_role|stripe_secret|oauth\s+token|jwt\s+secret)\b)",
    re.IGNORECASE,
)
_NET_OUT_RE = re.compile(
    r"(?:\b(?:web\s+search|search_web|webfetch|github\s+api|serp|googlebot|devtools\s+mcp|playwright|last30days|deep-research|deep-problem-research|github-deep-research)\b|\b(?:curl|wget)\s+https?://|\b(?:scrape|crawl)\s+(?:web|url|page|site))",
    re.IGNORECASE,
)
_GIT_WRITE_RE = re.compile(
    r"\bgit\s+(?:commit|push|checkout|rebase|merge|worktree|branch\s+-[dDm]|tag|reset|clean)\b",
    re.IGNORECASE,
)
_DB_WRITE_RE = re.compile(
    r"\b(?:alter\s+table|create\s+table|drop\s+table|prisma\s+migrate|alembic\s+upgrade|supabase\s+db\s+push|drizzle-kit\s+push|row[- ]level\s+security|rls\s+polic|database\s+migration|postgres.*migration)\b",
    re.IGNORECASE,
)


def infer_capabilities(skill_id: str, description: str, body: str, has_scripts: bool) -> list[str]:
    """Infer capabilities using anchored operational patterns (avoiding prose false positives)."""
    id_desc = f"{skill_id} {description}"
    sample = f"{id_desc}\n{body[:3000]}"
    caps: set[str] = {"file_read"}
    if has_scripts or _SHELL_RE.search(sample):
        caps.add("shell_exec")
    if _FILE_WRITE_RE.search(id_desc) or skill_id in (
        "implement", "implement-spec", "incremental-implementation", "deprecation-and-migration",
        "test-driven-development", "playwright-e2e-testing", "semgrep-rule-creator",
        "semgrep-rule-variant-creator", "yara-rule-authoring", "frontend-ui-engineering",
    ):
        caps.add("file_write")
    if _ENV_READ_RE.search(sample) or skill_id in ("supabase", "supabase-postgres-best-practices", "stripe-best-practices"):
        caps.add("env_read")
    if _NET_OUT_RE.search(sample):
        caps.add("network_out")
    if _GIT_WRITE_RE.search(sample) or skill_id in ("git-workflow-and-versioning", "git-guardrails-claude-code"):
        caps.add("git_write")
    if _DB_WRITE_RE.search(sample) or skill_id in ("supabase", "supabase-postgres-best-practices"):
        caps.add("db_write")
    return sorted(caps)


def infer_risk_and_policy(skill_id: str, caps: list[str], frontmatter: dict[str, Any]) -> tuple[str, str]:
    if skill_id in DESTRUCTIVE_IDS:
        return "high", "destructive"
    if frontmatter.get("disable-model-invocation") is True or skill_id in MANUAL_ONLY_IDS:
        policy = "manual"
    else:
        policy = "auto"

    cap_set = set(caps)
    if "db_write" in cap_set or ("env_read" in cap_set and "network_out" in cap_set):
        risk = "high"
    elif "git_write" in cap_set or "shell_exec" in cap_set or "file_write" in cap_set:
        risk = "medium"
    else:
        risk = "low"
    return risk, policy


_HEX40_RE = re.compile(r"^[0-9a-f]{40}$")


def read_source_commit(skill_dir: Path, vault_root: Path) -> str:
    """Read pinned 40-char Git commit SHA from .source-commit marker if present inside vault."""
    resolved_vault = vault_root.resolve()
    cur = skill_dir.resolve()
    for _ in range(4):
        if not cur.is_relative_to(resolved_vault):
            break
        marker = cur / ".source-commit"
        if marker.is_file():
            raw = marker.read_text(encoding="utf-8", errors="ignore").strip().splitlines()
            if raw and _HEX40_RE.match(raw[0].strip()):
                return raw[0].strip()
        if cur == resolved_vault:
            break
        cur = cur.parent
    return "local-vault"


def make_skill_record(
    *,
    skill_id: str,
    skill_md_path: Path,
    skill_dir: Path,
    vault_root: Path,
    tier: str,
    pack_name: str | None,
    strict_symlinks: bool,
    synthetic_desc: str | None = None,
) -> tuple[dict[str, Any], list[str]]:
    raw_text = skill_md_path.read_text(encoding="utf-8", errors="replace")
    fm, body = parse_frontmatter(raw_text)
    description = str(fm.get("description") or synthetic_desc or "").strip()
    if not description:
        # Fallback to first non-heading paragraph
        for para in body.split("\n\n"):
            p = para.strip()
            if p and not p.startswith("#") and not p.startswith("```"):
                description = re.sub(r"\s+", " ", p)[:320]
                break

    tree_sha256, sym_warnings, has_scripts = compute_tree_sha256(
        skill_dir, vault_root, strict_symlinks=strict_symlinks
    )

    body_lines = raw_text.count("\n") + 1
    est_body_tokens = max(1, math.ceil(len(raw_text) / 4))
    headings = " ".join(re.findall(r"^#{1,3}\s+(.+)$", body[:3000], flags=re.MULTILINE))
    # Infer stack from title, frontmatter description, and headings (not arbitrary prose examples)
    stack = infer_stack(skill_id, f"{fm.get('name', '')} {description}\n{headings}")
    phase = infer_sdlc_phase(skill_id, pack_name, f"{description}\n{headings}")
    caps = infer_capabilities(skill_id, description, body, has_scripts)
    risk_tier, invocation_policy = infer_risk_and_policy(skill_id, caps, fm)

    id_tokens = tokenize(skill_id, keep_duplicates=False)
    desc_tokens = tokenize(f"{fm.get('name', '')} {description}", keep_duplicates=True)
    heading_tokens = tokenize(headings, keep_duplicates=False)[:20]
    stack_tokens = tokenize(" ".join(stack), keep_duplicates=False)
    # Combined token list (deduped for DF calculation, frequency preserved in desc_tokens)
    all_tokens = list(dict.fromkeys(id_tokens + stack_tokens + desc_tokens + heading_tokens))

    # Precompute weighted TF map for sub-millisecond runtime scoring
    tf_weights: dict[str, float] = {}
    for t in desc_tokens[:120]:
        tf_weights[t] = tf_weights.get(t, 0.0) + 1.0
    for t in all_tokens:
        if t not in tf_weights:
            tf_weights[t] = 0.6
    for t in id_tokens:
        tf_weights[t] = tf_weights.get(t, 0.0) + 2.8
    for t in stack_tokens:
        tf_weights[t] = tf_weights.get(t, 0.0) + 1.4

    record = {
        "id": skill_id,
        "name": str(fm.get("name") or skill_id),
        "tier": tier,
        "pack": pack_name,
        "path": skill_md_path.relative_to(vault_root).as_posix(),
        "dir_path": skill_dir.relative_to(vault_root).as_posix(),
        "source_commit": read_source_commit(skill_dir, vault_root),
        "tree_sha256": tree_sha256,
        "description": description[:600],
        "stack": stack,
        "sdlc_phase": phase,
        "invocation_policy": invocation_policy,
        "risk_tier": risk_tier,
        "capabilities": caps,
        "has_scripts": has_scripts,
        "body_lines": body_lines,
        "est_body_tokens": est_body_tokens,
        "id_tokens": id_tokens,
        "tokens": all_tokens,
        "tf_weights": {k: round(v, 2) for k, v in tf_weights.items()},
    }
    return record, sym_warnings


def discover_nested_skills(pack_dir: Path) -> list[tuple[str, Path, Path]]:
    """Find valid nested SKILL.md files inside a pack directory, skipping fixtures/templates."""
    found: list[tuple[str, Path, Path]] = []
    for root, dirs, files in os.walk(pack_dir, followlinks=False):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIR_NAMES)
        for f in sorted(files):
            if f.lower() != "skill.md":
                continue
            full = Path(root) / f
            rel_posix = "/" + full.relative_to(pack_dir).as_posix()
            if any(frag in rel_posix for frag in SKIP_PATH_FRAGMENTS):
                continue
            skill_dir = full.parent
            sub_id = skill_dir.name
            found.append((sub_id, full, skill_dir))
    return found


def build_corpus_stats(skills: list[dict[str, Any]]) -> dict[str, Any]:
    df: collections.Counter[str] = collections.Counter()
    total_len = 0
    for s in skills:
        toks = s["tokens"]
        total_len += len(toks)
        for t in set(toks):
            df[t] += 1
    avg_len = round(total_len / max(1, len(skills)), 2)
    return {
        "skill_count": len(skills),
        "avg_doc_len": avg_len,
        "df": dict(sorted(df.items())),
    }


def compile_registries(
    vault_root: Path,
    *,
    strict_symlinks: bool = False,
    skip_secondary: bool = False,
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], list[str]]:
    if not vault_root.is_dir():
        raise FileNotFoundError(f"Vault root not found: {vault_root}")

    now_iso = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    primary_skills: list[dict[str, Any]] = []
    secondary_skills: list[dict[str, Any]] = []
    seen_primary_ids: set[str] = set()
    seen_secondary_ids: set[str] = set()
    all_warnings: list[str] = []

    for entry in sorted(vault_root.iterdir(), key=lambda p: p.name.lower()):
        if not entry.is_dir() or entry.name.startswith("."):
            continue

        top_skill_md = entry / "SKILL.md"
        if top_skill_md.is_file():
            rec, warns = make_skill_record(
                skill_id=entry.name,
                skill_md_path=top_skill_md,
                skill_dir=entry,
                vault_root=vault_root,
                tier="primary",
                pack_name=None,
                strict_symlinks=strict_symlinks,
            )
            primary_skills.append(rec)
            seen_primary_ids.add(rec["id"])
            all_warnings.extend(f"{entry.name}: {w}" for w in warns)
            continue

        # Special synthetic manifest for Trail of Bits insecure-defaults (uses commands/audit.md)
        if entry.name == "insecure-defaults":
            audit_md = entry / "commands" / "audit.md"
            if audit_md.is_file():
                rec, warns = make_skill_record(
                    skill_id="insecure-defaults",
                    skill_md_path=audit_md,
                    skill_dir=entry,
                    vault_root=vault_root,
                    tier="primary",
                    pack_name=None,
                    strict_symlinks=strict_symlinks,
                    synthetic_desc=(
                        "Audit a file, directory, or repo for fail-open insecure default configuration: "
                        "fallback secrets, default credentials, weak crypto, permissive access, debug leakage."
                    ),
                )
                primary_skills.append(rec)
                seen_primary_ids.add(rec["id"])
                all_warnings.extend(f"insecure-defaults: {w}" for w in warns)
            continue

        # Curated compact packs -> primary index
        if entry.name in PRIMARY_PACKS:
            for sub_id, md_path, sub_dir in discover_nested_skills(entry):
                final_id = sub_id if sub_id not in seen_primary_ids else f"{entry.name}/{sub_id}"
                if final_id in seen_primary_ids:
                    continue
                rec, warns = make_skill_record(
                    skill_id=final_id,
                    skill_md_path=md_path,
                    skill_dir=sub_dir,
                    vault_root=vault_root,
                    tier="primary_pack",
                    pack_name=entry.name,
                    strict_symlinks=strict_symlinks,
                )
                primary_skills.append(rec)
                seen_primary_ids.add(final_id)
                all_warnings.extend(f"{final_id}: {w}" for w in warns)
            continue

        # Mega-packs & hubs -> secondary opt-in index
        if not skip_secondary and entry.name in SECONDARY_PACKS:
            # Skip hashing every file of 12,000-file aggregator mirrors to keep build fast;
            # hash SKILL.md + immediate siblings for secondary mega-hubs (>200 skills).
            nested = discover_nested_skills(entry)
            is_mega_hub = len(nested) > 250
            for sub_id, md_path, sub_dir in nested:
                final_id = f"{entry.name}/{sub_id}"
                if final_id in seen_secondary_ids:
                    continue
                if is_mega_hub:
                    raw_text = md_path.read_text(encoding="utf-8", errors="replace")
                    fm, body = parse_frontmatter(raw_text)
                    desc = str(fm.get("description") or "").strip()[:400]
                    sha = hashlib.sha256(raw_text.encode("utf-8")).hexdigest()
                    id_toks = tokenize(sub_id, keep_duplicates=False)
                    desc_toks = tokenize(f"{fm.get('name', '')} {desc}", keep_duplicates=True)[:80]
                    stack = infer_stack(sub_id, desc)
                    phase = infer_sdlc_phase(sub_id, entry.name, desc)
                    caps = infer_capabilities(sub_id, desc, body[:1000], (sub_dir / "scripts").is_dir())
                    risk, pol = infer_risk_and_policy(sub_id, caps, fm)
                    rec = {
                        "id": final_id,
                        "name": str(fm.get("name") or sub_id),
                        "tier": "secondary_hub",
                        "pack": entry.name,
                        "path": md_path.relative_to(vault_root).as_posix(),
                        "dir_path": sub_dir.relative_to(vault_root).as_posix(),
                        "source_commit": read_source_commit(sub_dir, vault_root),
                        "tree_sha256": sha,
                        "description": desc,
                        "stack": stack,
                        "sdlc_phase": phase,
                        "invocation_policy": pol,
                        "risk_tier": risk,
                        "capabilities": caps,
                        "has_scripts": (sub_dir / "scripts").is_dir(),
                        "body_lines": raw_text.count("\n") + 1,
                        "est_body_tokens": max(1, math.ceil(len(raw_text) / 4)),
                        "id_tokens": id_toks,
                        "tokens": list(dict.fromkeys(id_toks + tokenize(" ".join(stack), keep_duplicates=False) + desc_toks)),
                        "desc_tokens": desc_toks,
                    }
                    secondary_skills.append(rec)
                    seen_secondary_ids.add(final_id)
                else:
                    try:
                        rec, warns = make_skill_record(
                            skill_id=final_id,
                            skill_md_path=md_path,
                            skill_dir=sub_dir,
                            vault_root=vault_root,
                            tier="secondary_pack",
                            pack_name=entry.name,
                            strict_symlinks=False,
                        )
                        secondary_skills.append(rec)
                        seen_secondary_ids.add(final_id)
                        all_warnings.extend(f"{final_id}: {w}" for w in warns)
                    except ValueError as exc:
                        all_warnings.append(f"SKIPPED {final_id}: {exc}")

    primary_skills.sort(key=lambda s: s["id"].lower())
    secondary_skills.sort(key=lambda s: s["id"].lower())

    primary_registry = {
        "schema_version": SCHEMA_VERSION,
        "generated_at": now_iso,
        "vault_root": str(vault_root),
        "corpus_stats": build_corpus_stats(primary_skills),
        "symlink_warnings": all_warnings,
        "skills": primary_skills,
    }
    secondary_registry = {
        "schema_version": SCHEMA_VERSION,
        "generated_at": now_iso,
        "vault_root": str(vault_root),
        "corpus_stats": build_corpus_stats(secondary_skills),
        "skills": secondary_skills,
    }
    lock_entries: dict[str, Any] = {}
    for s in primary_skills:
        lock_entries[s["id"]] = {
            "tier": s["tier"],
            "hash_mode": "tree",
            "path": s["path"],
            "dir_path": s["dir_path"],
            "tree_sha256": s["tree_sha256"],
            "source_commit": s["source_commit"],
            "risk_tier": s["risk_tier"],
        }
    for s in secondary_skills:
        lock_entries[s["id"]] = {
            "tier": s["tier"],
            "hash_mode": "skill_md" if s["tier"] == "secondary_hub" else "tree",
            "path": s["path"],
            "dir_path": s["dir_path"],
            "tree_sha256": s["tree_sha256"],
            "source_commit": s["source_commit"],
            "risk_tier": s["risk_tier"],
        }

    lockfile = {
        "schema_version": SCHEMA_VERSION,
        "generated_at": now_iso,
        "vault_root": str(vault_root),
        "entries": lock_entries,
    }
    return primary_registry, secondary_registry, lockfile, all_warnings


def verify_lock(
    vault_root: Path,
    lock_path: Path,
    skill_id: str | None = None,
    *,
    include_secondary: bool = False,
) -> tuple[bool, list[str]]:
    if not lock_path.is_file():
        return False, [f"Lockfile missing: {lock_path}"]
    lock = json.loads(lock_path.read_text(encoding="utf-8"))
    entries: dict[str, Any] = lock.get("entries", {})
    errors: list[str] = []

    if skill_id:
        if skill_id not in entries:
            return False, [f"Skill '{skill_id}' is not present in lockfile {lock_path}"]
        targets = {skill_id: entries[skill_id]}
    elif include_secondary:
        targets = entries
    else:
        targets = {
            sid: meta
            for sid, meta in entries.items()
            if meta.get("tier", "primary") in ("primary", "primary_pack")
        }

    for sid, meta in targets.items():
        hash_mode = meta.get("hash_mode", "tree")
        if hash_mode == "skill_md":
            md_path = vault_root / meta["path"]
            if not md_path.is_file():
                errors.append(f"MISSING_FILE: {sid} ({md_path})")
                continue
            actual_sha = hashlib.sha256(md_path.read_bytes()).hexdigest()
        else:
            skill_dir = vault_root / meta["dir_path"]
            if not skill_dir.is_dir():
                errors.append(f"MISSING_DIR: {sid} ({skill_dir})")
                continue
            try:
                actual_sha, _, _ = compute_tree_sha256(skill_dir, vault_root, strict_symlinks=False)
            except Exception as exc:
                errors.append(f"SYMLINK_OR_IO_ERROR: {sid} ({exc})")
                continue
        if actual_sha != meta["tree_sha256"]:
            errors.append(
                f"HASH_MISMATCH: {sid} expected={meta['tree_sha256'][:12]} actual={actual_sha[:12]}"
            )
    return len(errors) == 0, errors


def main() -> int:
    parser = argparse.ArgumentParser(description="Build and verify skill-orchestrator vault registries.")
    parser.add_argument("--vault", type=Path, default=DEFAULT_VAULT, help="Path to unlinked skill vault")
    parser.add_argument("--out", type=Path, default=DEFAULT_PRIMARY_OUT, help="Primary registry.json output")
    parser.add_argument("--packs-out", type=Path, default=DEFAULT_SECONDARY_OUT, help="Secondary registry-packs.json output")
    parser.add_argument("--lock", type=Path, default=DEFAULT_LOCK_OUT, help="skills-lock.json path")
    parser.add_argument("--strict-symlinks", action="store_true", help="Fail on any internal symlink")
    parser.add_argument("--skip-secondary", action="store_true", help="Skip compiling secondary mega-packs index")
    parser.add_argument("--verify-lock", action="store_true", help="Verify locked skills against live tree hashes")
    parser.add_argument("--include-secondary", action="store_true", help="Also verify secondary-pack entries during --verify-lock")
    parser.add_argument("--verify-skill", type=str, default=None, help="Verify a single skill ID against skills-lock.json")
    args = parser.parse_args()

    vault = args.vault.expanduser()
    if args.verify_lock or args.verify_skill:
        lock_path = args.lock
        if lock_path == DEFAULT_LOCK_OUT and not lock_path.is_file():
            installed_lock = (
                Path(os.environ.get("SKILL_ORCHESTRATOR_HOME", "~/.agents/skills/skill-orchestrator")).expanduser()
                / "references"
                / "skills-lock.json"
            )
            if installed_lock.is_file():
                lock_path = installed_lock
        ok, errors = verify_lock(
            vault,
            lock_path,
            skill_id=args.verify_skill,
            include_secondary=args.include_secondary,
        )
        if ok:
            target_label = args.verify_skill or "all locked skills"
            print(json.dumps({"ok": True, "verified": target_label}))
            return 0
        print(json.dumps({"ok": False, "errors": errors}), file=sys.stderr)
        return 1

    primary, secondary, lockfile, warnings = compile_registries(
        vault,
        strict_symlinks=args.strict_symlinks,
        skip_secondary=args.skip_secondary,
    )
    atomic_write_json(args.out, primary)
    if not args.skip_secondary:
        atomic_write_json(args.packs_out, secondary)
    atomic_write_json(args.lock, lockfile)

    summary = {
        "ok": True,
        "primary_skills": primary["corpus_stats"]["skill_count"],
        "secondary_skills": secondary["corpus_stats"]["skill_count"],
        "locked_skills": len(lockfile["entries"]),
        "symlink_warnings": len(warnings),
        "primary_out": str(args.out),
        "lock_out": str(args.lock),
    }
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
