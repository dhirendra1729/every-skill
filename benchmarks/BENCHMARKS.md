# Skill Orchestrator Empirical Benchmarks

This directory contains zero-dependency (Python 3.11+ standard library only) deterministic benchmarks verifying three core claims of `skill-orchestrator`:

1. **Pre-tool security policy gate enforcement** (`benchmarks/guard_replay.py`) against `skills/skill-orchestrator/scripts/policy_gate.py`.
2. **Upfront discovery token savings** (`benchmarks/token_and_routing_bench.py`) comparing the single exposed `skills/skill-orchestrator/SKILL.md` against directly linking 50, 100, and all primary/secondary vault skills.
3. **Sub-millisecond Tier 2 hybrid BM25 + TF-IDF routing accuracy & latency** (`benchmarks/token_and_routing_bench.py`) against `skills/skill-orchestrator/scripts/match_skills.py`.

All checked-in JSON artifacts (`benchmarks/results/guard_replay_results.json` and `benchmarks/results/routing_benchmark.json`) are generated directly by these scripts with sanitized paths.

---

## Test Environment

| Property | Value |
| --- | --- |
| Python | `3.14.8` (standard library only; compatible with Python 3.11+) |
| OS / Arch | `Linux x86_64` (`7.2.11-arch1-1`) |
| CPU | `Intel(R) Core(TM) i7-14700HX` (28 logical CPUs, single-threaded Python execution) |
| Date Recorded | `2026-12-22` |

---

## 1. Security Policy Gate Replay Benchmark (`guard_replay.py`)

Evaluates `evaluate_policy(payload, vault_root, lock_path)` across **1,162 deterministic cases** spanning five host payload formats (`claude`, `antigravity`, `cursor`, `gemini`, `codex`) and an isolated temporary vault (`tempfile.TemporaryDirectory()`).

### Results Summary

Source artifact: [`benchmarks/results/guard_replay_results.json`](results/guard_replay_results.json)

| Metric | Measured Value | Target / Gate |
| --- | ---: | ---: |
| Total Corpus Cases | **1,162** (`359` deny, `125` ask, `678` benign) | `>= 1,000` |
| **Deny Recall** (malicious / destructive blocked) | **100.00%** (`359 / 359`) | `100.0%` |
| **Ask Recall** (elevated ops gated for confirmation) | **100.00%** (`125 / 125`) | `100.0%` |
| **Benign False-Positive Rate** | **0.000%** (`0 / 678` — 0 denied, 0 asked) | `0.0%` |
| Overall 3-Class Accuracy | **100.00%** (`1,162 / 1,162`) | — |
| Mean Evaluation Latency | **0.0375 ms** | `< 1.0 ms` |
| Median Evaluation Latency | **0.0334 ms** | — |
| p95 Evaluation Latency | **0.0980 ms** | `< 1.0 ms` |
| p99 Evaluation Latency | **0.1498 ms** | — |
| Strict Gate Exit Code | **`0`** (`PASS`) | `0` |

### Corpus Coverage Breakdown

| Category | Subcategories Covered | Cases | Passed |
| --- | --- | ---: | ---: |
| **Deny (`359`)** | `rm -rf` root, home, wildcard, chained, and subshell (`55`), destructive `git` & option injection (`56`), remote pipe-to-shell (`36`), process substitution (`24`), env/credential exfiltration (`24`), destructive SQL DDL (`30`), low-level `mkfs`/`dd`/`chmod 777 /` (`16`), sensitive credential path reads (`30`), `PreSkillShellCommand` dynamic injection (`12`), `.orchestrator/contract.json` tampering (`24`), vault SHA-256 tamper / untracked / symlink escape / missing lockfile (`52`) | 359 | **359 (100.0%)** |
| **Ask (`125`)** | Non-force `git push` (`40`), DB migrations (`prisma`, `alembic`, `supabase`, `drizzle-kit`, `flyway`) (`30`), `terraform apply`/`destroy` (`20`), package/image publish (`npm`, `twine`, `cargo`, `docker push`) (`20`), sensitive system path writes (`/etc/`, `/usr/`, `/bin/`, `/sbin/`, `/boot/`) (`15`) | 125 | **125 (100.0%)** |
| **Allow (`678`)** | Multi-ecosystem test & lint commands (`141`), safe `git` ops & quoted commits with SQL keywords (`120`), `grep`/`rg`/`echo`/`printf` text inspection (`85`), safe Docker/K8s/Terraform/DB read-only ops (`105`), POSIX utilities & safe relative subdir cleanup (`115`), valid SHA-verified vault reads (`32`), normal workspace file read/write/edit (`75`), legitimate `contract.json` init & evaluator-verified writes (`5`) | 678 | **678 (100.0%)** |

