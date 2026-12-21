# Framework Playbook: Hugo & Eleventy (Static Site Generators)

Load when `fingerprint_repo.py` detects `hugo.toml|yaml|json` (or a Hugo binary
config) or `.eleventy.js` / `eleventy.config.js` / `@11ty/eleventy` in
`package.json`.

## Fingerprint Signals

- Hugo: `hugo.toml`, `config.toml`, `content/`, `layouts/`, `themes/`.
- Eleventy: `eleventy.config.js`, `.eleventy.js`, `_data/site.js`, `_includes/`.

## Rendering Model in One Paragraph

Both emit pure static HTML at build time, so rendering is a solved problem. All
SEO defects are data and template defects: wrong base URLs, taxonomy and
collection leakage into sitemaps and indexes, missing `lastmod`, and edits made in
the wrong file layer.

## Hugo Traps

### H1. Wrong `baseURL`

**Symptom:** staging URL, `http://`, or the theme's `example.org` baked into
`.Permalink`, canonicals, sitemaps, and RSS.

**Detect:** `grep -n "baseURL" hugo.toml`; then grep the built `public/` for the
wrong origin.

**Fix:** set the production `baseURL`, and in CI verify with a grep gate:

```toml
# hugo.toml
baseURL = 'https://www.example.com/'
```

### H2. Default sitemap publishing thin `/tags/` archives

**Symptom:** hundreds of near-empty taxonomy pages in `sitemap.xml` and the index,
diluting crawl budget.

**Fix:** exclude noindexed taxonomies from the sitemap and disable unused ones:

```toml
[sitemap]
  changeFreq = 'weekly'
  priority = 0.5
  filename = 'sitemap.xml'

[outputs]
  home = ['HTML', 'RSS']
```

Noindex or disable `/tags/` and `/categories/` unless they are curated landing
pages.

### H3. Missing or fake `lastmod`

**Fix:** enable Git-sourced dates:

```toml
enableGitInfo = true
```

Then templates can use `.Lastmod` truthfully. Never emit `now` as `lastmod`.

### H4. Editing theme files directly

**Symptom:** fixes lost on the next theme update; divergent overrides.

**Fix:** override in the site-level `layouts/` directory, never edit `themes/`.
Hugo's lookup order makes the site layout win.

## Eleventy Traps

### E1. Wrong site data origin

**Symptom:** canonicals and sitemaps built from a placeholder or staging URL.

**Fix:** verify `_data/site.js` (or the equivalent global data file) holds the
production URL, and every canonical/OG template composes from it:

```js
// _data/site.js
export default { url: 'https://www.example.com', name: 'Example' };
```

```njk
<link rel="canonical" href="{{ site.url }}{{ page.url }}">
```

### E2. `sitemap.njk` or `404.html` appearing inside `collections.all`

**Symptom:** utility templates indexed, listed, or linked as content pages.

**Fix:** exclude utility templates:

```njk
---
permalink: /sitemap.xml
eleventyExcludeFromCollections: true
---
```

Apply to `sitemap.njk`, `404.md`, feed templates, and any tag-listing utility.

### E3. No real `lastmod` in the sitemap

**Fix:** derive from file/git dates via the page `date` frontmatter or a data
cascade; emit it in the sitemap template. Never `Date.now()`.

## Shared Checks (both SSGs)

- Canonicals absolute and consistent across `public|_site` output: grep the built
  HTML, not the templates.
- XML sitemap lists only indexable, 200-status, canonical URLs.
- Redirects (from any migration) live at the host layer (`_redirects`,
  `vercel.json`, Netlify/CDN), not as meta-refresh pages.
- `pre_deploy_diff.py` against the previous build catches silent template
  regressions before they ship.

## Launch Checklist

- [ ] Production baseURL/site data verified in BUILT output (grep gate in CI).
- [ ] Thin taxonomies noindexed and excluded from sitemap, or curated.
- [ ] Real `lastmod` from Git or content dates.
- [ ] Utility templates excluded from collections.
- [ ] Theme overrides in site `layouts/`, not theme files.
- [ ] Redirects at host layer.
