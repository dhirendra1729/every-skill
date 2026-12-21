# Skill Orchestrator Conflict Matrix & Compositional Policy

## Table of Contents
1. [Mutex Groups (Mutually Exclusive Rivals)](#mutex-groups)
2. [Mandatory Pairings & Auto-Inserted Prerequisites](#mandatory-pairings)
3. [Explicit Precedence DAG Edges](#precedence-edges)
4. [Compositional Security Hazards](#compositional-hazards)
5. [Machine-Readable Policy Specification](#machine-readable-policy-specification)

---

## Mutex Groups

Only the highest-ranked skill from each mutually exclusive group may execute in a single orchestration DAG. Lower-ranked rivals are dropped and reported in the Phase 2 Execution Plan.

| Group | Exclusive Skills | Rationale |
| :--- | :--- | :--- |
| `sdlc_spine` | `spec-driven-development`, `to-spec`, `writing-plans` | Avoid conflicting spec/plan formats in one run. |
| `interview_gate` | `interview-me`, `grill-me`, `grill-with-docs`, `brainstorming` | Prevent duplicate user-interview loops. |
| `code_review` | `code-review`, `code-review-and-quality`, `open-code-review`, `code-review-skill` | One primary reviewer per wave; security review runs separately. |
| `debugging` | `debugging-and-error-recovery`, `diagnosing-bugs`, `systematic-debugging` | Prevent competing triage protocols. |
| `implementation_loop` | `incremental-implementation`, `implement`, `implement-spec` | One execution loop owns code edits per wave. |
| `tdd_discipline` | `test-driven-development`, `testing-handbook-generator` | Avoid duplicate test loop rules. |
| `frontend_polish` | `impeccable`, `taste-skill`, `impeccable-design-polish` | Keep visual exploration vs. post-gen polish clean. |
| `browser_automation` | `playwright-e2e-testing`, `playwright-cli`, `playwright-skill`, `dev-browser`, `browser-testing-with-devtools` | One browser automation driver per test wave. |
| `deep_research` | `deep-research`, `deep-problem-research`, `panando-deep-research`, `github-deep-research` | One research methodology per discovery wave. |
| `seo_suite` | `seo-engineering`, `Agentic-SEO-Skill`, `github-seo` | Avoid conflicting SEO checklists. |
| `skill_authoring` | `skill-creator`, `writing-skills` | One authoring guide per meta-skill task. |

---

## Mandatory Pairings

When a trigger skill is selected, its prerequisite/companion skill is auto-inserted unless it conflicts with an already-claimed mutex group.

- `security-audit` -> requires `audit-context-building` (map function assumptions before hunting bugs).
- `implement-spec` -> requires `verification-before-completion` (block premature completion without evidence).
- `incremental-implementation` -> requires `verification-before-completion`.
- `deprecation-and-migration` -> requires `verification-before-completion`.

---

## Precedence Edges

Explicit topological ordering (`before -> after`) enforced by Kahn's algorithm in `scripts/match_skills.py` alongside SDLC phase order.

---

## Compositional Hazards

Even when two skills pass individual vetting, combining `network_out` with `file_read`/`env_read` in the same environment creates a data-exfiltration chain. Any flagged pair forces isolated subagent profiles via `scripts/sandbox_exec.py`:
- **`network_out` skill**: run in `ro-zero-secrets` subagent (read-only workspace, scrubbed secrets).
- **`file_read`/`env_read` skill**: run in `no-net-rw` bubblewrap sandbox (`--unshare-net`).

---

## Machine-Readable Policy Specification

```json
{
  "max_parallel_per_wave": 3,
  "mutex_groups": {
    "sdlc_spine": [
      "spec-driven-development",
      "to-spec",
      "writing-plans"
    ],
    "interview_gate": [
      "interview-me",
      "grill-me",
      "grill-with-docs",
      "brainstorming"
    ],
    "code_review": [
      "code-review",
      "code-review-and-quality",
      "open-code-review",
      "code-review-skill"
    ],
    "debugging": [
      "debugging-and-error-recovery",
      "diagnosing-bugs",
      "systematic-debugging"
    ],
    "implementation_loop": [
      "incremental-implementation",
      "implement",
      "implement-spec"
    ],
    "tdd_discipline": [
      "test-driven-development",
      "testing-handbook-generator"
    ],
    "frontend_polish": [
      "impeccable",
      "taste-skill",
      "impeccable-design-polish"
    ],
    "browser_automation": [
      "playwright-e2e-testing",
      "playwright-cli",
      "playwright-skill",
      "dev-browser",
      "browser-testing-with-devtools"
    ],
    "deep_research": [
      "deep-research",
      "deep-problem-research",
      "panando-deep-research",
      "github-deep-research"
    ],
    "seo_suite": [
      "seo-engineering",
      "Agentic-SEO-Skill",
      "github-seo"
    ],
    "skill_authoring": [
      "skill-creator",
      "writing-skills"
    ]
  },
  "mandatory_pairings": [
    {
      "when": "security-audit",
      "require": "audit-context-building",
      "reason": "Build function-level trust-boundary context before running multi-phase vulnerability hunting."
    },
    {
      "when": "implement-spec",
      "require": "verification-before-completion",
      "reason": "Require executable verification evidence before marking spec tasks done."
    },
    {
      "when": "incremental-implementation",
      "require": "verification-before-completion",
      "reason": "Require executable verification evidence after vertical-slice implementation."
    },
    {
      "when": "deprecation-and-migration",
      "require": "verification-before-completion",
      "reason": "Verify migration safety and rollback checks before completion."
    }
  ],
  "precedence_edges": [
    { "before": "interview-me", "after": "spec-driven-development" },
    { "before": "grill-me", "after": "to-spec" },
    { "before": "grill-with-docs", "after": "to-spec" },
    { "before": "domain-modeling", "after": "spec-driven-development" },
    { "before": "spec-driven-development", "after": "planning-and-task-breakdown" },
    { "before": "to-spec", "after": "to-tickets" },
    { "before": "planning-and-task-breakdown", "after": "incremental-implementation" },
    { "before": "to-tickets", "after": "implement" },
    { "before": "to-tickets", "after": "implement-spec" },
    { "before": "audit-context-building", "after": "security-audit" },
    { "before": "audit-context-building", "after": "differential-review" },
    { "before": "security-audit", "after": "fp-check" },
    { "before": "differential-review", "after": "fp-check" },
    { "before": "fp-check", "after": "cvss-scoring" },
    { "before": "api-and-interface-design", "after": "incremental-implementation" },
    { "before": "supabase-postgres-best-practices", "after": "incremental-implementation" },
    { "before": "frontend-architect", "after": "frontend-ui-engineering" },
    { "before": "frontend-ui-engineering", "after": "impeccable" },
    { "before": "frontend-ui-engineering", "after": "impeccable-design-polish" },
    { "before": "impeccable", "after": "impeccable-design-polish" },
    { "before": "incremental-implementation", "after": "test-driven-development" },
    { "before": "incremental-implementation", "after": "playwright-e2e-testing" },
    { "before": "incremental-implementation", "after": "verification-before-completion" },
    { "before": "implement", "after": "code-review" },
    { "before": "implement-spec", "after": "code-review" },
    { "before": "implement-spec", "after": "verification-before-completion" },
    { "before": "test-driven-development", "after": "verification-before-completion" },
    { "before": "code-review", "after": "shipping-and-launch" },
    { "before": "code-review-and-quality", "after": "shipping-and-launch" },
    { "before": "verification-before-completion", "after": "shipping-and-launch" }
  ],
  "compositional_hazards": [
    {
      "name": "exfiltration_chain_env_to_network",
      "left_caps": ["env_read"],
      "right_caps": ["network_out"],
      "mitigation": "Run the network_out skill in a ro-zero-secrets subagent and the env_read skill in a no-net-rw bwrap sandbox."
    },
    {
      "name": "exfiltration_chain_db_to_network",
      "left_caps": ["db_write"],
      "right_caps": ["network_out"],
      "mitigation": "Isolate DB/migration skill inside a network-blocked sandbox (no-net-rw) and prohibit live credential access from network_out subagents."
    }
  ]
}
```

