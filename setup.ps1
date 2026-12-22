#Requires -Version 5.1
<#
.SYNOPSIS
    Single-command Windows PowerShell installer for skill-orchestrator + SHA-pinned modular skill vault.
.DESCRIPTION
    Running `.\setup.ps1` with no flags installs the fast ~22 MB `core` profile end-to-end:
      1. Migrates existing ~/.agents/skills/* into ~/.agents/skill-vault/
      2. Copies bundled skills from skill-vault/ into ~/.agents/skill-vault/
      3. Installs skill-orchestrator (+ catalog-manifest.json) as the sole exposed skill
      4. Fetches the selected SHA-pinned catalog profile(s) from GitHub (default: core)
      5. Compiles registry.json, registry-packs.json & SHA-256 skills-lock.json
      6. Wires fail-closed host hooks (with timestamped .bak backups)
      7. Runs Tier 1 structural & security fixture verification
.EXAMPLE
    .\setup.ps1
    .\setup.ps1 -Profile "core,web-fullstack,ai-engineer"
    .\setup.ps1 -Profile "byos"
    .\setup.ps1 -ListProfiles
#>
[CmdletBinding()]
param(
    [string]$Profile = "core",
    [switch]$ListProfiles,
    [switch]$PrimaryOnly,
    [switch]$NoHubs,
    [switch]$SkipFetch,
    [switch]$SkipSecondary,
    [switch]$NoHooks,
    [int]$Workers = 6,
    [string]$Vault = $(if ($env:SKILL_VAULT_ROOT) { $env:SKILL_VAULT_ROOT } else { Join-Path $HOME ".agents\skill-vault" }),
    [string]$Dest = $(Join-Path $HOME ".agents\skills\skill-orchestrator")
)

$ErrorActionPreference = "Stop"
$env:DO_NOT_TRACK = "1"
$env:DISABLE_TELEMETRY = "1"

$RepoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$SrcSkill = Join-Path $RepoRoot "skills\skill-orchestrator"
$SrcVault = Join-Path $SrcSkill "skill-vault"
$Manifest = Join-Path $RepoRoot "catalog-manifest.json"

function Resolve-Python {
    foreach ($candidate in @(@("python", @()), @("python3", @()), @("py", @("-3")))) {
        $exe = $candidate[0]
        $prefix = $candidate[1]
        if (Get-Command $exe -ErrorAction SilentlyContinue) {
            try {
                $verArgs = $prefix + @("-c", "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')")
                $ver = & $exe @verArgs 2>$null
                if ($LASTEXITCODE -eq 0 -and $ver) {
                    $parts = $ver.Trim().Split(".")
                    if ([int]$parts[0] -gt 3 -or ([int]$parts[0] -eq 3 -and [int]$parts[1] -ge 11)) {
                        return @{ Exe = $exe; Prefix = $prefix }
                    }
                }
            } catch {
                continue
            }
        }
    }
    throw "Python 3.11+ is required. Install from https://www.python.org/downloads/ and re-run."
}

function Invoke-Py {
    param([hashtable]$Py, [string[]]$ScriptArgs)
    $allArgs = @($Py.Prefix) + $ScriptArgs
    & $Py.Exe @allArgs
    if ($LASTEXITCODE -ne 0) {
        throw "Python command failed (exit $LASTEXITCODE): $($allArgs -join ' ')"
    }
}

$Py = Resolve-Python

if ($ListProfiles) {
    Invoke-Py $Py @((Join-Path $SrcSkill "scripts\fetch_vault.py"), "--manifest", $Manifest, "--list-profiles")
    exit 0
}

if (-not $SkipFetch -and $Profile -ne "byos") {
    if (-not (Get-Command "git" -ErrorAction SilentlyContinue)) {
        throw "git is required to download upstream skills (or re-run with -Profile byos or -SkipFetch)."
    }
}

# 1. Migrate existing skills out of ~/.agents/skills/* into the unlinked vault
$SkillsParent = Split-Path -Parent $Dest
New-Item -ItemType Directory -Force -Path $Vault | Out-Null
New-Item -ItemType Directory -Force -Path $SkillsParent | Out-Null

$Moved = 0
Get-ChildItem -Path $SkillsParent -ErrorAction SilentlyContinue | ForEach-Object {
    if ($_.Name -ne "skill-orchestrator") {
        $target = Join-Path $Vault $_.Name
        if (Test-Path $target) {
            Write-Host "  Skipping move for '$($_.Name)' (already present in $Vault)"
        } else {
            Move-Item -Path $_.FullName -Destination $target
            $Moved++
        }
    }
}
Write-Host "[1/7] Vault ready at $Vault (migrated $Moved existing skill folder(s))"

# 2. Copy bundled vault skills into main vault
$BundledCount = 0
if (Test-Path $SrcVault) {
    Get-ChildItem -Path $SrcVault -Directory | ForEach-Object {
        $target = Join-Path $Vault $_.Name
        if (-not (Test-Path $target)) {
            Copy-Item -Path $_.FullName -Destination $target -Recurse -Force
            $BundledCount++
        }
    }
}
Write-Host "[2/7] Bundled vault skills ensured in $Vault (+$BundledCount new)"

# 3. Install skill-orchestrator as the sole exposed skill
New-Item -ItemType Directory -Force -Path $Dest | Out-Null
Copy-Item -Path (Join-Path $SrcSkill "SKILL.md") -Destination $Dest -Force
foreach ($sub in @("agents", "hooks", "evals", "scripts")) {
    Copy-Item -Path (Join-Path $SrcSkill $sub) -Destination $Dest -Recurse -Force
}
$DestRefs = Join-Path $Dest "references"
New-Item -ItemType Directory -Force -Path $DestRefs | Out-Null
foreach ($refFile in @("conflict-matrix.md", "prompt-frameworks.md", "registry.example.json")) {
    Copy-Item -Path (Join-Path $SrcSkill "references\$refFile") -Destination $DestRefs -Force
}
Copy-Item -Path $Manifest -Destination (Join-Path $DestRefs "catalog-manifest.json") -Force
Write-Host "[3/7] Installed skill-orchestrator -> $Dest"

# 4. Fetch upstream catalog (default: fast SHA-pinned `core` profile)
if (-not $SkipFetch) {
    $fetchArgs = @(
        (Join-Path $Dest "scripts\fetch_vault.py"),
        "--manifest", $Manifest,
        "--vault", $Vault,
        "--workers", "$Workers"
    )
    if ($PSBoundParameters.ContainsKey("Profile")) {
        $fetchArgs += @("--profile", $Profile)
    } elseif ($PrimaryOnly) {
        $fetchArgs += "--primary-only"
    } elseif ($NoHubs) {
        $fetchArgs += "--no-hubs"
    } else {
        $fetchArgs += @("--profile", $Profile)
    }
    Write-Host "[4/7] Fetching SHA-pinned catalog profile(s) [$Profile] into $Vault..."
    Invoke-Py $Py $fetchArgs
} else {
    Write-Host "[4/7] Skipped upstream download (-SkipFetch)."
}

# 5. Compile local registry & SHA-256 lockfile
$VaultCount = (Get-ChildItem -Path $Vault -Directory -ErrorAction SilentlyContinue | Measure-Object).Count
if ($VaultCount -gt 0) {
    $buildArgs = @((Join-Path $Dest "scripts\build_registry.py"), "--vault", $Vault)
    if ($SkipSecondary) { $buildArgs += "--skip-secondary" }
    Write-Host "[5/7] Compiling registry.json & skills-lock.json for $VaultCount vault folder(s)..."
    Invoke-Py $Py $buildArgs
    Invoke-Py $Py @((Join-Path $Dest "scripts\build_registry.py"), "--vault", $Vault, "--verify-lock")
} else {
    Write-Host "[5/7] Vault is empty; skipped registry build."
}

# 6. Wire fail-closed host hooks (with timestamped .bak backups)
if (-not $NoHooks) {
    Write-Host "[6/7] Wiring fail-closed policy_gate.py host hooks (with .bak backups)..."
    Invoke-Py $Py @((Join-Path $Dest "scripts\install_hooks.py"), "--apply", "--orch-dir", $Dest, "--vault-dir", $Vault)
} else {
    Write-Host "[6/7] Previewing host hooks (-NoHooks specified):"
    Invoke-Py $Py @((Join-Path $Dest "scripts\install_hooks.py"), "--dry-run", "--orch-dir", $Dest, "--vault-dir", $Vault)
}

# 7. Run Tier 1 structural & security verification
Write-Host "[7/7] Running Tier 1 structural & security verification..."
Invoke-Py $Py @((Join-Path $Dest "evals\tier1_structural.py"), "--fixture")

Write-Host ""
Write-Host "All done! ($VaultCount folders in $Vault)"
Write-Host "Add more domain profiles anytime:"
Write-Host "  python `"$Dest\scripts\fetch_vault.py`" --list-profiles"
Write-Host "  python `"$Dest\scripts\fetch_vault.py`" --profile web-fullstack,ai-engineer"
Write-Host "  python `"$Dest\scripts\build_registry.py`""
Write-Host ""
Write-Host "Open a fresh agent session - your agent now sees only:"
Write-Host "  $Dest\SKILL.md"

