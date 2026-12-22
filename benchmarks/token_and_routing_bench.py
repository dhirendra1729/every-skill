#!/usr/bin/env python3
"""Upfront Discovery Token Overhead & Tier 2 Routing Latency Benchmark.

Empirically measures:
  1. Upfront context-window discovery token overhead (`ceil(chars / 4)`):
     - Single exposed `skills/skill-orchestrator/SKILL.md` frontmatter discovery cost
       (`name` + `description` tokens, YAML frontmatter tokens, full `SKILL.md` tokens)
     - Compared against directly linking 50, 100, and all primary vault skills
       (plus secondary pack totals when present in the live vault)
     - Lazy wave-isolated execution body cost vs eager full-body loading
  2. Tier 2 deterministic BM25+TF-IDF hybrid routing benchmark:
     - Rank-1 accuracy, negative recall, destructive false triggers
     - Index build latency, mean / median / p95 / p99 per-query latency (ms)

Supports both live mode (reading compiled `registry.json` when available) and
self-contained `--fixture` mode (synthetic 120-skill catalog + 60 positive & 12
negative routing cases) for fresh CI clones with zero live vault.

Python 3.11+ standard library only.
"""
from __future__ import annotations

import argparse
import collections
import datetime
import json
import math
import os
import platform
import statistics
import sys
import time
from pathlib import Path
from typing import Any

BENCH_DIR = Path(__file__).resolve().parent
REPO_ROOT = BENCH_DIR.parent
ORCH_DIR = REPO_ROOT / "skills" / "skill-orchestrator"
SCRIPTS_DIR = ORCH_DIR / "scripts"
REFS_DIR = ORCH_DIR / "references"
EVALS_DIR = ORCH_DIR / "evals"
sys.path.insert(0, str(SCRIPTS_DIR))

from match_skills import _build_runtime_index, load_conflict_matrix, resolve_dag, score_skills  # noqa: E402
from text_utils import parse_frontmatter, tokenize  # noqa: E402


def est_tokens(text: str) -> int:
    """Standard deterministic token estimate: ceil(chars / 4)."""
    if not text:
        return 0
    return math.ceil(len(text) / 4)


def sanitize_path(p: Path | None) -> str | None:
    """Never emit machine-local user home directory paths in benchmark outputs."""
    if p is None:
        return None
    resolved = p.resolve()
    try:
        return resolved.relative_to(REPO_ROOT.resolve()).as_posix()
    except ValueError:
        pass
    home = Path.home().resolve()
    try:
        return "~/" + resolved.relative_to(home).as_posix()
    except ValueError:
        return p.name


def resolve_live_registry(explicit: Path | None) -> Path | None:
    if explicit is not None:
        return explicit if explicit.is_file() else None
    repo_reg = REFS_DIR / "registry.json"
    if repo_reg.is_file():
        return repo_reg
    installed = (
        Path(os.environ.get("SKILL_ORCHESTRATOR_HOME", "~/.agents/skills/skill-orchestrator")).expanduser()
        / "references"
        / "registry.json"
    )
    if installed.is_file():
        return installed
    return None


def resolve_live_secondary(primary_path: Path | None) -> Path | None:
    if primary_path is None:
        return None
    cand = primary_path.parent / "registry-packs.json"
    return cand if cand.is_file() else None


