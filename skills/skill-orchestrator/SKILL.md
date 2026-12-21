---
name: skill-orchestrator
description: >-
  Master 4-phase AI coding orchestrator and Project Doctor (/improve) backed by an unlinked
  100+ skill vault (~/.agents/skill-vault/). Activate for ANY non-trivial software engineering
  task across discovery, specs, system/API design, frontend UI/UX/motion, backend/Postgres/Supabase/
  Stripe/ClickHouse, refactoring, debugging, TDD, Playwright E2E, security audits, Semgrep/CodeQL,
  CI/CD, Terraform, SEO, technical docs, or when the user runs /improve for a codebase health scan.
---

# Skill Orchestrator (4-Phase Vault State Machine)

> **Paths**:
> - `ORCH` = `~/.agents/skills/skill-orchestrator`
> - `VAULT` = `~/.agents/skill-vault`

## Mode Switch, Fast-Path Gate & Hard Invariants

1. **MODE SWITCH**:
   - If the user invokes `/improve` or requests a full codebase health/gap scan -> enter **`MODE_DOCTOR`** (skip Phases 1–3; jump directly to Phase 4 Full Scan).
   - Otherwise -> enter **`MODE_AUTO`** (execute Phases 1 -> 2 -> 3 -> 4 Diff Scan).
2. **FAST-PATH GATE (`GATE_BYPASS`)**:
   - Before invoking any Python script, bypass full orchestration and execute directly ONLY IF the request is:
     - a single-file mechanical fix (typo, rename, log line), OR
     - a pure read-only conceptual/explanation question, OR
     - an explicit direct invocation of **one** named vault skill (still verify lock hash before reading).
3. **HARD INVARIANTS (NON-NEGOTIABLE)**:
   - **Never read any vault `SKILL.md` prior to Phase 3.** Phases 1–2 consume only compact JSON from local scripts.
   - **Never skip `GATE_PLAN_APPROVAL`** on multi-skill DAGs, elevated side effects (writes outside `src/`, package installs, DB migrations, external network/MCP mutations), or compositional security warnings.
   - **Never load 2+ heavy vault `SKILL.md` files into one parent thread.** Dispatch each wave skill in a fresh-context subagent.
   - **Never self-grade.** Non-trivial wave completion requires a fresh read-only Evaluator (`$ORCH/agents/grader.md`).
   - **Hard Harness Caps**: max **3** parallel subagents per wave; max **3** retries per failing step before human escalation.

---

## Phase 1: Prompt Refiner & Scope Gate (`MODE_AUTO`)

1. If `GATE_BYPASS` did not trigger, read `$ORCH/references/prompt-frameworks.md` on demand.
2. Ground stack awareness by checking `.orchestrator/fingerprint.json` (if missing in a git repo, run `python3 $ORCH/scripts/fingerprint_repo.py --diff-only --write-cache`).
3. Silently compile the **4-Field Normalized Task Spec**:
   - **Objective** (concrete deliverable)
   - **Target Files & Detected Stack** (grounded in repo fingerprint, never guessed)
   - **Constraints & Non-Goals** (scope boundaries + existing `CLAUDE.md`/`AGENTS.md` conventions)
   - **Verifiable Done-Condition** (executable test, build, lint, or browser check)
4. **`GATE_CLARIFY` (Hard Turn-Stop)**:
   - Trigger ONLY if an unknown answer would change **which vault skills** get selected or force an **irreversible architectural choice**.
   - Ask at most **1–2 targeted questions** and **STOP THE TURN IMMEDIATELY** (no script calls, no vault reads, no edits).

---

## Phase 2: Deterministic Discovery, Conflict Resolution & Execution DAG

1. Run the local 20/80 BM25 + TF-IDF hybrid router + Kahn DAG scheduler outside LLM context:
   ```bash
   python3 ~/.agents/skills/skill-orchestrator/scripts/match_skills.py \
     --query "<Normalized Objective + key tech terms>" \
     --fingerprint .orchestrator/fingerprint.json
   ```
   - Add `--include-packs` ONLY when primary candidates miss a niche domain (e.g., scientific computing, gamedev, Go/.NET/Google/Microsoft mega-packs, marketing).
   - Add `--worktree` ONLY when running parallel write-capable subagents in separate git worktrees.
2. Inspect the concise JSON output (`selected`, `dropped_rivals`, `auto_inserted`, `waves`, `compositional_warnings`, `requires_plan_approval`).
   - If `selected` is empty (stays-quiet threshold), execute cleanly without forcing an irrelevant skill.
3. Print a compact **Execution Plan (DAG)** showing:
   - Each sequential wave and parallel lane (`<=3` lanes/wave) + sandbox profile (`no-net-rw`, `ro-zero-secrets`, or `read-only`)
   - Dropped mutex rivals and auto-inserted prerequisites
   - Any compositional security warnings (`network_out` × `env_read`/`db_write`)
   - Exact handoff artifact between Wave `N` and Wave `N+1`
4. **`GATE_PLAN_APPROVAL`**:
   - If `requires_plan_approval == true`: **HALT** and request explicit `y/n` user confirmation before entering Phase 3 or reading any vault `SKILL.md`.
   - If `requires_plan_approval == false` (low-risk single skill): proceed directly to Phase 3.

---

## Phase 3: Isolated Wave Execution, Checkpointing & Read-Only Evaluation

