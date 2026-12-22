# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [2.0.0] - 2026-12-22

### Added
- **Profiled, 100% SHA-Pinned Catalog (`catalog-manifest.json` v2.0.0)**: Expanded catalog to **123 upstream GitHub repositories (242 extracts)** organized into **11 modular profiles** (`core`, `web-fullstack`, `cloud-devops`, `ai-engineer`, `data-eng`, `mobile`, `security`, `qa-automation`, `design-pro`, `heavy-packs`, `byos`), with every repository pinned to an exact 40-character Git commit SHA.
- **Fast ~22 MB Core Default (`setup.sh` + `fetch_vault.py`)**: Switched default install from full 2 GB clone to `--profile core`, added `--profile <csv>` and `--list-profiles`, exact 40-hex commit SHA checkout, `.source-commit` provenance markers, and 0 MB `--profile byos` mode.
- **Windows PowerShell Installer (`setup.ps1`)**: Native PowerShell 5.1+/7+ installer mirroring `setup.sh` with `-Profile`, `-ListProfiles`, `-NoHooks`, `-SkipFetch`, `-Vault`, and `-Dest`.
- **Zero-Dependency Local Stdio MCP Server (`scripts/mcp_server.py` + `.mcp.json`)**: Pure Python 3.11+ JSON-RPC 2.0 MCP server supporting newline-delimited and `Content-Length` framed stdio, exposing 5 tools: `route_skills`, `project_doctor`, `verify_vault`, `checkpoint_state`, and `list_profiles`.
- **Multi-Harness Plugin Manifests**: Added `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`, `.codex-plugin/plugin.json`, `.cursor-plugin/plugin.json`, `.antigravity-plugin/plugin.json`, root `plugin.json` (`agent-plugins.org`), and `gemini-extension.json`.
- **Thin Zero-Dependency CLI (`package.json` + `bin/skill-orchestrator.mjs`)**: Cross-platform `skill-orchestrator` CLI wrapping `init`, `profiles`, `route`, `doctor`, `verify`, `hooks`, and `mcp`.
- **macOS Seatbelt OS Sandbox (`scripts/sandbox_exec.py`)**: Added Apple `sandbox-exec` SBPL backend (`no-net-rw` and `ro-zero-secrets` profiles) alongside Linux `bubblewrap` (`bwrap`).
- **CI, Security & Community Health**: Added MIT `LICENSE`, `SECURITY.md`, `CONTRIBUTING.md`, GitHub issue/PR templates, `.github/workflows/ci.yml` (Python 3.11–3.13 + Node 20), `.github/workflows/security-scan.yml` (Gitleaks + path hygiene), SARIF 2.1.0 export in `fingerprint_repo.py`, and `--fixture` CI mode + full MCP subprocess tests in `evals/tier1_structural.py`.

### Fixed
- **Indexer over-tagging (`build_registry.py`)**: Word-boundary stack matching and anchored operational capability regexes cut false high-risk tagging from `53.7%` to `2.85%`, and added real 40-hex `.source-commit` provenance tracking plus Phase B vendor packs.
- **Fail-closed vault lock (`build_registry.py` + `policy_gate.py`)**: Locked all primary + secondary skills in `skills-lock.json` and made `policy_gate.py` fail closed (`deny`) on any untracked path inside `~/.agents/skill-vault/`.
- **Mutex tie-break (`match_skills.py` + `text_utils.py`)**: Separated `explicit_id_hit` so explicitly named skills always beat unnamed mutex rivals.
- **Policy gate precision (`policy_gate.py`)**: `shlex`-aware command parsing prevents false positives on quoted `git commit -m` / `grep` arguments while blocking process substitution, `rm -rf *`, and `env | curl` exfiltration.
- **OpenCode adapter (`hooks/opencode-plugin.ts`)**: Enforced both `deny` and `ask` verdicts from `policy_gate.py`.
- **Project Doctor (`fingerprint_repo.py`)**: Added source-extension stack detection (Python/TS/JS/Rust/Go without manifests) and expanded git doc-drift roots.

## [0.1.0] - 2026-12-21

### Added
- Initial 4-phase Vault Skill Orchestrator (`SKILL.md`, 20/80 BM25+TF-IDF router, Kahn DAG wave scheduler, atomic `state.md` + Default-FAIL `contract.json`, Linux `bwrap` sandbox, multi-host `policy_gate.py`, Project Doctor `/improve`, 3-tier evals, and 139-entry catalog bootstrap).
