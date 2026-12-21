# Framework Playbook: WordPress / CMS

Load when `fingerprint_repo.py` detects `wp-config.php`, `wp-content/`, or a
WordPress login/admin path.

## Fingerprint Signals

- `wp-config.php`, `wp-content/themes/`, `wp-content/plugins/`.
- Active SEO plugin directory: `wordpress-seo` (Yoast), `seo-by-rank-math`,
  `all-in-one-seo-pack`, `seopress`.
- Theme: block theme (`theme.json`) vs classic (`functions.php`, template files).

## Rendering Model in One Paragraph

WordPress renders server-side, so content reaches crawlers. The characteristic
failures are index bloat from auto-generated archives, multiple plugins fighting
over canonicals and schema, robots.txt blocking the assets Google needs to render,
and the staging "Discourage search engines" toggle shipping to production.

## Trap Table

### W1. Auto-generated archives inflating index bloat

**Symptom:** tag archives, single-author archives, date archives, and media
attachment pages outnumber real content; thin pages absorb crawl budget and
create duplicate-content clusters.

**Fix:** assign canonical and schema output to ONE SEO plugin (Yoast or Rank Math,
not both), then:

- Set thin author, date, and redundant tag archives to `noindex, follow` (or
  disable unused taxonomies entirely).
- Redirect media attachment pages to the parent post or the file itself.
- Exclude all noindexed archives from the XML sitemaps.

### W2. Multiple plugins/themes emitting conflicting canonicals or duplicate JSON-LD

**Symptom:** two `<link rel="canonical">` tags with different values; two
`Article` JSON-LD blocks from theme + plugin.

**Detect:** fetch raw HTML and count canonical tags and JSON-LD blocks;
`validate_schema.py` flags duplicate entity collisions.

**Fix:** one owner for SEO output. Disable schema/canonical features in the theme
and every plugin except the chosen SEO plugin.

### W3. robots.txt blocking rendering assets

**Symptom:** `Disallow: /wp-includes/` or `Disallow: /wp-content/themes/` blocks
the CSS/JS Google needs to render and validate the page.

**Fix:** allow rendering assets; a sane baseline:

```
User-agent: *
Disallow: /wp-admin/
Allow: /wp-admin/admin-ajax.php
Disallow: /?s=
Disallow: /search/

Sitemap: https://www.example.com/sitemap_index.xml
```

Never block `/wp-content/uploads/` (images) or theme/plugin asset paths.

### W4. Staging "Discourage search engines" left checked

**Symptom:** site-wide `noindex` after a migration from staging. Traffic falls off
a cliff.

**Detect:** fetch the homepage; look for `<meta name="robots" content="noindex">`;
also check Settings > Reading via the admin or the `blog_public` option:

```bash
wp option get blog_public   # must print 1 in production
```

**Fix:** set `blog_public = 1`, then re-submit the sitemap in Search Console.
This is a P0 score-capping blocker; fix it before any other work.

### W5. Plugin/theme updates silently resetting SEO configuration

**Symptom:** a previously fixed canonical/noindex setup regresses after an update.

**Fix:** export the SEO plugin settings; add the raw-HTML checks
(`diff_raw_vs_rendered.py`, `validate_schema.py`) to a scheduled monitor
(`refresh_targets.md`) so regressions surface within days, not quarters.

### W6. Performance drag from plugin stacks

**Symptom:** LCP and INP failures from slider, popup, and page-builder plugins;
WordPress mobile CWV pass rates lag (BENCHMARK: 48.3% on September 2026 HTTP
Archive mobile origins, versus 71.1% Astro).

**Fix:** the field-first CWV sequence in `search-standards-2026.md`: explicit
image dimensions, LCP image in initial HTML with `fetchpriority="high"` (never
lazy), and pruning or deferring main-thread-blocking third-party scripts. Audit
the plugin list against actual usage; remove, do not just deactivate-test.

## Launch Checklist

- [ ] Exactly one SEO plugin owns canonicals, schema, and sitemaps.
- [ ] Thin archives `noindex, follow` and excluded from sitemaps.
- [ ] robots.txt allows rendering assets and uploads.
- [ ] `blog_public = 1` in production; no `noindex` on the homepage.
- [ ] No duplicate canonical or JSON-LD blocks in raw HTML.
- [ ] CWV field data reviewed mobile-first; top three fixes applied.
- [ ] SEO settings exported; raw-HTML monitoring scheduled.
