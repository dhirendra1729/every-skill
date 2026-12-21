# Framework Playbook: Astro (Static / Hybrid / Server, v6-v7)

Load when `fingerprint_repo.py` detects `astro` in `package.json` or an
`astro.config.mjs` at the root.

## Fingerprint Signals

- `astro.config.mjs|ts|mjs` with `site`, `output` ('static' | 'hybrid' | 'server'),
  `trailingSlash`, `build.format`, `integrations` (`@astrojs/sitemap`,
  `@astrojs/vercel`, `@astrojs/node`, etc.).
- `src/pages/` route inventory; `src/content/` collections.

## Rendering Model in One Paragraph

Astro ships zero-JS static HTML by default, which is ideal for crawlers. Its SEO
failures are configuration-layer failures: the `site` option, the five
trailing-slash layers, sitemap generation details, and islands (`client:only`,
`server:defer`) hiding copy from raw HTML.

## Trap Table

### T1. Missing `site` in `astro.config`

**Symptom:** canonicals, `Astro.url`, and `@astrojs/sitemap` quietly produce
relative or wrong-origin URLs. No build error; it just ships broken.

**Detect:** `grep -n "site:" astro.config.mjs` returns nothing.

**Fix:**

```js
// astro.config.mjs
import { defineConfig } from 'astro/config';
import sitemap from '@astrojs/sitemap';

export default defineConfig({
  site: 'https://www.example.com',
  trailingSlash: 'always',
  integrations: [sitemap()],
});
```

### T2. The five trailing-slash layers out of sync

**Symptom:** dual URLs (`/about` and `/about/`) both serving 200, split equity,
canonical/host redirect contradictions. Note: static `trailingSlash` governs
dev/SSR only, NOT production host redirects; `Astro.url` keeps trailing slashes
under the default `build.format: 'directory'`.

**Detect:** fetch both slash variants of sampled routes; both 200 = defect.

**Fix:** synchronize all five layers:

1. `astro.config.mjs` (`trailingSlash: 'always'` or `'never'`, pick one).
2. Host config (`vercel.json` `trailingSlash`, Netlify/CDN normalization 301s).
3. Redirects covering both slash variants.
4. A single normalized canonical helper used by every layout.
5. A post-build HTML verifier (`pre_deploy_diff.py` or a script asserting every
   canonical matches the chosen form).

### T3. Key copy inside `client:only` or `server:defer` islands

**Symptom:** pricing, FAQs, or hero copy absent from raw HTML; invisible to AI
crawlers and to Google's first wave.

**Detect:** `grep -rn "client:only\|server:defer" src/pages src/components` near
primary content components.

**Fix:** keep core copy in static/server-rendered `.astro` HTML. Islands are for
interactivity (cart buttons, filters), not for the words that must rank.

### T4. Sitemap defects in `@astrojs/sitemap`

**Symptoms:** on-demand SSR routes omitted; `sitemap-index.xml` shipped instead of
`sitemap.xml`; missing `lastmod`. A 2026 agency study of 194 Astro sitemaps found
59.8% lacked `lastmod` (BENCHMARK).

**Fix:**

```js
sitemap({
  serialize(item) {
    item.lastmod = lastmodFor(item.url); // real per-page date, not new Date()
    return item;
  },
})
```

Add a custom endpoint for SSR routes the integration cannot see. Reference
`sitemap-index.xml` (the actual default output) in robots.txt, not a nonexistent
`sitemap.xml`.

### T5. Static redirects emitting meta-refresh

**Symptom:** Astro's `redirects` config in static output emits HTML meta-refresh
pages, which pass less equity and slower than 301s.

**Fix:** move redirects to host rules (`vercel.json`, Netlify `_redirects`, CDN).
Host 301/308 beats framework meta-refresh every time.

### T6. i18n routing without hreflang

**Symptom:** Astro i18n routing configured but no `hreflang` emitted; locales
compete and cross-canonicalize.

**Fix:** emit the full bidirectional cluster from a single locale map in the base
layout (see the hreflang rules in `migrations-and-pseo.md`), with same-locale
self-canonicals.

## Launch Checklist

- [ ] `site` set; canonicals absolute on every sampled route.
- [ ] All five trailing-slash layers agree; the other variant 301s.
- [ ] No primary copy inside `client:only` / `server:defer`.
- [ ] Sitemap includes SSR routes, has real `lastmod`, and the robots.txt
      `Sitemap:` line matches the actual filename.
- [ ] Redirects live at the host layer.
- [ ] i18n sites emit bidirectional hreflang clusters.
- [ ] `diff_raw_vs_rendered.py` shows raw word count ~= rendered word count.
