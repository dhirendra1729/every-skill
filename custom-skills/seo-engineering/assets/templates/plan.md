# SEO Engineering Plan (Phase 1 approval artifact)

Fill this in Phase 0, present it in Phase 1, and get explicit confirmation before
spending paid API credits or mutating files. Delete bracketed guidance as you go.

## Scope

- **Target domain(s):** [production origin; staging origin if different]
- **Repository:** [path or URL]
- **Business goal:** [one sentence: what decision or outcome this audit serves]
- **Mode:** `read-only` | `fix`
- **Depth tier:** `quick` | `standard` | `deep`  [see SKILL.md depth table]
- **Framework fingerprint:** [from capabilities.json / fingerprint_repo.py]
- **Loaded playbook:** [references/framework-<stack>.md, exactly one]

## Capability Probe Results

| Capability | Available? | If missing, checks left UNMEASURED |
|---|---|---|
| Production build runs locally |  | Build-level diffs, pre_deploy_diff |
| Live/staging URL reachable |  | Raw-vs-rendered, live crawl |
| Playwright / headless browser |  | Rendered-DOM comparison |
| lychee |  | Second-opinion link checking |
| SEOmator CLI |  | 398-rule crawl, score caps |
| GSC connector |  | All first-party query data |
| GA4 connector |  | Session behavior, tracking integrity |
| Bing WMT connector |  | Copilot grounding loop |
| DataForSEO / OpenSEO / Ahrefs / Semrush |  | SERP consensus, volumes, backlinks |

## API Budget Gate

Metered calls only. One plain-English request can chain four or five paid
lookups; the ceiling applies to the whole chain.

| Provider | Endpoint / tool | Row ceiling | Est. cost | Decision this data changes |
|---|---|---|---|---|
|  |  | 20-50 rows default |  |  |

**Total estimated spend:** [amount]  **Approved by:** [name, date]

## Track Plan (Phase 2)

- Track A (repo static audit): [routes/components in scope]
- Track B (build/live crawl): [URL set, max 100 for standard]
- Track C (SERP/competitor): [keyword clusters, max N queries]
- Track D (telemetry): [date window, excluding the last 2-3 unsettled days]

Sub-agent ID ranges: Track A F001-F099, Track B F100-F199, Track C F200-F299,
Track D F300-F399.

## Stop Conditions

- [Stop condition 1, e.g. "stop after the P0 blocker is verified fixed"]
- [Stop condition 2, e.g. "no more than 2 remediation slices without re-approval"]

## Out of Scope

- [Anything explicitly excluded, e.g. paid search, social, content rewrites]
