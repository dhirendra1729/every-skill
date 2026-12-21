# Research Protocols: Live SERP, Competitors, and First-Party Telemetry

Loaded by Phase 2 Tracks C and D. These are repeatable empirical procedures, not
vibes. Every protocol names its data source, its exact query recipe, its output
schema, and its cost guardrail. When a connector is absent, the protocol's rows are
`UNMEASURED` with the dependency named. Never fill the gap with an estimate.

Routing rule: answer every research question with the highest-authority,
lowest-cost connector available. First-party data (GSC, GA4, Bing) beats third-party
estimates; free beats metered.

---

## Protocol C1: SERP Reverse-Engineering (SXO Consensus)

Run on every target keyword cluster or priority commercial URL.

1. Pull the live top 10 organic results plus visible SERP features (AI Overviews,
   People Also Ask, Shopping, Local Pack, Video) for each query.
2. Classify every ranking URL by **page format**: interactive tool, comparison
   matrix, category/collection, product detail, tutorial, documentation,
   forum/UGC.
3. Classify every ranking domain by **competitor role**: aggregator to get listed
   on, informational publisher owning the demand, or direct competitor you can
   realistically outrank.
4. Calculate page-type share across the top 10:
   - **> 60%**: strong intent consensus. Match the dominant format
     architecturally; a different format will not rank.
   - **40-60%**: mixed intent. Match the plurality format and cover the secondary
     intent in-page.
   - **< 40%**: fragmented intent. A stronger differentiated format can win.
5. Price commercial landing-page priorities from advertiser CPC where a keyword
   connector exists: high CPC on a query signals commercial value worth a
   dedicated page.

Output: `research/serp-consensus.csv` with columns
`query, position, url, domain, page_format, competitor_role, serp_features, notes`
plus a per-cluster summary row giving the page-type share and the consensus call.

---

## Protocol C2: Competitor Bucketing

Sort every SERP competitor into three strategic buckets before recommending any
content work:

- **Aggregators to get listed on** (directories, marketplaces, review platforms):
  the play is submission or partnership, not outranking.
- **Informational publishers** owning informational demand: the play is
  differentiated depth, original evidence, and format upgrade.
- **Direct competitors you can outrank**: the play is head-to-head page quality,
  internal linking, and authority building.

Never recommend "write a better article" against an aggregator-dominated SERP.

---

## Protocol D1: First-Party Opportunity and Anomaly Mining (GSC + GA4)

Run whenever GSC and GA4 are connected. Span 3-16 months of data and always
exclude the last 2-3 unsettled days. Extract exactly four views:

**(a) Striking-distance quick wins.** Non-brand queries averaging positions 4-20
with at least 100 impressions. Filter out queries longer than 80 characters and
prompt/ID-like strings (they are noise and LLM prompt leakage, not demand).

**(b) Keyword cannibalization.** Queries where clicks and impressions split across
two or more competing URLs on the site. One intent, one owner URL: pick the owner,
301 or canonical the rest, and retarget internal links.

**(c) AI Overview decoupling.** Informational and question-style queries (how, why,
what is, vs, or six-plus words) where impressions and average position rose while
CTR dropped. Cross-check against Search Console's Generative AI Performance
report and live SERP checks before attributing the CTR loss to AI Overviews;
seasonality and SERP-feature changes produce the same signature.

**(d) Ordered traffic-drop triage.** Always in this order; never skip ahead:

1. GA4-versus-GSC tracking integrity (5 minutes: are both still collecting?).
2. 301/308 redirect status on the top losing old URLs.
3. Leftover staging `noindex`, `X-Robots-Tag`, robots.txt blocks, or staging
   canonicals reaching production.
4. Lost template metadata, headings, internal links, or schema (diff templates
   against the pre-drop versions).
5. Core Web Vitals regressions (field data).
6. Only lastly: seasonality (Google Trends) or a core update.

---

## Protocol D2: Entity and Information-Gain Mapping

Run before drafting or rewriting any page.

1. Inventory core and related entities from Knowledge Graph/Wikidata, People Also
   Ask trees, competitor hubs, and the repository's own product docs.
2. Assign strictly one owner URL per intent. Two pages owning one intent is
   cannibalization by design.
3. Audit existing copy against Google's "Who, How, and Why" framework and
   non-commodity content guidance: require verifiable first-hand evidence
   (proprietary data, real benchmarks, original code or screenshots, dated
   sources, linked author credentials) rather than rephrased consensus summaries.

---

## Protocol D3: Bing and Copilot Grounding Loop

Run when Bing Webmaster Tools is connected. Especially relevant for desktop B2B
sites: industry reporting citing August 2026 StatCounter data placed Bing at
12.82% of US desktop search versus Google's 81.99% (BENCHMARK), and Microsoft
confirmed Copilot runs on Bing's crawl, index, and ranking foundation (OFFICIAL).

1. Export Grounding Query-Page Mapping from Bing's AI Performance report (public
   preview February 10, 2026; expanded June 2026 with Intents, Topics, Citation
   Share, Compare). Microsoft notes the data is sampled and that citations do not
   represent clicks, traffic, or rankings.
2. Bucket target pages into three workflows:
   - **Top-20 ranked and cited:** protect freshness; keep the cited facts current.
   - **Top-20 ranked but uncited:** tighten direct lead answers and clean HTML
     structure so answers are extractable.
   - **Unranked:** build or expand coverage.
