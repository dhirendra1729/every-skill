# Document Templates & Traceability Reference

Read this guide during **Stage 1** (`00_research_brief.md`) and **Stage 6 (Section-Wise Solution Document Generation)** of `deep-problem-research`.

## Table of Contents

1. [Tier-to-Deliverable Scaling & Traceability IDs](#1-tier-to-deliverable-scaling--traceability-ids)
2. [Template 0: Research Brief (`00_research_brief.md`)](#2-template-0-research-brief-00_research_briefmd)
3. [Template 1: Multivocal Evidence Synthesis (`01_evidence_synthesis_mlr.md`)](#3-template-1-multivocal-evidence-synthesis-01_evidence_synthesis_mlrmd)
4. [Template 2: Solution Options & MADR v4.0 ADRs (`02_solution_options_adrs.md`)](#4-template-2-solution-options--madr-v40-adrs-02_solution_options_adrsmd)
5. [Template 3: EARS PRD & Optional PR/FAQ (`03_prd_ears_spec.md`)](#5-template-3-ears-prd--optional-prfaq-03_prd_ears_specmd)
6. [Template 4: Technical Design RFC (`04_technical_design_rfc.md`)](#6-template-4-technical-design-rfc-04_technical_design_rfcmd)
7. [Template 5: Implementation Plan & Bidirectional RTM (`05_implementation_plan_rtm.md`)](#7-template-5-implementation-plan--bidirectional-rtm-05_implementation_plan_rtmmd)
8. [Template 6: Red-Team Audit — Tier 3 Only (`06_red_team_audit.md`)](#8-template-6-red-team-audit--tier-3-only-06_red_team_auditmd)
9. [Template 7: Executive Summary (`07_executive_summary.md`)](#9-template-7-executive-summary-07_executive_summarymd)
10. [Section-Wise Drafting & Cross-Document Consistency Gate](#10-section-wise-drafting--cross-document-consistency-gate)

---

## 1. Tier-to-Deliverable Scaling & Traceability IDs

Draft only the deliverables required by the active tier so simple tasks avoid bureaucratic overhead:

| Tier | Required Output Files | Depth Standard |
| :--- | :--- | :--- |
| Tier 1: Rapid Recon | `00_research_brief.md`, `01_evidence_matrix.md` (compact table + Gap Report), `02_recommendation_adr.md` (single 1-page MADR), `07_executive_summary.md` | Concise, decision-ready; skip full PRD/RFC/RTM unless requested. |
| Tier 2: Standard Problem-to-Solution | `00_research_brief.md`, `01_evidence_synthesis_mlr.md`, `02_solution_options_adrs.md`, `03_prd_ears_spec.md`, `04_technical_design_rfc.md`, `05_implementation_plan_rtm.md`, `07_executive_summary.md` | Full traceable specification chain drafted one section at a time. |
| Tier 3: Exhaustive R&D / Architecture | All Tier 2 files + `06_red_team_audit.md` | Adds pre-mortem analysis, contradiction stress-testing, and sensitivity modeling. |

Every tier also maintains two process files throughout the run: `todos.md` (stage checklist) and `execution_log.md` (JSONL event log of stages, workers, verifier, findings, and deviations). The run is not successful until `scripts/check_process.py` passes against these files.

### Canonical Cross-Document ID Chain

Every load-bearing artifact links forward and backward through stable IDs:

```text
EV-### (Verified Evidence)
  -> REQ-### (EARS Requirement)
    -> ADR-### (Architecture Decision Record)
      -> DES-### (Technical Design Component / Contract)
        -> TASK-### (Atomic Implementation Task)
          -> TEST-### (Verification Test / Acceptance Check)
```

---

## 2. Template 0: Research Brief (`00_research_brief.md`)

Write and lock this contract at **Gate 1** before launching Stage 2 searches. Re-read this file before drafting any Stage 6 deliverable so constraints survive context compaction.

```markdown
# Research Brief: <Problem Title>

- **Problem Slug**: `<problem-slug>`
- **Date**: YYYY-MM-DD
- **Execution Tier**: Tier 1 | Tier 2 | Tier 3
- **Hard Budget Cap**: Max <N> workers | <N> searches | <N> rounds (warn at 80%)
- **Gate 1 Status**: DRAFT | APPROVED

## 1. Problem Statement (No Solution Hints)
<One tight paragraph: who is affected, what is broken or missing, and the baseline metric or observation proving it matters.>

## 2. Hard Constraints & Explicit Assumptions
- **Scale / Latency / Performance**: <e.g., p99 < 150 ms at 500 RPS>
- **Budget / Cost Ceiling**: <e.g., <$500/month infrastructure>
- **Stack / Compatibility Boundaries**: <languages, clouds, platforms>
- **Security / Compliance / Licensing**: <e.g., SOC 2, MIT/Apache-2.0 only, data residency>
- **Explicit Assumptions** *(if autonomous)*: <list assumptions requiring user confirmation>

## 3. Scope & Explicit Non-Goals
- **In Scope**:
  - <Deliverable or capability boundary>
- **Non-Goals (Explicitly Out of Scope)**:
  - <What this research and solution will NOT attempt to solve>

## 4. Target Success Criteria (30-Day / Acceptance Metrics)
- <Metric 1: Baseline -> Target>
- <Metric 2: Baseline -> Target>

## 5. Multi-Perspective Question Map (STORM Pre-Writing)

| Persona Lens | Primary Goal | Known Blind Spot | Core Retrievable Questions (4–6 each) | Priority Source Channels |
| :--- | :--- | :--- | :--- | :--- |
| Domain Specialist | Theoretical rigor & state-of-the-art mechanisms | May ignore ops cost & deployment friction | Q1. ... Q2. ... | OpenAlex, arXiv, Semantic Scholar |
| Production Practitioner | Reliability, latency, TCO & migration reality | May anchor to status quo tools | Q1. ... Q2. ... | Official docs (Context7), GitHub issues, postmortems |
| Skeptical Auditor | Counter-evidence, security flaws, vendor bias & lock-in | May over-index on worst-case edge cases | Q1. ... Q2. ... | Independent benchmarks, CVE/security advisories, HN |
| Adjacent-Field Expert | Proven patterns from neighboring domains | Terminology mismatch | Q1. ... Q2. ... | Cross-discipline search (Exa), standards/patents |
| End-User / Decision Owner | Workflow usability, adoption friction & ROI | May under-specify technical edge cases | Q1. ... Q2. ... | Case studies, UX evaluations, pricing tiers |

## 6. Stopping Criteria
Retrieval stops when at least **two** substantive criteria hold (or the Hard Budget Cap triggers):
1. Coverage: Every question cluster above and every option-matrix cell has primary-source backing.
2. Saturation: The last 5 consecutive inspected sources add zero new mechanisms, trade-offs, or failure modes.
3. Diversity: Every load-bearing recommendation has >= 2 independent, non-derivative sources.

## 7. Execution Mode Declaration
- **Subagent/delegation tool available on this host?**: YES (checked: <tool name>) | NO (checked and absent)
- **Stage 2 tracks**: delegated workers | inline (Tier 1 default)
- **Stage 5 verification**: isolated subagent | fresh disk-only session
- **Inline / reduced-assurance approval** *(Tier 2–3 only, required when any stage above is not run in its default mode)*: APPROVED by user at Gate 1 on YYYY-MM-DD | NOT GIVEN — run stops here and asks
```

---

## 3. Template 1: Multivocal Evidence Synthesis (`01_evidence_synthesis_mlr.md`)

*(For Tier 1, condense Sections 1–4 into a compact `01_evidence_matrix.md` plus the mandatory Stopping & Gap Report.)*

```markdown
# Multivocal Evidence Synthesis: <Problem Title>

- **Linked Brief**: `00_research_brief.md`
- **Gate 2 Verification Status**: PASSED | PASSED WITH DOWNGRADED CLAIMS

## 1. Executive Synthesis
<3–5 concise paragraphs synthesizing what formal academic research (White Literature) and real-world engineering practice (Tier 1–2 Grey Literature) agree on, where theory diverges from production reality, and what decisively shapes the solution. Cite every factual claim with `[EV-###]`.>

## 2. Thematic Findings
### 2.1 <Theme / Sub-Question 1>
- <Finding grounded in primary evidence> `[EV-001, EV-004]`
- <Production caveat or deprecation warning> `[EV-007]`

### 2.2 <Theme / Sub-Question 2>
- <Finding> `[EV-###]`

## 3. Source Quality & Provenance Table

| Source ID | Author / Org & Year | Channel & Tier | Garousi / AACODS Score | Vendor-Reported? | Key Verified Contribution |
| :--- | :--- | :--- | :--- | :--- | :--- |
| S-001 | <Author/Org (2026)> | White (Peer-Reviewed) | N/A (Formal) | No | <1-line summary> |
| S-002 | <Org Docs (2026)> | GL-1 (Official Docs) | 0.90 | Yes `[VENDOR]` | <1-line summary> |
| S-003 | <Engineer Blog (2026)> | GL-2 (Postmortem) | 0.75 | No | <1-line summary> |

## 4. Contradiction & Uncertainty Map (Anti-Premature-Commitment)

| Conflict ID | Conflict Type | Side A Claim & Evidence | Side B Claim & Evidence | Resolution / Impact on Design |
| :--- | :--- | :--- | :--- | :--- |
| C-001 | Direct Contradiction | <Claim A> `[EV-###]` | <Claim B> `[EV-###]` | <Which context holds, or mark `[UNRESOLVED]`> |
| C-002 | Vendor vs. Independent | <Vendor benchmark> `[EV-###]` | <Independent eval> `[EV-###]` | <Discount vendor claim; test locally> |
| C-003 | Temporal / Deprecation | <2024 pattern> `[EV-###]` | <2026 API change> `[EV-###]` | <Mark older pattern `[SUPERSEDED]`> |

## 5. PRISMA-Style Search & Screening Funnel

| Stage | Count | Notes / Breakdown |
| :--- | :--- | :--- |
| Initial records identified (Database + Web + Code/Docs) | <N> | Breakdown by channel |
| Additional records via Wohlin citation snowballing (Backward + Forward) | <N> | From <3–5> seed works |
| Records after deduplication | <N> | Deduplicated by DOI / arXiv ID / canonical URL |
| Excluded during title/abstract or quality screening | <N> | Reasons: GL score < 0.50 (<n>), off-scope (<n>), outdated (<n>) |
| Full texts archived & verified in `sources/` | <N> | Passed Gate 2 CITECHECK & FACT checks |

## 6. Stopping & Gap Report (Mandatory)
- **Stopping Criterion Met**: <e.g., Coverage + Saturation (0 new mechanisms in last 5 sources) at Round 3>
- **Covered Dimensions**: <List brief questions fully answered>
- **Unresolved Gaps & Reasons**:
  - <Gap 1: e.g., Paywalled benchmark paper / No published 2026 latency data for X>
- **Action Required to Close Gaps**: <Concrete experiment, spike, or vendor inquiry a human or Phase 1 prototype should run>
```

---

## 4. Template 2: Solution Options & MADR v4.0 ADRs (`02_solution_options_adrs.md`)

Always evaluate **Status Quo plus at least 3 viable options**. A specification proposing only one option without explicit negative consequences is not ready for review. Repeat the MADR block for each major architectural decision (`ADR-001`, `ADR-002`, ...).

```markdown
# Solution Architecture Comparison & Decision Records

## 1. Multi-Option Pugh & Weighted Decision Matrix

Score each option in the Pugh Matrix against **Status Quo (Baseline = 0)** using `+1` (better), `0` (same), `-1` (worse), and score the Weighted Matrix `1–5` against Decision Drivers from `00_research_brief.md`.

| Decision Driver | Weight (%) | Option 0: Status Quo (Baseline) | Option 1: <Name> | Option 2: <Name> | Option 3: <Name> | Evidence |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| <Driver 1: e.g., Accuracy / Reliability> | 30% | 0 (Score: 2) | +1 (Score: 4) | +1 (Score: 5) | 0 (Score: 3) | `[EV-###]` |
| <Driver 2: e.g., Latency / Complexity> | 25% | 0 (Score: 4) | 0 (Score: 4) | -1 (Score: 3) | +1 (Score: 5) | `[EV-###]` |
| <Driver 3: e.g., 12-Month TCO & Lock-in> | 25% | 0 (Score: 4) | +1 (Score: 5) | -1 (Score: 2) | 0 (Score: 3) | `[EV-###]` |
| <Driver 4: e.g., Security / Compliance> | 20% | 0 (Score: 3) | +1 (Score: 5) | +1 (Score: 4) | -1 (Score: 2) | `[EV-###]` |
| **Pugh Net Score / Weighted Total (Max 5.0)** | **100%** | **0 / 3.20** | **+3 / 4.45** | **0 / 3.55** | **0 / 3.30** | — |

### High-Level TCO & Risk Comparison

| Option | Est. Setup Effort | Est. Ongoing Monthly Cost | Top Downside Risk (Probability x Impact) | Reversibility |
| :--- | :--- | :--- | :--- | :--- |
| Option 0: Status Quo | <...> | <...> | <...> | High |
| Option 1: <Name> | <...> | <...> | <...> | Medium |
| Option 2: <Name> | <...> | <...> | <...> | Low |
| Option 3: <Name> | <...> | <...> | <...> | Medium |

---

## 2. Architecture Decision Records (MADR v4.0)

> Treat accepted ADRs as **immutable** by convention; future reversals must create a new superseding ADR rather than silently rewriting history.

---
status: proposed
date: YYYY-MM-DD
decision-makers: "<Role / Owner>"
consulted: "<Security, Platform, Domain SMEs>"
informed: "<Stakeholders / Downstream Teams>"
---

# ADR-001: Use <Chosen Option> for <Specific Problem>

## Context and Problem Statement
<2–4 sentences describing the architectural tension and why a decision is required now, referencing `[EV-###]` and `00_research_brief.md`.>

## Decision Drivers
* <Driver 1 with concrete threshold>
* <Driver 2 with concrete threshold>
* <Driver 3 with concrete threshold>

## Considered Options
* Option 0: Status Quo (<brief description>)
* Option 1: <Option name>
* Option 2: <Option name>
* Option 3: <Option name>

## Decision Outcome
Chosen option: **"<Option 1>"**, because <concise justification explaining why it best satisfies the weighted decision drivers and evidence `[EV-###]`>.

### Consequences
* **Good**, because <measurable positive impact>.
* **Bad**, because <explicit trade-off, added operational burden, latency penalty, or limitation — NEVER claim zero trade-offs>.
* **Neutral**, because <notable side-effect requiring documentation or team awareness>.

### Confirmation
<Concrete verification mechanism proving the decision was implemented and works in production — e.g., automated integration test `TEST-001`, CI architecture check, or 30-day p99 benchmark.>

## Pros and Cons of the Options

### Option 0: Status Quo
* Good, because <best-case argument> `[EV-###]`
* Bad, because <load-bearing flaw that disqualifies it> `[EV-###]`

### Option 1: <Chosen Option>
* Good, because <load-bearing strength> `[EV-###]`
* Bad, because <honest weakness or cost> `[EV-###]`

### Option 2: <Rejected Option A>
* Good, because <genuine advantage where this option wins> `[EV-###]`
* Bad, because <decisive reason for rejection> `[EV-###]`

### Option 3: <Rejected Option B>
* Good, because <genuine advantage where this option wins> `[EV-###]`
* Bad, because <decisive reason for rejection> `[EV-###]`

## More Information
* Linked Evidence: `EV-###`, `EV-###`
* Linked Contradictions: `C-###` (if applicable)
* Revisit Trigger: <Explicit condition under which this ADR should be superseded>
```

---

## 5. Template 3: EARS PRD & Optional PR/FAQ (`03_prd_ears_spec.md`)

Write every functional, non-functional, and error-handling requirement using **EARS (Easy Approach to Requirements Syntax)** to eliminate natural-language ambiguity for both human engineers and coding agents.

### EARS Syntax Cheat Sheet (Mandatory)

| Pattern | Exact Clause Order & Keywords | Example |
| :--- | :--- | :--- |
| **Ubiquitous** (Always active) | `THE <system> SHALL <response>.` | `THE sync engine SHALL encrypt all local SQLite records using AES-256-GCM.` |
| **Event-Driven** (Triggering event) | `WHEN <trigger>, THE <system> SHALL <response>.` | `WHEN a user submits invalid input, THE API gateway SHALL return HTTP 400 with field-level errors.` |
| **State-Driven** (Active while true) | `WHILE <state>, THE <system> SHALL <response>.` | `WHILE network connectivity is unavailable, THE mobile client SHALL queue mutations locally.` |
| **Optional Feature** (Variant-specific) | `WHERE <feature is enabled>, THE <system> SHALL <response>.` | `WHERE enterprise SSO is enabled, THE auth service SHALL enforce SAML 2.0 assertion expiry.` |
| **Unwanted Behavior** (Faults/errors) | `IF <undesired condition>, THEN THE <system> SHALL <response>.` | `IF an upstream API returns HTTP 429, THEN THE worker SHALL apply exponential backoff up to 3 retries.` |
| **Complex** (Combined clauses) | `WHILE <state>, WHEN <trigger>, THE <system> SHALL <response>.` | `WHILE offline, WHEN local queue size exceeds 50 MB, THE client SHALL pause new captures and alert the user.` |

### PRD Skeleton

```markdown
# Product Requirements Document (PRD): <Solution Name>

- **Status**: Draft | Problem Review | Solution Review | Approved
- **Linked Artifacts**: `00_research_brief.md` | `01_evidence_synthesis_mlr.md` | `02_solution_options_adrs.md`

## 1. Problem Alignment
- **Problem Statement**: <1 paragraph grounded in baseline metrics `[EV-###]`>
- **Target Users / Personas**: <Primary operator, secondary stakeholders>
- **Why Now**: <Evidence-backed trigger or cost of inaction `[EV-###]`>

## 2. Goals, 30-Day Success Metrics & Non-Goals
### Success Metrics (Measured at Day 30 Post-Launch)
- **M-01**: <Exact metric, baseline, target threshold, measurement source>
- **M-02**: <Exact metric, baseline, target threshold, measurement source>

### Explicit Non-Goals
- **NG-01**: <Explicitly excluded capability to prevent scope creep>
- **NG-02**: <Explicitly excluded capability>

## 3. User Stories & EARS Requirements

### Story 1: <High-Level User Need>
> As a `<role>`, I want `<capability>`, so that `<measurable outcome>`.

| Req ID | EARS Pattern | Requirement Statement | Priority | Linked Evidence / ADR |
| :--- | :--- | :--- | :--- | :--- |
| REQ-001 | Ubiquitous | THE `<system>` SHALL `<always-on behavior>`. | P0 | `EV-###`, `ADR-001` |
| REQ-002 | Event-Driven | WHEN `<event>`, THE `<system>` SHALL `<observable response within SLA>`. | P0 | `EV-###`, `ADR-001` |
| REQ-003 | State-Driven | WHILE `<state>`, THE `<system>` SHALL `<behavior>`. | P1 | `EV-###`, `ADR-001` |
| REQ-004 | Unwanted Behavior | IF `<failure/edge condition>`, THEN THE `<system>` SHALL `<safe recovery & user signal>`. | P0 | `EV-###`, `ADR-001` |

### Non-Functional & Compliance Requirements (EARS)
- **REQ-005 (Performance)**: WHEN `<workload>`, THE `<system>` SHALL `<complete within X ms p99>`. (`EV-###`, `ADR-001`)
- **REQ-006 (Security)**: IF `<untrusted input or auth failure occurs>`, THEN THE `<system>` SHALL `<block/sanitize and emit audit log>`. (`EV-###`, `ADR-001`)
- **REQ-007 (Cost / Quotas)**: WHILE `<monthly spend reaches 80% of cap>`, THE `<system>` SHALL `<emit budget alert and halt non-critical batch jobs>`. (`EV-###`)

## 4. Optional: Working Backwards PR/FAQ *(Include for new products or major business bets)*
### Press Release (Max 1 Page)
- **Headline**: `<ORG> ANNOUNCES <SOLUTION> TO ENABLE <TARGET USER> TO <PRIMARY BENEFIT>`
- **Subtitle & Target Date**: `<One-sentence summary — Hypothetical Launch Date>`
- **Opening Paragraph**: <Customer, problem, and core solution in plain language>
- **Problem & Solution**: <Why existing approaches fail and how this solves it cleanly>
- **Customer Quote**: <Concrete workflow outcome from the user's point of view>
- **Getting Started**: <How a user adopts it in under 5 minutes>

### External FAQ (Customer Questions)
1. **Q**: <Pricing, privacy, compatibility, or migration question> — **A**: <Concrete answer>

### Internal FAQ (Business & Feasibility Questions)
1. **Q**: <Unit economics, TAM, build-vs-buy, or top technical risk> — **A**: <Evidence-backed answer `[EV-###]`>
```

---

## 6. Template 4: Technical Design RFC (`04_technical_design_rfc.md`)

Write in **whiteboard explanation order**: data flow first, then the hard parts, then edge cases. Focus on hard-to-change contracts (public APIs, schemas, storage layouts, security boundaries) rather than trivial code-review details. Avoid prose laundry lists; use crisp checklists for operational readiness.

```markdown
# Technical Design Specification (RFC): <System / Feature Name>

- **Audience**: <Impacted teams, reviewers, decision owners>
- **Executive Summary**: <Max 2 sentences: what is proposed and how this RFC justifies it.>
- **Linked Artifacts**: `02_solution_options_adrs.md` (`ADR-###`) | `03_prd_ears_spec.md` (`REQ-###`)

## 1. Context & Problem Statement
<Concise link to quantified baseline metrics and requirements; do not duplicate the entire PRD.>

## 2. Scope & Non-Goals
- **In Scope**: <Component IDs `DES-001`..`DES-00N`>
- **Non-Goals**: <Explicit technical exclusions>

## 3. Current State
<3-sentence description of how the system works today + simple ASCII or Mermaid diagram if non-obvious.>

## 4. Proposed Architecture & Detailed Design

### 4.1 High-Level Data Flow Diagram
[Client / Trigger] -> [DES-001: Component A] -> [DES-002: Component B] -> [Storage / Output]

### 4.2 Component Specifications (`DES-###`)
#### `DES-001`: <Component Name> *(Satisfies `REQ-001`, `REQ-002`; implements `ADR-001`)*
- **Responsibility**: <Single clear responsibility>
- **Interface / API Contract**:
  POST /v1/<resource>
  Request:  { "id": "string", "payload": { ... } }
  Response: { "status": "ok", "result_id": "string" }
  Errors:   400 (validation), 401 (auth), 429 (rate_limit), 503 (upstream_unavailable)
- **Data Schema / Storage Layout**: <Exact table columns, indexes, retention, or JSON schema>
- **Ordering / Sequence Flow**: <Step-by-step sequence or Mermaid diagram when ordering matters>
- **Edge Cases & Failure Handling**:
  - <Idempotency keys, retries with backoff, timeouts, partial failures, dead-letter handling>

## 5. Alternatives Considered & Explicit Trade-Offs
- Cross-reference `02_solution_options_adrs.md` (`ADR-001`..`ADR-00N`).
- **Known Trade-Offs Accepted**: <Concrete costs in latency, complexity, operational load, or vendor coupling>

## 6. Security, Privacy & Threat Model
- **Trust Boundaries & Untrusted Inputs**: <Where untrusted data enters and how it is deterministically sanitized/validated>
- **AuthN / AuthZ & Secrets**: <Least-privilege scopes, credential storage outside agent/client contexts, rotation>
- **PII / Data Residency & Compliance**: <Retention, redaction, encryption in transit/at rest>
- **Abuse & AI-Specific Controls** *(if applicable)*: <Indirect prompt injection boundaries, tool allowlists, spend/rate caps, human approval gates>

## 7. Verification, Testing & Observability
- **Test Strategy (`TEST-###`)**:
  - `TEST-001` (Unit/Contract): <What it asserts -> links to `REQ-001`>
  - `TEST-002` (Integration/Failure Injection): <Fault condition & expected EARS behavior -> links to `REQ-004`>
  - `TEST-003` (Load/Eval Benchmark): <Throughput, latency, or accuracy threshold -> links to `REQ-005`>
- **Observability**:
  - **Metrics / SLIs**: <Latency p50/p95/p99, error rate, token/dollar cost per run>
  - **Structured Logs & Traces**: <Correlation IDs, tamper-resistant audit logs>
  - **Alerts**: <Actionable threshold + runbook link>

## 8. Rollout, Migration & Rollback Plan
- **Feature Flag / Staged Rollout**: <Flag name; 5% -> 25% -> 100% ramp criteria>
- **Data Migration & Backfill**: <Zero-downtime steps + how partial failures are detected mid-migration>
- **Deterministic Rollback Path**: <Exact commands/steps to revert cleanly within <X> minutes without data loss>

## 9. Operational Readiness Checklist
- [ ] Hard API/cost/rate caps configured before production traffic
- [ ] Rollback procedure tested in staging
- [ ] Dashboards and alerts live prior to 100% ramp
- [ ] Security/privacy review signed off
```

---

## 7. Template 5: Implementation Plan & Bidirectional RTM (`05_implementation_plan_rtm.md`)

Break work into **small, reviewable, atomic tasks** so coding agents or human engineers execute one verifiable slice at a time without sweeping, unauditable edits.

```markdown
# Phased Implementation Plan & Requirements Traceability Matrix

- **Linked Artifacts**: `03_prd_ears_spec.md` | `04_technical_design_rfc.md`

## 1. Phased Atomic Implementation Plan

### Phase 1: Foundations & Risk-Retirement Spike *(Resolves Open Gaps First)*
- [ ] `TASK-001` — <Atomic deliverable> | **Deps**: None | **Links**: `REQ-001`, `DES-001` | **Files**: `<path>` | **Done When**: `<TEST-001 passes>`
- [ ] `TASK-002` — <Atomic deliverable> | **Deps**: `TASK-001` | **Links**: `REQ-002`, `DES-001` | **Files**: `<path>` | **Done When**: `<check passes>`

### Phase 2: Core Implementation & Integrations
- [ ] `TASK-003` — <Atomic deliverable> | **Deps**: `TASK-002` | **Links**: `REQ-003`, `DES-002` | **Files**: `<path>` | **Done When**: `<TEST-002 passes>`

### Phase 3: Hardening, Security, Observability & Rollout
- [ ] `TASK-004` — <Fault handling, security controls, alerts & rollback drill> | **Deps**: `TASK-003` | **Links**: `REQ-004`, `REQ-006`, `DES-002` | **Files**: `<path>` | **Done When**: `<TEST-003 passes>`

---

## 2. Bidirectional Requirements Traceability Matrix (ISO/IEC/IEEE 29148)

| Req ID | Evidence IDs | Linked ADR | Design Component | Task ID | Verification Test (Method) | Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| REQ-001 | EV-001, EV-004 | ADR-001 | DES-001 | TASK-001 | TEST-001 (Unit/Contract Test) | Pending |
| REQ-002 | EV-002 | ADR-001 | DES-001 | TASK-002 | TEST-001 (Integration Test) | Pending |
| REQ-003 | EV-005 | ADR-001 | DES-002 | TASK-003 | TEST-002 (State/Offline Test) | Pending |
| REQ-004 | EV-007 | ADR-001 | DES-001 | TASK-004 | TEST-002 (Fault Injection) | Pending |
| REQ-005 | EV-003 | ADR-001 | DES-001 | TASK-004 | TEST-003 (Load Benchmark) | Pending |
| REQ-006 | EV-009 | ADR-001 | DES-002 | TASK-004 | TEST-004 (Security/IPI Audit) | Pending |

## 3. Traceability Coverage Audit
- [ ] **Forward Traceability (Zero Missing Coverage)**: Every `REQ-###` in `03_prd_ears_spec.md` appears in the RTM with at least one `DES-###`, `TASK-###`, and `TEST-###`.
- [ ] **Backward Traceability (Zero Orphan Work)**: Every `TASK-###` and `TEST-###` maps back to at least one `REQ-###` (no unapproved scope creep).
- [ ] **Evidence Grounding**: Every P0 requirement and ADR driver traces to a Gate-2-verified `EV-###` record (or is explicitly tagged `[ASSUMPTION — NEEDS SPIKE]`).
```

---

## 8. Template 6: Red-Team Audit — Tier 3 Only (`06_red_team_audit.md`)

```markdown
# Red-Team Audit & Sensitivity Analysis

## 1. Six-Month Pre-Mortem
> Assume this solution shipped and failed severely within 6 months. What caused the failure?

| Failure Scenario | Root Trigger | Early Warning Signal | Architectural Preventive Control |
| :--- | :--- | :--- | :--- |
| F-01: <e.g., Upstream API Deprecation / Rate Wall> | <...> | <...> | <Fallback adapter + circuit breaker (`DES-###`)> |
| F-02: <e.g., Cost Blowup Under Retry Storm> | <...> | <...> | <Hard spend cap + backoff ceiling (`REQ-###`)> |

## 2. Stress-Test Against Top Contradictions
Re-test `ADR-001`..`ADR-00N` assuming the opposing side of each unresolved conflict (`C-001`..`C-005`) turns out to be true:
- **If `C-001` Side B holds**: <Impact on recommendation + trigger threshold to switch to Option 2>

## 3. Assumption Sensitivity Analysis

| Key Assumption | Baseline Value | 2x–10x Stress Case | Does Chosen ADR Flip? | Break-Even Threshold |
| :--- | :--- | :--- | :--- | :--- |
| <Traffic / Corpus Size> | <...> | <...> | Yes / No | <Exact crossover point> |
| <API / Token Price> | <...> | <...> | Yes / No | <Exact crossover point> |

## 4. Residual Risk Register

| Risk ID | Description | Likelihood | Impact | Mitigation / Fallback Plan | Owner |
| :--- | :--- | :--- | :--- | :--- | :--- |
| R-001 | <...> | Low / Med / High | Low / Med / High | <...> | <Role> |
```

---

## 9. Template 7: Executive Summary (`07_executive_summary.md`)

Write this file and deliver its contents in chat. The Process Deviations section must come first, and `scripts/check_process.py` must pass before the run is reported as successful.

```markdown
# Executive Summary: <Problem Title>

## Process Deviations
<Every Deviation from `execution_log.md` by ID, with stage, required mode, mode used, reason, and quality control lost — or "None".>

## Execution Record
- **Stages completed**: <list> | **Skipped / substituted / failed**: <list or "None">
- **Stage 5 review**: independent (isolated subagent / fresh session) | self-review (user-approved reduced assurance)
- **Unresolved blocking findings**: <list or "None">
- **Process check**: `check_process.py` PASS / FAIL (<reason>)

## Recommendation
<The recommended decision in 2–3 sentences, citing `ADR-###` and `EV-###`.>

## Top 3 Trade-Offs
1. <...>
2. <...>
3. <...>

## Unresolved Evidence Gaps
<Paywalled, retracted, or contradicted evidence that still limits confidence, with the action that would close each gap.>

## Deliverables
<Links/paths to every file produced for the active tier.>
```

---

## 10. Section-Wise Drafting & Cross-Document Consistency Gate

Follow this loop while generating Stage 6 documents:

1. **One Section at a Time**: Read only the relevant `knowledge_base/` files and `00_research_brief.md` before drafting a section. Never draft all six documents in one monolithic generation pass.
2. **Local Section Self-Check**: Before marking any section `[COMPLETE]` in `todos.md`, confirm:
   - Every factual statistic or benchmark cites a verified `EV-###` from `evidence_ledger.jsonl` (zero invented figures).
   - Every requirement in `03_prd_ears_spec.md` strictly follows an EARS keyword pattern.
   - Every ADR lists >=3 viable options plus Status Quo and names explicit Negative Consequences.
   - Zero Non-Goals from `00_research_brief.md` leaked into the design or tasks.
3. **Global Consistency Pass**: After finishing `05_implementation_plan_rtm.md`, verify that all IDs (`EV-###`, `REQ-###`, `ADR-###`, `DES-###`, `TASK-###`, `TEST-###`), numbers, latency/cost targets, and technology versions match identically across all documents. If any inconsistency surfaces, mark that section `[IN-PROGRESS]` and repair it before presenting the Executive Summary.
