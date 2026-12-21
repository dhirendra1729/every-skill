# Migrations, Redesigns, and Programmatic SEO

Loaded only for redesigns, domain/platform migrations, or programmatic-scale work.
Everything here assumes the 8-phase pipeline is running; this file sharpens Phases
2-6 for those two scenarios.

---

## Part 1: Redesign and Migration Triage

### The 48-hour post-launch triage order

When traffic drops after a redesign or migration, diagnose in this exact order.
Each step is cheap; the expensive mistake is skipping ahead.

1. **Tracking integrity (5 minutes).** Confirm GA4 and GSC are both still
   collecting. A dropped analytics snippet masquerades as an SEO collapse.
2. **Redirect status on top losing old URLs.** Every previously ranking URL must
   return a single 301/308 to its closest equivalent. Check for chains, loops,
   302s, meta-refresh "redirects," and 200s on old URLs that should have moved.
3. **Staging leakage.** Leftover `noindex` meta or `X-Robots-Tag` headers,
   robots.txt blocks, or canonicals pointing at the staging host reaching
   production.
4. **Lost template assets.** Diff new templates against the pre-migration
   versions: titles, meta descriptions, headings, internal link blocks, schema,
   hreflang.
5. **Core Web Vitals regression** in field data (CrUX, mobile first).
6. **Only lastly:** seasonality (Google Trends) or a core update.

### 301 redirect mapping

- Map every old URL to exactly one new URL by closest topical equivalent. Never
  mass-redirect everything to the homepage; Google treats irrelevant catch-all
  redirects as soft 404s.
- One hop only. Chain old -> intermediate -> new by rewriting the first hop's
  target.
- Preserve the path hierarchy where possible; a URL that keeps its slug keeps its
  signals.
- Ship the map as `redirect-map.csv` (`old_url, new_url, status, notes`), implement
  at the host/CDN layer (fastest, framework-independent), and verify every row
  returns 301/308 with a single hop before launch. Re-verify 48 hours after.
- Keep redirects live for at least a year; signals transfer slowly on
  low-crawl-frequency URLs.

### Pagination rules

- `?page=n` (or path-equivalent) must be unique, crawlable URLs. Never paginate
  with `#` fragments; fragments are not sent to the server and are invisible to
  crawlers.
- Every paginated page needs a self-referencing canonical (not a canonical to page
  1) and sequential `<a href>` links to adjacent pages.
- Do not rely on `rel="next"`/`rel="prev"`; Google has ignored them for years, but
  sequential links remain the crawl path.

### Faceted navigation policy

Faceted URLs are the top crawl-waste source on catalog sites. Policy:

- Use `&` separators and a fixed parameter order so equivalent filter combinations
  resolve to one URL.
- Return a real 404 on empty result states; never render a thin "no products"
  page as 200.
- Never combine a robots.txt block with `noindex` on the same URL set: blocked
  pages cannot be crawled, so the `noindex` is never seen and the URLs can still
  index as bare links. Pick one mechanism per URL set.
- Decide per facet: indexable (search demand exists, unique inventory) vs
  crawlable-but-noindexed vs blocked. Write the decision matrix into the plan.

### Hreflang cluster graphs

For multi-locale sites, verify the cluster as a graph, not as individual tags:

- **Bidirectionality:** if A links to B as an alternate, B must link back to A.
  One-way clusters are dropped.
- **Self-reference:** every page lists itself in its own hreflang set.
- **Absolute URLs**, HTTPS, returning 200.
- **Valid codes:** ISO 639-1 language, optional ISO 3166-1 alpha-2 region.
- **`x-default`** present, pointing at the locale chooser or primary locale.
- **Same-locale self-canonicals:** the `/fr/` page canonicals to `/fr/`, never to
  `/en/`. A cross-locale canonical contradicts the hreflang cluster and wins.

`audit_directives_and_i18n.py` builds the cluster graph and reports each of these
as a separate check.

---

## Part 2: Programmatic SEO Quality Gates

Load this whenever the user asks to generate or audit programmatic templates
(integration pages, regional service pages, catalog comparisons). Enforce all five
gates before allowing bulk route generation.

**Epistemic boundary.** Google's official Scaled Content Abuse and Doorway Abuse
policies are qualitative and method-neutral: they judge whether pages add genuine
user value regardless of human or AI authorship. The numeric thresholds below are
industry compliance benchmarks and vendor CI gates, not official Google constants.
Label them as benchmarks whenever you cite them.

### Gate 1: Opportunity

Verify every generated URL targets a distinct search intent not already owned by
an existing page. Run the SERP consensus protocol
(`research-protocols.md`, C1) per template family, not per row. If the SERP for
the pattern is aggregator-dominated, stop and report; generated pages will not
displace aggregators.

### Gate 2: Data Completeness

Require real, structured per-row evidence: prices, specifications, dates,
proprietary metrics. Refuse to generate pages for sparse rows. Never let the
model fabricate missing attributes; a fabricated spec on 2,000 pages is a scaled
trust failure, not content.

### Gate 3: Uniqueness and Generation

- **Variable-removal test:** strip the interpolated entity names from two sibling
  pages. Substantive entity-specific content must remain. If the pages collapse
  into the same boilerplate, the template fails.
- **Uniqueness ratio (BENCHMARK):** practitioner compliance frameworks flag pages
  below a 30-40% uniqueness ratio as high-risk.
- **Similarity gates (BENCHMARK):** vendor CI gates (for example Search Atlas's
  2026 programmatic gate) reject sibling sections with cosine similarity >= 0.85
  or identical shared boilerplate sentences.

### Gate 4: Automated QA

Confirm, mechanically, on a sample of generated URLs: unique titles,
self-referencing canonicals, valid schema (`validate_schema.py`), at least one
contextual internal link from a hub page (`audit_link_graph.py`), and exclusion of
quarantined `noindex` pages from XML sitemaps.

### Gate 5: Pilot and Lifecycle Pruning

- Ship an initial controlled cohort: industry practice recommends 500-2,000 pages
  or staggered rollouts rather than an overnight spike (BENCHMARK).
- Track Search Console indexation for 60-90 days. An indexed ratio under 40%
  relative to discovered / crawled-not-indexed URLs indicates failing quality
  thresholds (BENCHMARK) and triggers pruning or consolidation before scaling
  further.
- Log the cohort, its ship date, and the 60/90-day re-check dates in
  `refresh_targets.md`. Pruning is a normal lifecycle stage, not an admission of
  failure.

---

## Part 3: Migration Runbook Checklist

Condensed sequence for a full redesign or platform migration:

1. Pre-launch: crawl the old site; freeze the URL inventory; build
   `redirect-map.csv`; snapshot baseline HTML with `pre_deploy_diff.py
   --snapshot`; record 90-day GSC baselines for the top 100 queries and pages.
2. Staging: verify redirects one-hop on staging; run all six scripts against the
   staging build; confirm staging itself stays noindexed AND the noindex is in
   the launch removal checklist.
3. Launch: deploy redirects at the host layer in the same release as the new
   site; submit the new XML sitemaps; stream changed URLs via IndexNow.
4. 48 hours: run the triage order above; verify a sample of top old URLs 301
   correctly; check GSC for crawl errors and index coverage shifts.
5. 28 days: CrUX field-data re-check; log results in `refresh_targets.md`.
6. 60-90 days: indexation and ranking stabilization review; prune or fix losers.
