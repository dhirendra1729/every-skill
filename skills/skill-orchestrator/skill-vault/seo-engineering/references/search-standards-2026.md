# Search Standards 2026: Verified Rules and the Myth Filter

Loaded in Phases 3 and 4. This file is the rejection list for outdated SEO folklore
and the acceptance test for every proposed finding. LLM weights retain years of
retired playbooks; validate every ledger row against the tables below before it
ships.

Provenance labels used throughout:

- **OFFICIAL**: stated in first-party documentation (Google Search Central, Bing
  Webmaster Guidelines, Microsoft) as of late 2026.
- **BENCHMARK**: measured by a named third-party study or vendor report. Treat as
  directional evidence, not a platform guarantee. Figures are carried as published;
  re-verify before quoting them to a client.

---

## 1. Structured Data and Rich Results

### Enforce: a 3-tier durability architecture

- **Tier 1, core entities:** `Organization`, `Person`, `Article`, `Product`,
  `LocalBusiness`. Stable, long-lived, worth marking up everywhere they apply.
- **Tier 2, connected `@graph`:** link entities across blocks and pages via stable
  `@id` references so the graph resolves as one connected structure instead of
  orphaned islands.
- **Tier 3, active rich-result features:** `Product`/`MerchantListing` (use
  `Certification`, which replaced the phased-out `EnergyConsumptionDetails`),
  `VideoObject` with `creator`, physical public `Event`, `Review`,
  `BreadcrumbList`. Only mark up features Google still renders.

All markup must match visible page content. Markup that describes content the user
cannot see is a spam-policy violation, not an optimization. (OFFICIAL)

### Reject: retired rich-result targets

| Feature | Status |
|---|---|
| `FAQPage` rich results | Permanently removed May 7, 2026; documentation and the Search Console report removed June 2026. Never promise FAQ snippets. (OFFICIAL) |
| `HowTo` rich results | Retired September 2023. (OFFICIAL) |
| `WebSite` + `SearchAction` sitelinks search box | Retired November 2024. (OFFICIAL) |
| Course Info, ClaimReview, Estimated Salary, Learning Video, SpecialAnnouncement, Vehicle Listing, Book Actions feed tool | Phased out across 2025-2026. (OFFICIAL) |

Finding template that suggests targeting any of these = auto-reject in Phase 3.
`validate_schema.py` flags their `@type`s in existing markup.

---

## 2. AI Search (AI Overviews and AI Mode)

### Enforce

Per Google's May 2026 AI Optimization Guide and the November 24, 2026 Attribution
and Controls documentation (OFFICIAL):

- Eligibility for AI Overviews and AI Mode rests on standard crawlability,
  indexing, and snippet eligibility. The existing controls apply:
  `nosnippet`, `data-nosnippet`, `max-snippet`, `noindex`, plus Search Console's
  Search generative AI opt-out.
- Win visibility through query fan-out topical depth and corroborated,
  non-commodity content: pages that add verifiable first-hand evidence
  (proprietary data, real benchmarks, original code or screenshots, dated sources,
  linked author credentials), not rephrased consensus.
- Measurement: use Search Console's Generative AI Performance reporting (rolled
  out worldwide August 31, 2026; expanded December 1, 2026 with clicks, CTR, AI
  query groups, impression share, and the `googsrc=ai-uk` UK attribution
  parameter) plus live SERP checks. (OFFICIAL)

### Reject

- Chopping prose into tiny artificial "AI chunks" as a ranking tactic.
- Adding "special GEO schema" claimed to feed AI answers. No such schema class
  exists in Google documentation.
- Trusting third-party tools that claim direct visibility into Google's internal AI
  ranking systems.

---

## 3. llms.txt

Treat `llms.txt` strictly as an optional developer-documentation convenience for
coding agents. Never schedule it as an SEO or AI-search citation task.

- Google clarified in June 2026 that Google Search ignores `llms.txt`: it neither
  helps nor harms. (OFFICIAL)
