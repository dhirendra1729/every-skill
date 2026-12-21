# Skill Orchestrator — Production 4-Phase Vault Orchestrator for 50–100+ Agent Skills

A zero-dependency, portable **Agent Skills (`SKILL.md`) Orchestrator** and **Project Doctor (`/improve`)** engineered to govern large (50–100+) multi-source coding skill libraries across **Antigravity**, **Claude Code**, **OpenAI Codex CLI**, **Cursor**, **Gemini CLI**, and **OpenCode**.

Instead of exposing dozens or hundreds of `SKILL.md` directories natively (~10,000+ upfront discovery tokens and silent eviction under 1% host context-window caps), this framework isolates your entire catalog inside an **unlinked local vault (`~/.agents/skill-vault/`)**, exposes **only one ~120-token `skill-orchestrator/SKILL.md`**, and offloads skill retrieval, stack filtering, conflict resolution, Kahn DAG wave scheduling, and repository diagnostics to deterministic Python 3.11+ standard-library scripts.

---

## Architecture Overview

```mermaid
flowchart TD
    U["User Prompt / /improve"] --> M{"Mode Switch"}
    M -->|"MODE_AUTO (Default)"| P1["Phase 1: Scope Gate & 4-Field Prompt Refiner"]
    M -->|"MODE_DOCTOR (/improve)"| P4F["Phase 4 Full Read-Only Scan (fingerprint_repo.py --full)"]

    P1 -->|"Trivial / Single-File"| BP["GATE_BYPASS: Execute Directly"]
    P1 -->|"Ambiguous & Changes Routing"| CL["GATE_CLARIFY: Hard Stop (1-2 Qs)"]
    P1 -->|"Normalized Task Spec"| P2["Phase 2: match_skills.py (20/80 BM25+TF-IDF + Conflict Matrix + Kahn DAG)"]

    P2 -->|"Multi-Skill / Elevated Risk"| PA["GATE_PLAN_APPROVAL (Explicit y/n)"]
    P2 -->|"Low-Risk Single Skill"| P3
    PA -->|"Approved"| P3["Phase 3: Wave-Scoped Fresh Subagents + OS Sandbox"]

    subgraph Guard["External Safety Boundary (Outside LLM)"]
        PG["policy_gate.py (Fail-Closed PreToolUse/BeforeTool + SHA-256 Lock Check)"]
        BW["sandbox_exec.py (Linux bwrap: no-net-rw / ro-zero-secrets)"]
    end

    P3 -.-> Guard
    P3 --> CP["checkpoint.py (Atomic state.md + Default-FAIL contract.json + Git Commit)"]
    CP --> EV["Fresh Read-Only Evaluator (agents/grader.md)"]
    EV -->|"PASS + Evidence"| P4D["Phase 4 Diff Scan (<= 3 Next Moves)"]
    EV -->|"FAIL (<= 3 retries)"| P3

    V[("~/.agents/skill-vault/ (Unlinked Local Vault)")] -.->|"Single SKILL.md read on demand in Phase 3"| P3
    IDX[("references/registry.json + skills-lock.json")] -.-> P2
    IDX -.-> P4F
```

### Core Capabilities

| Layer | Implementation | Why It Matters |
| :--- | :--- | :--- |
| **Vault Isolation** | `~/.agents/skill-vault/` + single `skill-orchestrator/SKILL.md` (`157` lines) | Cuts upfront discovery overhead by **97.6%–98.8%** at 50–100+ skills and eliminates silent 1% listing-cap eviction & double-router interference. |
| **Tiered Dual-Index** | `scripts/build_registry.py` -> `registry.json` + opt-in `registry-packs.json` | Keeps primary IDF statistics sharp and search sub-millisecond while still allowing mega-packs via `--include-packs`. |
| **Hybrid Lexical Router** | `scripts/match_skills.py` (**20/80 BM25 + TF-IDF**, `SHORT_TERMS` allowlist, clipped-word aliases, stack filter) | Preserves 2-letter acronyms (`CI`, `CD`, `UI`, `PR`, `DB`, `QA`, `TF`), blocks destructive false triggers (including negated prompts), and resolves in **< 1 ms**. |
| **Conflict & DAG Engine** | `references/conflict-matrix.md` + Kahn's topological sort | Deduplicates mutex rivals, auto-inserts prerequisites, caps parallel lanes at `<= 3`, serializes conflicting writes, and flags compositional exfiltration pairs (`network_out` × `env_read`/`db_write`). |
| **Durable Execution** | `scripts/checkpoint.py` + `agents/grader.md` | Atomic `tempfile` + `os.replace()` writes to `.orchestrator/state.md` and Default-FAIL `.orchestrator/contract.json`, disposable-branch git rollback, and mandatory read-only Evaluator (`evaluator_id != author_id`). |
| **Layer 1–3 Hard Security** | `scripts/policy_gate.py` + `scripts/sandbox_exec.py` + `skills-lock.json` | Fail-closed multi-host hooks (chained-command parsing, contract tamper blocking, live SHA-256 vault tree-hash checks) layered atop Linux `bwrap` (`no-net-rw` / `ro-zero-secrets`). |
| **Project Doctor (`/improve`)** | `scripts/fingerprint_repo.py` (`--full` / `--diff-only`) | Read-only repo health scan with git-timestamp doc-drift detection, `.orchestrator-ignore.json` suppression, and severity-by-effort backlog mapped to exact vault skills. |
| **3-Tier Eval Suite** | `evals/tier1_structural.py`, `tier2_routing.py`, `tier3_harness.py` | Zero-LLM structural & routing CI (`>= 95%` Rank-1, `0%` destructive false triggers) plus paired `with_orchestrator` vs. `baseline` harness compatible with `skill-creator`. |

