# Framework Playbook: SvelteKit

Load when `fingerprint_repo.py` detects `@sveltejs/kit` in `package.json` or a
`svelte.config.js` at the root.

## Fingerprint Signals

- `svelte.config.js`: `kit.adapter-*` (the adapter decides the hosting redirect
  story), `prerender` config.
- `src/routes/`: `+page.svelte`, `+page.server.ts`, `+layout.svelte`,
  `+layout.js|ts` files.
- `src/app.html` for the shell.

## Rendering Model in One Paragraph

SvelteKit renders server-side by default and hydrates after. The SEO failure modes
are the `ssr`/`prerender` export switches cascading further than intended,
`<svelte:head>` dedup rules surprising authors, scripts double-running across SSR
and hydration, and canonicals built from untrusted request hosts.

## Trap Table

### T1. Root `+layout.js` exporting `ssr = false`

**Symptom:** one line at the root turns the whole site into a CSR SPA, including
every public route that inherits the layout.

**Detect:** `grep -rn "export const ssr" src/routes/` and check scope: a root
layout export cascades to everything below it.

**Fix:** keep SSR on for public routes. Disable it per-route only for app surfaces
(`src/routes/app/+layout.js`), and pair those with `noindex`.

### T2. Duplicate `<meta>`/OG tags from layout + page `<svelte:head>`

**Symptom:** both `+layout.svelte` and `+page.svelte` declare meta tags. Only
`<title>` deduplicates cleanly; meta tags stack as duplicates.

**Fix:** render one canonical `<svelte:head>` in the root layout and pass
page-specific values up through `page.data`:

```svelte
<!-- src/routes/+layout.svelte -->
<script lang="ts">
  import { page } from '$app/state';
  const meta = $derived(page.data.meta ?? {});
</script>

<svelte:head>
  <title>{meta.title ?? 'Example'}</title>
  {#if meta.description}<meta name="description" content={meta.description} />{/if}
  {#if meta.canonical}<link rel="canonical" href={meta.canonical} />{/if}
</svelte:head>
```

Child pages put values in their `load` return, never their own `<svelte:head>`
meta tags.

### T3. Scripts in `<svelte:head>` double-running

**Symptom:** analytics or schema scripts execute once in SSR output and again on
hydration, double-counting pageviews or duplicating JSON-LD in the live DOM.

**Fix:** load third-party scripts once in `app.html` or behind `{#if browser}`
from `$app/environment`; keep JSON-LD as static markup in the SSR head (it should
not re-run, only exist).

### T4. Canonicals built from `request.host` / `url.host`

**Symptom:** preview deployments, alternate domains, or a hostile `Host` header
leak into canonical URLs.

**Fix:** derive absolute canonicals from a fixed production origin env var:

```ts
// src/routes/blog/[slug]/+page.server.ts
import { SITE_ORIGIN } from '$env/static/private';

export async function load({ params, fetch }) {
  const post = await getPost(params.slug, fetch);
  if (!post) error(404, 'Not found');
  return {
    post,
    meta: {
      title: post.title,
      description: post.excerpt,
      canonical: `${SITE_ORIGIN}/blog/${post.slug}`,
    },
  };
}
```

### T5. Inconsistent trailing slashes

**Symptom:** dual URLs, split equity. SvelteKit normalizes by default but adapters
and host configs can reintroduce both variants.

**Fix:** pick one form, enforce it at the adapter/host layer with a 301, and
verify both variants on sampled routes.

### T6. Fetching SEO data in the wrong place

**Symptom:** meta values resolved on the client after mount; absent from
view-source.

**Fix:** fetch SEO fields in `+page.server.ts` (or a universal `load()` that runs
on the server for the first render), pass via `page.data`, render in the layout
head as above. Verify with `curl -s` on three routes.

## Launch Checklist

- [ ] No `ssr = false` reachable from public routes.
- [ ] Exactly one `<svelte:head>` owner (root layout); zero duplicate meta keys.
- [ ] Canonicals from a fixed origin env var.
- [ ] Missing records throw `error(404)` (real status, verified with curl).
- [ ] Third-party scripts load once; no double execution after hydration.
- [ ] Trailing-slash policy enforced at host layer.