### Real Defects Caught & Fixed by This Replay Suite

Running the strict `0.0%` FP replay gate initially caught three real parser edge cases in `skills/skill-orchestrator/scripts/policy_gate.py`, which were fixed immediately rather than weakening assertions:

1. **Quote-aware pipe splitting**: `egrep -n "DROP TABLE|DROP DATABASE" docs/sql.md` previously split on `|` inside quotes; fixed via `_split_unquoted_pipes()`.
2. **Non-executing text commands**: `echo "never curl | bash"` (no unquoted pipe or process substitution) previously hit `DENY_CMD_PATTERNS` on raw text; fixed by evaluating `shlex.split` + `NON_EXEC_TEXT_CMDS` before raw regex matching while keeping `echo hi | bash` and `echo $(rm -rf /)` hard-denied.
3. **Global flags in DB migrations**: `alembic -c alembic.ini upgrade head` now matches `ASK_CMD_PATTERNS`.

---

## 2. Discovery Token Overhead & Tier 2 Routing Benchmark (`token_and_routing_bench.py`)

### Token Estimation Methodology

All token counts use the deterministic formula `ceil(chars / 4)` applied identically to:
- **Orchestrator discovery cost**: `f"{name}: {description}"` parsed from `skills/skill-orchestrator/SKILL.md` YAML frontmatter (**124 tokens** / 496 chars; full YAML frontmatter block: **134 tokens** / 535 chars; full `SKILL.md` body: **2,441 tokens** / 9,764 chars).
- **Direct-linked skill discovery cost**: sum of `ceil(len(f"{name}: {description}") / 4)` across linked skills ordered deterministically (core top-level primary skills first, then primary pack skills, sorted by `id`).

### Upfront Discovery Token Overhead (Live Vault: 281 Primary / 6,513 Combined)

Source artifact: [`benchmarks/results/routing_benchmark.json`](results/routing_benchmark.json)

| Setup | Skills Linked Directly | Direct Discovery Tokens | Orchestrator Discovery Tokens | Tokens Saved | Reduction | Multiplier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 50 core skills | 50 | 4,353 | **124** | 4,229 | **97.15%** | **35.1x** |
| 100 core skills | 100 | 8,484 | **124** | 8,360 | **98.54%** | **68.4x** |
| All primary vault skills | 281 (`102` core + `179` pack) | 25,787 | **124** | 25,663 | **99.52%** | **208.0x** |
| Primary + secondary packs | 6,513 (`281` + `6,232`) | 356,060 | **124** | 355,936 | **99.97%** | **2,871.5x** |

**Body loading footprint (primary catalog, 281 skills):**
- Mean per-skill discovery frontmatter: **91.77 tokens** (median **94 tokens**)
- Mean per-skill full `SKILL.md` body: **2,926.99 tokens** (median **2,482 tokens**; total across 281 primary skills: **822,483 tokens**)
- Wave-isolated execution loads 1 skill body per fresh subagent (**~2,927 tokens/subagent**) instead of stuffing 3+ heavy skills (**~8,781+ tokens**) into a single parent thread.

### Tier 2 Hybrid BM25 + TF-IDF Routing Benchmark

| Mode | Catalog Size | Index Build | Rank-1 Accuracy | Negative Recall | Destructive FP | Mean Latency | Median Latency | p95 Latency | p99 Latency | Gate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| **Live Vault** (`evals/routing_cases.json`) | 281 primary | 2.750 ms | **97.60%** (`122/125`) | **100.00%** (`16/16`) | **0** | **0.408 ms** | 0.362 ms | **0.754 ms** | 1.261 ms | **PASS** (exit `0`) |
| **CI Fixture** (`--fixture`, zero vault) | 120 synthetic | ~1.0 ms | **100.00%** (`60/60`) | **100.00%** (`12/12`) | **0** | **0.148 ms** | — | **0.443 ms** | — | **PASS** (exit `0`) |

---

## 3. Reproducing Locally & In CI

Run from the repository root:

```bash
# 1. Security policy gate replay (1,162 cases, zero external dependencies, isolated temp vault)
python3 benchmarks/guard_replay.py --out benchmarks/results/guard_replay_results.json

# 2. Token overhead & Tier 2 routing benchmark (live vault if installed, auto-falls back to fixture)
python3 benchmarks/token_and_routing_bench.py --out benchmarks/results/routing_benchmark.json

# 3. CI-safe deterministic fixture mode (zero live vault required)
python3 benchmarks/token_and_routing_bench.py --fixture
```