---

## Prerequisites

- **Python 3.11+** (standard library only — **zero `pip` installs required**)
- **Git** (for diff-scoped Phase 4 scans, doc drift checks, and disposable-branch rollback)
- **Optional OS Sandbox**:
  - Linux: `bubblewrap` (`bwrap`) — e.g. `sudo pacman -S bubblewrap` / `sudo apt install bubblewrap`
  - macOS: Anthropic's open-source `sandbox-runtime` (`srt`)

---

## Quick Start (One Command)

Clone this repository and run `./setup.sh`:

```bash
git clone https://github.com/<your-username>/<your-repo>.git
cd <your-repo>

# Recommended: migrate any existing ~/.agents/skills/* into ~/.agents/skill-vault/,
# install skill-orchestrator, compile local registry/lockfile, and wire host hooks
./setup.sh --migrate-vault --install-hooks
```

To preview host hook changes without modifying existing agent configs first:

```bash
./setup.sh --migrate-vault
```

> **Note:** `./setup.sh` creates timestamped `.bak.<timestamp>` backups before merging hooks into live host configs and preserves existing hooks (such as `impeccable`).

---

## Manual Step-by-Step Setup

### Step 1: Isolate Your Skills in an Unlinked Vault

Move your existing skills (or clone upstream skill packs) into `~/.agents/skill-vault/`:

```bash
mkdir -p ~/.agents/skill-vault
# Move any existing skills out of ~/.agents/skills/
mv ~/.agents/skills/* ~/.agents/skill-vault/ 2>/dev/null || true
```

*(Optional)* When installing third-party skills into your vault via `npx skills add`, always disable telemetry and vet every `SKILL.md` and bundled script before promoting:

```bash
export DISABLE_TELEMETRY=1
export DO_NOT_TRACK=1
```

### Step 2: Install `skill-orchestrator`

Copy `skills/skill-orchestrator/` into your agent's global skills directory so it is the **only** skill loaded upfront:

```bash
mkdir -p ~/.agents/skills
cp -a skills/skill-orchestrator ~/.agents/skills/skill-orchestrator
chmod +x ~/.agents/skills/skill-orchestrator/scripts/*.py ~/.agents/skills/skill-orchestrator/evals/*.py
```

*(For Claude Code / Cursor / OpenCode project-local installs, you can also copy or symlink `skills/skill-orchestrator` into `.claude/skills/`, `.cursor/skills/`, or `.opencode/skills/`.)*

### Step 3: Compile Your Local Registry & SHA-256 Lockfile

`references/registry.json`, `references/registry-packs.json`, and `references/skills-lock.json` are intentionally excluded from Git so every machine builds and locks hashes against its own vault:

```bash
python3 ~/.agents/skills/skill-orchestrator/scripts/build_registry.py
python3 ~/.agents/skills/skill-orchestrator/scripts/build_registry.py --verify-lock
```

Use `--skip-secondary` if you only want to index top-level skills and compact official packs (skipping large aggregator hubs).

### Step 4: Wire Fail-Closed Host Hooks

Preview and apply the shared `policy_gate.py` hook across your installed harnesses:

```bash
# Preview target config paths
python3 ~/.agents/skills/skill-orchestrator/scripts/install_hooks.py --dry-run

# Backup existing configs (*.bak.*) and merge non-destructively
python3 ~/.agents/skills/skill-orchestrator/scripts/install_hooks.py --apply

# To cleanly remove orchestrator hooks later (preserving other hooks):
python3 ~/.agents/skills/skill-orchestrator/scripts/install_hooks.py --uninstall
```

Supported host hook integrations:

| Host Agent | Live Config Path | Template in Repo | Notes |
| :--- | :--- | :--- | :--- |
| **Antigravity** | `~/.gemini/config/hooks.json` | `hooks/antigravity-hooks.json` | CamelCase protojson; blocks via exit `0` + `{"decision":"deny"}`. |
| **Claude Code** | `~/.claude/settings.json` | `hooks/claude-settings.json` | `PreToolUse` + `PreSkillShellCommand` with `onFailure: "block"`, exit `2` on deny. |
| **OpenAI Codex CLI** | `~/.codex/hooks.json` | `hooks/codex-hooks.json` | `PreToolUse` with `onFailure: "block"`, exit `2` on deny. |
| **Gemini CLI** | `~/.gemini/settings.json` | `hooks/gemini-settings.json` | `BeforeTool`, strict JSON-only stdout (maps `ask` -> conservative `deny`). |
| **Cursor** | `.cursor/hooks.json` (per project) | `hooks/cursor-hooks.json` | Copy into your project's `.cursor/hooks.json` (`failClosed: true`). |
| **OpenCode** | `.opencode/plugins/` (per project) | `hooks/opencode-plugin.ts` | Copy into `.opencode/plugins/skill-orchestrator-gate.ts`. |

