# Contributing to Skill Orchestrator

Thank you for helping improve `skill-orchestrator` and its developer skill catalog!

## Principles
- **Zero external Python dependencies**: All scripts under `skills/skill-orchestrator/scripts/` and `evals/` must run on Python 3.11+ standard library only.
- **Keep `SKILL.md` compact**: `skills/skill-orchestrator/SKILL.md` must stay strictly under **400 lines** (`< 500` Agent Skills spec limit).
- **Deterministic & verified**: Every routing, conflict-matrix, or security change must ship with automated tests in `evals/tier1_structural.py` or `evals/routing_cases.json`.

## Local Verification Before Opening a PR

Run all checks from the repository root:

```bash
# 1. Shell & Python syntax checks
bash -n setup.sh
python3 -m py_compile skills/skill-orchestrator/scripts/*.py skills/skill-orchestrator/evals/*.py

# 2. Tier 1 structural, DAG, lockfile & policy gate tests (works on fresh clone with zero network)
python3 skills/skill-orchestrator/evals/tier1_structural.py --fixture

# 3. Tier 2 routing evals (when ~/.agents/skill-vault/ is populated)
python3 ~/.agents/skills/skill-orchestrator/evals/tier2_routing.py

# 4. Tier 3 behavioral harness schema check
python3 skills/skill-orchestrator/evals/tier3_harness.py
```

## Ways to Contribute

### 1. Add a Routing Regression Case
Whenever `match_skills.py` misroutes a messy real-world developer prompt:
- Add the prompt + expected skill ID (or negative stays-quiet case) to `skills/skill-orchestrator/evals/routing_cases.json`.
- Run `tier2_routing.py` and confirm `>= 95%` Rank-1 accuracy and `0%` destructive false triggers.

### 2. Propose a New Verified Skill for `catalog-manifest.json`
Before submitting a PR adding an upstream skill repo:
1. Verify the repository has a clear open-source license (prefer MIT / Apache-2.0 / BSD-3-Clause; avoid unlicensed or copyleft repos in default bundles).
2. Read its `SKILL.md` and every bundled script manually for supply-chain safety.
3. Add the entry to `catalog-manifest.json` with exact `src` and `dest` paths, and add any mutex/precedence rules to `references/conflict-matrix.md`.

### 3. Fix a Policy Gate False Positive or Bypass
- Add a reproduction test case directly in `skills/skill-orchestrator/evals/tier1_structural.py`.
- Confirm both the malicious command is denied and benign quoted commands remain allowed.

