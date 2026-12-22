# Skill Orchestrator (`every-skill`)

[![CI](https://github.com/dhirendra1729/every-skill/actions/workflows/ci.yml/badge.svg)](https://github.com/dhirendra1729/every-skill/actions/workflows/ci.yml)
[![Security Scan](https://github.com/dhirendra1729/every-skill/actions/workflows/security-scan.yml/badge.svg)](https://github.com/dhirendra1729/every-skill/actions/workflows/security-scan.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](./LICENSE)
[![Python 3.11+ Stdlib](https://img.shields.io/badge/Python-3.11%2B%20stdlib--only-blue.svg)](https://www.python.org/)

Isolate 240+ SHA-pinned agent skills inside an unlinked local vault, expose one 124-token orchestrator skill to your coding agent, route tasks in under 1 ms via BM25+TF-IDF and Kahn DAG scheduling, and enforce fail-closed OS sandboxing across Claude Code, Codex, Cursor, Gemini CLI, Antigravity, and OpenCode.

![Skill Orchestrator Demo](./assets/hero-demo.svg)

---

## Why an Unlinked Skill Vault

Linking 50 to 280 coding agent skills directly into a host runtime creates three immediate failure modes. First, every session pays thousands of upfront discovery tokens just to list `SKILL.md` frontmatter, and hosts with a 1% context listing cap silently drop skills before the agent sees them. Second, overlapping skills compete inside the same prompt and trigger inconsistent tool loops. Third, unpinned upstream skill repositories can change silently between updates without cryptographic verification.

`skill-orchestrator` solves all three outside the LLM. Your entire skill library lives inside an unlinked local directory (`~/.agents/skill-vault/`) that your coding agent never enumerates at startup. Only one compact entrypoint (`skill-orchestrator/SKILL.md`, 124 discovery tokens) is linked into the host. When a non-trivial task arrives, a zero-dependency Python 3.11+ router selects the minimal conflict-free skill subset in under one millisecond, schedules parallel waves via Kahn topological sorting, and loads each skill body on demand inside fresh wave-scoped subagents guarded by SHA-256 lockfile verification and OS-level sandboxing.

---

## Quick Start (~22 MB Default Core Profile)

Install the default `core` profile (~22 MB, under 15 seconds) on macOS, Linux, or Windows, or wire the orchestrator directly through your host runtime's plugin or MCP interface.

```bash
# macOS / Linux (~22 MB core profile)
git clone https://github.com/dhirendra1729/every-skill.git && cd every-skill
./setup.sh
```

```powershell
# Windows PowerShell 5.1+ / 7+
git clone https://github.com/dhirendra1729/every-skill.git; cd every-skill
.\setup.ps1
```

| Host / Ecosystem | Install / Wire Command |
| :--- | :--- |
| **Claude Code (Self-Hosted Marketplace)** | `/plugin marketplace add dhirendra1729/every-skill` then `/plugin install skill-orchestrator` |
| **Vercel `skills` CLI (40+ Agents)** | `npx skills add dhirendra1729/every-skill --skill skill-orchestrator` |
| **Gemini CLI Extension** | `gemini extensions install https://github.com/dhirendra1729/every-skill` |
| **Cursor / Codex / Antigravity** | Native `.cursor-plugin/plugin.json`, `.codex-plugin/plugin.json`, `.antigravity-plugin/plugin.json`, and root `plugin.json` |
| **Zero-Dep Node CLI (Node 18+)** | `npx @dhirendra1729/skill-orchestrator init --profile core,web-fullstack` (or `node bin/skill-orchestrator.mjs`) |
| **Local Stdio MCP Server** | [`.mcp.json`](./.mcp.json) runs `python3 skills/skill-orchestrator/scripts/mcp_server.py` (zero `pip` deps) |
| **BYOS (Wrap Existing Local Vault, 0 MB)** | `./setup.sh --profile byos` (or `.\setup.ps1 -Profile byos`) |

---

## Measured Benchmarks

All metrics below were recorded on Linux x86_64 (`2026-12-22`) using deterministic Python 3.11+ standard-library harnesses checked into this repository. Token overhead applies `ceil(chars / 4)` identically to `name: description` frontmatter for both the orchestrator and directly linked skills. The full methodology, corpus breakdown, three real parser edge cases caught and fixed by the replay suite, and checked-in JSON artifacts live in [`benchmarks/BENCHMARKS.md`](./benchmarks/BENCHMARKS.md).

| Benchmark | Measured Result | Baseline / Corpus | Latency |
| :--- | :--- | :--- | :--- |
| **Upfront Discovery (100 Skills)** | **124 tokens** (**-98.54%**, `68.4x` reduction) | `8,484` tokens linked directly | Static |
| **Upfront Discovery (281 Primary)** | **124 tokens** (**-99.52%**, `208.0x` reduction) | `25,787` tokens (`356,060` across 6,513 combined, `-99.97%`) | Static |
| **Tier 2 Hybrid Router (`match_skills.py`)** | **97.6% Rank-1** (`122/125`), **100% neg recall** (`16/16`), **0 destructive FP** | 281 primary skills, 141 eval queries | **0.408 ms** mean / **0.754 ms** p95 |
| **Security Guard Replay (`policy_gate.py`)** | **100.00% deny** (`359/359`), **100.00% ask** (`125/125`), **0.000% benign FP** (`0/678`) | **1,162 cases** across 5 host payload formats | **0.0375 ms** mean / **0.0980 ms** p95 |

![Token & Architecture Comparison](./assets/before-after-tokens.svg)

Reproduce every benchmark locally with zero external dependencies:

```bash
python3 benchmarks/guard_replay.py --out benchmarks/results/guard_replay_results.json
python3 benchmarks/token_and_routing_bench.py --out benchmarks/results/routing_benchmark.json
python3 benchmarks/token_and_routing_bench.py --fixture   # CI-safe mode (zero vault required)
```

Scope caveat: these benchmarks verify deterministic local routing, upfront discovery token overhead, and pre-tool security gate enforcement. Three Tier 2 positive queries (`grill-with-docs`, `implement`, `implement-spec`) currently miss Rank-1 against closely related engineering skills, and end-to-end LLM behavioral comparisons run separately via `skills/skill-orchestrator/evals/tier3_harness.py`.

---

## 11 Modular SHA-Pinned Profiles

Every upstream repository in [`catalog-manifest.json`](./catalog-manifest.json) (**123 repositories + 1 pinned raw-file entry = 242 extracts**) is pinned to an exact 40-character Git commit SHA (`100%` pinned) and records commit provenance inside `skills-lock.json`. Weekly automated pin checks open reviewable pull requests via [`.github/workflows/update-pins.yml`](./.github/workflows/update-pins.yml). Browse all 123 pinned repositories and licenses in [`docs/CATALOG.md`](./docs/CATALOG.md), or search skills and test BM25/DAG wave planning in your browser using the [Interactive Vault Explorer & DAG Playground](https://dhirendra1729.github.io/every-skill/) ([source](./docs/index.html)).

| Profile | Est. Size | Repos | Extracts | Highlights |
| :--- | :---: | :---: | :---: | :--- |
| **`core`** *(default)* | ~22 MB | 27 | 140 | SDLC spines (`mattpocock`, `addyosmani`, `obra/superpowers`, `anthropics/skills`), deep research, review, docs, modern Python |
| **`web-fullstack`** | ~24 MB | 32 | 56 | React/Next.js, Vercel AI SDK, shadcn/ui, Vue/Nuxt/Vite (`antfu`), Svelte, Angular, GSAP, Figma, Prisma, Auth, Supabase, Stripe |
| **`cloud-devops`** | ~35 MB | 13 | 19 | Docker, AWS, Cloudflare full pack, Terraform, OpenTofu, Pulumi, mirrord/K8s, Grafana, Datadog, OpenTelemetry, PostHog |
| **`ai-engineer`** | ~32 MB | 10 | 21 | Anthropic MCP Builder & Claude API, OpenAI Skills, Hugging Face, LangChain/LangGraph, Pydantic AI, Gemini, Qdrant |
| **`data-eng`** | ~28 MB | 16 | 21 | DuckDB, dbt, Airflow, ClickHouse, PostgresAI, PlanetScale, Neon, MongoDB, Redis, Turso/SQLite, Databricks, Snowflake |
| **`mobile`** | ~16 MB | 8 | 14 | Expo, Callstack React Native, Flutter/Dart, SwiftUI, iOS Simulator, Firebase, Kotlin |
| **`security`** | ~18 MB | 5 | 34 | Trail of Bits SAST/fuzzing/smart-contract plugins, Cloudflare `security-audit-skill`, OpenAI threat modeling, Sentry GHA |
| **`qa-automation`** | ~12 MB | 8 | 19 | Playwright (CLI, E2E, DevTools), Cypress, LambdaTest 94-framework QA pack, Anthropic `webapp-testing`, n8n |
| **`design-pro`** | ~180 MB | 16 | 16 | Impeccable, Emil Kowalski, Ibelick UI, Jakub Krehel, Design Critic, Diagram Design, Archify, UI/UX Pro Max, Motion |
| **`heavy-packs`** | ~1.75 GB | 23 | 23 | Opt-in multi-hundred-skill packs and hubs (`sickn33`, `scientific-agent-skills`, `gstack`, `google/skills`, `microsoft/skills`) |
| **`byos`** | **0 MB** | 0 | 0 | Bring-Your-Own-Skills: installs only `skill-orchestrator` and fail-closed hooks over your existing local vault |

Add profiles anytime, rebuild the registry and lockfile, and verify SHA-256 integrity:

```bash
python3 ~/.agents/skills/skill-orchestrator/scripts/fetch_vault.py --profile web-fullstack,security
python3 ~/.agents/skills/skill-orchestrator/scripts/build_registry.py
python3 ~/.agents/skills/skill-orchestrator/scripts/build_registry.py --verify-lock
```

---

## 5-Tool Local Stdio MCP Server

`skills/skill-orchestrator/scripts/mcp_server.py` implements JSON-RPC 2.0 over stdio (supporting both newline-delimited JSON and `Content-Length` framing) using Python 3.11+ standard library modules only. Any MCP-capable host can load [`.mcp.json`](./.mcp.json) to call five deterministic local tools without installing third-party packages:

1. **`route_skills`**: Sub-millisecond hybrid 20/80 BM25+TF-IDF skill routing, mutex deduplication, Kahn DAG wave scheduling, and compositional exfiltration checks.
2. **`project_doctor`**: Read-only `/improve` codebase health scan or Phase 4 diff-only scan with JSON and **SARIF 2.1.0** export for GitHub Code Scanning.
3. **`verify_vault`**: Live SHA-256 verification of primary and secondary vault skills against `skills-lock.json`.
4. **`checkpoint_state`**: Atomic dual-artifact `.orchestrator/contract.json` and `state.md` lifecycle management (`status`, `init`, `decision`, `veto`; self-grading strictly blocked).
5. **`list_profiles`**: Inspect all 11 modular SHA-pinned catalog profiles and preview included upstream repositories.

---

## Architecture

Execution separates planning, wave-scoped implementation, external policy enforcement, and independent read-only grading so a coding agent cannot silently modify its own contract or bypass vault integrity checks.

```mermaid
flowchart TD
    U["User Prompt / /improve"] --> M{"Mode Switch"}
    M -->|"MODE_AUTO (Default)"| P1["Phase 1: Scope Gate & 4-Field Prompt Refiner"]
    M -->|"MODE_DOCTOR (/improve)"| P4F["Phase 4 Full Read-Only Scan (fingerprint_repo.py --full / --sarif)"]

    P1 -->|"Trivial / Single-File"| BP["GATE_BYPASS: Execute Directly"]
    P1 -->|"Ambiguous & Changes Routing"| CL["GATE_CLARIFY: Hard Stop (1-2 Qs)"]
    P1 -->|"Normalized Task Spec"| P2["Phase 2: match_skills.py (20/80 BM25+TF-IDF + Conflict Matrix + Kahn DAG)"]

    P2 -->|"Multi-Skill / Elevated Risk"| PA["GATE_PLAN_APPROVAL (Explicit y/n)"]
    P2 -->|"Low-Risk Single Skill"| P3
    PA -->|"Approved"| P3["Phase 3: Wave-Scoped Fresh Subagents + OS Sandbox"]

    subgraph Guard["External Safety Boundary (Outside LLM)"]
        PG["policy_gate.py (Fail-Closed PreToolUse/BeforeTool + SHA-256 Lock Check)"]
        SB["sandbox_exec.py (Linux bwrap / macOS Seatbelt: no-net-rw & ro-zero-secrets)"]
    end

    P3 -.-> Guard
    P3 --> CP["checkpoint.py (Atomic state.md + Default-FAIL contract.json + Git Commit)"]
    CP --> EV["Fresh Read-Only Evaluator (agents/grader.md)"]
    EV -->|"PASS + Evidence"| P4D["Phase 4 Diff Scan (<= 3 Next Moves)"]
    EV -->|"FAIL (<= 3 retries)"| P3

    V[("~/.agents/skill-vault/ (Unlinked SHA-Pinned Vault)")] -.->|"Single SKILL.md read on demand in Phase 3"| P3
    IDX[("references/registry.json + skills-lock.json")] -.-> P2
    IDX -.-> P4F
    MCP["scripts/mcp_server.py (Stdio MCP)"] -.-> P2
    MCP -.-> P4F
```

---

## Supported Host Runtimes

Every supported runtime receives native plugin metadata and fail-closed hook wiring that invokes `policy_gate.py` before shell commands or vault file reads execute.

| Host Agent | Live Hook / Plugin Manifest | Enforcement Model |
| :--- | :--- | :--- |
| **Antigravity** | `~/.gemini/config/hooks.json` + `.antigravity-plugin/plugin.json` | Fail-closed pre-tool hook wired by `setup.sh` / `setup.ps1` |
| **Claude Code** | `~/.claude/settings.json` + `.claude-plugin/{plugin,marketplace}.json` | Self-hosted marketplace + `onFailure: "block"` hooks |
| **OpenAI Codex CLI** | `~/.codex/hooks.json` + `.codex-plugin/plugin.json` | Fail-closed hook (`onFailure: "block"`) |
| **Gemini CLI** | `~/.gemini/settings.json` + `gemini-extension.json` | Strict JSON stdout; conservatively maps `ask` to `deny` |
| **Cursor** | `.cursor/hooks.json` + `.cursor-plugin/plugin.json` | Native `failClosed: true` hook manifest + MCP integration |
| **OpenCode** | `.opencode/plugins/` (`hooks/opencode-plugin.ts`) | Enforces both `deny` and `ask` verdicts from `policy_gate.py` |

---

## Daily CLI & Verification

Run routing, codebase diagnostics, lockfile verification, and the automated 3-tier verification suite from the terminal or inside CI:

```bash
# Daily zero-dep CLI commands
node bin/skill-orchestrator.mjs profiles
node bin/skill-orchestrator.mjs route "audit Postgres RLS policies and add Playwright tests"
node bin/skill-orchestrator.mjs doctor --full --sarif
node bin/skill-orchestrator.mjs verify

# Rebuild registry & lockfile, then verify SHA-256 integrity
python3 ~/.agents/skills/skill-orchestrator/scripts/build_registry.py
python3 ~/.agents/skills/skill-orchestrator/scripts/build_registry.py --verify-lock

# 3-tier verification suite
python3 skills/skill-orchestrator/evals/tier1_structural.py --fixture
python3 ~/.agents/skills/skill-orchestrator/evals/tier1_structural.py
python3 ~/.agents/skills/skill-orchestrator/evals/tier2_routing.py
python3 skills/skill-orchestrator/evals/tier3_harness.py
```

---

## Security, Contributing & License

Maintained by Dhirendra (`dhirendra1729`). Read [SECURITY.md](./SECURITY.md) for the SHA-256 lockfile boundary, Linux `bwrap` / macOS Seatbelt sandbox profiles, and private vulnerability reporting. See [CONTRIBUTING.md](./CONTRIBUTING.md) to add SHA-pinned skills or profiles, [CHANGELOG.md](./CHANGELOG.md) for release notes, and [docs/LAUNCH_KIT.md](./docs/LAUNCH_KIT.md) for maintainer release hygiene.

The orchestrator (`skills/skill-orchestrator/`), installers (`setup.sh`, `setup.ps1`), CLI (`bin/`), plugin manifests, `catalog-manifest.json`, and bundled vault skills are released under the **MIT License** ([LICENSE](./LICENSE)). Upstream skills fetched into `~/.agents/skill-vault/` retain their respective upstream licenses and ownership.
