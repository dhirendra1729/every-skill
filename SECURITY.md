# Security Policy

## Threat Model & Safety Architecture

`skill-orchestrator` treats every third-party `SKILL.md`, script, and manifest inside `~/.agents/skill-vault/` as **untrusted executable input**. Hard safety boundaries live **outside the LLM prompt**:

1. **Layer 1 — Fail-Closed Multi-Host Policy Gate (`scripts/policy_gate.py`)**:
   - Intercepts shell commands (`run_command` / `Bash` / `run_shell_command`) and file reads/writes across Antigravity, Claude Code, OpenAI Codex CLI, Cursor, Gemini CLI, and OpenCode.
   - Splits chained commands (`&&`, `||`, `;`, `|`, subshells) and blocks destructive filesystem/git/SQL operations, process-substitution remote execution (`bash <(curl ...)`), env exfiltration (`env | curl`), git option injection, credential file reads, and direct `.orchestrator/contract.json` tampering.
   - Fails closed (`deny`) on malformed stdin, missing lockfile, or any untracked/tampered path inside `~/.agents/skill-vault/`.
2. **Layer 2 — Vault Integrity Lockfile (`references/skills-lock.json`)**:
   - Pins SHA-256 hashes for both primary and secondary vault skills.
   - Rejects symlinks escaping a skill's root directory.
   - Verifies live hashes before allowing reads of vault skills.
3. **Layer 3 — OS-Level Sandboxing (`scripts/sandbox_exec.py`)**:
   - Wraps subagent script execution in Linux `bubblewrap` (`bwrap`) with `no-net-rw` (`--unshare-net`, scrubbed env, workspace-only write bind) and `ro-zero-secrets` (read-only workspace, scrubbed secrets for `network_out` research skills).
   - Note: On macOS or containers where unprivileged user namespaces are unavailable, Layer 1–2 hooks and lock verification remain active.

## Supported Versions

Only the latest commit on `main` and the latest tagged release receive security fixes.

## Reporting a Vulnerability

**Do not open a public GitHub issue for security vulnerabilities.**

Use **GitHub Private Vulnerability Reporting** (`Security → Advisories → Report a vulnerability`) to report:
- Policy gate bypasses or chained-command evasion vectors
- Vault symlink traversal or SHA-256 verification bypasses
- Prompt-injection or compositional exfiltration gaps in `SKILL.md` / `conflict-matrix.md`
- Malicious or compromised upstream repositories in `catalog-manifest.json`

We aim to acknowledge reports within **72 hours** and publish fixes with regression tests in `evals/tier1_structural.py`.

