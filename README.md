# Skill Orchestrator (`every-skill`)

[![CI](https://github.com/dhirendra1729/every-skill/actions/workflows/ci.yml/badge.svg)](https://github.com/dhirendra1729/every-skill/actions/workflows/ci.yml)
[![Security Scan](https://github.com/dhirendra1729/every-skill/actions/workflows/security-scan.yml/badge.svg)](https://github.com/dhirendra1729/every-skill/actions/workflows/security-scan.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](./LICENSE)
[![Python 3.11+ Stdlib](https://img.shields.io/badge/Python-3.11%2B%20stdlib--only-blue.svg)](https://www.python.org/)

**Install 240+ developer agent skills without drowning your context window.**

`every-skill` isolates your entire skill library inside an **unlinked local vault (`~/.agents/skill-vault/`)**, exposes **only one ~120-token `skill-orchestrator/SKILL.md`** to your coding agent, routes tasks in **< 1 ms** with a deterministic BM25/TF-IDF + Kahn DAG scheduler, and enforces **fail-closed SHA-256 lockfile verification & OS sandboxing** outside the LLM across **Antigravity**, **Claude Code**, **OpenAI Codex CLI**, **Cursor**, **Gemini CLI**, and **OpenCode**.

---

## Quick Start (~22 MB Default Core Profile)

### macOS / Linux

```bash
git clone https://github.com/dhirendra1729/every-skill.git
cd every-skill
./setup.sh
```

### Windows (PowerShell 5.1+ / 7+)

```powershell
git clone https://github.com/dhirendra1729/every-skill.git
cd every-skill
.\setup.ps1
```

### Multi-Harness Plugin & CLI Installs

| Host / Ecosystem | Install Command |
| :--- | :--- |
| **Claude Code (Self-Hosted Marketplace)** | `/plugin marketplace add dhirendra1729/every-skill` then `/plugin install skill-orchestrator` |
| **Vercel `skills` CLI (40+ Agents)** | `npx skills add dhirendra1729/every-skill --skill skill-orchestrator` |
| **Gemini CLI Extension** | `gemini extensions install https://github.com/dhirendra1729/every-skill` |
| **Cursor / Codex / Antigravity** | Ships native `.cursor-plugin/plugin.json`, `.codex-plugin/plugin.json`, `.antigravity-plugin/plugin.json`, and root `plugin.json` |
| **CLI Wrapper (Node 18+)** | `node bin/skill-orchestrator.mjs init --profile core,web-fullstack` (or `npx @dhirendra1729/skill-orchestrator`) |
| **Local Stdio MCP Server** | `.mcp.json` runs `python3 skills/skill-orchestrator/scripts/mcp_server.py` (zero `pip` installs) |
| **BYOS (Wrap Your Existing Skills, 0 MB)** | `./setup.sh --profile byos` (or `.\setup.ps1 -Profile byos`) |

---

## Modular SHA-Pinned Skill Profiles (`catalog-manifest.json` v2.0)

Every upstream repository in [`catalog-manifest.json`](./catalog-manifest.json) (**123 repos / 242 extracts**) is pinned to an **exact 40-character Git commit SHA** (`100%` pinned) and records its commit provenance into `skills-lock.json`.

Run `./setup.sh` for the fast ~22 MB `core` default, or combine any domain profiles:

```bash
# Install Core + Web Fullstack + AI Engineering
./setup.sh --profile core,web-fullstack,ai-engineer

# Inspect all 11 profiles & sizes
./setup.sh --list-profiles

# Add another profile later, rebuild registry & lockfile, and verify
python3 ~/.agents/skills/skill-orchestrator/scripts/fetch_vault.py --profile cloud-devops,security
python3 ~/.agents/skills/skill-orchestrator/scripts/build_registry.py
python3 ~/.agents/skills/skill-orchestrator/scripts/build_registry.py --verify-lock
```

| Profile | Est. Size | Repos | Extracts | What's Included |
| :--- | :---: | :---: | :---: | :--- |
| **`core`** *(default)* | ~22 MB | 27 | 140 | Core SDLC spines (`mattpocock`, `addyosmani`, `obra/superpowers`, `anthropics/skills`), deep research, code review, docs, security basics, modern Python & GitHub workflows |
| **`web-fullstack`** | ~24 MB | 32 | 56 | React/Next.js, Vercel AI SDK, shadcn/ui, Vue/Nuxt/Vite/Vitest (`antfu`), Svelte, Angular, GSAP, Figma, Prisma, Better Auth, Clerk, Resend, GraphQL, Supabase, Stripe, Tailwind v4 |
| **`cloud-devops`** | ~35 MB | 13 | 19 | Docker, AWS (`aws/agent-toolkit-for-aws`), Cloudflare full pack, HashiCorp Terraform, OpenTofu, Pulumi, mirrord/K8s, Grafana, Datadog, OpenTelemetry, PostHog |
| **`ai-engineer`** | ~32 MB | 10 | 21 | Anthropic MCP Builder & Claude API, OpenAI Skills, Vercel AI SDK, Hugging Face, LangChain/LangGraph, Pydantic AI, Gemini, Context Engineering, AI Research, Qdrant |
| **`data-eng`** | ~28 MB | 16 | 21 | DuckDB, dbt, Apache Airflow, ClickHouse, PostgresAI, PlanetScale, Neon, MongoDB, Redis, Turso/SQLite, Databricks, Snowflake |
| **`mobile`** | ~16 MB | 8 | 14 | Expo, Callstack React Native, Flutter/Dart, SwiftUI, iOS Simulator, Firebase, Kotlin, Vercel React Native |
| **`security`** | ~18 MB | 5 | 34 | Trail of Bits security/fuzzing/SAST/smart-contract plugins, Cloudflare `security-audit-skill`, OpenAI threat-modeling, Sentry GHA review, Firebase rules auditor |
| **`qa-automation`** | ~12 MB | 8 | 19 | Playwright (CLI + E2E + Skill + DevTools), Cypress, LambdaTest 94-framework QA pack, Anthropic `webapp-testing`, n8n workflow automation |
| **`design-pro`** | ~180 MB | 16 | 16 | Impeccable, Emil Kowalski, Ibelick UI, Jakub Krehel, Design Critic, Diagram Design, Archify, UI/UX Pro Max, Motion Design, Taste Skill |
| **`heavy-packs`** | ~1.75 GB | 23 | 23 | Large multi-hundred-skill packs & aggregator hubs (`sickn33`, `scientific-agent-skills`, `MengTo`, `gstack`, `rea`, `baoyu-design`, `google/skills`, `microsoft/skills`, `ComposioHQ`, `VoltAgent`) |
| **`byos`** | **0 MB** | 0 | 0 | Bring-Your-Own-Skills: installs only `skill-orchestrator` + fail-closed hooks over your existing local vault |

---

## Local Stdio MCP Server (Zero Dependencies)

`skills/skill-orchestrator/scripts/mcp_server.py` implements JSON-RPC 2.0 over stdio (supporting both newline-delimited JSON and `Content-Length` framing) using Python 3.11+ stdlib only, exposing **5 deterministic local tools**:

1. **`route_skills`** — Sub-2ms hybrid 20/80 BM25 + TF-IDF skill routing, mutex deduplication, Kahn DAG wave scheduling, and compositional exfiltration checks.
2. **`project_doctor`** — Read-only `/improve` codebase health scan or Phase 4 diff-only scan (JSON or **SARIF 2.1.0** for GitHub Code Scanning).
3. **`verify_vault`** — Live cryptographic SHA-256 verification of vault skills against `skills-lock.json`.
4. **`checkpoint_state`** — Atomic dual-artifact `.orchestrator/contract.json` + `state.md` lifecycle (`status`, `init`, `decision`, `veto`; self-grading strictly disallowed).
5. **`list_profiles`** — Inspect all 11 modular SHA-pinned catalog profiles and preview included repos.

---

## Architecture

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

### Core Engineering Guarantees

| Layer | Implementation | Guarantee |
| :--- | :--- | :--- |
| **Zero Context Bloat** | `~/.agents/skill-vault/` + single `skill-orchestrator/SKILL.md` (`157` lines) | Cuts upfront skill-discovery tokens by **97.6%–98.8%** and avoids silent 1% listing-cap eviction. |
| **Supply-Chain Pinning** | 100% 40-char commit SHAs + `.source-commit` + `skills-lock.json` | Every primary & secondary vault skill is SHA-256 locked; `policy_gate.py` fails closed on tampered or untracked vault paths. |
| **Hybrid Sub-ms Router** | `scripts/match_skills.py` (20/80 BM25+TF-IDF, `SHORT_TERMS`, aliases) | **97.6% Rank-1** accuracy, **100% negative recall**, **0% destructive FP**, **< 0.5 ms** mean routing latency. |
| **Cross-Platform Sandbox** | `scripts/sandbox_exec.py` (Linux `bwrap` + macOS `sandbox-exec` Seatbelt) | Enforces `no-net-rw` and `ro-zero-secrets` isolation and blocks `~/.ssh`, `~/.aws`, `~/.gnupg`, `~/.claude`. |
| **Independent Grading** | `scripts/checkpoint.py` + `agents/grader.md` | Default-FAIL `contract.json` rejects self-grading (`evaluator_id == author_id`) and blocks direct edits via `policy_gate.py`. |
| **Project Doctor + SARIF** | `scripts/fingerprint_repo.py` (`--full` / `--diff-only` / `--sarif`) | Stack detection, git-timestamp doc drift, `.orchestrator-ignore.json` suppressions, and SARIF 2.1.0 Code Scanning export. |

---

## Supported Host Runtimes

| Host Agent | Live Hook / Plugin Support | Notes |
| :--- | :--- | :--- |
| **Antigravity** | `~/.gemini/config/hooks.json` + `.antigravity-plugin/plugin.json` | Wired automatically by `./setup.sh` / `.\setup.ps1`. |
| **Claude Code** | `~/.claude/settings.json` + `.claude-plugin/{plugin,marketplace}.json` | Self-hosted marketplace + `onFailure: "block"` fail-closed hooks. |
| **OpenAI Codex CLI** | `~/.codex/hooks.json` + `.codex-plugin/plugin.json` | Wired automatically (`onFailure: "block"`). |
| **Gemini CLI** | `~/.gemini/settings.json` + `gemini-extension.json` | Strict JSON-only stdout; conservatively maps `ask` -> `deny`. |
| **Cursor** | `.cursor/hooks.json` + `.cursor-plugin/plugin.json` | Native `failClosed: true` hook manifest + MCP integration. |
| **OpenCode** | `.opencode/plugins/` (`hooks/opencode-plugin.ts`) | Enforces both `deny` and `ask` verdicts from `policy_gate.py`. |

---

## Daily CLI & Verification Commands

```bash
# CLI wrapper (zero npm runtime deps)
node bin/skill-orchestrator.mjs profiles
node bin/skill-orchestrator.mjs route "audit Postgres RLS policies and add Playwright tests"
node bin/skill-orchestrator.mjs doctor --full --sarif
node bin/skill-orchestrator.mjs verify
node bin/skill-orchestrator.mjs hooks --dry-run
node bin/skill-orchestrator.mjs mcp

# Automated 3-tier verification suite
python3 skills/skill-orchestrator/evals/tier1_structural.py --fixture   # CI fixture mode (zero network)
python3 ~/.agents/skills/skill-orchestrator/evals/tier1_structural.py   # Live vault + MCP + policy gate
python3 ~/.agents/skills/skill-orchestrator/evals/tier2_routing.py      # 125 positives + 16 negatives
python3 skills/skill-orchestrator/evals/tier3_harness.py                # Behavioral eval schema
```

---

## Security & Contributing

- See [SECURITY.md](./SECURITY.md) for our threat model, SHA-256 lockfile boundary, and vulnerability reporting policy.
- See [CONTRIBUTING.md](./CONTRIBUTING.md) for adding new SHA-pinned skills, profiles, and running local CI checks.
- See [CHANGELOG.md](./CHANGELOG.md) for release history.

## License

- The orchestrator (`skills/skill-orchestrator/`), installers (`setup.sh`, `setup.ps1`), CLI (`bin/`), plugin manifests, `catalog-manifest.json`, and bundled `skill-vault/` skills are licensed under the **MIT License** — see [LICENSE](./LICENSE).
- Upstream skills fetched into your local `~/.agents/skill-vault/` retain their respective upstream licenses and ownership.
