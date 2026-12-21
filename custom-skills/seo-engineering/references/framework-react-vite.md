# Framework Playbook: React + Vite SPA (Client-Rendered)

Load when `fingerprint_repo.py` detects `react` + `vite` without a meta-framework
(no Next.js, no Remix/React Router framework mode, no Astro).

## Fingerprint Signals

- `package.json` dependencies `react`, `react-dom`, `vite`; scripts like
  `vite build`; no `app/`, no `pages/`, no server entry.
- `index.html` with `<div id="root">` and a module script.
- `react-router-dom` in dependencies (SPA routing) or hash-based routing in code.

## Rendering Model in One Paragraph

A Vite SPA ships an empty `<div id="root">` shell; every word arrives via
JavaScript after download and execution. Googlebot renders it in a second wave
(delayed, sometimes weeks). Independent AI crawlers (GPTBot, ClaudeBot,
PerplexityBot) predominantly do not render at all: to them the site is a blank
page. This is the single highest-stakes architecture decision in the audit. The
honest options are: prerender at build time, adopt a framework-mode SSR setup, or
add dynamic rendering at the edge. "Leave it as a SPA" is a legitimate answer only
for app surfaces behind login, never for marketing, docs, or blog content.

## Trap Table

### T1. Empty shell served to every crawler

**Symptom:** raw HTML word count near zero; title and meta are the homepage's on
every route; AI crawlers index nothing.

**Detect:** `diff_raw_vs_rendered.py --url <route>`: raw word count < 50 while
rendered count is high. This is the P0 score-capping blocker for SPA sites.

**Fix (static marketing/docs/blog content):** build-time prerendering.

Option A, dual Vite builds:

```jsonc
// package.json
{
  "scripts": {
    "build": "vite build && vite build --ssr src/entry-server.jsx && node prerender.js"
  }
}
```

Option B, React Router v7/v8 framework mode with `ssr: false` + `prerender` in
`react-router.config.ts` for a static export with real per-route HTML.

Option C (stopgap for dynamic legacy SPAs): CDN/Worker dynamic rendering that
serves prerendered HTML to known crawler user-agents. Document it as a stopgap,
not a target architecture.

### T2. Playwright prerender scripts hanging or polluting data

**Symptoms:** `networkidle` never fires (analytics, websockets); prerender run
records pageviews in GA4; `dist/index.html` overwritten so every route inherits
homepage meta tags.

**Fix (battle-tested prerender recipe):**

```js
// prerender.js (essentials)
await page.route('**/*', (route) => {
  const type = route.request().resourceType();
  const url = route.request().url();
  if (['image', 'media', 'font'].includes(type)) return route.abort();
  if (url.includes('googletagmanager') || url.includes('google-analytics'))
    return route.abort(); // never pollute GA4 from prerender runs
  return route.continue();
});
await page.goto(url, { waitUntil: 'domcontentloaded' });
await page.waitForSelector('[data-prerender-ready]', { timeout: 15000 });
```

- Copy the pristine `dist/index.html` to `dist/__fallback.html` BEFORE
  prerendering, and write per-route output to `dist/<route>/index.html`, never
  over the fallback.
- Deduplicate `<head>` tags per route: replace, do not append, title/meta/canonical.
- Use an explicit ready signal (a `data-prerender-ready` attribute set by the app)
  instead of `networkidle`.

### T3. Unguarded browser globals breaking Node prerendering

**Symptom:** `window is not defined` / `localStorage is not defined` during the
SSR/prerender build.

**Detect:** `grep -rn "window\.\|localStorage\|document\." src/ | grep -v useEffect`
top-level usages.

**Fix:** move browser-global access into `useEffect` (or guard with
`typeof window !== 'undefined'`). Top-level module code must be Node-safe.

### T4. Hash routing (`#/path`)

**Symptom:** everything after `#` is never sent to the server; every "page" is the
same URL to crawlers.

**Fix:** migrate to `BrowserRouter` (history API). Hash routing has no SEO
remediation path.

### T5. Soft 404s on missing client routes

**Symptom:** unknown paths render the app shell with a "not found" component at
HTTP 200.

**Fix:** with prerendering, unknown paths have no HTML file, so the host's 404
works. For SPA fallbacks, configure the host to serve a real 404 status page for
unmatched paths where the platform allows (Netlify/Vercel/Cloudflare rules), or
accept the limitation and document it.

### T6. Broken in-page anchors

**Symptom:** docs/marketing pages with `#section` links pointing at IDs that do
not exist.

**Detect:** `audit_link_graph.py` checks fragment targets against collected
`id=` attributes; `lychee --offline` confirms.

## Decision Guide (present in Phase 4 as JUDGEMENT with evidence)

| Surface | Recommended architecture |
|---|---|
| Marketing, blog, docs, landing pages | Build-time prerender or migrate to Astro/Next |
| App behind login | Stay SPA; exclude from audit scope |
| Mixed (app + marketing) | Split hosts/subpaths; prerender the marketing half |
| Highly dynamic UGC at scale | Edge dynamic rendering as stopgap; plan SSR migration |

## Launch Checklist

- [ ] Raw HTML of every priority route contains its primary copy (script-verified).
- [ ] Per-route title/meta/canonical in prerendered output, no homepage leakage.
- [ ] GA4 excluded from prerender requests.
- [ ] `dist/__fallback.html` preserved pristine.
- [ ] No hash routing on indexable paths.
- [ ] `audit_link_graph.py` + `lychee --offline` clean on the built output.