- Third-party correlation work by SE Ranking reported zero citation lift across
  roughly 10% domain adoption. (BENCHMARK)

---

## 4. AI Crawler Access and Governance

Manage three distinct bot classes deliberately. A single "block AI" robots.txt line
is always wrong.

| Class | Bots | What blocking does |
|---|---|---|
| Search / citation | `Googlebot`, `Bingbot`, `OAI-SearchBot`, `Claude-SearchBot`, `PerplexityBot` | Removes the site from search indexes and AI answers that cite sources. Almost never what the site owner wants. |
| Live user fetchers | `ChatGPT-User`, `Claude-User`, `Perplexity-User` | Stops real-time page fetches when a user asks an assistant about the page. No training implication. |
| Training | `GPTBot`, `Google-Extended`, `ClaudeBot`, `CCBot` | Opts out of model training / non-search grounding. |

Key distinctions (OFFICIAL unless noted):

- Blocking `GPTBot` does NOT opt out of ChatGPT Search citations; those are
  governed by `OAI-SearchBot`.
- Blocking `Google-Extended` limits training and non-search grounding without
  harming Google Search or AI Overviews eligibility.
- Google treats Cloudflare's `Content-Signal` robots.txt lines as unsupported
  syntax and ignores them (no crawl penalty; they may still record legal TDM
  reservations in the EU). Content-Signal lines alone do not block AI crawlers.
- Google plans early-2027 support for the IETF AIPREF vocabulary
  (`__usage_ai-training`). Microsoft's separate AI Training/Grounding controls
  begin taking effect February 1, 2027.
- Always audit the Cloudflare WAF / AI Crawl Control layer: default managed rules
  can silently lock out desired search crawlers even when robots.txt is correct.
- Rendering reality: Googlebot, Bingbot, and Applebot execute JavaScript (Google
  renders in a second wave; Bing warns against hiding critical content behind
  client-side rendering). Independent AI crawlers rely predominantly on the raw
  initial HTML response. (OFFICIAL + BENCHMARK mix, see section 6.)

`audit_directives_and_i18n.py` reports the per-class robots policy as a matrix so
each class is a conscious decision, not an accident.

---

## 5. Spam Policies and Scaled Content

Audit code and templates against Google's method-neutral policies (OFFICIAL):

- **Scaled Content Abuse:** judged by whether pages add genuine user value,
  regardless of human or AI authorship. "A human reviewed it" does not legitimize
  thin variable-swapped templates.
- **Doorway Abuse:** multiple near-duplicate pages or sites targeting slightly
  different queries that funnel users to the same destination.
- **Site Reputation Abuse:** third-party content hosted on a domain to exploit its
  ranking signals.
- **Back Button Hijacking:** enforced June 2026. The November 23, 2026 FAQ
  confirmed coverage across Discover and social browser visits, while allowing
  third-party ad scripts unless a page actually hijacks back navigation. Audit any
  injected ad or affiliate code that traps the browser back button.

Reject: AI-content detectors as Google penalty proxies (Google does not use them);
the assumption that any numeric "uniqueness score" is an official Google constant
(official policy is qualitative; numeric thresholds are industry benchmarks, see
`migrations-and-pseo.md`).

---

## 6. Rendering Architecture and Payload Limits

### The 2 MB ceiling (OFFICIAL)

Google's February 2026 Googlebot documentation: Googlebot stops fetching HTML and
individually referenced CSS/JS resources after the first **2 MB of uncompressed
data** (64 MB for PDFs). Oversized client bundles or massive serialized RSC/JSON
blobs embedded early in the HTML can truncate body copy, links, or JSON-LD past
the ceiling. `diff_raw_vs_rendered.py` flags any uncompressed HTML response over
2 MB.

### Do AI crawlers render JavaScript? (BENCHMARK, note data vintage)

