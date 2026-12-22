# GitHub SEO & Viral Launch Kit (`skill-orchestrator` / `every-skill`)

Owner-ready pre-publish hygiene, GitHub UI configuration, and sequenced distribution playbook for `skill-orchestrator`.

> **Evidence Labels (per `github-seo`):**
> - **[verified]** checked against a primary source or live documentation/output.
> - **[observed]** seen in real search results or live API checks at a point in time; re-check before relying on it.
> - **[general]** established open-source practice, not a documented GitHub ranking rule.

---

## 1. Repository Metadata (Exact Copy-Paste)

### Slug Decision (Act Before Public Indexing) `[observed]`
The repository slug appears directly in Google search titles as `owner/repo-name`. Before publishing any external links, decide whether to keep `dhirendra1729/every-skill` or rename to `dhirendra1729/skill-orchestrator` (1:1 match with `SKILL.md` and the CLI package name). Renaming after backlinks accrue is costly; lock the slug before Day 1.

### Optimal GitHub About Description (`119` characters) `[general]`
Under ~120 characters displays untruncated in GitHub search results and social unfurls:

```text
Deterministic agent skill orchestrator, MCP server & vault for Claude Code, Codex, Cursor, Gemini CLI, and Antigravity.
```

### Optimal 20 GitHub Topics (GitHub Maximum = 20) `[general]`
Includes `mcp` because [`skills/skill-orchestrator/scripts/mcp_server.py`](../skills/skill-orchestrator/scripts/mcp_server.py) and [`.mcp.json`](../.mcp.json) ship a working 5-tool local stdio MCP server:

```text
claude-code agent-skills ai-agents coding-agent cursor codex gemini-cli antigravity skill-md claude-code-skills claude-plugins opencode mcp context-engineering developer-tools llm-orchestration ai-coding-assistant agent-harness security-hooks python
```

Apply description and all 20 topics in one `gh` CLI command (update `OWNER/REPO` if renamed):

```bash
gh repo edit dhirendra1729/every-skill \
  --description "Deterministic agent skill orchestrator, MCP server & vault for Claude Code, Codex, Cursor, Gemini CLI, and Antigravity." \
  --add-topic claude-code,agent-skills,ai-agents,coding-agent,cursor,codex,gemini-cli,antigravity,skill-md,claude-code-skills,claude-plugins,opencode,mcp,context-engineering,developer-tools,llm-orchestration,ai-coding-assistant,agent-harness,security-hooks,python
```

---

## 2. Social Preview Image & GitHub Pages (Manual UI Steps)

### Upload `1280×640` Social Preview `[general]`
GitHub offers no CLI or API for uploading a repository social preview image. Upload [`assets/social-preview.png`](../assets/social-preview.png) manually:

1. Open your repository on GitHub and click **Settings** → **General**.
2. Scroll to **Social preview** and click **Edit** → **Upload an image...**.
3. Select `assets/social-preview.png` (`1280×640` PNG).
4. Verify unfurls using OpenGraph / X Card validators before Day 1 posting.

### Enable GitHub Pages for the Interactive Vault Explorer `[verified]`
[`docs/index.html`](index.html) is a zero-build static web app (Interactive Vault Explorer & live in-browser BM25/DAG routing playground) powered by [`docs/catalog-data.json`](catalog-data.json).

1. Go to **Settings** → **Pages**.
2. Under **Build and deployment**, set **Source** to **Deploy from a branch**.
3. Set **Branch** to `main` and **Folder** to `/docs`, then click **Save**.
4. Wait ~60 seconds for the Pages build to go green and verify the live URL (`https://<owner>.github.io/<repo>/`).
5. Protect the publishing branch (`main`) with deletion and force-push blocking `[general]` (covered in Section 4 below).

---

## 3. Mandatory Pre-Publish Safety Pass

Complete before making the repository public or posting externally:

```bash
# Scan full git history (not just HEAD) for leaked credentials or private keys
gitleaks detect --source . -v

# Check commit author metadata across full git history
git log --format="%h %an <%ae>" | sort -u

# Verify required community & legal files are non-empty
ls -lh LICENSE SECURITY.md CONTRIBUTING.md CHANGELOG.md
```