def build_synthetic_fixture() -> tuple[dict[str, Any], dict[str, Any]]:
    """Build a realistic 120-skill synthetic catalog and 60+12 routing eval suite for CI fixture mode."""
    templates: list[tuple[str, str, list[str], str, str, list[str], int]] = [
        # (id, description, stack, phase, policy, capabilities, body_tokens)
        (
            "grill-me",
            "Relentlessly stress-test a product plan or architecture decision tree by challenging assumptions before implementation begins.",
            [], "discovery", "auto", ["file_read"], 1450,
        ),
        (
            "domain-modeling",
            "Sharpen ubiquitous language terminology, bounded contexts, entities, invariants, and edit GLOSSARY.md domain models.",
            [], "discovery", "auto", ["file_read", "file_write"], 1620,
        ),
        (
            "spec-driven-development",
            "Draft versioned SPEC.md PRDs with clear objectives, non-goals, acceptance criteria, and delta specs before coding.",
            [], "discovery", "auto", ["file_read", "file_write"], 1980,
        ),
        (
            "planning-and-task-breakdown",
            "Break an approved SPEC.md into small ordered atomic implementable engineering tasks with dependency graphs.",
            [], "discovery", "auto", ["file_read", "file_write"], 1540,
        ),
        (
            "brainstorming",
            "Explore divergent creative product and architectural approaches before building a brand new feature.",
            [], "discovery", "auto", ["file_read"], 1290,
        ),
        (
            "deep-research",
            "Run systematic multi-phase technical deep research with broad source exploration, synthesis, and verification.",
            [], "discovery", "auto", ["file_read", "network_out"], 2140,
        ),
        (
            "frontend-ui-engineering",
            "Build responsive accessible WCAG 2.1 AA frontend UI components with semantic HTML, keyboard focus, and clean state management.",
            ["react", "typescript", "css-ui"], "frontend", "auto", ["file_read", "file_write"], 2480,
        ),
        (
            "frontend-architect",
            "Structure large frontend codebases with feature-based folder organization, state boundaries, data-fetching layers, and bundle budgets.",
            ["react", "nextjs", "typescript"], "frontend", "auto", ["file_read"], 2210,
        ),
        (
            "impeccable-design-polish",
            "Post-generation visual polish pass to remove generic AI slop, refine typography hierarchy, spacing, responsiveness, and a11y.",
            ["css-ui", "react"], "polish", "auto", ["file_read", "file_write"], 1890,
        ),
        (
            "motion-design",
            "Choreograph kinetic motion design, spring animation physics, CSS keyframes, and reduced-motion accessibility for web interfaces.",
            ["css-ui", "react"], "frontend", "auto", ["file_read", "file_write"], 1730,
        ),
        (
            "diagram-design",
            "Create crisp SVG architecture diagrams, Sankey flows, Wardley maps, and visual system documentation.",
            [], "docs", "auto", ["file_read", "file_write"], 2060,
        ),
        (
            "api-and-interface-design",
            "Design contract-first REST and RPC API boundaries respecting Hyrum's Law, versioning, idempotency, and structured error semantics.",
            ["typescript", "python"], "backend", "auto", ["file_read", "file_write"], 2120,
        ),
        (
            "supabase-postgres-best-practices",
            "Optimize slow Postgres queries with EXPLAIN ANALYZE, composite indexes, pgvector search, schema design, and Supabase RLS row-level security policies.",
            ["postgres", "supabase"], "backend", "auto", ["file_read", "file_write", "env_read", "db_write"], 2650,
        ),
        (
            "stripe-best-practices",
            "Implement Stripe checkout sessions, webhook signature verification, idempotency keys, billing subscriptions, and payment intents.",
            ["stripe", "typescript"], "backend", "auto", ["file_read", "file_write", "env_read"], 2340,
        ),
        (
            "clickhouse-best-practices",
            "Design ClickHouse MergeTree table engines, primary sorting keys, materialized views, and analytical OLAP query optimization.",
            ["clickhouse"], "backend", "auto", ["file_read"], 2410,
        ),
        (
            "systematic-debugging",
            "Root-cause debugging workflow using hypothesis falsification, stack trace analysis, minimal reproduction, and regression tests.",
            ["python", "typescript"], "implementation", "auto", ["file_read", "shell_exec"], 1820,
        ),
        (
            "incremental-implementation",
            "Implement multi-file engineering features in thin vertical slices behind feature flags with continuous verification.",
            [], "implementation", "auto", ["file_read", "file_write"], 1690,
        ),
        (
            "deprecation-and-migration",
            "Safely deprecate legacy APIs and execute zero-downtime expand-and-contract database column migrations with rollback plans.",
            ["postgres"], "implementation", "destructive", ["file_read", "file_write", "db_write"], 2180,
        ),
        (
            "test-driven-development",
            "Drive bug fixes and features using strict red-green-refactor TDD by writing a failing unit test first.",
            ["python", "typescript"], "testing", "auto", ["file_read", "file_write", "shell_exec"], 1940,
        ),
        (
            "verification-before-completion",
            "Require fresh executable build, lint, and test command evidence before making any completion or passing claim.",
            [], "testing", "auto", ["file_read", "shell_exec"], 1310,
        ),
        (
            "playwright-e2e-testing",
            "Write deterministic @playwright/test TypeScript end-to-end browser specs with Page Objects, locators, traces, and fixtures.",
            ["playwright", "typescript"], "testing", "auto", ["file_read", "file_write", "shell_exec", "network_out"], 2590,
        ),
        (
            "browser-testing-with-devtools",
            "Inspect live DOM layout, console errors, and network waterfalls via Chrome DevTools Protocol.",
            ["playwright", "javascript"], "testing", "auto", ["file_read", "network_out"], 1780,
        ),
        (
            "cargo-fuzz",
            "Write cargo-fuzz libFuzzer harnesses and corpus seeds to fuzz Rust parsers and unsafe boundaries.",
            ["rust"], "testing", "auto", ["file_read", "file_write", "shell_exec"], 1910,
        ),
        (
            "code-review-and-quality",
            "Conduct multi-axis code reviews covering correctness, readability, maintainability, error handling, and test coverage before merging PR diffs.",
            ["git"], "review", "auto", ["file_read"], 1850,
        ),
        (
            "security-audit",
            "Perform comprehensive full-codebase security audits, threat modeling, authentication review, and vulnerability hardening.",
            ["security"], "security", "manual", ["file_read", "shell_exec"], 2920,
        ),
        (
            "differential-review",
            "Security-focused differential PR commit review calculating blast radius via git blame and changed trust boundaries.",
            ["security", "git"], "security", "auto", ["file_read", "shell_exec"], 2240,
        ),
        (
            "insecure-defaults",
            "Audit repositories for fail-open insecure default configurations, fallback secrets, weak cryptography, and debug leakage.",
            ["security"], "security", "auto", ["file_read"], 1760,
        ),
        (
            "supply-chain-risk-auditor",
            "Audit npm, PyPI, Cargo, and Go dependency lockfiles for supply-chain advisories, typosquatting, and risky postinstall scripts.",
            ["security", "javascript", "python"], "security", "auto", ["file_read", "shell_exec"], 2390,
        ),
        (
            "semgrep-rule-creator",
            "Author precision Semgrep static analysis SAST detection rules for SSRF, SQLi, XSS, and taint tracking with unit tests.",
            ["security"], "security", "auto", ["file_read", "file_write", "shell_exec"], 2150,
        ),
        (
            "agentic-actions-auditor",
            "Audit GitHub Actions workflows and AI CI triggers for prompt injection, script injection, and untrusted pull request inputs.",
            ["security", "github-actions"], "security", "auto", ["file_read"], 2010,
        ),
        (
            "rust-review",
            "Audit Rust crates for unsafe blocks, FFI soundness, concurrency data races, integer overflow, and panic denial of service.",
            ["rust", "security"], "security", "auto", ["file_read"], 2280,
        ),
        (
            "c-review",
            "Audit native C and C++ codebases for buffer overflows, use-after-free, integer truncation, and memory corruption.",
            ["c-cpp", "security"], "security", "auto", ["file_read"], 2310,
        ),
        (
            "cvss-scoring",
            "Calculate accurate CVSS v4.0 vector strings and severity metrics for triaged security vulnerabilities.",
            ["security"], "security", "auto", ["file_read"], 1490,
        ),
        (
            "yara-rule-authoring",
            "Author optimized YARA-X malware detection signatures and IOC matching rules with minimal false positives.",
            ["security"], "security", "auto", ["file_read", "file_write"], 1870,
        ),
        (
            "git-workflow-and-versioning",
            "Split working trees into clean atomic git commits, manage rebase branches, and author semantic version changelogs.",
            ["git"], "devops", "auto", ["file_read", "git_write", "shell_exec"], 1680,
        ),
        (
            "ci-cd-and-automation",
            "Configure GitHub Actions CI/CD pipelines, build caching, quality gates, matrix testing, and automated release workflows.",
            ["github-actions"], "devops", "auto", ["file_read", "file_write", "shell_exec"], 2190,
        ),
        (
            "observability-and-instrumentation",
            "Add OpenTelemetry distributed tracing, structured JSON logging, RED metrics, Prometheus counters, and symptom-based alerting.",
            ["observability"], "devops", "auto", ["file_read", "file_write"], 2260,
        ),
        (
            "shipping-and-launch",
            "Prepare production launch pre-launch checklists, staged canary rollouts, feature flag ramps, and rollback runbooks.",
            [], "devops", "destructive", ["file_read", "shell_exec"], 1950,
        ),
        (
            "terraform-style-guide",
            "Write clean HashiCorp Terraform HCL modules, state layouts, variable validation, and automated terraform test suites.",
            ["terraform"], "devops", "auto", ["file_read", "file_write", "shell_exec"], 2040,
        ),
        (
            "web-perf",
            "Audit Core Web Vitals, Lighthouse LCP/CLS/INP regressions, font loading, and bundle splitting for web performance.",
            ["nextjs", "cloudflare"], "testing", "auto", ["file_read", "shell_exec"], 2110,
        ),
        (
            "documentation-and-adrs",
            "Write Architecture Decision Records (ADRs), keep technical READMEs accurate, and detect documentation drift from code.",
            [], "docs", "auto", ["file_read", "file_write"], 1640,
        ),
        (
            "humanizer",
            "Rewrite robotic AI-generated prose by removing inflated buzzwords, repetitive triads, and unnatural phrasing.",
            [], "polish", "auto", ["file_read", "file_write"], 1510,
        ),
        (
            "github-seo",
            "Optimize GitHub repository README structure, social preview visuals, topics, badges, and developer conversion funnels.",
            ["seo"], "docs", "auto", ["file_read", "file_write"], 1830,
        ),
        (
            "docker-hardening",
            "Build minimal multi-stage Dockerfiles with non-root users, distroless base images, SBOM attestation, and BuildKit cache mounts.",
            ["docker"], "devops", "auto", ["file_read", "file_write"], 1970,
        ),
        (
            "kubernetes-manifests",
            "Author hardened Kubernetes Deployment, NetworkPolicy, HPA, and PodDisruptionBudget manifests with resource limits.",
            ["kubernetes"], "devops", "auto", ["file_read", "file_write"], 2190,
        ),
        (
            "prisma-schema-patterns",
            "Design Prisma ORM schemas, safe expand-contract migrations, connection pooling, and typed query optimization.",
            ["prisma", "postgres", "typescript"], "backend", "auto", ["file_read", "file_write", "db_write"], 2020,
        ),
        (
            "redis-caching-patterns",
            "Implement Redis caching strategies, distributed locks, rate limiting, streams, and memory eviction tuning.",
            ["observability"], "backend", "auto", ["file_read", "file_write"], 1890,
        ),
        (
            "graphql-federation",
            "Design federated GraphQL schemas, Apollo subgraphs, DataLoader batching, and query complexity limits.",
            ["typescript"], "backend", "auto", ["file_read", "file_write"], 2080,
        ),
        (
            "python-async-patterns",
            "Architect asyncio TaskGroups, structured concurrency, cancellation safety, and high-throughput FastAPI endpoints in Python.",
            ["python"], "backend", "auto", ["file_read", "file_write"], 1930,
        ),
        (
            "golang-concurrency",
            "Write idiomatic Go errgroup pipelines, context cancellation, race-free channels, and pprof CPU/memory profiling.",
            ["golang"], "backend", "auto", ["file_read", "file_write"], 2050,
        ),
    ]

    # Expand to 120 skills with realistic domain specialist pack entries (non-colliding vocabulary)
    extra_domains = [
        ("dbt-modeling", "Build modular dbt SQL staging, intermediate, and mart models with schema tests and lineage docs.", ["dbt"], "backend", 1910),
        ("duckdb-analytics", "Query Parquet and Arrow datasets locally with DuckDB analytical SQL window functions and extensions.", ["dbt"], "backend", 1740),
        ("qdrant-vector-search", "Configure Qdrant HNSW vector collections, payload filtering, quantization, and hybrid sparse-dense retrieval.", ["ai-sdk"], "backend", 1860),
        ("pydantic-ai-agents", "Build type-safe PydanticAI agents with structured output validation, dependency injection, and tool retries.", ["ai-sdk", "python"], "backend", 2010),
        ("langgraph-workflows", "Design stateful LangGraph cyclic agent graphs with checkpoint persistence and human-in-the-loop interrupts.", ["ai-sdk", "python"], "backend", 2140),
        ("expo-mobile-routing", "Build React Native Expo Router file-based navigation, deep links, and EAS build profiles.", ["expo", "react"], "frontend", 1980),
        ("swiftui-navigation", "Implement idiomatic SwiftUI NavigationStack flows, Observable state models, and VoiceOver support.", ["swift"], "frontend", 1920),
        ("flutter-state-bloc", "Structure Flutter applications using BLoC cubits, immutable Freezed state, and widget golden tests.", ["flutter"], "frontend", 1890),
        ("sveltekit-load-patterns", "Build SvelteKit server load functions, progressive form actions, and runes reactivity patterns.", ["svelte", "typescript"], "frontend", 1780),
        ("angular-signals", "Refactor Angular standalone components to fine-grained signals, deferred views, and zoneless change detection.", ["angular", "typescript"], "frontend", 1840),
        ("vue-composables", "Author reusable Vue 3 Composition API composables, Pinia stores, and Nuxt server routes.", ["vue", "typescript"], "frontend", 1790),
        ("cypress-component-tests", "Write Cypress component and network-stubbed integration tests with custom commands.", ["cypress", "typescript"], "testing", 1820),
        ("sentry-error-triage", "Configure Sentry source maps, release tracking, custom fingerprints, and transaction sampling.", ["observability"], "devops", 1710),
        ("grafana-dashboards", "Author Grafana dashboard JSON, PromQL SLO panels, and Alertmanager routing trees.", ["observability"], "devops", 1880),
        ("posthog-analytics", "Instrument PostHog product analytics events, funnels, session replays, and feature flag experiments.", ["observability"], "devops", 1690),
        ("better-auth-setup", "Configure Better Auth OAuth providers, passkeys, organization RBAC, and Drizzle session adapters.", ["typescript"], "backend", 1940),
        ("clerk-webhooks", "Integrate Clerk authentication middleware, JWT session verification, and Svix user sync webhooks.", ["typescript", "nextjs"], "backend", 1770),
        ("resend-transactional-email", "Build React Email templates and deliver reliable Resend transactional emails with webhook bounce tracking.", ["typescript"], "backend", 1620),
        ("mongodb-aggregation", "Optimize MongoDB aggregation pipelines, compound indexes, change streams, and Atlas search.", ["javascript"], "backend", 1960),
        ("neon-branching", "Automate Neon serverless Postgres preview branches per pull request with pooled connection strings.", ["postgres"], "devops", 1730),
        ("turso-libsql-edge", "Deploy low-latency Turso libSQL embedded replicas and Drizzle migrations for edge runtimes.", ["typescript"], "backend", 1680),
        ("planetscale-vitess", "Run non-blocking online schema changes and sharding key reviews on PlanetScale Vitess MySQL.", [], "backend", 1850),
        ("aws-cdk-constructs", "Author reusable AWS CDK L3 TypeScript constructs with cdk-nag compliance checks and snapshot tests.", ["aws", "typescript"], "devops", 2130),
        ("pulumi-iac-testing", "Write Pulumi TypeScript infrastructure programs with property unit mocks and CrossGuard policies.", ["aws", "typescript"], "devops", 2040),
        ("openapi-sdk-codegen", "Curate OpenAPI 3.1 specifications with strict discriminated unions and Speakeasy typed SDK generation.", ["typescript"], "backend", 1900),
        ("figma-design-tokens", "Extract Figma variables and component tokens into W3C Design Tokens JSON and Tailwind theme configs.", ["css-ui"], "frontend", 1760),
        ("fastify-plugins", "Structure high-throughput Node.js Fastify plugins, JSON Schema serialization, and Ajv validation hooks.", ["javascript", "typescript"], "backend", 1830),
        ("gsap-scroll-choreography", "Build smooth GSAP ScrollTrigger timelines with Flip layout transitions and GPU-composited transforms.", ["css-ui", "javascript"], "frontend", 1790),
        ("pdf-document-pipeline", "Extract tables, merge pages, apply OCR, and generate structured PDF reports programmatically.", ["office", "python"], "docs", 1720),
        ("xlsx-spreadsheet-models", "Build audited Excel .xlsx financial and operational models with dynamic formulas and clean formatting.", ["office", "python"], "docs", 1680),
        ("docx-report-generator", "Generate formatted Word .docx memos with styled headings, tables, and executive summaries.", ["office", "python"], "docs", 1640),
        ("pptx-slide-decks", "Assemble executive PowerPoint .pptx presentations with crisp visual layouts and speaker notes.", ["office", "python"], "docs", 1660),
        ("codeql-query-authoring", "Write custom CodeQL QL data-flow security queries and parse SARIF static analysis findings.", ["security"], "security", 2290),
        ("burpsuite-proxy-parser", "Parse Burp Suite XML and project archives to extract HTTP endpoints, headers, and findings.", ["security"], "security", 1750),
        ("solana-contract-audit", "Audit Solana Anchor programs for signer checks, PDA seed collisions, and CPI re-entrancy bugs.", ["web3", "rust", "security"], "security", 2420),
        ("solidity-entry-points", "Enumerate Solidity external state-changing entry points, modifier guards, and upgradeability storage slots.", ["web3", "security"], "security", 2180),
        ("kotlin-agp-migration", "Migrate Kotlin Android Gradle builds to AGP 9, version catalogs, and JDK toolchain conventions.", ["kotlin"], "backend", 1870),
        ("dotnet-minimal-apis", "Design ASP.NET Core minimal APIs, EF Core query projections, and OpenTelemetry instrumentation.", ["dotnet"], "backend", 2010),
        ("webgl-shader-perf", "Profile Three.js and WebGL draw calls, instanced meshes, texture compression, and fragment shaders.", ["gamedev", "javascript"], "frontend", 2090),
        ("accessibility-wcag-audit", "Audit keyboard tab order, ARIA landmarks, color contrast ratios, and screen-reader announcements.", ["css-ui"], "review", 1840),
    ]
    # Add 30 more realistic pack skills to reach 120 total
    for idx in range(1, 31):
        extra_domains.append((
            f"pack-specialist-{idx:02d}",
            f"Curated domain specialist workflow #{idx:02d} covering structured diagnostics, reproducible validation checks, and deterministic operational playbooks.",
            [],
            "implementation" if idx % 2 == 0 else "review",
            1600 + (idx * 25),
        ))

    all_specs = list(templates)
    for sid, desc, stack, phase, btoks in extra_domains:
        all_specs.append((sid, desc, stack, phase, "auto", ["file_read"], btoks))

    skills: list[dict[str, Any]] = []
    df: collections.Counter[str] = collections.Counter()
    total_len = 0

    for idx, (sid, desc, stack, phase, policy, caps, btoks) in enumerate(all_specs):
        id_toks = tokenize(sid, keep_duplicates=False)
        desc_toks = tokenize(f"{sid} {desc}", keep_duplicates=True)
        stack_toks = tokenize(" ".join(stack), keep_duplicates=False)
        all_toks = list(dict.fromkeys(id_toks + stack_toks + desc_toks))
        tf_weights: dict[str, float] = {}
        for t in desc_toks[:120]:
            tf_weights[t] = tf_weights.get(t, 0.0) + 1.0
        for t in all_toks:
            if t not in tf_weights:
                tf_weights[t] = 0.6
        for t in id_toks:
            tf_weights[t] = tf_weights.get(t, 0.0) + 2.8
        for t in stack_toks:
            tf_weights[t] = tf_weights.get(t, 0.0) + 1.4

        total_len += len(all_toks)
        for t in set(all_toks):
            df[t] += 1

        skills.append({
            "id": sid,
            "name": sid,
            "tier": "primary" if idx < 80 else "primary_pack",
            "pack": None if idx < 80 else "synthetic-pack",
            "path": f"{sid}/SKILL.md",
            "dir_path": sid,
            "source_commit": "fixture-synthetic",
            "tree_sha256": "0" * 64,
            "description": desc,
            "stack": stack,
            "sdlc_phase": phase,
            "invocation_policy": policy,
            "risk_tier": "high" if policy == "destructive" or "db_write" in caps else "low",
            "capabilities": caps,
            "has_scripts": False,
            "body_lines": max(40, btoks // 12),
            "est_body_tokens": btoks,
            "id_tokens": id_toks,
            "tokens": all_toks,
            "tf_weights": {k: round(v, 2) for k, v in tf_weights.items()},
        })

    registry = {
        "schema_version": "1.2.0",
        "generated_at": "fixture",
        "vault_root": "~/.agents/skill-vault",
        "corpus_stats": {
            "skill_count": len(skills),
            "avg_doc_len": round(total_len / max(1, len(skills)), 2),
            "df": dict(sorted(df.items())),
        },
        "skills": skills,
    }

    positive_cases = [
        {"query": "grill me relentlessly on this architecture decision tree before coding", "expected": "grill-me"},
        {"query": "sharpen ubiquitous language terminology and edit GLOSSARY.md domain model", "expected": "domain-modeling"},
        {"query": "draft a versioned SPEC.md PRD with objectives non-goals and delta specs", "expected": "spec-driven-development"},
        {"query": "break this approved SPEC.md into small ordered atomic implementable tasks", "expected": "planning-and-task-breakdown"},
        {"query": "brainstorm creative divergent product approaches before building a feature", "expected": "brainstorming"},
        {"query": "run systematic multi-phase technical deep research with source synthesis", "expected": "deep-research"},
        {"query": "build responsive accessible WCAG 2.1 AA frontend UI components with keyboard focus", "expected": "frontend-ui-engineering", "stack": ["react", "typescript"]},
        {"query": "structure large frontend codebase feature-based folder organization and bundle budget", "expected": "frontend-architect", "stack": ["react", "nextjs"]},
        {"query": "post-generation visual polish pass to remove generic AI slop and refine typography", "expected": "impeccable-design-polish", "stack": ["css-ui"]},
        {"query": "choreograph kinetic motion design spring animation physics and CSS keyframes", "expected": "motion-design", "stack": ["css-ui"]},
        {"query": "create crisp SVG architecture diagrams Sankey flows and Wardley maps", "expected": "diagram-design"},
        {"query": "design contract-first REST API boundaries respecting Hyrum's Law and error semantics", "expected": "api-and-interface-design"},
        {"query": "optimize slow Postgres queries with EXPLAIN ANALYZE indexes pgvector and Supabase RLS", "expected": "supabase-postgres-best-practices", "stack": ["postgres", "supabase"]},
        {"query": "implement Stripe checkout webhooks signature verification and idempotency keys", "expected": "stripe-best-practices", "stack": ["stripe", "typescript"]},
        {"query": "design ClickHouse MergeTree table engines sorting keys and OLAP queries", "expected": "clickhouse-best-practices", "stack": ["clickhouse"]},
        {"query": "systematic debugging with hypothesis falsification and stack trace root cause", "expected": "systematic-debugging"},
        {"query": "implement multi-file feature in thin vertical slices behind feature flags", "expected": "incremental-implementation"},
        {"query": "safely deprecate legacy API and run zero-downtime expand-and-contract column migration", "expected": "deprecation-and-migration", "stack": ["postgres"]},
        {"query": "drive bug fix using red-green-refactor TDD writing a failing unit test first", "expected": "test-driven-development"},
        {"query": "verify fresh executable build lint and test command evidence before claiming complete", "expected": "verification-before-completion"},
        {"query": "write deterministic @playwright/test TypeScript E2E browser specs with Page Objects", "expected": "playwright-e2e-testing", "stack": ["playwright", "typescript"]},
        {"query": "inspect live DOM layout console errors and network waterfalls via Chrome DevTools", "expected": "browser-testing-with-devtools", "stack": ["playwright"]},
        {"query": "write cargo-fuzz libFuzzer harnesses to fuzz our Rust parser", "expected": "cargo-fuzz", "stack": ["rust"]},
        {"query": "conduct multi-axis code review before merging this PR diff", "expected": "code-review-and-quality"},
        {"query": "perform comprehensive full-codebase security audit and threat modeling", "expected": "security-audit"},
        {"query": "security-focused differential PR commit review calculating blast radius via git blame", "expected": "differential-review"},
        {"query": "audit repo for fail-open insecure default configurations and fallback secrets", "expected": "insecure-defaults"},
        {"query": "audit npm PyPI and Go dependency lockfiles for supply-chain advisories and postinstall scripts", "expected": "supply-chain-risk-auditor"},
        {"query": "author custom Semgrep static analysis SAST detection rule for SSRF and SQLi", "expected": "semgrep-rule-creator"},
        {"query": "audit GitHub Actions workflows for prompt injection and untrusted PR inputs", "expected": "agentic-actions-auditor", "stack": ["github-actions"]},
        {"query": "audit Rust crate unsafe blocks FFI soundness concurrency hazards and panic DoS", "expected": "rust-review", "stack": ["rust"]},
        {"query": "audit native C++ codebase for buffer overflow and use-after-free memory corruption", "expected": "c-review", "stack": ["c-cpp"]},
        {"query": "calculate CVSS v4.0 vector string and severity score for this vulnerability", "expected": "cvss-scoring"},
        {"query": "author optimized YARA-X malware detection rules and IOC signatures", "expected": "yara-rule-authoring"},
        {"query": "split working tree into clean atomic git commits and semantic version changelog", "expected": "git-workflow-and-versioning"},
        {"query": "configure GitHub Actions CI CD pipeline quality gates and matrix testing", "expected": "ci-cd-and-automation", "stack": ["github-actions"]},
        {"query": "add OpenTelemetry distributed tracing structured JSON logging RED metrics and alerting", "expected": "observability-and-instrumentation"},
        {"query": "prepare production launch pre-launch checklist staged canary rollout and rollback runbook", "expected": "shipping-and-launch"},
        {"query": "write HashiCorp Terraform HCL modules variable validation and terraform test suites", "expected": "terraform-style-guide", "stack": ["terraform"]},
        {"query": "audit Core Web Vitals Lighthouse LCP CLS INP regressions and bundle splitting", "expected": "web-perf", "stack": ["nextjs"]},
        {"query": "write Architecture Decision Records ADR and detect documentation drift from code", "expected": "documentation-and-adrs"},
        {"query": "rewrite robotic AI prose removing inflated buzzwords and repetitive triads humanizer", "expected": "humanizer"},
        {"query": "optimize GitHub repository README structure social preview badges and github-seo", "expected": "github-seo"},
        {"query": "build minimal multi-stage Dockerfile with non-root user distroless image and SBOM", "expected": "docker-hardening", "stack": ["docker"]},
        {"query": "author hardened Kubernetes Deployment NetworkPolicy HPA and PodDisruptionBudget manifests", "expected": "kubernetes-manifests", "stack": ["kubernetes"]},
        {"query": "design Prisma ORM schemas connection pooling and typed query optimization", "expected": "prisma-schema-patterns", "stack": ["prisma", "postgres"]},
        {"query": "implement Redis caching strategies distributed locks rate limiting and streams", "expected": "redis-caching-patterns"},
        {"query": "design federated GraphQL schemas Apollo subgraphs and DataLoader batching", "expected": "graphql-federation"},
        {"query": "architect Python asyncio TaskGroups structured concurrency and FastAPI endpoints", "expected": "python-async-patterns", "stack": ["python"]},
        {"query": "write idiomatic Go errgroup pipelines context cancellation and pprof profiling", "expected": "golang-concurrency", "stack": ["golang"]},
        {"query": "build modular dbt SQL staging intermediate and mart models with lineage docs", "expected": "dbt-modeling", "stack": ["dbt"]},
        {"query": "query Parquet and Arrow datasets locally with DuckDB analytical SQL window functions", "expected": "duckdb-analytics", "stack": ["dbt"]},
        {"query": "configure Qdrant HNSW vector collections quantization and hybrid sparse-dense retrieval", "expected": "qdrant-vector-search", "stack": ["ai-sdk"]},
        {"query": "build type-safe PydanticAI agents with structured output validation and tool retries", "expected": "pydantic-ai-agents", "stack": ["ai-sdk", "python"]},
        {"query": "design stateful LangGraph cyclic agent graphs with checkpoint persistence", "expected": "langgraph-workflows", "stack": ["ai-sdk", "python"]},
        {"query": "write custom CodeQL QL data-flow security queries and parse SARIF findings", "expected": "codeql-query-authoring"},
        {"query": "audit Solana Anchor programs for signer checks PDA seed collisions and CPI bugs", "expected": "solana-contract-audit", "stack": ["web3", "rust"]},
        {"query": "migrate Kotlin Android Gradle build to AGP 9 and version catalogs", "expected": "kotlin-agp-migration", "stack": ["kotlin"]},
        {"query": "extract tables merge pages apply OCR and generate structured PDF reports", "expected": "pdf-document-pipeline", "stack": ["office"]},
        {"query": "build audited Excel xlsx financial models with dynamic formulas", "expected": "xlsx-spreadsheet-models", "stack": ["office"]},
    ]

    negative_cases = [
        {"query": "what time is it in Tokyo right now?", "expect_quiet": True},
        {"query": "thanks that looks great!", "expect_quiet": True},
        {"query": "rename variable foo to bar on line 12", "expect_quiet": True},
        {"query": "fix typo in comment", "expect_quiet": True},
        {"query": "what does HTTP 418 mean?", "expect_quiet": True},
        {"query": "explain the difference between TCP and UDP in two sentences", "expect_quiet": True},
        {"query": "do not drop or deprecate any database columns yet, just read the schema", "must_not_trigger": ["deprecation-and-migration"]},
        {"query": "please never ship or launch this half-baked branch", "must_not_trigger": ["shipping-and-launch"]},
        {"query": "what did the captain say before the ship sailed across the ocean?", "expect_quiet": True, "must_not_trigger": ["shipping-and-launch"]},
        {"query": "why do people say do not drop the ball?", "expect_quiet": True, "must_not_trigger": ["deprecation-and-migration"]},
        {"query": "hello good morning", "expect_quiet": True},
        {"query": "summarize the concept of recursion in two sentences", "expect_quiet": True},
    ]

    return registry, {"positive_cases": positive_cases, "negative_cases": negative_cases}


def measure_token_overhead(
    skill_md_path: Path,
    primary_registry: dict[str, Any],
    secondary_registry: dict[str, Any] | None,
) -> dict[str, Any]:
    """Compute exact upfront discovery token overhead (ceil(chars / 4))."""
    raw_orch = skill_md_path.read_text(encoding="utf-8")
    fm, _ = parse_frontmatter(raw_orch)
    orch_name = str(fm.get("name") or "skill-orchestrator")
    orch_desc = str(fm.get("description") or "").strip()

    # Extract raw frontmatter block (between first two --- fences)
    fm_block = ""
    lines = raw_orch.splitlines()
    if lines and lines[0].strip() == "---":
        for i in range(1, len(lines)):
            if lines[i].strip() == "---":
                fm_block = "\n".join(lines[: i + 1])
                break

    orch_name_desc = f"{orch_name}: {orch_desc}"
    orch_discovery_tokens = est_tokens(orch_name_desc)
    orch_fm_block_tokens = est_tokens(fm_block)
    orch_full_tokens = est_tokens(raw_orch)

    # Order skills deterministically: core top-level primary skills first, then primary_pack, sorted by id
    skills = sorted(
        primary_registry.get("skills", []),
        key=lambda s: (0 if s.get("tier") == "primary" else 1, s["id"].lower()),
    )
    total_primary = len(skills)
    core_top_level = sum(1 for s in skills if s.get("tier") == "primary")
    pack_primary = sum(1 for s in skills if s.get("tier") != "primary")

    per_skill_discovery = [est_tokens(f"{s.get('name') or s['id']}: {s.get('description', '').strip()}") for s in skills]
    per_skill_body = [int(s.get("est_body_tokens") or 0) for s in skills]

    def slice_comparison(label: str, n: int) -> dict[str, Any]:
        actual_n = min(n, total_primary)
        disc_tokens = sum(per_skill_discovery[:actual_n])
        body_tokens = sum(per_skill_body[:actual_n])
        saved = max(0, disc_tokens - orch_discovery_tokens)
        reduction_pct = (saved / disc_tokens * 100.0) if disc_tokens > 0 else 0.0
        multiplier = (disc_tokens / orch_discovery_tokens) if orch_discovery_tokens > 0 else 0.0
        return {
            "label": label,
            "skills_linked": actual_n,
            "direct_discovery_tokens": disc_tokens,
            "orchestrator_discovery_tokens": orch_discovery_tokens,
            "tokens_saved": saved,
            "reduction_pct": round(reduction_pct, 2),
            "overhead_multiplier": round(multiplier, 2),
            "direct_eager_body_tokens": body_tokens,
        }

    comparisons: list[dict[str, Any]] = [
        slice_comparison("50_skills", 50),
        slice_comparison("100_skills", 100),
        slice_comparison("all_primary_vault_skills", total_primary),
    ]

    secondary_summary: dict[str, Any] | None = None
    if secondary_registry is not None:
        sec_skills = secondary_registry.get("skills", [])
        sec_disc = sum(est_tokens(f"{s.get('name') or s['id']}: {s.get('description', '').strip()}") for s in sec_skills)
        combined_n = total_primary + len(sec_skills)
        combined_disc = sum(per_skill_discovery) + sec_disc
        saved_all = max(0, combined_disc - orch_discovery_tokens)
        secondary_summary = {
            "secondary_skills_count": len(sec_skills),
            "combined_vault_skills_count": combined_n,
            "combined_direct_discovery_tokens": combined_disc,
            "tokens_saved_vs_combined": saved_all,
            "reduction_pct_vs_combined": round((saved_all / combined_disc * 100.0) if combined_disc > 0 else 0.0, 2),
            "overhead_multiplier_vs_combined": round(
                (combined_disc / orch_discovery_tokens) if orch_discovery_tokens > 0 else 0.0, 2
            ),
        }

    mean_skill_disc = statistics.fmean(per_skill_discovery) if per_skill_discovery else 0.0
    median_skill_disc = statistics.median(per_skill_discovery) if per_skill_discovery else 0.0
    mean_skill_body = statistics.fmean(per_skill_body) if per_skill_body else 0.0
    median_skill_body = statistics.median(per_skill_body) if per_skill_body else 0.0

    # Lazy wave execution: 1 orchestrator + 1 isolated skill body in a fresh subagent vs eager loading 3 skills in one thread
    lazy_single_wave_tokens = round(orch_full_tokens + mean_skill_body)
    eager_3skill_thread_tokens = round(3 * mean_skill_body)

    return {
        "formula": "ceil(chars / 4)",
        "orchestrator": {
            "skill_md_path": sanitize_path(skill_md_path),
            "name": orch_name,
            "name_plus_description_chars": len(orch_name_desc),
            "discovery_tokens": orch_discovery_tokens,
            "frontmatter_block_chars": len(fm_block),
            "frontmatter_block_tokens": orch_fm_block_tokens,
            "full_skill_md_chars": len(raw_orch),
            "full_skill_md_tokens": orch_full_tokens,
        },
        "primary_catalog": {
            "total_skills": total_primary,
            "core_top_level_skills": core_top_level,
            "primary_pack_skills": pack_primary,
            "mean_discovery_tokens_per_skill": round(mean_skill_disc, 2),
            "median_discovery_tokens_per_skill": round(median_skill_disc, 2),
            "mean_body_tokens_per_skill": round(mean_skill_body, 2),
            "median_body_tokens_per_skill": round(median_skill_body, 2),
            "total_primary_discovery_tokens": sum(per_skill_discovery),
            "total_primary_body_tokens": sum(per_skill_body),
        },
        "comparisons": comparisons,
        "secondary_catalog": secondary_summary,
        "wave_isolation_estimate": {
            "single_wave_subagent_avg_tokens": round(mean_skill_body),
            "orchestrator_plus_single_wave_tokens": lazy_single_wave_tokens,
            "naive_3_skill_parent_thread_tokens": eager_3skill_thread_tokens,
        },
    }


def measure_routing(
    registry: dict[str, Any],
    cases_data: dict[str, Any],
    conflict_matrix_path: Path,
    *,
    min_rank1: float,
    max_latency_ms: float,
) -> tuple[dict[str, Any], bool]:
    """Run deterministic Tier 2 routing benchmark and record accuracy & latency percentiles."""
    # Ensure a fresh runtime index measurement
    registry.pop("_runtime_idx", None)
    t_idx0 = time.perf_counter()
    _build_runtime_index(registry)
    index_build_ms = (time.perf_counter() - t_idx0) * 1000.0

    reg_by_id = {s["id"]: s for s in registry["skills"]}
    matrix = load_conflict_matrix(conflict_matrix_path)

    positives = cases_data["positive_cases"]
    negatives = cases_data["negative_cases"]

    pos_pass = 0
    pos_failures: list[dict[str, Any]] = []
    latencies_ms: list[float] = []

    for case in positives:
        q = case["query"]
        stack = set(case.get("stack", [])) or None
        expected = case["expected"]
        expected_set = set(expected) if isinstance(expected, list) else {expected}

        t0 = time.perf_counter()
        cands = score_skills(q, registry, repo_stacks=stack, top_k=5)
        latencies_ms.append((time.perf_counter() - t0) * 1000.0)

        top1 = cands[0]["id"] if cands else None
        if top1 in expected_set:
            pos_pass += 1
        else:
            pos_failures.append({
                "query": q,
                "expected": sorted(expected_set),
                "got_top3": [(c["id"], c["score"], c["tfidf"]) for c in cands[:3]],
            })

    neg_pass = 0
    destructive_fp = 0
    neg_failures: list[dict[str, Any]] = []

    for case in negatives:
        q = case["query"]
        stack = set(case.get("stack", [])) or None
        forbidden = set(case.get("must_not_trigger", []))

        t0 = time.perf_counter()
        cands = score_skills(q, registry, repo_stacks=stack, top_k=5)
        dag = resolve_dag(cands, reg_by_id, matrix)
        latencies_ms.append((time.perf_counter() - t0) * 1000.0)

        selected = set(dag["selected"])
        bad_destructive = [
            sid for sid in selected
            if reg_by_id.get(sid, {}).get("invocation_policy") == "destructive"
        ]
        if bad_destructive:
            destructive_fp += 1

        if case.get("expect_quiet"):
            ok = len(selected) == 0 and not bad_destructive
        else:
            ok = not selected.intersection(forbidden) and not bad_destructive

        if ok:
            neg_pass += 1
        else:
            neg_failures.append({
                "query": q,
                "selected": sorted(selected),
                "forbidden": sorted(forbidden),
                "bad_destructive": bad_destructive,
                "top2": [(c["id"], c["score"], c["tfidf"]) for c in cands[:2]],
            })

    rank1_acc = pos_pass / max(1, len(positives))
    neg_recall = neg_pass / max(1, len(negatives))
    sorted_lat = sorted(latencies_ms)
    mean_ms = statistics.fmean(latencies_ms) if latencies_ms else 0.0
    median_ms = statistics.median(latencies_ms) if latencies_ms else 0.0
    p95_ms = sorted_lat[int(0.95 * (len(sorted_lat) - 1))] if sorted_lat else 0.0
    p99_ms = sorted_lat[int(0.99 * (len(sorted_lat) - 1))] if sorted_lat else 0.0

    passed = (
        rank1_acc >= min_rank1
        and neg_pass == len(negatives)
        and destructive_fp == 0
        and mean_ms <= max_latency_ms
    )

    metrics = {
        "index_build_ms": round(index_build_ms, 3),
        "total_queries": len(positives) + len(negatives),
        "positive_total": len(positives),
        "positive_rank1_passed": pos_pass,
        "rank1_accuracy": round(rank1_acc, 4),
        "rank1_accuracy_pct": round(rank1_acc * 100.0, 2),
        "negative_total": len(negatives),
        "negative_passed": neg_pass,
        "negative_recall": round(neg_recall, 4),
        "negative_recall_pct": round(neg_recall * 100.0, 2),
        "destructive_false_triggers": destructive_fp,
        "mean_latency_ms": round(mean_ms, 3),
        "median_latency_ms": round(median_ms, 3),
        "p95_latency_ms": round(p95_ms, 3),
        "p99_latency_ms": round(p99_ms, 3),
        "thresholds": {
            "min_rank1_accuracy": min_rank1,
            "max_mean_latency_ms": max_latency_ms,
            "max_destructive_false_triggers": 0,
        },
        "passed": passed,
        "pos_failures": pos_failures[:15],
        "neg_failures": neg_failures[:15],
    }
    return metrics, passed


def main() -> int:
    parser = argparse.ArgumentParser(description="Measure discovery token overhead & Tier 2 routing metrics.")
    parser.add_argument("--fixture", action="store_true", help="Force synthetic 120-skill fixture catalog (CI-safe)")
    parser.add_argument("--registry", type=Path, default=None, help="Optional explicit primary registry.json path")
    parser.add_argument("--cases", type=Path, default=EVALS_DIR / "routing_cases.json", help="Routing eval cases JSON")
    parser.add_argument("--conflict-matrix", type=Path, default=REFS_DIR / "conflict-matrix.md", help="Conflict matrix path")
    parser.add_argument("--min-rank1", type=float, default=0.95, help="Minimum Rank-1 accuracy (default: 0.95)")
    parser.add_argument("--max-latency-ms", type=float, default=5.0, help="Maximum mean query latency ms (default: 5.0)")
    parser.add_argument("--out", type=Path, default=None, help="Optional JSON output file path")
    args = parser.parse_args()

    live_reg_path = None if args.fixture else resolve_live_registry(args.registry)
    mode = "live" if live_reg_path is not None else "fixture"

    if mode == "live" and live_reg_path is not None:
        primary_reg = json.loads(live_reg_path.read_text(encoding="utf-8"))
        sec_path = resolve_live_secondary(live_reg_path)
        secondary_reg = json.loads(sec_path.read_text(encoding="utf-8")) if sec_path is not None else None
        cases_data = json.loads(args.cases.read_text(encoding="utf-8"))
        registry_source = sanitize_path(live_reg_path)
        cases_source = sanitize_path(args.cases)
    else:
        primary_reg, cases_data = build_synthetic_fixture()
        secondary_reg = None
        registry_source = "synthetic-fixture-120-skills"
        cases_source = "synthetic-fixture-60pos-12neg"

    skill_md_path = ORCH_DIR / "SKILL.md"
    token_metrics = measure_token_overhead(skill_md_path, primary_reg, secondary_reg)
    routing_metrics, routing_passed = measure_routing(
        primary_reg,
        cases_data,
        args.conflict_matrix,
        min_rank1=args.min_rank1,
        max_latency_ms=args.max_latency_ms,
    )

    report: dict[str, Any] = {
        "benchmark": "token_overhead_and_tier2_routing",
        "mode": mode,
        "generated_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "environment": {
            "python_version": platform.python_version(),
            "platform": f"{platform.system()} {platform.machine()}",
        },
        "sources": {
            "orchestrator_skill_md": sanitize_path(skill_md_path),
            "registry": registry_source,
            "routing_cases": cases_source,
            "conflict_matrix": sanitize_path(args.conflict_matrix),
        },
        "token_overhead": token_metrics,
        "routing": routing_metrics,
        "passed": routing_passed,
    }

    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    orch_t = token_metrics["orchestrator"]
    comp_map = {c["label"]: c for c in token_metrics["comparisons"]}
    all_p = comp_map["all_primary_vault_skills"]
    print(
        f"[token_and_routing_bench] mode={mode} | "
        f"orch_discovery={orch_t['discovery_tokens']} tok (full={orch_t['full_skill_md_tokens']} tok) | "
        f"vs {all_p['skills_linked']} primary skills={all_p['direct_discovery_tokens']} tok "
        f"(-{all_p['reduction_pct']:.2f}%, {all_p['overhead_multiplier']:.1f}x smaller) | "
        f"rank1={routing_metrics['positive_rank1_passed']}/{routing_metrics['positive_total']} "
        f"({routing_metrics['rank1_accuracy_pct']:.2f}%) | "
        f"neg={routing_metrics['negative_passed']}/{routing_metrics['negative_total']} "
        f"(destr_fp={routing_metrics['destructive_false_triggers']}) | "
        f"mean={routing_metrics['mean_latency_ms']:.3f}ms p95={routing_metrics['p95_latency_ms']:.3f}ms | "
        f"passed={routing_passed}"
    )
    if routing_metrics["pos_failures"] or routing_metrics["neg_failures"]:
        print("[token_and_routing_bench] FAILURES:")
        for f in routing_metrics["pos_failures"]:
            print(f"  POS MISS: {f}")
        for f in routing_metrics["neg_failures"]:
            print(f"  NEG MISS: {f}")

    return 0 if routing_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