- The largest public crawl-log measurement remains Vercel's December 2024 network
  analysis (569M GPTBot requests and 370M Claude requests in one month): GPTBot
  downloaded `.js` files on 11.5% of requests and ClaudeBot on 23.8%, without
  executing any of them; both hit 404 responses on roughly 35% of fetches versus
  8% for Googlebot.
- No provider has re-run a study at that scale in 2026. searchVIU's smaller
  single-page test (December 2025) directionally corroborated it: only Gemini
  executed JavaScript on a direct live fetch, while Perplexity and Google AI Mode
  picked up JS-rendered text only after background indexing.
- Design rule: anything that must be seen by an AI crawler must be in the raw
  initial HTML. Anything that must be seen by Google can rely on rendering, but
  with second-wave delay.

### Field-first Core Web Vitals (OFFICIAL thresholds)

Google assesses CWV at the 75th percentile of real-user CrUX page loads over 28
days, separately for mobile and desktop:

| Metric | Good threshold |
|---|---|
| LCP | <= 2.5 s |
| INP | <= 200 ms |
| CLS | <= 0.1 |

A single failing metric fails the entire URL group. A clean synthetic Lighthouse
score is not evidence of field performance. Inspect field data (mobile first, via
CrUX / Search Console) before lab traces.

Framework pass-rate context (BENCHMARK): an agency analysis of September 2026
HTTP Archive mobile origins reported 71.1% CWV pass rates on Astro and 71.3% on
Webflow versus 48.3% on WordPress and 35.7% on Next.js. Use as directional
context for stack conversations, never as a verdict on a specific site.

The three highest-leverage code fixes, in order:

1. Declare explicit `width` and `height` on every image and embed (eliminates CLS).
2. Render the above-the-fold LCP image in the initial HTML with
   `fetchpriority="high"`. Never `loading="lazy"` or a JS `data-src` swap on the
   LCP element.
3. Defer or prune main-thread-blocking third-party scripts (chat widgets, tag
   managers, analytics) hurting INP.

After every performance deploy, log a 28-day CrUX re-check in
`refresh_targets.md`.

### Agent-readiness pass (Track A addition)

Google's May 2026 AI Optimization Guide and web.dev's April 2026 UX guidance
address autonomous browser agents that navigate via screenshots, DOMs, and
accessibility trees. For templates with interactive elements, check:

- Native semantic controls (`<button>`, `<a>`, `<input>`) instead of clickable
  `<div>`/`<span>`; explicit `role` and `tabindex="0"` only when unavoidable.
- A `<label for="...">` binding on every form control.
- Zero transparent "ghost overlays" masking interactive nodes.
- Clickable targets exceeding 8 square pixels.
- Consistent CTA placement across equivalent templates.
- For transactional commerce: readiness for Chrome's emerging WebMCP origin trial
  and the Universal Commerce Protocol (ucp.dev).

---

## 7. Myth-Filter Quick Table

Run every Phase 3 finding through this table before it enters the ledger.

| Proposed finding or action | Verdict |
|---|---|
| Add FAQPage schema to win rich results | REJECT: retired May 7, 2026 |
| Add HowTo schema for snippets | REJECT: retired September 2023 |
| Publish llms.txt to improve AI visibility | REJECT as an SEO task: Google ignores it; optional dev-docs convenience only |
| Block GPTBot to opt out of ChatGPT Search | REJECT: wrong bot; ChatGPT Search uses OAI-SearchBot |
| Chunk content into AI-sized fragments | REJECT: no official basis; invest in topical depth and evidence |
| Buy an "AI visibility score" from a third-party tool | REJECT: no tool has visibility into Google's internal AI ranking |
| Keep content above the 2 MB uncompressed mark | ENFORCE: Googlebot fetch ceiling |
| Trust a 95+ Lighthouse score as CWV proof | REJECT: field CrUX p75 over 28 days is the standard |
| Mark up content not visible on the page | REJECT: spam-policy violation |
| Treat Content-Signal robots.txt lines as AI blocking | REJECT for Google: unsupported syntax, ignored |