3. Use IndexNow for deploy-time submission of changed/deleted URLs (see connector
   table for limits).

---

## Connector Economics and Guardrails (Late 2026)

Every SEO data API carries operational traps that quietly distort analysis. Honor
these explicitly.

### Google Search Console (first-party, free)

- Connectors: community MCPs (`saurabhsharma2u/search-console-mcp`,
  `kkvlabs/ga4-gsc-mcp`, `FlorianBruniaux/google-search-console-mcp`). Google
  ships no official GSC MCP.
- Search Analytics API: free; 1,200 QPM per site; 16-month retention; max 25,000
  rows per request (defaults to 1,000 if `rowLimit` is omitted, so always set it
  explicitly) and 50,000 rows per day per search type.
- Exclude the last 2-3 unsettled days from every window.
- Grouped rows never sum to totals because Google omits rare anonymized queries.
  Request each grouping directly rather than summing groups.
- URL Inspection API: hard 2,000 queries per day / 600 QPM per site, no
  quota-increase process. It reports indexed state, not live indexability.
  Restrict to sampled priority URLs; segment large sites via folder-level
  properties.

### Google Analytics 4 (first-party, free)

- Connectors: the official open-source `googleanalytics/google-analytics-mcp`
  (read-only by default), Google's hosted `analyticsdata.googleapis.com/mcp/v1`,
  or the bundled `ga4-gsc-mcp`.
- Data-model traps (BENCHMARK: Windsor.ai September 2026 MCP audit):
  - `hostname` is stored per event, not per session. Always match host before
    joining on landing-page path.
  - Roughly 19% of organic sessions showed `(not set)` landing pages.
  - Cookie declines and ad blockers produced 0.8-0.9 GA4 sessions per GSC click.
    Never treat GSC clicks and GA4 sessions as interchangeable.

### Bing Webmaster Tools and IndexNow

- Connectors: combined `ga4-gsc-mcp` / `search-console-mcp`, or claude-seo's Bing
  extension.
- AI Performance report: public preview February 10, 2026; expanded June 2026
  (Intents, Topics, Citation Share, Compare). Surfaces Copilot/Bing AI citations
  and Grounding Query-Page Mapping. Data is sampled; citations are not clicks,
  traffic, or rankings.
- IndexNow reaches Bing, Yandex, Seznam, Naver, Yep, Amazon, and Internet Archive
  (not Google). Caps: 10,000 URLs per request; at least 5 minutes between
  resubmissions of the same URL; draws from crawl quota. Stream changed/deleted
  URLs on deploy rather than bulk-resubmitting the whole site.

### SERP, keyword, and backlink data (metered)

- Connectors: official `dataforseo/mcp-server-typescript` (89 tools),
  `every-app/open-seo` MCP, or official remote Ahrefs / Semrush MCPs.
- **DataForSEO:** $0.60-2.00 per 1k SERPs ($1 trial, $50 non-expiring floor).
  Official limit 10,000 RPM general and 30 simultaneous requests on OnPage,
  Backlinks, Trends, Content Analysis, and AI Optimization APIs. Watch the 5x
  search-operator multiplier (`site:`), the +$0.002 async AI Overview fee, and
  failed Live calls still being billed (BENCHMARK: 6 of 22 Live calls failed in
  GoLogin's October 2026 test).
- **Ahrefs MCP:** 50-unit call minimum (cached calls free). Lite ($129/mo, 200k
  units) silently caps exports at 100 rows per request (250 Standard, 500
  Advanced), and the terms bar calling the MCP from custom scripts.
- **Semrush MCP:** Starter ($199/mo) includes 50k units/mo with no top-ups below
  Advanced/Business; traffic data requires the Trends API.
- Cross-vendor volume divergence is normal (BENCHMARK: 260 vs 390 searches/mo on
  identical keywords in RankBuddy's comparison). Use third-party metrics for
  relative prioritization only, never as absolute demand.

### Local rendering, crawling, and performance

- SEOmator CLI (`@seomator/seo-audit`, 398 rules): use `--format llm` XML. In
  SEOmator's November 2026 homepage benchmark without browser rendering, the XML
  output weighed 38.6 KB versus 209.5 KB raw JSON, an 81.6% payload reduction
  preserving every issue, affected URL, and fix suggestion (BENCHMARK). The
  SEOmator MCP blocks private/localhost IPs by default unless launched with
  `--allow-private`.
- Google `chrome-devtools-mcp` (Apache-2.0, Chrome only): real performance traces
  (`performance_start_trace`), CrUX checks, `lighthouse_audit`. Pass `--slim` to
  reduce schema token overhead and `--no-usage-statistics
  --no-performance-crux` for private staging URLs.
- Microsoft `@playwright/mcp`: cross-browser WebKit/Firefox validation and
  explicit element assertions.
- Unlighthouse / `@lhci/cli` for Lighthouse CI budgets; `lychee` for offline link
  checking; Screaming Frog ($279/yr) as the paid CLI/MCP fallback.

### Phase 1 budget gate recipe

Before any metered call, state in `plan.md`: provider, endpoint, row ceiling,
estimated unit cost, and the decision the data will change. One plain-English
request can chain four or five paid lookups (volume, difficulty, SERP, competitor
rankings, backlinks); the ceiling applies to the whole chain, not each call.
