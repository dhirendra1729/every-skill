#!/usr/bin/env bash
set -euo pipefail

# Single-command installer for the Skill Suite + 4-Phase Skill Orchestrator
# Running `./setup.sh` with NO flags installs the fast ~22 MB `core` profile end-to-end:
#   1. Moves any existing ~/.agents/skills/* into ~/.agents/skill-vault/
#   2. Copies bundled skills from skill-vault/ into ~/.agents/skill-vault/
#   3. Installs skill-orchestrator (+ catalog-manifest.json) into ~/.agents/skills/skill-orchestrator/
#   4. Downloads the selected SHA-pinned profile(s) from GitHub (default: `core`, ~22 MB)
#   5. Compiles registry.json, registry-packs.json & SHA-256 skills-lock.json
#   6. Wires fail-closed policy_gate.py host hooks (with timestamped .bak backups)
#   7. Runs Tier 1 structural/security verification & OS sandbox probe

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SRC_SKILL="$REPO_ROOT/skills/skill-orchestrator"
SRC_VAULT="$SRC_SKILL/skill-vault"
MANIFEST="$REPO_ROOT/catalog-manifest.json"
VAULT_DIR="${SKILL_VAULT_ROOT:-$HOME/.agents/skill-vault}"
DEST_DIR="$HOME/.agents/skills/skill-orchestrator"

PROFILE="core"
PROFILE_EXPLICIT=false
LIST_PROFILES=false
FETCH_CATALOG=true
NO_HUBS=false
PRIMARY_ONLY=false
INSTALL_HOOKS=true
SKIP_SECONDARY=false
WORKERS=6

usage() {
  cat <<'EOF'
Usage: ./setup.sh [options]

Running `./setup.sh` with no flags installs the fast, SHA-pinned `core` profile (~22 MB):
  - Core SDLC spines, research, review, docs, security basics, modern Python & GitHub workflows
  - skill-orchestrator (exposed as the sole skill in ~/.agents/skills/)
  - Local BM25/TF-IDF registry + SHA-256 lockfile + fail-closed multi-host hooks

Optional flags:
  --profile LIST    Comma-separated profiles to install (default: core).
                    Available: core, web-fullstack, cloud-devops, ai-engineer, data-eng,
                               mobile, security, qa-automation, design-pro, heavy-packs, byos, all
                    Examples:
                      ./setup.sh --profile core,web-fullstack,ai-engineer
                      ./setup.sh --profile byos          (0 MB download; wrap your existing vault)
                      ./setup.sh --profile all           (full 123-repo catalog)
  --list-profiles   Display all 11 catalog profiles with sizes and exit.
  --primary-only    Fetch only primary individual skills + compact core packs.
  --no-hubs         Skip large ecosystem aggregator hub repos.
  --skip-fetch      Do not download upstream skills from GitHub (local/bundled skills only).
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
    --profile)        PROFILE="$2"; PROFILE_EXPLICIT=true; shift 2 ;;
    --list-profiles)  LIST_PROFILES=true; shift ;;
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

if [[ "$LIST_PROFILES" == true ]]; then
  python3 "$SRC_SKILL/scripts/fetch_vault.py" --manifest "$MANIFEST" --list-profiles
  exit 0
fi

if [[ "$FETCH_CATALOG" == true && "$PROFILE" != "byos" ]] && ! command -v git >/dev/null 2>&1; then
  echo "Error: git is required to download upstream skills (or re-run with --profile byos or --skip-fetch)." >&2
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
cp -a "$MANIFEST" "$DEST_DIR/references/catalog-manifest.json"
chmod +x "$DEST_DIR/scripts/"*.py "$DEST_DIR/evals/"*.py
echo "[3/7] Installed skill-orchestrator -> $DEST_DIR"

# 5. Fetch upstream catalog (default: lightweight SHA-pinned `core` profile)
if [[ "$FETCH_CATALOG" == true ]]; then
  FETCH_ARGS=(--manifest "$MANIFEST" --vault "$VAULT_DIR" --workers "$WORKERS")
  if [[ "$PROFILE_EXPLICIT" == true ]]; then
    FETCH_ARGS+=(--profile "$PROFILE")
  elif [[ "$PRIMARY_ONLY" == true ]]; then
    FETCH_ARGS+=(--primary-only)
  elif [[ "$NO_HUBS" == true ]]; then
    FETCH_ARGS+=(--no-hubs)
  else
    FETCH_ARGS+=(--profile "$PROFILE")
  fi
  echo "[4/7] Fetching SHA-pinned catalog profile(s) [$PROFILE] into $VAULT_DIR..."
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
echo "[7/7] Checking OS sandbox & Tier 1 structural verification..."
if python3 "$DEST_DIR/scripts/sandbox_exec.py" --check; then
  echo "  OS sandbox ready."
else
  echo "  Note: OS sandbox unavailable or restricted on this host; Layer 1-2 hook & lock gates remain active."
fi
if [[ -f "$DEST_DIR/references/registry.json" ]]; then
  python3 "$DEST_DIR/evals/tier1_structural.py" --fixture >/dev/null && echo "  Tier 1 structural & security fixture suite: PASS"
fi

echo ""
echo "All done! ($VAULT_COUNT folders in $VAULT_DIR)"
echo "Add more domain profiles anytime:"
echo "  python3 \"$DEST_DIR/scripts/fetch_vault.py\" --list-profiles"
echo "  python3 \"$DEST_DIR/scripts/fetch_vault.py\" --profile web-fullstack,ai-engineer && python3 \"$DEST_DIR/scripts/build_registry.py\""
echo ""
echo "Open a fresh agent session — your agent now sees only:"
echo "  $DEST_DIR/SKILL.md"
