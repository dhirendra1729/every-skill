# Skill Orchestrator + Full 139-Entry Developer Agent Skill Suite

One command (`./setup.sh`) installs **the entire 139-entry developer skill catalog** (3 bundled custom MIT skills + 136 upstream catalog skills, vendor packs, and ecosystem hubs) into an **unlinked local vault (`~/.agents/skill-vault/`)**, exposes **only one ~120-token `skill-orchestrator/SKILL.md`** to your coding agent, builds the local BM25/TF-IDF search index + SHA-256 lockfile, and wires fail-closed safety hooks across **Antigravity**, **Claude Code**, **OpenAI Codex CLI**, **Cursor**, **Gemini CLI**, and **OpenCode**.

---

## One-Command Setup

```bash
git clone https://github.com/<your-username>/<your-repo>.git
cd <your-repo>
./setup.sh
```

That single command automatically:
1. Moves any existing `~/.agents/skills/*` into `~/.agents/skill-vault/` (skipping duplicates).
2. Installs the **3 bundled custom MIT skills** (`deep-problem-research`, `frontend-architect`, `seo-engineering`) directly into `~/.agents/skill-vault/`.
3. Downloads **all 136 upstream skills, official vendor packs, and ecosystem hubs** listed in [`catalog-manifest.json`](./catalog-manifest.json) from GitHub using `fetch_vault.py` (with `DO_NOT_TRACK=1` & `DISABLE_TELEMETRY=1`, parallel shallow clones, sparse checkout for `bytedance/deer-flow`, and pinned commit fetch for archived `edit-article`).
4. Installs `skill-orchestrator` as the **sole exposed skill** in `~/.agents/skills/skill-orchestrator/`.
5. Compiles `references/registry.json`, `references/registry-packs.json`, and SHA-256 `references/skills-lock.json`, then verifies every lock hash.
6. Non-destructively merges fail-closed `policy_gate.py` hooks into Antigravity, Claude Code, Codex CLI, and Gemini CLI configs (creating timestamped `.bak` backups and preserving existing hooks like `impeccable`).
7. Probes Linux `bubblewrap` (`bwrap`) sandbox availability and runs Tier 1 structural verification.

### Optional `./setup.sh` Flags

| Flag | Effect |
| :--- | :--- |
| *(none)* | **Full install**: all 139 entries (primary + packs + hubs) + orchestrator + hooks + verification. |
| `--no-hubs` | Skip the 5 large ecosystem aggregator hub repos (~650 MB smaller, faster clone). |
| `--primary-only` | Download only the curated primary individual skills (fastest, smallest footprint). |
| `--skip-fetch` | Skip downloading upstream GitHub repos (install orchestrator + 3 custom skills + any local skills only). |
| `--no-hooks` | Preview hook config changes (`--dry-run`) without modifying `~/.claude`, `~/.codex`, or `~/.gemini`. |
| `--skip-secondary` | Skip compiling the secondary mega-packs search index. |
| `--workers N` | Set parallel `git clone` worker count (default: `6`). |
| `--vault DIR` | Custom vault path (default: `~/.agents/skill-vault`). |

---

## What's Inside the 139-Entry Skill Suite

- **Bundled Directly (`custom-skills/`, MIT)**:
  - `deep-problem-research` — Multi-phase web/academic research, citation verification, ADRs, EARS PRDs, RFCs
  - `frontend-architect` — OKLCH dual-contrast tokens, fluid typography, `DESIGN.md`, motion choreography, headless browser QA
  - `seo-engineering` — Full-stack raw-vs-rendered HTML audits, SERPs, AI crawler readiness, CI SEO gates