### 3.1 Initialize Durable Checkpoints & Rollback Substrate
Before Wave 1 edits begin:
```bash
python3 ~/.agents/skills/skill-orchestrator/scripts/checkpoint.py init \
  --task-id "<slug>" \
  --objective "<Normalized Objective>" \
  --criterion "<Executable Done-Condition 1>" \
  --criterion "<Executable Done-Condition 2>"
```
- Creates atomic `.orchestrator/state.md` and Default-FAIL `.orchestrator/contract.json` (`"passes": false`).
- For code-modifying tasks in a git repo, create/use a disposable branch (`orchestrator/<slug>`) so atomic git commits serve as the true rollback substrate.

### 3.2 Wave-Scoped Subagent Dispatch (`WAVE_DISPATCH`)
For each Wave `k` in `waves`:
1. **Verify Vault Integrity**: Confirm each skill's SHA-256 lock hash before reading:
   ```bash
   python3 ~/.agents/skills/skill-orchestrator/scripts/build_registry.py --verify-skill "<skill-id>"
   ```
2. **Log Intent Before Action**:
   ```bash
   python3 ~/.agents/skills/skill-orchestrator/scripts/checkpoint.py intent --wave k --skills "<ids>"
   ```
3. **Dispatch Fresh-Context Subagent(s)** (max 3 parallel lanes):
   - Pass **ONLY**:
     1. The absolute path to that **single** vault skill (`~/.agents/skill-vault/<path>`)
     2. The bounded target file slice
     3. The original **Normalized Task Spec** (re-read at every wave to prevent goal drift)
     4. The concise `.orchestrator/state.md` summary (including all recorded vetoes) — **never raw parent chat history**.
   - **Host Runtime Traps (MANDATORY)**:
     - **Claude Code (`context: fork`)**: Always wrap forked vault skills in an explicit imperative step-by-step task prompt + concrete output contract (reference-only forked skills silently return empty output otherwise).
     - **Cursor / Shared Checkout**: Never run parallel write-capable subagents in one checkout; rely on `match_skills.py`'s default write serialization or separate `git worktree` directories.
   - **OS Sandbox & Compositional Isolation**:
     - Run untrusted scripts or `file_write`/`env_read` commands via:
       `python3 ~/.agents/skills/skill-orchestrator/scripts/sandbox_exec.py --profile no-net-rw --workspace "$PWD" -- <cmd>`
     - Whenever `compositional_warnings` is non-empty, isolate `network_out` skills under `--profile ro-zero-secrets` and `env_read`/`db_write` skills under `--profile no-net-rw`.
4. **Atomic Wave Commit**:
   - After wave edits succeed, record an atomic git commit (`checkpoint.py git-commit --message "wave-k: <summary>"`).

### 3.3 Fresh-Context Read-Only Evaluation (`EVAL_GATE`)
Before marking any non-trivial wave or final contract criterion `passes: true`:
1. Dispatch a **separate read-only Evaluator subagent** instructed with `$ORCH/agents/grader.md` (stripped of Write/Edit tools) against `git diff` and the executable verification commands.
2. If Evaluator returns `overall_passed: true` and `early_stopped: false`:
   ```bash
   python3 ~/.agents/skills/skill-orchestrator/scripts/checkpoint.py verify \
     --criterion-id "<id>" \
     --evaluator-id "<evaluator_id>" \
     --command "<cmd>" \
     --exit-code 0 \
     --evidence "<concise command + diff evidence>"
   ```
3. If Evaluator fails: record the failure/veto (`checkpoint.py veto`), retry up to **3** times maximum, then escalate to the user with the git rollback point.

---

## Phase 4: Proactive Project Improvement Scanner (`MODE_AUTO` vs `MODE_DOCTOR`)

### `MODE_AUTO` Post-Task Diff Scan (Default)
After Phase 3 passes `EVAL_GATE`, run a fast diff-scoped scan over touched files:
```bash
python3 ~/.agents/skills/skill-orchestrator/scripts/fingerprint_repo.py --diff-only
```
- Surface at most **2–3 concrete follow-up moves** mapped to exact vault skill IDs and verification commands.
- **Never auto-execute** Phase 4 suggestions.

### `MODE_DOCTOR` Full Scan (`/improve`) (`DOCTOR_REPORT`)
Bypass Phases 1–3 and run a strictly read-only repository health scan:
```bash
python3 ~/.agents/skills/skill-orchestrator/scripts/fingerprint_repo.py --full
```
- Present the resulting **Severity-by-Effort Backlog** (`Quick Wins <2 hrs`, `Medium Refactors`, `Architectural Upgrades`), pairing every gap with its exact vault skill ID and verification command (honoring `.orchestrator-ignore.json`).
- **Remain strictly read-only** until the user picks one backlog item to route through Phases 1–3.

---

## Termination & Verification Checklist (Closing Invariants)

Before finishing a `MODE_AUTO` task, verify EVERY box:
- [ ] Every criterion in `.orchestrator/contract.json` is `"passes": true` with non-empty Evaluator evidence (`evaluator_id != author_id`).
- [ ] No vault `SKILL.md` was tampered with (`build_registry.py --verify-lock` or per-skill hash verified).
- [ ] Atomic git commit exists for rollback (if inside a git repo).
- [ ] Retry count did not exceed 3 without explicit user input; parallel subagents did not exceed 3 per wave.
- [ ] Phase 4 diff-only follow-ups (if any) are capped at **2–3** actionable items and were NOT auto-executed.

