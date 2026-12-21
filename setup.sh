#!/usr/bin/env bash
set -euo pipefail

# Single-command installer for the full Skill Suite (139 entries) + 4-Phase Skill Orchestrator
# Running `./setup.sh` with NO flags sets up everything end-to-end:
#   1. Moves any existing ~/.agents/skills/* into ~/.agents/skill-vault/
#   2. Copies bundled skills from skill-vault/ into ~/.agents/skill-vault/
#   3. Downloads all 137 upstream catalog skills, vendor packs & ecosystem hubs from GitHub
#   4. Installs skill-orchestrator into ~/.agents/skills/skill-orchestrator/
#   5. Compiles registry.json, registry-packs.json & SHA-256 skills-lock.json
#   6. Wires fail-closed policy_gate.py host hooks (with timestamped .bak backups)
#   7. Runs Tier 1 structural/security verification & OS sandbox probe

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SRC_SKILL="$REPO_ROOT/skills/skill-orchestrator"
SRC_VAULT="$SRC_SKILL/skill-vault"
MANIFEST="$REPO_ROOT/catalog-manifest.json"
VAULT_DIR="${SKILL_VAULT_ROOT:-$HOME/.agents/skill-vault}"
DEST_DIR="$HOME/.agents/skills/skill-orchestrator"

FETCH_CATALOG=true
NO_HUBS=false
PRIMARY_ONLY=false
INSTALL_HOOKS=true
SKIP_SECONDARY=false
WORKERS=6

usage() {
  cat <<'EOF'
Usage: ./setup.sh [options]

Running `./setup.sh` with no flags installs the ENTIRE package:
  - Full 139-entry skill vault (bundled skills in skill-vault/ + 137 upstream catalog repos/packs/hubs)
  - skill-orchestrator (exposed as the sole skill in ~/.agents/skills/)
  - Local BM25/TF-IDF registry + SHA-256 lockfile + fail-closed multi-host hooks

Optional flags:
  --primary-only    Download only primary individual skills (faster, smaller disk footprint).
  --no-hubs         Skip the 5 large ecosystem aggregator hub repos (~650 MB savings).
  --skip-fetch      Do not download upstream skills from GitHub (local/custom skills only).
  --skip-secondary  Skip compiling the secondary mega-packs search index.
  --no-hooks        Preview host hook changes without modifying ~/.claude, ~/.codex, or ~/.gemini configs.
  --workers N       Parallel git clone workers (default: 6).
  --vault DIR       Custom vault directory (default: ~/.agents/skill-vault).
  --dest DIR        Custom install path (default: ~/.agents/skills/skill-orchestrator).
  -h, --help        Show this help message.
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --primary-only)   PRIMARY_ONLY=true; shift ;;
    --no-hubs)        NO_HUBS=true; shift ;;
    --skip-fetch)     FETCH_CATALOG=false; shift ;;
    --skip-secondary) SKIP_SECONDARY=true; shift ;;
    --no-hooks)       INSTALL_HOOKS=false; shift ;;
    --workers)        WORKERS="$2"; shift 2 ;;
    --vault)          VAULT_DIR="$2"; shift 2 ;;
    --dest)           DEST_DIR="$2"; shift 2 ;;
    -h|--help)        usage; exit 0 ;;
    *)                echo "Unknown option: $1" >&2; usage; exit 1 ;;
  esac
done

export DO_NOT_TRACK=1
export DISABLE_TELEMETRY=1

# 1. Prerequisites
if ! command -v python3 >/dev/null 2>&1; then
  echo "Error: python3 (3.11+) is required." >&2
  exit 1
fi
python3 -c 'import sys; assert sys.version_info >= (3, 11), f"Need Python 3.11+, found {sys.version}"'

if [[ "$FETCH_CATALOG" == true ]] && ! command -v git >/dev/null 2>&1; then
  echo "Error: git is required to download upstream skills (or re-run with --skip-fetch)." >&2
  exit 1
fi