- **Downloaded Automatically by `./setup.sh` (`catalog-manifest.json`, 136 entries)**:
  - **Core Lifecycle Suites**: `mattpocock/skills` (19 skills + pinned `edit-article`), `addyosmani/agent-skills` (19 skills), `obra/superpowers` (5 skills), `anthropics/skills` (`docx`, `pdf`, `pptx`, `xlsx`, `skill-creator`)
  - **Research & Discovery**: `bytedance/deer-flow` (`deep-research`, `github-deep-research`), `panando/deep-research`, `mvanhorn/last30days-skill`, `Weizhena/Deep-Research-skills`
  - **UI/UX, Design Systems & Frontend**: `pbakaus/impeccable`, `nextlevelbuilder/ui-ux-pro-max-skill`, `nexu-io/open-design`, `Leonxlnx/taste-skill`, `vercel-labs/agent-skills`, `emilkowalski/skills`, `ibelick/skills`, `jakubkrehel/skills`, `cathrynlavery/diagram-design`, `tt-a1i/archify`, `MengTo/Skills`, `Owl-Listener/designer-skills`, `openartifactsai/open-artifacts`
  - **Backend, Databases, Payments & Languages**: `supabase/agent-skills`, `ClickHouse/agent-skills`, `stripe/ai`, `google/skills`, `google-gemini/gemini-skills`, `microsoft/skills`, `Kotlin/kotlin-agent-skills`, `samber/cc-skills-golang`, `Aaronontheweb/dotnet-skills`, `waynesutton/builder-skills`, `veniceai/skills`, `alpacahq/alpaca-skills`
  - **Code Quality, Debugging & Review**: `DietrichGebert/ponytail`, `alibaba/open-code-review`, `awesome-skills/code-review-skill`, `mohi-devhub/antivibe`, `ciembor/agent-rules-books`, `humanlayer/skills`
  - **Testing & Browser Automation**: `microsoft/playwright-cli`, `fugazi/test-automation-skills-agents`, `SawyerHood/dev-browser`, `lackeyjb/playwright-skill`
  - **Security & Supply Chain**: `cloudflare/security-audit-skill`, `trailofbits/skills` (22 skills & plugins including `differential-review`, `insecure-defaults`, `supply-chain-risk-auditor`, `agentic-actions-auditor`, `static-analysis`, `testing-handbook-skills`, `trailmark`, `building-secure-contracts`)
  - **DevOps, Infra, SEO, Domains & Meta**: `hashicorp/agent-skills`, `cloudflare/skills` (`web-perf`), `AgriciDaniel/claude-seo`, `Bhanunamikaze/Agentic-SEO-Skill`, `devkindhq/github-seo-skill`, `coreyhaines31/marketingskills`, `blader/humanizer`, `virgiliojr94/book-to-skill`, `gamedev-skills/awesome-gamedev-agent-skills`, `K-Dense-AI/scientific-agent-skills`, `garrytan/gstack`, `morluto/rea`, `skills-directory/skill-codex`
  - **5 Ecosystem Hubs** *(opt-out via `--no-hubs`)*: `Jeffallan/claude-skills`, `sickn33/agentic-awesome-skills`, `ComposioHQ/awesome-claude-skills`, `VoltAgent/awesome-agent-skills`, `hesreallyhim/awesome-claude-code`

> **Why download upstream instead of vendoring 2 GB?**
> Vendoring all 139 repos directly would bloat this Git repository to **~2.0 GB** and risk violating upstream redistribution licenses. Using `catalog-manifest.json` + `fetch_vault.py` keeps the repo **< 1 MB**, respects every upstream author's license, and still gives users the entire suite from a single `./setup.sh` command.

---

## Orchestrator Architecture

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

    V[("~/.agents/skill-vault/ (Unlinked: 139 Entries)")] -.->|"Single SKILL.md read on demand in Phase 3"| P3
    IDX[("references/registry.json + skills-lock.json")] -.-> P2
    IDX -.-> P4F