- Confirm zero private client data, internal hostnames, or local machine paths exist in git history.
- If you prefer not to expose a personal email in initial commit history, rewrite author metadata to GitHub's noreply address before public launch.
- Verify CI (`ci.yml`) and security scanning (`security-scan.yml`) pass green on `main`.

---

## 4. Seven GitHub UI Security Settings Checklist

All seven controls below are **owner-applied in GitHub Settings** (never auto-mutated by scripts). Read-only `gh api` audit commands are provided; any `403` or ambiguous `404` under a non-admin token must be treated as **`MANUAL`** (unchecked, needs admin verification), never as passed `[observed]`.

| # | Security Control | Recommended Setting | GitHub UI Click Path | Read-Only `gh api` Check |
| :-: | :--- | :--- | :--- | :--- |
| 1 | **Default Branch Ruleset (`main`)** | Enforcement `Active`; block **deletion**, block **force pushes** (`non_fast_forward`), require **pull request** before merging `[verified]` | **Settings** → **Rules** → **Rulesets** → **New branch ruleset** (target `main`) | `gh api repos/OWNER/REPO/rules/branches/main` |
| 2 | **Secret Scanning** | `enabled` (free on public repos) `[verified]` | **Settings** → **Code security** → **Secret protection** → **Enable** | `gh api repos/OWNER/REPO --jq .security_and_analysis` |
| 3 | **Push Protection** | `enabled` (blocks commits containing secrets before push) `[verified]` | **Settings** → **Code security** → **Push protection** → **Enable** | `gh api repos/OWNER/REPO --jq .security_and_analysis` |
| 4 | **Dependabot Alerts & Security Updates** | Both `enabled` `[verified]` | **Settings** → **Code security** → **Dependabot alerts** & **Dependabot security updates** | `gh api -i repos/OWNER/REPO/vulnerability-alerts` |
| 5 | **Private Vulnerability Reporting** | `enabled: true` (paired with [`SECURITY.md`](../SECURITY.md)) `[observed]` | **Settings** → **Code security** → **Private vulnerability reporting** → **Enable** | `gh api repos/OWNER/REPO/private-vulnerability-reporting` |
| 6 | **Actions Default `GITHUB_TOKEN`** | `default_workflow_permissions: read` and `can_approve_pull_request_reviews: false` `[verified]` | **Settings** → **Actions** → **General** → **Workflow permissions** → **Read repository contents and packages permissions** | `gh api repos/OWNER/REPO/actions/permissions/workflow` |
| 7 | **Fork PR Workflow Approval** | `first_time_contributors` or `all_external_contributors` (avoid `first_time_contributors_new_to_github`) `[verified]` | **Settings** → **Actions** → **General** → **Fork pull request workflows from outside collaborators** | `gh api repos/OWNER/REPO/actions/permissions/fork-pr-contributor-approval` |

---

## 5. Sequenced Launch Calendar (Day -3 to Day 14+)

Order matters: each stage produces the proof artifact the next channel links to `[general]`.

### Day -3 to Day 0 — Silent Polish & Trust Baseline
- [ ] Lock repository slug (`every-skill` vs `skill-orchestrator`) and verify all links in `README.md` and `docs/CATALOG.md`.
- [ ] Run full-history `gitleaks detect --source . -v` and confirm green GitHub Actions (`ci.yml`, `security-scan.yml`).
- [ ] Apply all **7 GitHub UI Security Settings** (Section 4).
- [ ] Upload `assets/social-preview.png` (`1280×640`) and enable GitHub Pages (`main` `/docs`).
- [ ] Apply the 119-char About description and 20 Topics.
- [ ] Cut annotated GitHub Release `v1.0.0` referencing [`CHANGELOG.md`](../CHANGELOG.md) and benchmark numbers.
- [ ] Pin the repository on your GitHub personal/org profile `[general]`.

