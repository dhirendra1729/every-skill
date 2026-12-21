#!/usr/bin/env bash
set -euo pipefail

# Portable installer for skill-orchestrator (Vault + Local Indexer + Fail-Closed Multi-Host Hooks)
# Usage:
#   ./setup.sh [--migrate-vault] [--install-hooks] [--skip-secondary] [--vault DIR] [--dest DIR]

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SRC_SKILL="$REPO_ROOT/skills/skill-orchestrator"
VAULT_DIR="${SKILL_VAULT_ROOT:-$HOME/.agents/skill-vault}"
DEST_DIR="$HOME/.agents/skills/skill-orchestrator"
MIGRATE_VAULT=false
INSTALL_HOOKS=false
SKIP_SECONDARY=false

usage() {
  cat <<'EOF'
Usage: ./setup.sh [options]

Options:
  --migrate-vault   Move existing skills in ~/.agents/skills/* (except skill-orchestrator)
                    into ~/.agents/skill-vault/ so only skill-orchestrator is exposed.
  --install-hooks   Non-destructively merge fail-closed policy_gate.py hooks into live
                    Antigravity, Claude Code, Codex CLI, and Gemini CLI configs (creates .bak backups).
  --skip-secondary  Skip compiling the secondary mega-packs index (faster build).
  --vault DIR       Custom vault directory (default: ~/.agents/skill-vault).
  --dest DIR        Custom install path (default: ~/.agents/skills/skill-orchestrator).
  -h, --help        Show this help message.
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --migrate-vault)  MIGRATE_VAULT=true; shift ;;
    --install-hooks)  INSTALL_HOOKS=true; shift ;;
    --skip-secondary) SKIP_SECONDARY=true; shift ;;
    --vault)          VAULT_DIR="$2"; shift 2 ;;
    --dest)           DEST_DIR="$2"; shift 2 ;;
    -h|--help)        usage; exit 0 ;;
    *)                echo "Unknown option: $1" >&2; usage; exit 1 ;;
  esac
done

# 1. Verify Python 3.11+
if ! command -v python3 >/dev/null 2>&1; then
  echo "Error: python3 (3.11+) is required." >&2
  exit 1
fi
python3 -c 'import sys; assert sys.version_info >= (3, 11), f"Need Python 3.11+, found {sys.version}"'

# 2. Ensure vault directory exists and optionally migrate existing skills
mkdir -p "$VAULT_DIR" "$(dirname "$DEST_DIR")"

if [[ "$MIGRATE_VAULT" == true ]]; then
  SKILLS_PARENT="$(dirname "$DEST_DIR")"
  MOVED=0
  for item in "$SKILLS_PARENT"/*; do
    [[ -e "$item" ]] || continue
    base="$(basename "$item")"
    if [[ "$base" != "skill-orchestrator" ]]; then
      if [[ -e "$VAULT_DIR/$base" ]]; then
        echo "Skipping move for '$base' (already exists in $VAULT_DIR)"
      else
        mv "$item" "$VAULT_DIR/"
        MOVED=$((MOVED + 1))
      fi
    fi
  done
  echo "[1/5] Migrated $MOVED existing skill folder(s) into $VAULT_DIR"
else
  echo "[1/5] Vault directory ready: $VAULT_DIR (pass --migrate-vault to move existing ~/.agents/skills/*)"
fi

# 3. Copy skill-orchestrator into destination (preserving any existing compiled references if updating)
mkdir -p "$DEST_DIR"
cp -a "$SRC_SKILL/SKILL.md" "$SRC_SKILL/agents" "$SRC_SKILL/hooks" "$SRC_SKILL/evals" "$SRC_SKILL/scripts" "$DEST_DIR/"
mkdir -p "$DEST_DIR/references"
cp -a "$SRC_SKILL/references/conflict-matrix.md" "$SRC_SKILL/references/prompt-frameworks.md" "$SRC_SKILL/references/registry.example.json" "$DEST_DIR/references/"
chmod +x "$DEST_DIR/scripts/"*.py "$DEST_DIR/evals/"*.py
echo "[2/5] Installed skill-orchestrator -> $DEST_DIR"

# 4. Build local vault registry & SHA-256 lockfile if vault is non-empty
VAULT_COUNT="$(find "$VAULT_DIR" -mindepth 1 -maxdepth 1 -type d 2>/dev/null | wc -l | tr -d ' ')"
if [[ "$VAULT_COUNT" -gt 0 ]]; then
  BUILD_ARGS=(--vault "$VAULT_DIR")
  if [[ "$SKIP_SECONDARY" == true ]]; then
    BUILD_ARGS+=(--skip-secondary)
  fi
  echo "[3/5] Compiling registry.json & skills-lock.json for $VAULT_COUNT vault folder(s)..."
  python3 "$DEST_DIR/scripts/build_registry.py" "${BUILD_ARGS[@]}"
  python3 "$DEST_DIR/scripts/build_registry.py" --vault "$VAULT_DIR" --verify-lock
else
  echo "[3/5] Vault ($VAULT_DIR) is currently empty. Add skills to $VAULT_DIR, then run:"
  echo "      python3 $DEST_DIR/scripts/build_registry.py"
fi

# 5. Host hooks (dry-run or apply)
if [[ "$INSTALL_HOOKS" == true ]]; then
  echo "[4/5] Merging fail-closed host hooks into live configs (with .bak backups)..."
  python3 "$DEST_DIR/scripts/install_hooks.py" --apply
else
  echo "[4/5] Host hooks not yet wired (preview below). Run with --install-hooks to apply:"
  python3 "$DEST_DIR/scripts/install_hooks.py" --dry-run
fi

# 6. Sandbox probe
echo "[5/5] Checking OS sandbox (Linux bubblewrap / bwrap)..."
if python3 "$DEST_DIR/scripts/sandbox_exec.py" --check; then
  echo "Sandbox ready."
else
  echo "Note: Linux bwrap unavailable or restricted on this host. Policy hooks still enforce Layer 1-2 gates."
fi

echo ""
echo "Setup complete! Open a fresh agent session so it discovers only:"
echo "  $DEST_DIR/SKILL.md"

