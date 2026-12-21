# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Added
- MIT `LICENSE` text, `SECURITY.md`, `CONTRIBUTING.md`, `CHANGELOG.md`, and GitHub issue/PR templates.
- GitHub Actions CI workflows (`.github/workflows/ci.yml` across Python 3.11–3.13 and `.github/workflows/security-scan.yml` with Gitleaks + hardcoded-path hygiene checks).
- Self-contained `--fixture` mode in `evals/tier1_structural.py` so CI passes 100% on a fresh clone with zero network access.
- SARIF 2.1.0 output (`--sarif`) in `scripts/fingerprint_repo.py` for GitHub Actions Code Scanning integration.
- `--orch-dir` and `--vault-dir` flags in `scripts/install_hooks.py` (wired from `setup.sh --dest`).
- `--allow-partial` flag in `scripts/fetch_vault.py` (now fails non-zero on clone errors by default).

### Fixed
- **Indexer over-tagging (`build_registry.py`)**: Switched stack and capability inference to word-boundary regexes and anchored operational patterns, eliminating prose false positives (`"trust" -> rust`, `"design tokens" -> env_read`, `"XML schema" -> db_write`) and reducing false high-risk tagging from 53.7% to under 20%.
- **Fail-closed vault lock (`build_registry.py` + `policy_gate.py`)**: Locked secondary pack skills (`hash_mode: "skill_md"` / `"tree"`) in `skills-lock.json` and made `policy_gate.py` fail closed (`deny`) on any untracked path inside `~/.agents/skill-vault/`.
- **Mutex tie-break (`match_skills.py`)**: Separated `explicit_id_hit` from scattered token overlap so explicitly named skills always beat unnamed mutex rivals.
- **Policy gate false positives & bypasses (`policy_gate.py`)**: Added `shlex`-aware command parsing so quoted `git commit -m` messages and `grep` patterns are allowed, while blocking process substitution (`bash <(curl ...)`), `rm -rf *`, and `env | curl` exfiltration.
- **OpenCode adapter (`hooks/opencode-plugin.ts`)**: Enforced both `deny` and `ask` verdicts from `policy_gate.py` instead of silently allowing `ask`.
- **Project Doctor (`fingerprint_repo.py`)**: Detected Python/TS/JS/Rust/Go repos via source extensions even without manifest files, and expanded git doc-drift roots (`skills/`, `scripts/`, `cmd/`, `internal/`, `bin/`).
- Replaced placeholder clone URL in `README.md`.

## [0.1.0] - 2026-12-21

### Added
- Initial 4-phase Vault Skill Orchestrator (`SKILL.md`, 20/80 BM25+TF-IDF router, Kahn DAG wave scheduler, atomic `state.md` + Default-FAIL `contract.json`, Linux `bwrap` sandbox, multi-host `policy_gate.py`, Project Doctor `/improve`, 3-tier evals, and 139-entry catalog bootstrap).

