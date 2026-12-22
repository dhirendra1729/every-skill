#!/usr/bin/env node
/**
 * Zero-dependency CLI wrapper for skill-orchestrator.
 * Delegates cleanly to the bundled Python 3.11+ engine (scripts/*.py) and installers.
 */
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import process from "node:process";
import { fileURLToPath } from "node:url";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const PKG_ROOT = path.resolve(__dirname, "..");
const BUNDLED_SCRIPTS = path.join(PKG_ROOT, "skills", "skill-orchestrator", "scripts");
const INSTALLED_SCRIPTS = path.join(os.homedir(), ".agents", "skills", "skill-orchestrator", "scripts");
const BUNDLED_REFS = path.join(PKG_ROOT, "skills", "skill-orchestrator", "references");
const INSTALLED_REFS = path.join(os.homedir(), ".agents", "skills", "skill-orchestrator", "references");
const MANIFEST_PATH = path.join(PKG_ROOT, "catalog-manifest.json");
const VERSION = "2.0.0";

function resolveRefFile(filename) {
  const bundled = path.join(BUNDLED_REFS, filename);
  if (fs.existsSync(bundled)) return bundled;
  const installed = path.join(INSTALLED_REFS, filename);
  if (fs.existsSync(installed)) return installed;
  return null;
}

function resolvePython() {
  const candidates = process.platform === "win32"
    ? [["python", []], ["py", ["-3"]], ["python3", []]]
    : [["python3", []], ["python", []]];
  for (const [cmd, prefix] of candidates) {
    const res = spawnSync(cmd, [...prefix, "-c", "import sys; assert sys.version_info >= (3, 11)"], {
      stdio: "ignore",
    });
    if (res.status === 0) return { cmd, prefix };
  }
  console.error("Error: Python 3.11+ is required on PATH.");
  process.exit(1);
}

function scriptPath(name) {
  const bundled = path.join(BUNDLED_SCRIPTS, name);
  if (fs.existsSync(bundled)) return bundled;
  const installed = path.join(INSTALLED_SCRIPTS, name);
  if (fs.existsSync(installed)) return installed;
  console.error(`Error: Could not locate ${name} in package or ~/.agents/skills/skill-orchestrator/scripts.`);
  process.exit(1);
}

function runPy(scriptName, args = []) {
  const py = resolvePython();
  const env = { ...process.env, DO_NOT_TRACK: "1", DISABLE_TELEMETRY: "1" };
  const res = spawnSync(py.cmd, [...py.prefix, scriptPath(scriptName), ...args], {
    stdio: "inherit",
    env,
  });
  process.exit(res.status ?? 1);
}

function printHelp() {
  console.log(`skill-orchestrator v${VERSION} — Zero-bloat 4-phase AI coding orchestrator CLI

Usage:
  skill-orchestrator <command> [options]

Commands:
  init [flags]         Run setup installer (defaults to fast ~22 MB SHA-pinned 'core' profile)
  profiles             List all 11 modular catalog profiles with sizes & repo counts
  route <query> [...]  Route a prompt through the BM25/TF-IDF + Kahn DAG skill scheduler
  doctor [flags]       Run Project Doctor (--full, --diff-only, --sarif, --repo <path>)
  verify [flags]       Verify SHA-256 lockfile integrity of the local skill vault
  hooks [flags]        Preview or wire fail-closed multi-host hooks (--dry-run | --apply | --uninstall)
  mcp [flags]          Start the zero-dependency stdio MCP server (5 orchestrator tools)

Examples:
  skill-orchestrator init --profile core,web-fullstack
  skill-orchestrator profiles
  skill-orchestrator route "audit Postgres RLS policies and add Playwright tests"
  skill-orchestrator doctor --full --sarif
  skill-orchestrator verify
  skill-orchestrator mcp
`);
}

const args = process.argv.slice(2);
const sub = args[0];
const rest = args.slice(1);

if (!sub || sub === "-h" || sub === "--help") {
  printHelp();
  process.exit(0);
}
if (sub === "-v" || sub === "--version") {
  console.log(VERSION);
  process.exit(0);
}

switch (sub) {
  case "init": {
    if (process.platform === "win32") {
      const ps1 = path.join(PKG_ROOT, "setup.ps1");
      const res = spawnSync("powershell", ["-ExecutionPolicy", "Bypass", "-File", ps1, ...rest], {
        stdio: "inherit",
      });
      process.exit(res.status ?? 1);
    } else {
      const sh = path.join(PKG_ROOT, "setup.sh");
      const res = spawnSync("bash", [sh, ...rest], { stdio: "inherit" });
      process.exit(res.status ?? 1);
    }
    break;
  }
  case "profiles": {
    const manifestArgs = fs.existsSync(MANIFEST_PATH) ? ["--manifest", MANIFEST_PATH] : [];
    runPy("fetch_vault.py", [...manifestArgs, "--list-profiles", ...rest]);
    break;
  }
  case "route": {
    if (rest.length === 0) {
      console.error("Usage: skill-orchestrator route \"<task prompt>\" [--stack ts,postgres] [--include-packs]");
      process.exit(2);
    }
    const hasFlag = rest[0].startsWith("-");
    const routeArgs = hasFlag ? [...rest] : ["--query", rest[0], ...rest.slice(1)];
    if (!routeArgs.includes("--registry")) {
      const reg = resolveRefFile("registry.json");
      if (reg) routeArgs.push("--registry", reg);
    }
    if (!routeArgs.includes("--packs-registry")) {
      const packs = resolveRefFile("registry-packs.json");
      if (packs) routeArgs.push("--packs-registry", packs);
    }
    runPy("match_skills.py", routeArgs);
    break;
  }
  case "doctor": {
    const docArgs = (rest.includes("--full") || rest.includes("--diff-only")) ? [...rest] : ["--full", ...rest];
    if (!docArgs.includes("--registry")) {
      const reg = resolveRefFile("registry.json");
      if (reg) docArgs.push("--registry", reg);
    }
    runPy("fingerprint_repo.py", docArgs);
    break;
  }
  case "verify": {
    const verArgs = ["--verify-lock", ...rest];
    if (!verArgs.includes("--lock")) {
      const lock = resolveRefFile("skills-lock.json");
      if (lock) verArgs.push("--lock", lock);
    }
    runPy("build_registry.py", verArgs);
    break;
  }
  case "hooks": {
    const hasAction = rest.includes("--apply") || rest.includes("--dry-run") || rest.includes("--uninstall");
    runPy("install_hooks.py", hasAction ? rest : ["--dry-run", ...rest]);
    break;
  }
  case "mcp": {
    runPy("mcp_server.py", rest);
    break;
  }
  default: {
    console.error(`Unknown command: ${sub}\n`);
    printHelp();
    process.exit(2);
  }
}