### Day 1 — Owned-Domain Canonical Benchmark Write-Up `[observed]`
Publish a long-form technical post on a domain you own *before* any community post, then set GitHub **About → Website** to its URL. Structured benchmark tables on an owned domain are significantly more likely to be cited in comparison answers `[observed]`.

**Recommended Title:**
> *We Measured What Happens When You Link 100+ Coding Agent Skills (98.5% Upfront Token Overhead) — and Built a 124-Token Unlinked Vault Router*

**Article Outline:**
1. **The Problem:** Context-window tax, 1% listing-cap silent eviction, and unverified upstream `SKILL.md` supply-chain risk when linking 50–280 skills directly.
2. **Architecture:** Unlinked local vault (`~/.agents/skill-vault/`), single 124-token `SKILL.md` entrypoint, deterministic 20/80 BM25+TF-IDF + Kahn DAG wave scheduler, fail-closed `policy_gate.py`, and Linux `bwrap` / macOS Seatbelt sandboxing.
3. **Empirical Results Table (from [`benchmarks/BENCHMARKS.md`](../benchmarks/BENCHMARKS.md)):**
   - Upfront discovery tokens: **124** vs **8,484** at 100 skills (`-98.54%`, `68.4x`) and **25,787** at 281 primary (`-99.52%`, `208.0x`).
   - Routing (`141` queries): **97.6% Rank-1** (`122/125`), **100% negative recall** (`16/16`), **0 destructive FP**, **0.408 ms** mean / **0.754 ms** p95.
   - Policy Guard Replay (`1,162` cases across 5 host formats): **100.00% deny recall** (`359/359`), **100.00% ask recall** (`125/125`), **0.000% benign FP** (`0/678`), **0.0375 ms** mean / **0.0980 ms** p95.
4. **Honest Boundaries & Bugs Caught:** Include the 3 real `policy_gate.py` parser edge cases caught by the replay suite, the 3 Tier 2 routing misses (`grill-with-docs`, `implement`, `implement-spec`), and the distinction between deterministic local benchmarks vs LLM Tier 3 evals.
5. **Reproduce in 30 Seconds:** Exact `guard_replay.py` and `token_and_routing_bench.py` commands plus link to the live GitHub Pages Playground and repository.

### Day 2 to Day 3 — Ecosystem Directories, `skills.sh` Seeding & MCP Registries
- **`skills.sh` Leaderboard Seeding:** Share the 1-line `npx skills add <owner>/<repo> --skill skill-orchestrator` command in early developer threads; installs feed `skills.sh` telemetry automatically.
- **Claude Code Self-Hosted Marketplace:** Promote `/plugin marketplace add <owner>/<repo>` → `/plugin install skill-orchestrator`.
  - **Important Constraint `[observed]`:** The Claude Official Plugin Directory (`claude.ai/directory/manage`) rejects non-Verified org bundles that include `.py`/`.sh`/`.ts` scripts, shebangs, or command hooks, and locks `homepage`/`icon`/`license`/`keywords` on first submission. Use the self-hosted `.claude-plugin/marketplace.json` route to preserve full Python scripts and fail-closed hooks.
- **Multi-Harness Plugin Directories:** Submit native manifests to Cursor Marketplace (`.cursor-plugin/plugin.json`), Codex Marketplace (`.codex-plugin/plugin.json`), Gemini CLI Extensions (`gemini-extension.json`), `skillsmd.dev`, and `agentskills.io`.
- **Active MCP Registries (unlocked by `scripts/mcp_server.py` + `.mcp.json`):**
  - Prepare `server.json` (with `websiteUrl` pointing to your canonical write-up) and publish via `mcp-publisher` to the **Official MCP Registry**.
  - Submit and verify listings on **Glama**, **mcp.so**, **mcpservers.org**, and **Cursor Directory**.

### Day 4 to Day 6 — Staggered Native Community Launches `[observed]`
Space posts **24–48 hours apart** with unique, community-tailored copy (never cross-post identical promo text). Lead with the empirical finding and include the summary table inside the post body so readers get value without clicking; disclose authorship and link the canonical write-up once at the bottom.

