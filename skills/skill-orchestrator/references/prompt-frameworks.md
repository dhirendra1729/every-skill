# Phase 1 Prompt Refiner & Scope Gate Framework

Read this reference on demand in Phase 1 only after `GATE_BYPASS` evaluates to `false`.

## 1. Fast-Path Bypass (`GATE_BYPASS`) Decision Table

Evaluate before running any Python script:

| Condition | Action |
| :--- | :--- |
| Single-file mechanical fix (typo, rename, log line, comment tweak) | `GATE_BYPASS` -> Execute directly without vault routing. |
| Pure read-only explanation or conceptual question about existing code | `GATE_BYPASS` -> Answer directly from workspace inspection. |
| User explicitly named one single vault skill (`"use supabase-postgres-best-practices to..."`) | `GATE_BYPASS` -> Verify its lock hash, read that single vault `SKILL.md`, execute directly. |
| Spans 2+ architectural layers (UI + API + DB + CI/tests) | Full Orchestration -> Continue Phase 1. |
| Adds dependencies, public APIs, schema migrations, auth, billing, security, or infra | Full Orchestration -> Continue Phase 1. |
| Ambiguous goal where multiple specialist workflows could apply | Full Orchestration -> Continue Phase 1. |

## 2. Four-Field Normalized Task Spec

Silently upgrade the user's raw prompt into this exact 4-field structure before calling `scripts/match_skills.py`:

```markdown
### Normalized Task Spec
- **Objective**: <Concrete, observable deliverable — no vague verbs>
- **Target Files & Detected Stack**: <Grounded in `.orchestrator/fingerprint.json` or repo inspection — never guessed>
- **Constraints & Non-Goals**: <Explicit scope boundaries, forbidden mutations, existing conventions from CLAUDE.md/AGENTS.md>
- **Verifiable Done-Condition**: <Executable test, build, linter, or browser check with expected exit 0>
```

## 3. Clarification Gate (`GATE_CLARIFY`) — Hard Turn-Stop Discipline

Trigger `GATE_CLARIFY` **ONLY** when an unknown answer would:
1. Change **which vault skills** get selected (e.g., Postgres RLS vs. MongoDB, Playwright E2E vs. unit-only), OR
2. Force an **irreversible architectural or destructive choice** (e.g., schema drop, public API break, live deployment target).

Rules when `GATE_CLARIFY` triggers:
- Ask at most **1–2 targeted questions** (concise, concrete options).
- **Hard stop**: End the turn immediately. Do **NOT** call `match_skills.py`, do **NOT** read vault skills, and do **NOT** edit files until the user responds.
- Infer stylistic defaults silently from `CLAUDE.md`, `AGENTS.md`, `package.json`, `pyproject.toml`, or existing code patterns without asking.

