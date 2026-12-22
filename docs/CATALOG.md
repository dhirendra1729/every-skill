# SHA-Pinned Skill Vault Catalog (`catalog-manifest.json` v2.0.0)

Complete reference for all **11 modular profiles**, **123 SHA-pinned upstream repositories**, and **1 pinned raw-file entry** (**242 total extracts**, **123/123 pinned to 40-character Git commit SHAs**).

- Interactive browser search & BM25/DAG playground: [Interactive Vault Explorer](./index.html)
- Automated weekly SHA-pin refresh workflow: [`.github/workflows/update-pins.yml`](../.github/workflows/update-pins.yml)
- Threat model & SHA-256 lockfile verification: [`SECURITY.md`](../SECURITY.md)
- Machine-readable manifest: [`catalog-manifest.json`](../catalog-manifest.json)

## Quick `--profile` Install Commands

```bash
# Default fast install (~22 MB core profile)
./setup.sh

# Combine domain profiles on initial setup
./setup.sh --profile core,web-fullstack,ai-engineer,security

# Windows PowerShell 5.1+ / 7+
.\setup.ps1 -Profile core,web-fullstack

# Add profiles later, rebuild registry & skills-lock.json, then verify
python3 ~/.agents/skills/skill-orchestrator/scripts/fetch_vault.py --profile cloud-devops,data-eng
python3 ~/.agents/skills/skill-orchestrator/scripts/build_registry.py
python3 ~/.agents/skills/skill-orchestrator/scripts/build_registry.py --verify-lock

# Inspect profiles via zero-dep Node CLI
node bin/skill-orchestrator.mjs profiles
```

## 11 Modular Profiles Overview

| Profile | Est. Size | Repos | Extracts | Description |
| :--- | :---: | :---: | :---: | :--- |
| **`core`** *(default)* | ~22 MB | 27 | 140 | Default fast install (~22 MB): core SDLC spines, research, review, docs, security basics, modern Python & GitHub workflows. |
| **`web-fullstack`** | ~24 MB | 32 | 56 | React/Next.js, Vercel AI SDK, shadcn/ui, Vue/Nuxt/Vite/Vitest, Svelte, Angular, GSAP, Figma, Prisma, Better Auth, Clerk, Resend, GraphQL, Supabase, Stripe, Tailwind v4. |
| **`cloud-devops`** | ~35 MB | 13 | 19 | Docker, AWS, Cloudflare full pack, HashiCorp Terraform, OpenTofu, Pulumi, mirrord/K8s, Grafana, Datadog, OpenTelemetry, PostHog. |
| **`ai-engineer`** | ~32 MB | 10 | 21 | Anthropic MCP Builder & Claude API, OpenAI Skills, Vercel AI SDK, Hugging Face, LangChain/LangGraph, Pydantic AI, Gemini, Context Engineering, AI Research, Qdrant. |
| **`data-eng`** | ~28 MB | 16 | 21 | DuckDB, dbt, Apache Airflow, ClickHouse, PostgresAI, PlanetScale, Neon, MongoDB, Redis, Turso/SQLite, Databricks, Snowflake. |
| **`mobile`** | ~16 MB | 8 | 14 | Expo, Callstack React Native, Flutter/Dart, SwiftUI, iOS Simulator, Firebase, Kotlin, Vercel React Native. |
| **`security`** | ~18 MB | 5 | 34 | Trail of Bits security/fuzzing/SAST/smart-contract plugins, Cloudflare security-audit-skill, OpenAI threat-modeling, Sentry GHA review, Firebase rules auditor. |
| **`qa-automation`** | ~12 MB | 8 | 19 | Playwright (CLI + E2E + Skill + DevTools), Cypress, LambdaTest 94-framework QA pack, Anthropic webapp-testing, n8n workflow automation. |
| **`design-pro`** | ~180 MB | 16 | 16 | Impeccable, Emil Kowalski, Ibelick UI, Jakub Krehel, Design Critic, Diagram Design, Archify, UI/UX Pro Max, Motion Design, Taste Skill. |
| **`heavy-packs`** | ~1.75 GB | 23 | 23 | Large multi-hundred-skill packs & aggregator hubs (sickn33, scientific-agent-skills, MengTo, gstack, rea, baoyu-design, google-skills, microsoft-skills, ComposioHQ, VoltAgent, hesreallyhim). |
| **`byos`** | **0 MB** | 0 | 0 | Bring-Your-Own-Skills (0 MB upstream download): installs only skill-orchestrator + hooks over your existing local vault. |

> **Note:** 26 repositories span multiple profiles (for example `trailofbits/skills` spans `core` and `security`), so summing per-profile counts exceeds the 123 unique repositories listed below.

## Primary Curated Repositories (39 repos / 157 extracts)

Top-level skills extracted directly into `~/.agents/skill-vault/<dest>/` and indexed as primary catalog entries.