```

### Key Capabilities

| Layer | Implementation | Benefit |
| :--- | :--- | :--- |
| **Vault Isolation** | `~/.agents/skill-vault/` + single `skill-orchestrator/SKILL.md` (`157` lines) | Cuts upfront discovery tokens by **97.6%–98.8%** at 50–100+ skills and avoids silent 1% listing-cap eviction. |
| **Tiered Dual-Index** | `scripts/build_registry.py` -> `registry.json` + `registry-packs.json` | Keeps IDF sharp & search **< 1 ms** while indexing mega-packs on demand via `--include-packs`. |
| **Hybrid Router** | `scripts/match_skills.py` (20/80 BM25 + TF-IDF, `SHORT_TERMS`, aliases, stack filter) | Preserves 2-letter acronyms (`CI`, `CD`, `UI`, `PR`, `DB`, `QA`, `TF`) and blocks negated/destructive false triggers. |
| **DAG & Conflict Matrix** | `references/conflict-matrix.md` + Kahn's topological sort | Deduplicates mutex rivals, auto-inserts prerequisites, caps parallel lanes at `<= 3`, flags compositional exfiltration hazards. |
| **Checkpointing & Eval** | `scripts/checkpoint.py` + `agents/grader.md` | Atomic `state.md` + Default-FAIL `contract.json`, disposable-branch git rollback, mandatory read-only Evaluator. |
| **Hard Security** | `scripts/policy_gate.py` + `scripts/sandbox_exec.py` + `skills-lock.json` | Fail-closed multi-host hooks + chained-command analyzer + live SHA-256 lock verification + Linux `bwrap` sandbox. |
| **Project Doctor** | `scripts/fingerprint_repo.py` (`--full` / `--diff-only`) | Read-only `/improve` backlog with git-timestamp doc drift & `.orchestrator-ignore.json` suppression. |

---

## Supported Host Runtimes

| Host Agent | Live Config Path | Template | Notes |
| :--- | :--- | :--- | :--- |
| **Antigravity** | `~/.gemini/config/hooks.json` | `hooks/antigravity-hooks.json` | Automatically wired by `./setup.sh`. |
| **Claude Code** | `~/.claude/settings.json` | `hooks/claude-settings.json` | Automatically wired (`onFailure: "block"`, preserves `impeccable` hooks). |
| **OpenAI Codex CLI** | `~/.codex/hooks.json` | `hooks/codex-hooks.json` | Automatically wired (`onFailure: "block"`). |
| **Gemini CLI** | `~/.gemini/settings.json` | `hooks/gemini-settings.json` | Automatically wired (strict JSON-only stdout, maps `ask` -> `deny`). |
| **Cursor** | `.cursor/hooks.json` | `hooks/cursor-hooks.json` | Copy per project (`failClosed: true`). |
| **OpenCode** | `.opencode/plugins/` | `hooks/opencode-plugin.ts` | Copy per project as `skill-orchestrator-gate.ts`. |

---

## Prerequisites

- **Python 3.11+** (standard library only — **zero `pip` dependencies**)
- **Git** (for downloading upstream catalog skills, diff-scoped scans, and rollback commits)
- **Optional OS Sandbox**: Linux `bubblewrap` (`bwrap`) — e.g. `sudo apt install bubblewrap` / `sudo pacman -S bubblewrap`; macOS: Anthropic `sandbox-runtime`

---

## Daily Usage & Maintenance

- **Auto-Route (`MODE_AUTO`, default):** Open a fresh agent session and describe any non-trivial engineering task.
- **Project Doctor (`MODE_DOCTOR`):** Run `/improve` in any repo for a read-only severity-by-effort backlog mapped to exact vault skills.
- **Update / Re-sync the catalog later:**
  ```bash
  python3 ~/.agents/skills/skill-orchestrator/scripts/fetch_vault.py --manifest ./catalog-manifest.json
  python3 ~/.agents/skills/skill-orchestrator/scripts/build_registry.py
  python3 ~/.agents/skills/skill-orchestrator/scripts/build_registry.py --verify-lock
  ```
- **Verify anytime:**
  ```bash
  python3 ~/.agents/skills/skill-orchestrator/evals/tier1_structural.py
  python3 ~/.agents/skills/skill-orchestrator/evals/tier2_routing.py
  python3 ~/.agents/skills/skill-orchestrator/evals/tier3_harness.py
  ```
- **Uninstall hooks cleanly:**
  ```bash
  python3 ~/.agents/skills/skill-orchestrator/scripts/install_hooks.py --uninstall
  ```

---

## Repository Structure

```text
.
├── README.md
├── LICENSE
├── .gitignore
├── setup.sh                            # Single-command full installer (no flags required)
├── catalog-manifest.json               # All 136 upstream GitHub repos, subpaths & pinned commits
├── custom-skills/                      # 3 bundled custom MIT skills
│   ├── deep-problem-research/
│   ├── frontend-architect/
│   └── seo-engineering/
└── skills/
    └── skill-orchestrator/
        ├── SKILL.md                    # <400-line 4-phase state machine
        ├── agents/                     # grader.md + openai.yaml
        ├── references/                 # conflict-matrix.md + prompt-frameworks.md + registry.example.json
        ├── scripts/                    # fetch_vault.py, build_registry.py, match_skills.py, policy_gate.py, ...
        ├── hooks/                      # Host templates (Antigravity, Claude, Codex, Gemini, Cursor, OpenCode)
        └── evals/                      # Tier 1 / Tier 2 / Tier 3 automated verification suite
```

---

## License

- The orchestrator (`skills/skill-orchestrator/`), `setup.sh`, `catalog-manifest.json`, and `custom-skills/` are licensed under the **MIT License** — see [LICENSE](./LICENSE).
- Third-party skills downloaded automatically into your local `~/.agents/skill-vault/` retain their respective upstream licenses and ownership.