# 2. Migrate any existing skills out of ~/.agents/skills/* into the unlinked vault
mkdir -p "$VAULT_DIR" "$(dirname "$DEST_DIR")"
SKILLS_PARENT="$(dirname "$DEST_DIR")"
MOVED=0
for item in "$SKILLS_PARENT"/*; do
  [[ -e "$item" ]] || continue
  base="$(basename "$item")"
  if [[ "$base" != "skill-orchestrator" ]]; then
    if [[ -e "$VAULT_DIR/$base" ]]; then
      echo "  Skipping move for '$base' (already present in $VAULT_DIR)"
    else
      mv "$item" "$VAULT_DIR/"
      MOVED=$((MOVED + 1))
    fi
  fi
done
echo "[1/7] Vault ready at $VAULT_DIR (migrated $MOVED existing skill folder(s))"

# 3. Copy bundled vault skills into main vault
BUNDLED_COUNT=0
if [[ -d "$SRC_VAULT" ]]; then
  for sdir in "$SRC_VAULT"/*; do
    [[ -d "$sdir" ]] || continue
    sname="$(basename "$sdir")"
    if [[ ! -e "$VAULT_DIR/$sname" ]]; then
      cp -a "$sdir" "$VAULT_DIR/$sname"
      BUNDLED_COUNT=$((BUNDLED_COUNT + 1))
    fi
  done
fi
echo "[2/7] Bundled vault skills ensured in $VAULT_DIR (+$BUNDLED_COUNT new)"

# 4. Install skill-orchestrator as the sole exposed skill
mkdir -p "$DEST_DIR"
cp -a "$SRC_SKILL/SKILL.md" "$SRC_SKILL/agents" "$SRC_SKILL/hooks" "$SRC_SKILL/evals" "$SRC_SKILL/scripts" "$DEST_DIR/"
mkdir -p "$DEST_DIR/references"
cp -a "$SRC_SKILL/references/conflict-matrix.md" "$SRC_SKILL/references/prompt-frameworks.md" "$SRC_SKILL/references/registry.example.json" "$DEST_DIR/references/"
chmod +x "$DEST_DIR/scripts/"*.py "$DEST_DIR/evals/"*.py
echo "[3/7] Installed skill-orchestrator -> $DEST_DIR"

# 5. Fetch upstream catalog (all 137 skills, vendor packs & hubs by default)
if [[ "$FETCH_CATALOG" == true ]]; then
  FETCH_ARGS=(--manifest "$MANIFEST" --vault "$VAULT_DIR" --workers "$WORKERS")
  if [[ "$PRIMARY_ONLY" == true ]]; then
    FETCH_ARGS+=(--primary-only)
  elif [[ "$NO_HUBS" == true ]]; then
    FETCH_ARGS+=(--no-hubs)
  fi
  echo "[4/7] Downloading full catalog from upstream GitHub into $VAULT_DIR..."
  python3 "$DEST_DIR/scripts/fetch_vault.py" "${FETCH_ARGS[@]}"
else
  echo "[4/7] Skipped upstream download (--skip-fetch)."
fi

# 6. Compile local registry & SHA-256 lockfile
VAULT_COUNT="$(find "$VAULT_DIR" -mindepth 1 -maxdepth 1 -type d 2>/dev/null | wc -l | tr -d ' ')"
if [[ "$VAULT_COUNT" -gt 0 ]]; then
  BUILD_ARGS=(--vault "$VAULT_DIR")
  if [[ "$SKIP_SECONDARY" == true ]]; then
    BUILD_ARGS+=(--skip-secondary)
  fi
  echo "[5/7] Compiling registry.json & skills-lock.json for $VAULT_COUNT vault folder(s)..."
  python3 "$DEST_DIR/scripts/build_registry.py" "${BUILD_ARGS[@]}"
  python3 "$DEST_DIR/scripts/build_registry.py" --vault "$VAULT_DIR" --verify-lock
else
  echo "[5/7] Vault is empty; skipped registry build."
fi

# 7. Wire fail-closed host hooks (with timestamped .bak backups)
if [[ "$INSTALL_HOOKS" == true ]]; then
  echo "[6/7] Wiring fail-closed policy_gate.py host hooks (with .bak backups)..."
  python3 "$DEST_DIR/scripts/install_hooks.py" --apply --orch-dir "$DEST_DIR" --vault-dir "$VAULT_DIR"
else
  echo "[6/7] Previewing host hooks (--no-hooks specified):"
  python3 "$DEST_DIR/scripts/install_hooks.py" --dry-run --orch-dir "$DEST_DIR" --vault-dir "$VAULT_DIR"
fi

# 8. Verify sandbox & Tier 1 CI
echo "[7/7] Checking OS sandbox (bwrap) & Tier 1 structural verification..."
if python3 "$DEST_DIR/scripts/sandbox_exec.py" --check; then
  echo "  OS sandbox ready."
else
  echo "  Note: Linux bwrap unavailable or restricted on this host; Layer 1-2 hook & lock gates remain active."
fi
if [[ -f "$DEST_DIR/references/registry.json" ]]; then
  python3 "$DEST_DIR/evals/tier1_structural.py" || echo "  Note: Some Tier 1 checks reported warnings (e.g., if --primary-only skipped a referenced skill)."
fi

echo ""
echo "All done! ($VAULT_COUNT folders in $VAULT_DIR)"
echo "Open a fresh agent session — your agent now sees only:"
echo "  $DEST_DIR/SKILL.md"