### Step 5: Verify Installation

Run the zero-LLM CI checks and sandbox probe:

```bash
# Tier 1: Structural, frontmatter, SHA-256 lock, Kahn DAG acyclicity, compositional & policy_gate tests
python3 ~/.agents/skills/skill-orchestrator/evals/tier1_structural.py

# Tier 2: 125+ positive & 16 negative routing benchmark (when vault contains the full catalog)
python3 ~/.agents/skills/skill-orchestrator/evals/tier2_routing.py

# Tier 3: Validate paired behavioral benchmark spec
python3 ~/.agents/skills/skill-orchestrator/evals/tier3_harness.py

# OS Sandbox probe (Linux bubblewrap)
python3 ~/.agents/skills/skill-orchestrator/scripts/sandbox_exec.py --check
```

---

## Daily Usage

1. **Open a fresh agent session**: Confirm your host discovers only `skill-orchestrator` from `~/.agents/skills/`.
2. **Auto-Route Mode (`MODE_AUTO`, default)**:
   - Trivial single-file edits or read-only Q&A automatically hit `GATE_BYPASS`.
   - Complex multi-layer prompts trigger Phase 1 (4-field Normalized Task Spec), Phase 2 (`match_skills.py` -> Execution DAG + `GATE_PLAN_APPROVAL`), Phase 3 (isolated subagent waves, atomic `.orchestrator/state.md` + Default-FAIL `contract.json`, read-only Evaluator), and Phase 4 (`--diff-only` top 2–3 follow-ups).
3. **Project Doctor Mode (`MODE_DOCTOR`)**:
   - Type `/improve` in any repository to run a strictly read-only full scan (`fingerprint_repo.py --full`) and receive a severity-by-effort backlog paired with exact vault skill IDs.
   - Suppress known false positives per repo by creating `.orchestrator-ignore.json`:
     ```json
     {
       "ignore_rules": ["stale-documentation-drift"],
       "ignore_paths": ["legacy/**", "vendor/**"]
     }
     ```
4. **Adding or Updating Vault Skills**:
   Whenever you add, edit, or remove a skill inside `~/.agents/skill-vault/`, re-index and re-lock so `policy_gate.py`'s runtime SHA-256 verification stays in sync:
   ```bash
   python3 ~/.agents/skills/skill-orchestrator/scripts/build_registry.py
   python3 ~/.agents/skills/skill-orchestrator/scripts/build_registry.py --verify-lock
   ```

---

## Repository Structure

```text
.
├── README.md
├── LICENSE
├── .gitignore
├── setup.sh
└── skills/
    └── skill-orchestrator/
        ├── SKILL.md                        # <400-line 4-phase state machine
        ├── agents/
        │   ├── grader.md                   # Fresh read-only Evaluator & Tier 3 grader contract
        │   └── openai.yaml                 # Codex CLI metadata & invocation policy
        ├── references/
        │   ├── conflict-matrix.md          # Mutex groups, pairings, DAG edges, compositional hazards
        │   ├── prompt-frameworks.md        # Phase 1 spec template & GATE_BYPASS / GATE_CLARIFY
        │   └── registry.example.json       # Sanitized schema example
        ├── scripts/
        │   ├── text_utils.py               # Tokenizer, SHORT_TERMS, clipped-word aliases, YAML parser
        │   ├── build_registry.py           # Vault scanner, symlink guard, SHA-256 hasher, lockfile
        │   ├── match_skills.py             # 20/80 BM25+TF-IDF ranker, stack filter, Kahn DAG scheduler
        │   ├── checkpoint.py               # Atomic state.md + Default-FAIL contract.json + git commits
        │   ├── sandbox_exec.py             # Linux bwrap wrapper (no-net-rw / ro-zero-secrets)
        │   ├── policy_gate.py              # Shared fail-closed multi-host PreToolUse/BeforeTool gate
        │   ├── fingerprint_repo.py         # Project Doctor (/improve) & Phase 4 diff scanner
        │   └── install_hooks.py            # Non-destructive live host hook merger
        ├── hooks/
        │   ├── antigravity-hooks.json
        │   ├── claude-settings.json
        │   ├── codex-hooks.json
        │   ├── gemini-settings.json
        │   ├── cursor-hooks.json
        │   └── opencode-plugin.ts
        └── evals/
            ├── tier1_structural.py
            ├── tier2_routing.py
            ├── routing_cases.json
            ├── tier3_harness.py
            └── behavioral_tasks.json
```

---

## License

MIT — see [LICENSE](./LICENSE). Third-party skills stored in your local `~/.agents/skill-vault/` retain their respective upstream licenses.