| Repository | Pinned SHA | License | Profiles | Extracts |
| :--- | :---: | :---: | :--- | :--- |
| [addyosmani/agent-skills](https://github.com/addyosmani/agent-skills) | [`6d9652ef`](https://github.com/addyosmani/agent-skills/tree/6d9652ef3c1d10676d2bd61284e66c86cd3c6b41) | MIT | `core` | **25**: `interview-me`, `idea-refine`, `spec-driven-development`, `planning-and-task-breakdown`, `source-driven-development`, `context-engineering`, `constraint-driven-development`, `frontend-ui-engineering`, `accessibility-engineering`, `api-and-interface-design`, `incremental-implementation`, `code-simplification`, `doubt-driven-development`, `debugging-and-error-recovery`, `code-review-and-quality`, `deprecation-and-migration`, `test-driven-development`, `browser-testing-with-devtools`, `performance-optimization`, `security-and-hardening`, `git-workflow-and-versioning`, `ci-cd-and-automation`, `observability-and-instrumentation`, `shipping-and-launch`, `documentation-and-adrs` |
| [ag47-pt/Website](https://github.com/ag47-pt/Website) | [`200ee2b3`](https://github.com/ag47-pt/Website/tree/200ee2b3732413ddf193811d7b3cbf0a7a96b903) | MIT | `design-pro` | **1**: `motion-design` |
| [alibaba/open-code-review](https://github.com/alibaba/open-code-review) | [`d4b858c7`](https://github.com/alibaba/open-code-review/tree/d4b858c78fa412b1937cb9d7d9de687cf62352b3) | Apache-2.0 | `core` | **1**: `open-code-review` |
| [alissimore/nexus-notes](https://github.com/alissimore/nexus-notes) | [`e9ab6462`](https://github.com/alissimore/nexus-notes/tree/e9ab6462e9898a11a45a7ff7de0391ada34417f8) | MIT | `design-pro` | **1**: `ui-styling` |
| [anthropics/skills](https://github.com/anthropics/skills) | [`c82f95bc`](https://github.com/anthropics/skills/tree/c82f95bc9d46711013adb11f692bcd915f559ce0) | Apache-2.0 | `core`, `ai-engineer`, `qa-automation`, `web-fullstack` | **12**: `docx`, `pdf`, `pptx`, `xlsx`, `skill-creator`, `mcp-builder`, `claude-api`, `frontend-design`, `webapp-testing`, `doc-coauthoring`, `web-artifacts-builder`, `theme-factory` |
| [antonbabenko/terraform-skill](https://github.com/antonbabenko/terraform-skill) | [`f5a19599`](https://github.com/antonbabenko/terraform-skill/tree/f5a195992d84c8fb075b0176d666967cd07d2081) | Apache-2.0 | `cloud-devops` | **1**: `terraform-skill` |
| [awesome-skills/code-review-skill](https://github.com/awesome-skills/code-review-skill) | [`4850184d`](https://github.com/awesome-skills/code-review-skill/tree/4850184dfd7765ea7b3c5c4e9b6cf8e0815ee7cb) | MIT | `core` | **1**: `code-review-skill` |
| [Bhanunamikaze/Agentic-SEO-Skill](https://github.com/Bhanunamikaze/Agentic-SEO-Skill) | [`445c46c2`](https://github.com/Bhanunamikaze/Agentic-SEO-Skill/tree/445c46c268d947fac25c4b57d38aaf723129fe62) | MIT | `web-fullstack` | **1**: `Agentic-SEO-Skill` |
| [blader/humanizer](https://github.com/blader/humanizer) | [`772ddef0`](https://github.com/blader/humanizer/tree/772ddef05eaca885ea74a24eb3ff56c96a200a3b) | MIT | `core` | **1**: `humanizer` |
| [bytedance/deer-flow](https://github.com/bytedance/deer-flow) | [`f8fa22e2`](https://github.com/bytedance/deer-flow/tree/f8fa22e2e23adef1ad27a17b9a006b7f39b56f8f) | MIT | `core`, `data-eng` | **5**: `deep-research`, `github-deep-research`, `deerflow-data-analysis`, `chart-visualization`, `skill-reviewer` |
| [cathrynlavery/diagram-design](https://github.com/cathrynlavery/diagram-design) | [`95425dde`](https://github.com/cathrynlavery/diagram-design/tree/95425ddeaa260935288e498ac36f1a8a7cbd90e6) | MIT | `design-pro` | **1**: `diagram-design` |
| [cloudflare/security-audit-skill](https://github.com/cloudflare/security-audit-skill) | [`ff8913ca`](https://github.com/cloudflare/security-audit-skill/tree/ff8913ca900023b4b50b7d0db54fb9c321d7d29f) | MIT | `security` | **1**: `security-audit` |
| [cloudflare/skills](https://github.com/cloudflare/skills) | [`632f781b`](https://github.com/cloudflare/skills/tree/632f781b4a1f889050af7dbf70e83375135ba1ad) | Apache-2.0 | `cloud-devops`, `web-fullstack` | **7**: `web-perf`, `cloudflare`, `cloudflare-agents-sdk`, `cloudflare-durable-objects`, `cloudflare-workers-best-practices`, `cloudflare-wrangler`, `nextjs-on-cloudflare` |
| [curiositech/some_claude_skills](https://github.com/curiositech/some_claude_skills) | [`f3688811`](https://github.com/curiositech/some_claude_skills/tree/f3688811a5be25896a1522bb3161532728d2db30) | MIT | `design-pro` | **1**: `design-critic` |
| [devkindhq/github-seo-skill](https://github.com/devkindhq/github-seo-skill) | [`56d58a3b`](https://github.com/devkindhq/github-seo-skill/tree/56d58a3ba784d1f12282717688020a2a45efc20e) | MIT | `core` | **1**: `github-seo` |
| [DietrichGebert/ponytail](https://github.com/DietrichGebert/ponytail) | [`c0184881`](https://github.com/DietrichGebert/ponytail/tree/c01848810e995f356b91dfcf5d1d24fa8c5dda67) | MIT | `core` | **1**: `ponytail` |
| [fugazi/test-automation-skills-agents](https://github.com/fugazi/test-automation-skills-agents) | [`8a0248e9`](https://github.com/fugazi/test-automation-skills-agents/tree/8a0248e942855676b2febf0fa1cb874180bb6f35) | MIT | `qa-automation` | **1**: `playwright-e2e-testing` |
| [lackeyjb/playwright-skill](https://github.com/lackeyjb/playwright-skill) | [`dd47a6a0`](https://github.com/lackeyjb/playwright-skill/tree/dd47a6a023e249eb1b36e9e943eab89d0900865d) | MIT | `qa-automation` | **1**: `playwright-skill` |
| [Leonxlnx/taste-skill](https://github.com/Leonxlnx/taste-skill) | [`bada7b70`](https://github.com/Leonxlnx/taste-skill/tree/bada7b70eb0c0f0d59ebfeac5c3022d54646b0eb) | MIT | `design-pro` | **1**: `taste-skill` |
| [mattpocock/skills](https://github.com/mattpocock/skills) | [`6634aff3`](https://github.com/mattpocock/skills/tree/6634aff3416b6cd9cc6ac825ab68349096ff35eb) | MIT | `core` | **27**: `grill-me`, `grilling`, `writing-for-agents`, `handoff`, `grill-with-docs`, `domain-modeling`, `to-spec`, `to-tickets`, `wayfinder`, `triage`, `ask-matt`, `codebase-design`, `implement`, `implement-spec`, `improve-codebase-architecture`, `diagnosing-bugs`, `code-review`, `mattpocock-tdd`, `mattpocock-pr`, `prototype`, `mattpocock-research`, `retro`, `git-guardrails-claude-code`, `ea`, `claude-handoff`, `perfect-docs`, `setup-ts-deep-modules` |
| [microsoft/playwright-cli](https://github.com/microsoft/playwright-cli) | [`e21cc1fb`](https://github.com/microsoft/playwright-cli/tree/e21cc1fbaaff0f57dedc4e1a07f174978f729403) | Apache-2.0 | `core`, `qa-automation`, `web-fullstack` | **1**: `playwright-cli` |
| [mohi-devhub/antivibe](https://github.com/mohi-devhub/antivibe) | [`9991d12e`](https://github.com/mohi-devhub/antivibe/tree/9991d12ec52bc0b90eeab893fef27398be1ef616) | MIT | `core` | **1**: `antivibe` |
| [mvanhorn/last30days-skill](https://github.com/mvanhorn/last30days-skill) | [`d95277f2`](https://github.com/mvanhorn/last30days-skill/tree/d95277f2d684b4004383158cd71772e82dfd5cdb) | MIT | `design-pro` | **1**: `last30days` |
| [nextlevelbuilder/ui-ux-pro-max-skill](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill) | [`08bf7cb6`](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill/tree/08bf7cb659675b8a5a7957904bc36315f0f798fe) | MIT | `design-pro` | **1**: `ui-ux-pro-max-skill` |
| [nexu-io/open-design](https://github.com/nexu-io/open-design) | [`7f5c0c0d`](https://github.com/nexu-io/open-design/tree/7f5c0c0d96313388847a0a3aa66a87b7fb6b020d) | Apache-2.0 | `design-pro`, `web-fullstack` | **1**: `impeccable-design-polish` |
| [nimadorostkar/Claude-Skills-collection](https://github.com/nimadorostkar/Claude-Skills-collection) | [`d71ba142`](https://github.com/nimadorostkar/Claude-Skills-collection/tree/d71ba142880d2e597dfabfbbfc1ca9ab9d65c588) | MIT | `core`, `web-fullstack` | **1**: `frontend-architect` |
| [obra/superpowers](https://github.com/obra/superpowers) | [`522986da`](https://github.com/obra/superpowers/tree/522986dabe61efd8bee711a6ffe30df679cf6195) | MIT | `core` | **12**: `brainstorming`, `writing-plans`, `executing-plans`, `systematic-debugging`, `verification-before-completion`, `writing-skills`, `using-git-worktrees`, `dispatching-parallel-agents`, `subagent-driven-development`, `requesting-code-review`, `receiving-code-review`, `finishing-a-development-branch` |
| [Ozzeron/prompt-pack](https://github.com/Ozzeron/prompt-pack) | [`eb6e63e1`](https://github.com/Ozzeron/prompt-pack/tree/eb6e63e12ed989ab8ca122244a307e4f7ca1193a) | MIT | `core`, `web-fullstack` | **1**: `frontend-audit` |
| [panando/deep-research](https://github.com/panando/deep-research) | [`eeff283d`](https://github.com/panando/deep-research/tree/eeff283ddcbe54ca9eb416166caf3a6cd7519b75) | MIT | `core` | **1**: `panando-deep-research` |
| [pbakaus/impeccable](https://github.com/pbakaus/impeccable) | [`c65dbb6b`](https://github.com/pbakaus/impeccable/tree/c65dbb6b6fa75df118629698b53190564d2e7843) | Apache-2.0 | `core`, `design-pro`, `web-fullstack` | **1**: `impeccable` |
| [SawyerHood/dev-browser](https://github.com/SawyerHood/dev-browser) | [`520ba5cb`](https://github.com/SawyerHood/dev-browser/tree/520ba5cb4fa2856a501376cd8a62fe54a6576549) | MIT | `qa-automation` | **1**: `dev-browser` |
| [shadcn-ui/ui](https://github.com/shadcn-ui/ui) | [`b37b8de8`](https://github.com/shadcn-ui/ui/tree/b37b8de86abf8da35698ac8a0249118959330ed6) | MIT | `web-fullstack` | **1**: `shadcn-ui` |
| [skills-directory/skill-codex](https://github.com/skills-directory/skill-codex) | [`821a99b8`](https://github.com/skills-directory/skill-codex/tree/821a99b8ee166c23d621dd932a0a2a0cfdafd599) | MIT | `core` | **1**: `skill-codex` |
| [supabase/agent-skills](https://github.com/supabase/agent-skills) | [`c9be0e93`](https://github.com/supabase/agent-skills/tree/c9be0e931b7930f7d02126d04774d904c381e7d7) | MIT | `core`, `web-fullstack`, `data-eng` | **2**: `supabase-postgres-best-practices`, `supabase` |
| [trailofbits/skills](https://github.com/trailofbits/skills) | [`c8b88217`](https://github.com/trailofbits/skills/tree/c8b882174a4a67ef0ff56ea9eb1f02fd62e764e5) | CC-BY-SA-4.0 | `core`, `security` | **30**: `differential-review`, `insecure-defaults`, `supply-chain-risk-auditor`, `semgrep-rule-creator`, `semgrep-rule-variant-creator`, `sharp-edges`, `agentic-actions-auditor`, `audit-context-building`, `variant-analysis`, `fp-check`, `cvss-scoring`, `c-review`, `rust-review`, `dimensional-analysis`, `vulnerability-triage-brocards`, `entry-point-analyzer`, `burpsuite-project-parser`, `yara-rule-authoring`, `modern-python`, `modern-cpp`, `property-based-testing`, `mutation-testing`, `constant-time-analysis`, `devcontainer-setup`, `gh-cli`, `spec-to-code-compliance`, `testing-handbook-skills`, `static-analysis`, `trailmark`, `building-secure-contracts` |
| [tt-a1i/archify](https://github.com/tt-a1i/archify) | [`35b22303`](https://github.com/tt-a1i/archify/tree/35b223035dc0f99287838ed3d51f9ac373877ffe) | MIT | `design-pro` | **1**: `archify` |
| [vercel-labs/agent-skills](https://github.com/vercel-labs/agent-skills) | [`18e8440f`](https://github.com/vercel-labs/agent-skills/tree/18e8440f8e9eebe072fe1617bf19af957e942a97) | MIT | `core`, `web-fullstack`, `mobile` | **7**: `web-design-guidelines`, `vercel-react-best-practices`, `vercel-composition-patterns`, `vercel-react-native-skills`, `deploy-to-vercel`, `vercel-optimize`, `react-view-transitions` |
| [vercel/ai](https://github.com/vercel/ai) | [`382a415a`](https://github.com/vercel/ai/tree/382a415a50546d406089df7392668d04043f327d) | Apache-2.0 | `ai-engineer`, `web-fullstack` | **1**: `vercel-ai-sdk` |
| [virgiliojr94/book-to-skill](https://github.com/virgiliojr94/book-to-skill) | [`9baabdea`](https://github.com/virgiliojr94/book-to-skill/tree/9baabdea8d47218fd7041d11df57949bd5da656e) | MIT | `core` | **1**: `book-to-skill` |

## Domain Skill Packs (79 repos / 79 extracts)

Official vendor and specialist domain packs extracted into `~/.agents/skill-vault/<dest>/`.

| Repository | Pinned SHA | License | Profiles | Extracts |
| :--- | :---: | :---: | :--- | :--- |
| [Aaronontheweb/dotnet-skills](https://github.com/Aaronontheweb/dotnet-skills) | [`7a515161`](https://github.com/Aaronontheweb/dotnet-skills/tree/7a5151614681a89dc2feb16132971a1ec9bf52f8) | Apache-2.0 | `heavy-packs` | **1**: `dotnet-skills` |
| [addyosmani/web-quality-skills](https://github.com/addyosmani/web-quality-skills) | [`afa8da94`](https://github.com/addyosmani/web-quality-skills/tree/afa8da942115f2961fdbfa80807ea0b232ff6c00) | MIT | `web-fullstack` | **1**: `web-quality-skills` |
| [AgriciDaniel/claude-seo](https://github.com/AgriciDaniel/claude-seo) | [`f599db7b`](https://github.com/AgriciDaniel/claude-seo/tree/f599db7b1f4dbc3208ae0991792fc4b52181290a) | MIT | `heavy-packs` | **1**: `claude-seo` |
| [alpacahq/alpaca-skills](https://github.com/alpacahq/alpaca-skills) | [`0e7c3516`](https://github.com/alpacahq/alpaca-skills/tree/0e7c35163ae462730de1f4a0bfafceac82b7d59b) | MIT | `heavy-packs` | **1**: `alpaca-skills` |
| [angular/skills](https://github.com/angular/skills) | [`222582e1`](https://github.com/angular/skills/tree/222582e10e0e7cee2ed521e57c6fd5ea951aa7f4) | MIT | `web-fullstack` | **1**: `angular-skills` |
| [antfu/skills](https://github.com/antfu/skills) | [`33347c73`](https://github.com/antfu/skills/tree/33347c73b1227a4e15ee653fc4d617ac2e820b86) | MIT | `web-fullstack` | **1**: `antfu-skills` |
| [apollographql/skills](https://github.com/apollographql/skills) | [`7bb64757`](https://github.com/apollographql/skills/tree/7bb6475737811c4e20d6cee177d582b091ad44e0) | MIT | `web-fullstack` | **1**: `apollo-graphql-skills` |
| [astronomer/agents](https://github.com/astronomer/agents) | [`30333d30`](https://github.com/astronomer/agents/tree/30333d303393aa08f6b251c71998374ad5c61576) | Apache-2.0 | `data-eng` | **1**: `airflow-agent-skills` |
| [AvdLee/SwiftUI-Agent-Skill](https://github.com/AvdLee/SwiftUI-Agent-Skill) | [`5d05fea1`](https://github.com/AvdLee/SwiftUI-Agent-Skill/tree/5d05fea14f6a570b347ff20326a874ed8e4e5c0b) | MIT | `mobile` | **1**: `swiftui-agent-skill` |
| [aws/agent-toolkit-for-aws](https://github.com/aws/agent-toolkit-for-aws) | [`926b7356`](https://github.com/aws/agent-toolkit-for-aws/tree/926b7356d4d79374f583fa3415092c36ae60da11) | Apache-2.0 | `cloud-devops` | **1**: `aws-agent-toolkit` |
| [better-auth/skills](https://github.com/better-auth/skills) | [`20c9e88a`](https://github.com/better-auth/skills/tree/20c9e88a5c007461a703f1c213572b073196113e) | MIT | `web-fullstack` | **1**: `better-auth-skills` |
| [callstackincubator/agent-skills](https://github.com/callstackincubator/agent-skills) | [`59e9d174`](https://github.com/callstackincubator/agent-skills/tree/59e9d17446a248b21d86f078fcd0bd2d36db1ca4) | MIT | `mobile` | **1**: `callstack-rn-skills` |
| [ciembor/agent-rules-books](https://github.com/ciembor/agent-rules-books) | [`893a88a6`](https://github.com/ciembor/agent-rules-books/tree/893a88a6fce3a80c565bf39ac65021b43a8b2990) | MIT | `core`, `heavy-packs` | **1**: `agent-rules-books` |
| [clerk/skills](https://github.com/clerk/skills) | [`2daa3320`](https://github.com/clerk/skills/tree/2daa3320d35ce7093159b0abbd7bef37fd2da871) | MIT | `web-fullstack` | **1**: `clerk-skills` |
| [ClickHouse/agent-skills](https://github.com/ClickHouse/agent-skills) | [`2ffc3359`](https://github.com/ClickHouse/agent-skills/tree/2ffc33593fe04ea9325a8e537b3839f6ebb7ad11) | Apache-2.0 | `data-eng` | **1**: `ClickHouse-agent-skills` |
| [conorluddy/ios-simulator-skill](https://github.com/conorluddy/ios-simulator-skill) | [`86fb9ba9`](https://github.com/conorluddy/ios-simulator-skill/tree/86fb9ba90a438bd2ee7ab640165bd77da396d941) | MIT | `mobile` | **1**: `ios-simulator-skill` |
| [coreyhaines31/marketingskills](https://github.com/coreyhaines31/marketingskills) | [`52e78c71`](https://github.com/coreyhaines31/marketingskills/tree/52e78c716af775e50b80f72025413872aa0b09b5) | MIT | `heavy-packs` | **1**: `marketingskills` |
| [cypress-io/ai-toolkit](https://github.com/cypress-io/ai-toolkit) | [`daf599bd`](https://github.com/cypress-io/ai-toolkit/tree/daf599bdfb9cfd4d5fd1ac1fadf7ebac5530b213) | MIT | `qa-automation` | **1**: `cypress-ai-skills` |
| [czlonkowski/n8n-skills](https://github.com/czlonkowski/n8n-skills) | [`f370a6c7`](https://github.com/czlonkowski/n8n-skills/tree/f370a6c7085e52ed9749c53820ff495584ecfbf2) | MIT | `qa-automation` | **1**: `n8n-skills` |
| [databricks/databricks-agent-skills](https://github.com/databricks/databricks-agent-skills) | [`84a813e4`](https://github.com/databricks/databricks-agent-skills/tree/84a813e4d64a0774d4bf37d661c212c805dc02f7) | Apache-2.0 | `data-eng` | **1**: `databricks-agent-skills` |
| [datadog-labs/agent-skills](https://github.com/datadog-labs/agent-skills) | [`9f0421c8`](https://github.com/datadog-labs/agent-skills/tree/9f0421c876bcf850cea5c7f249b2bb23b7d1ae0b) | MIT | `cloud-devops` | **1**: `datadog-agent-skills` |
| [dbt-labs/dbt-agent-skills](https://github.com/dbt-labs/dbt-agent-skills) | [`b8facde2`](https://github.com/dbt-labs/dbt-agent-skills/tree/b8facde20b7a92c40ce3e6b86b71c4b92aa44040) | Apache-2.0 | `data-eng` | **1**: `dbt-agent-skills` |
| [docker/skills](https://github.com/docker/skills) | [`8dda0341`](https://github.com/docker/skills/tree/8dda0341f9789928a2bc94d76b5fa822500ad830) | Apache-2.0 | `cloud-devops`, `core` | **1**: `docker-skills` |
| [duckdb/duckdb-skills](https://github.com/duckdb/duckdb-skills) | [`44dfbbb4`](https://github.com/duckdb/duckdb-skills/tree/44dfbbb414e54187964a2212eae28495f6ae21d9) | MIT | `data-eng` | **1**: `duckdb-skills` |
| [elayadesign/ai-design-skills](https://github.com/elayadesign/ai-design-skills) | [`456d9e0d`](https://github.com/elayadesign/ai-design-skills/tree/456d9e0d3e2d84c748bb143c6ca3d90c45e16213) | MIT | `design-pro` | **1**: `ai-design-skills` |
| [emilkowalski/skills](https://github.com/emilkowalski/skills) | [`82d613b2`](https://github.com/emilkowalski/skills/tree/82d613b20ae1ef6e8c1951232d8f8edabf784f95) | MIT | `design-pro`, `web-fullstack` | **1**: `emilkowalski-skills` |
| [expo/skills](https://github.com/expo/skills) | [`759923e0`](https://github.com/expo/skills/tree/759923e0f388dbdab41d014a47fbf87a74bf6621) | MIT | `mobile` | **1**: `expo-skills` |
| [figma/mcp-server-guide](https://github.com/figma/mcp-server-guide) | [`e72fb1f3`](https://github.com/figma/mcp-server-guide/tree/e72fb1f3551281c6e044c1fc6fcdb7e70317ff1e) | MIT | `web-fullstack`, `design-pro` | **1**: `figma-mcp-skills` |
| [firebase/agent-skills](https://github.com/firebase/agent-skills) | [`6bacac67`](https://github.com/firebase/agent-skills/tree/6bacac67107360520b53232f54c1cd44e373a813) | Apache-2.0 | `mobile`, `web-fullstack`, `security` | **1**: `firebase-agent-skills` |
| [flutter/agent-plugins](https://github.com/flutter/agent-plugins) | [`45253851`](https://github.com/flutter/agent-plugins/tree/4525385100af3536abbe04230bcf2fea265ae56d) | BSD-3-Clause | `mobile` | **1**: `flutter-agent-plugins` |
| [gamedev-skills/awesome-gamedev-agent-skills](https://github.com/gamedev-skills/awesome-gamedev-agent-skills) | [`2edd54a2`](https://github.com/gamedev-skills/awesome-gamedev-agent-skills/tree/2edd54a2af7234030770e862b155057df79988be) | Apache-2.0 | `heavy-packs` | **1**: `awesome-gamedev-agent-skills` |
| [garrytan/gstack](https://github.com/garrytan/gstack) | [`fab7520e`](https://github.com/garrytan/gstack/tree/fab7520ebf22c2d5fac7dbe51363b72f4098b49c) | MIT | `heavy-packs` | **1**: `gstack` |
| [getsentry/skills](https://github.com/getsentry/skills) | [`c6bfe453`](https://github.com/getsentry/skills/tree/c6bfe453920f579a497019f3b03e8adbf182c32d) | Apache-2.0 | `core`, `cloud-devops`, `security` | **1**: `sentry-skills` |
| [google-gemini/gemini-skills](https://github.com/google-gemini/gemini-skills) | [`f4f25e3c`](https://github.com/google-gemini/gemini-skills/tree/f4f25e3c8b55af599231b0a00f97dfd56d031cb2) | Apache-2.0 | `ai-engineer` | **1**: `gemini-skills` |
| [google/skills](https://github.com/google/skills) | [`50f46fa0`](https://github.com/google/skills/tree/50f46fa074ee77168d1d3ea8b01bc859b33a95be) | Apache-2.0 | `heavy-packs` | **1**: `google-skills` |
| [grafana/skills](https://github.com/grafana/skills) | [`8fb72a52`](https://github.com/grafana/skills/tree/8fb72a527961f05e708f53d2a0500709e12d7970) | Apache-2.0 | `cloud-devops` | **1**: `grafana-skills` |
| [greensock/gsap-skills](https://github.com/greensock/gsap-skills) | [`aed9cfd3`](https://github.com/greensock/gsap-skills/tree/aed9cfd3277740755f6bfc1155c7aa645403b760) | MIT | `web-fullstack`, `design-pro` | **1**: `gsap-skills` |
| [hashicorp/agent-skills](https://github.com/hashicorp/agent-skills) | [`5e30fa5c`](https://github.com/hashicorp/agent-skills/tree/5e30fa5c867ba6777c37e4206babfd08049c396f) | MPL-2.0 | `cloud-devops` | **1**: `hashicorp-agent-skills` |
| [huggingface/skills](https://github.com/huggingface/skills) | [`a3699594`](https://github.com/huggingface/skills/tree/a36995947892afcd42e27f168c9d9962f54ff273) | Apache-2.0 | `ai-engineer` | **1**: `huggingface-skills` |
| [humanlayer/skills](https://github.com/humanlayer/skills) | [`4d69d20f`](https://github.com/humanlayer/skills/tree/4d69d20f6e9b57b4fcf0d501ccfb1be961f0f329) | Apache-2.0 | `core` | **1**: `humanlayer-skills` |
| [ibelick/skills](https://github.com/ibelick/skills) | [`62ac2c76`](https://github.com/ibelick/skills/tree/62ac2c76e189f040b8088e45be3ff4508b04f1b1) | MIT | `design-pro`, `web-fullstack` | **1**: `ibelick-ui-skills` |
| [jakubkrehel/skills](https://github.com/jakubkrehel/skills) | [`2c72762d`](https://github.com/jakubkrehel/skills/tree/2c72762dbc0c87b787ee4ec3e8c9de2579e57c5a) | MIT | `design-pro` | **1**: `jakubkrehel-skills` |
| [K-Dense-AI/scientific-agent-skills](https://github.com/K-Dense-AI/scientific-agent-skills) | [`e4e38c16`](https://github.com/K-Dense-AI/scientific-agent-skills/tree/e4e38c16181e688f379e7fbe287a9fae882b447d) | MIT | `heavy-packs` | **1**: `scientific-agent-skills` |
| [Kotlin/kotlin-agent-skills](https://github.com/Kotlin/kotlin-agent-skills) | [`698af2dc`](https://github.com/Kotlin/kotlin-agent-skills/tree/698af2dc51df8052a29284f14e6494805c23989d) | Apache-2.0 | `mobile` | **1**: `kotlin-agent-skills` |
| [LambdaTest/agent-skills](https://github.com/LambdaTest/agent-skills) | [`22a7c2f6`](https://github.com/LambdaTest/agent-skills/tree/22a7c2f6fc2fa2c768a277f30dfd9fb37fbe421e) | MIT | `qa-automation` | **1**: `lambdatest-qa-skills` |
| [langchain-ai/langchain-skills](https://github.com/langchain-ai/langchain-skills) | [`0bcf6cae`](https://github.com/langchain-ai/langchain-skills/tree/0bcf6cae1656b34312d653cbed319982fee79e46) | MIT | `ai-engineer` | **1**: `langchain-skills` |
| [laravel/boost](https://github.com/laravel/boost) | [`6b27b81a`](https://github.com/laravel/boost/tree/6b27b81a57f238cedb651e8212f347dfc4df6bdc) | MIT | `web-fullstack` | **1**: `laravel-tailwind-skills` |
| [mcollina/skills](https://github.com/mcollina/skills) | [`80b0da77`](https://github.com/mcollina/skills/tree/80b0da77af6efaed18e8741d9905cac5b95ead08) | MIT | `web-fullstack`, `core` | **1**: `nodejs-fastify-skills` |
| [MengTo/Skills](https://github.com/MengTo/Skills) | [`e822e1e0`](https://github.com/MengTo/Skills/tree/e822e1e038c94172ed35ecf986c81249795bb7a8) | MIT | `heavy-packs` | **1**: `MengTo-Skills` |
| [metalbear-co/skills](https://github.com/metalbear-co/skills) | [`a9bf63f9`](https://github.com/metalbear-co/skills/tree/a9bf63f93577ba889e305e290ce909e9636d6476) | MIT | `cloud-devops` | **1**: `mirrord-k8s-skills` |
| [microsoft/skills](https://github.com/microsoft/skills) | [`a50fc3f3`](https://github.com/microsoft/skills/tree/a50fc3f32c922763fef923d8ce4623fd5badbf73) | MIT | `heavy-packs` | **1**: `microsoft-skills` |
| [mongodb/agent-skills](https://github.com/mongodb/agent-skills) | [`8ac2ad54`](https://github.com/mongodb/agent-skills/tree/8ac2ad547e92e29c2c4e4ceb692088a214e14967) | Apache-2.0 | `data-eng` | **1**: `mongodb-agent-skills` |
| [morluto/rea](https://github.com/morluto/rea) | [`2bc272c2`](https://github.com/morluto/rea/tree/2bc272c2baf83bf3777f3c78a2a3fd8e664d2507) | MIT | `heavy-packs` | **1**: `rea` |
| [muratcankoylan/Agent-Skills-for-Context-Engineering](https://github.com/muratcankoylan/Agent-Skills-for-Context-Engineering) | [`9f062cad`](https://github.com/muratcankoylan/Agent-Skills-for-Context-Engineering/tree/9f062cad10b9d2d46c0aa4206b025be6bb5a85b1) | MIT | `ai-engineer` | **1**: `context-engineering-suite` |
| [neondatabase/agent-skills](https://github.com/neondatabase/agent-skills) | [`cb03db54`](https://github.com/neondatabase/agent-skills/tree/cb03db54826290595f753ebc59530da6c796ebf8) | Apache-2.0 | `data-eng`, `web-fullstack` | **1**: `neon-agent-skills` |
| [ollygarden/opentelemetry-agent-skills](https://github.com/ollygarden/opentelemetry-agent-skills) | [`2651922d`](https://github.com/ollygarden/opentelemetry-agent-skills/tree/2651922d906d2ae43f86d4e44efb4d5574c417b3) | Apache-2.0 | `cloud-devops` | **1**: `opentelemetry-skills` |
| [openai/skills](https://github.com/openai/skills) | [`49f948fa`](https://github.com/openai/skills/tree/49f948faa9258a0c61caceaf225e179651397431) | Apache-2.0 | `core`, `ai-engineer`, `security` | **1**: `openai-curated-skills` |
| [openartifactsai/open-artifacts](https://github.com/openartifactsai/open-artifacts) | [`c3a8e40b`](https://github.com/openartifactsai/open-artifacts/tree/c3a8e40b3d7bef6ce684940c025a712477577423) | Apache-2.0 | `heavy-packs` | **1**: `baoyu-design` |
| [Orchestra-Research/AI-Research-SKILLs](https://github.com/Orchestra-Research/AI-Research-SKILLs) | [`773a5294`](https://github.com/Orchestra-Research/AI-Research-SKILLs/tree/773a52944ba4747a18bd4ae9ade53fff041adcbc) | MIT | `ai-engineer` | **1**: `ai-research-skills` |
| [Owl-Listener/designer-skills](https://github.com/Owl-Listener/designer-skills) | [`42241ae6`](https://github.com/Owl-Listener/designer-skills/tree/42241ae6e1f74a536a731923b4ea3ec24a3a6a43) | MIT | `heavy-packs` | **1**: `designer-skills` |
| [planetscale/database-skills](https://github.com/planetscale/database-skills) | [`f6ed002d`](https://github.com/planetscale/database-skills/tree/f6ed002d03084cb39c01d1d58904d47a36f5322a) | MIT | `data-eng` | **1**: `planetscale-database-skills` |
| [postgres-ai/postgresai](https://github.com/postgres-ai/postgresai) | [`7140d773`](https://github.com/postgres-ai/postgresai/tree/7140d7738c715c8cf5e7299b616c718a88244d77) | Apache-2.0 | `data-eng` | **1**: `postgres-ai-skills` |
| [PostHog/skills](https://github.com/PostHog/skills) | [`ad764c52`](https://github.com/PostHog/skills/tree/ad764c52d37fb92e0960912da0e1543ddb31c86f) | MIT | `cloud-devops`, `web-fullstack` | **1**: `posthog-skills` |
| [prisma/skills](https://github.com/prisma/skills) | [`76973cd0`](https://github.com/prisma/skills/tree/76973cd0a86111a590b20fa3a2f7549b2eba0988) | MIT | `web-fullstack`, `data-eng` | **1**: `prisma-skills` |
| [pulumi/agent-skills](https://github.com/pulumi/agent-skills) | [`fe195529`](https://github.com/pulumi/agent-skills/tree/fe195529bcd970fcb0da6c8714baa50f6761dda1) | Apache-2.0 | `cloud-devops` | **1**: `pulumi-agent-skills` |
| [pydantic/skills](https://github.com/pydantic/skills) | [`8d3b5aea`](https://github.com/pydantic/skills/tree/8d3b5aea3737173fce7180cdd79ea8dbe23109d8) | MIT | `ai-engineer` | **1**: `pydantic-ai-skills` |
| [qdrant/skills](https://github.com/qdrant/skills) | [`489d3eb7`](https://github.com/qdrant/skills/tree/489d3eb7fbd5648eada66c102876733e84aaf0bf) | Apache-2.0 | `ai-engineer`, `data-eng` | **1**: `qdrant-skills` |
| [redis/agent-skills](https://github.com/redis/agent-skills) | [`74708dab`](https://github.com/redis/agent-skills/tree/74708dab4b3f81a9845803c3f642a4f7d443af69) | MIT | `data-eng` | **1**: `redis-agent-skills` |
| [resend/resend-skills](https://github.com/resend/resend-skills) | [`b4409c48`](https://github.com/resend/resend-skills/tree/b4409c4884fcfd2591a796d5d4e23ec1fb9473be) | MIT | `web-fullstack` | **1**: `resend-skills` |
| [samber/cc-skills-golang](https://github.com/samber/cc-skills-golang) | [`545e9d9a`](https://github.com/samber/cc-skills-golang/tree/545e9d9aaf00df6a5ac8ff6c7bb3f977a6621bbf) | MIT | `heavy-packs` | **1**: `cc-skills-golang` |
| [Snowflake-Labs/coco-skills](https://github.com/Snowflake-Labs/coco-skills) | [`53aff310`](https://github.com/Snowflake-Labs/coco-skills/tree/53aff3102d5c894b3be0df486812290d17b976d7) | Apache-2.0 | `data-eng` | **1**: `snowflake-coco-skills` |
| [speakeasy-api/sdk-generation-skills](https://github.com/speakeasy-api/sdk-generation-skills) | [`d2eab599`](https://github.com/speakeasy-api/sdk-generation-skills/tree/d2eab5991ef881b39a26ab47432cf273c2c1abb5) | Apache-2.0 | `web-fullstack` | **1**: `speakeasy-openapi-skills` |
| [stripe/ai](https://github.com/stripe/ai) | [`a5ce32a2`](https://github.com/stripe/ai/tree/a5ce32a26dfa46cc41835fb33dbbf0b1d7443618) | MIT | `web-fullstack` | **1**: `stripe-ai` |
| [sveltejs/ai-tools](https://github.com/sveltejs/ai-tools) | [`32e081d9`](https://github.com/sveltejs/ai-tools/tree/32e081d9b0e5f444bbdfda1cdad6a67a57275692) | MIT | `web-fullstack` | **1**: `svelte-skills` |
| [tursodatabase/agent-skills](https://github.com/tursodatabase/agent-skills) | [`34ced52f`](https://github.com/tursodatabase/agent-skills/tree/34ced52fd1bd32e802622126e299cfa886d68441) | MIT | `data-eng` | **1**: `turso-agent-skills` |
| [veniceai/skills](https://github.com/veniceai/skills) | [`a914f416`](https://github.com/veniceai/skills/tree/a914f4161d81be4057604ad34100e1a5fbe18e65) | MIT | `heavy-packs` | **1**: `veniceai-skills` |
| [waynesutton/builder-skills](https://github.com/waynesutton/builder-skills) | [`9f6eca02`](https://github.com/waynesutton/builder-skills/tree/9f6eca02540b5728876369e884e8ce0bf69d067b) | MIT | `heavy-packs` | **1**: `convexskills` |
| [Weizhena/Deep-Research-skills](https://github.com/Weizhena/Deep-Research-skills) | [`6ce38f60`](https://github.com/Weizhena/Deep-Research-skills/tree/6ce38f60e3f8b22502c29873f96503a4e0c5addb) | MIT | `heavy-packs` | **1**: `Deep-Research-skills` |
| [zxkane/aws-skills](https://github.com/zxkane/aws-skills) | [`68530c6f`](https://github.com/zxkane/aws-skills/tree/68530c6f296ccd2f5e99c79782f3e0fbf962c51a) | MIT | `cloud-devops` | **1**: `aws-cdk-skills` |

## Multi-Skill Aggregator Hubs (5 repos / 5 extracts)

Large opt-in aggregator repositories (`heavy-packs` profile) isolated from the default 22 MB core install.

| Repository | Pinned SHA | License | Profiles | Extracts |
| :--- | :---: | :---: | :--- | :--- |
| [ComposioHQ/awesome-claude-skills](https://github.com/ComposioHQ/awesome-claude-skills) | [`be2a4069`](https://github.com/ComposioHQ/awesome-claude-skills/tree/be2a406907dbc61b73e6827ded415c96139d13a2) | Apache-2.0 | `heavy-packs` | **1**: `ComposioHQ-awesome-claude-skills` |
| [hesreallyhim/awesome-claude-code](https://github.com/hesreallyhim/awesome-claude-code) | [`bb58edc3`](https://github.com/hesreallyhim/awesome-claude-code/tree/bb58edc3ee0bdcc2de8f82a7e43dd52587992ec0) | MIT | `heavy-packs` | **1**: `hesreallyhim-awesome-claude-code` |
| [Jeffallan/claude-skills](https://github.com/Jeffallan/claude-skills) | [`2a775921`](https://github.com/Jeffallan/claude-skills/tree/2a775921812cc1621a104c29adc2a72d0d243b9d) | MIT | `heavy-packs` | **1**: `Jeffallan-claude-skills` |
| [sickn33/agentic-awesome-skills](https://github.com/sickn33/agentic-awesome-skills) | [`2f11dd3a`](https://github.com/sickn33/agentic-awesome-skills/tree/2f11dd3a34dde9f28eac17f1423eca8b6764e827) | MIT | `heavy-packs` | **1**: `sickn33-agentic-awesome-skills` |
| [VoltAgent/awesome-agent-skills](https://github.com/VoltAgent/awesome-agent-skills) | [`ce4763dc`](https://github.com/VoltAgent/awesome-agent-skills/tree/ce4763dc3ae92b1b6d1afb95ac8fc3d3fcdabdad) | MIT | `heavy-packs` | **1**: `VoltAgent-awesome-agent-skills` |

## Pinned Raw File Extracts (1 entry / 1 extract)

Standalone files fetched directly from an exact commit SHA without cloning the full repository.

| Destination | Source Repo | Pinned SHA | Profiles | Files |
| :--- | :--- | :---: | :--- | :--- |
| `edit-article` | [mattpocock/skills](https://github.com/mattpocock/skills) | [`697d4ce9`](https://github.com/mattpocock/skills/tree/697d4ce9742da558fd1ba6697c8e9775e2e302dd) | `core` | `SKILL.md`, `agents/openai.yaml` |

---

Return to [README.md](../README.md) · View [Empirical Benchmarks](../benchmarks/BENCHMARKS.md) · Open [Interactive Vault Explorer](./index.html).
