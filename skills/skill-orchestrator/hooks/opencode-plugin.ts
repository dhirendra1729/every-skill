/**
 * OpenCode plugin adapter for skill-orchestrator fail-closed policy_gate.py.
 * Copy to `.opencode/plugins/skill-orchestrator-gate.ts` to activate.
 */
import { spawnSync } from "node:child_process";
import os from "node:os";
import path from "node:path";

const POLICY_GATE = path.join(
  os.homedir(),
  ".agents",
  "skills",
  "skill-orchestrator",
  "scripts",
  "policy_gate.py"
);

export const SkillOrchestratorGate = async () => ({
  "tool.execute.before": async (input: { tool: string; args?: Record<string, unknown> }) => {
    const payload = JSON.stringify({
      hook_event_name: "PreToolUse",
      tool_name: input.tool,
      tool_input: input.args ?? {},
    });
    const res = spawnSync("python3", [POLICY_GATE, "--host", "claude"], {
      input: payload,
      encoding: "utf-8",
      timeout: 10_000,
    });
    let decision = "deny";
    let reason = "Blocked by skill-orchestrator policy gate (fail-closed).";
    try {
      const parsed = JSON.parse(res.stdout || "{}");
      decision = parsed?.hookSpecificOutput?.permissionDecision ?? "deny";
      reason = parsed?.hookSpecificOutput?.permissionDecisionReason ?? reason;
    } catch {
      // Malformed or empty stdout fails closed
      throw new Error(reason);
    }
    if (res.status !== 0 || decision === "deny") {
      throw new Error(`[DENY] ${reason}`);
    }
    if (decision === "ask") {
      throw new Error(`[CONFIRMATION REQUIRED] ${reason}`);
    }
  },
});