1. **Day 4:** `r/ClaudeAI` — focus on 124-token vs 8,484-token discovery overhead, self-hosted `/plugin marketplace add`, and fail-closed `PreToolUse` hooks.
2. **Day 5:** `r/cursor` & `r/codex` (distinct posts tailored to `.cursor-plugin` / `.codex-plugin` and `.mcp.json`).
3. **Day 6:** `r/LocalLLaMA` — focus on local zero-dependency BM25+TF-IDF routing (`0.408 ms`), 1,162-case guard replay (`0.000%` benign FP), and OS sandboxing outside the LLM.
4. **Day 6 (Parallel):** X / Twitter thread leading with `assets/hero-demo.svg` (or rendered MP4/GIF) and `assets/before-after-tokens.svg`, linking the canonical write-up + GitHub Pages DAG playground.

> **Do NOT post promotional links to `r/programming` or standalone posts in `r/webdev`** `[observed]` — both remove self-promotional launches (`r/webdev` restricts technical shares to its weekly showcase thread).

### Day 7 to Day 10 — Show HN Launch `[general]`
Submit once early install feedback and edge cases from Days 2–6 are resolved (Hacker News only gives one shot per URL).
- **Optimal Window:** Tuesday–Thursday, **13:00–15:00 UTC** (8:00–10:00 AM US Eastern).
- **Title:**
  > `Show HN: Skill Orchestrator – 124-token vault router and fail-closed hooks for 240+ agent skills`
- **Target URL:** Repository root or canonical benchmark write-up (use `Show HN:` only when readers can immediately run the tool themselves).
- **First Comment:** Concise technical breakdown of why unlinked vault isolation beats direct skill linking, exact reproduction commands, and honest caveats.

### Day 10 to Day 12 — Canonical Cross-Posts `[general]`
- Cross-post the Day 1 write-up to **Dev.to** and **Hashnode** with `rel="canonical"` set to your owned-domain URL.
- Answer active questions on Claude Code, Cursor, Codex, and Gemini CLI forums/Discussions with concrete measurements and a single reference link.

### Day 14+ (or `>= 100` Stars) — Curated Awesome-Lists `[observed]`
Only submit after the repo has real stars, green CI, and a complete README (maintainers reject cold, thin launches):
- `hesreallyhim/awesome-claude-code` (use the repository's GitHub Issue submission template; enforces `>= 14 days` or `>= 100 stars` gate).
- `VoltAgent/awesome-agent-skills` (PR following entry format).
- `ComposioHQ/awesome-claude-skills` (PR).
- `sickn33/agentic-awesome-skills` (PR).
- `punkpeye/awesome-mcp-servers` (PR for the 5-tool zero-dependency stdio MCP server).

---

## 6. Anti-Patterns to Avoid `[general]`

- Never buy stars or participate in star-for-star swaps.
- Never cross-post identical promotional copy across subreddits.
- Never treat `llms.txt` as a discovery strategy `[observed: cited field studies found ~97% receive zero AI-agent requests]`.
- Never claim unverified ranking rules for GitHub Search; track traffic deltas across 14-day snapshots in **Insights → Traffic** (GitHub drops older traffic history).
- Keep the exact same maintainer name and attribution line across the README, canonical write-up, and registry profiles.

---

## 7. Owner-Only Manual Action Summary

Actions that cannot be automated from code and must be executed by the repository owner:
1. Finalize GitHub repository slug (`every-skill` vs `skill-orchestrator`) before Day 1.
2. Run full-history `gitleaks` check and confirm commit author email privacy.
3. Configure all **7 GitHub UI Security Settings** (Section 4).
4. Apply About description, 20 Topics, Website URL (after Day 1 post), and upload `assets/social-preview.png` (`1280×640`).
5. Enable GitHub Pages (`main` `/docs`) and pin the repository on your profile.
6. Publish the canonical write-up on an owned domain and execute the Day 2–14+ directory/MCP registry submissions under your authenticated accounts.
