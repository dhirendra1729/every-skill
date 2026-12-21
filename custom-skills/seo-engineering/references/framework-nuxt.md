# Framework Playbook: Nuxt (Vue SSR)

Load when `fingerprint_repo.py` detects `nuxt` in `package.json` or a
`nuxt.config.ts` at the root.

## Fingerprint Signals

- `nuxt.config.ts|js`: `ssr`, `routeRules`, `modules` (`@nuxtjs/seo`, sitemap),
  `nitro` config.
- `pages/` for file-based routing; `app.vue` for SPA-mode single-page setups.

## Rendering Model in One Paragraph

Nuxt's default is universal SSR: first response carries rendered HTML, then Vue
hydrates. SEO failures come from turning SSR off (globally or per-fetch), emitting
SEO tags too late to make the server render, duplicating tags across composables,
and missing real 404 statuses.

## Trap Table

### T1. Global `ssr: false`

**Symptom:** the entire site becomes a client-rendered SPA. Raw HTML is an empty
shell; AI crawlers see nothing.

**Detect:** `grep -n "ssr" nuxt.config.ts` shows `ssr: false`.

**Fix:** keep global `ssr: true`. Isolate client-only areas with `routeRules`:

```ts
// nuxt.config.ts
export default defineNuxtConfig({
  ssr: true,
  routeRules: {
    '/admin/**': { ssr: false },   // app surfaces: client-rendered, noindex
    '/blog/**': { prerender: true }, // content: static at build
  },
});
```

### T2. `useFetch(..., { server: false })`, `<ClientOnly>`, or delayed `useSeoMeta()`

**Symptom:** SEO tags or primary copy absent from view-source; present only after
hydration.

**Detect:** `grep -rn "server: false\|<ClientOnly" pages/ components/`; then
`curl -s <url> | grep '<title>'` to confirm what the server actually emits.

**Fix:** `await useAsyncData()` BEFORE any reactive `useSeoMeta()` getters that
read the data, so the tags resolve during SSR:

```vue
<script setup lang="ts">
const { data: post } = await useAsyncData(`post-${route.params.slug}`, () =>
  $fetch(`/api/posts/${route.params.slug}`),
);
useSeoMeta({
  title: () => post.value?.title,
  description: () => post.value?.excerpt,
  ogTitle: () => post.value?.title,
});
</script>
```

The `await` is the whole fix in most "useSeoMeta not in page source" reports.

### T3. `useSeoMeta()` combined with `useHead()` emitting duplicates

**Symptom:** two `<meta name="description">` tags, conflicting OG tags.

**Fix:** one composable owns SEO tags. Standardize on `useSeoMeta()` (typed,
dedupes by key); delete `useHead()` meta entries for the same keys.

### T4. Missing real 404 status codes

**Symptom:** missing records render a friendly "not found" page at HTTP 200.

**Fix:**

```ts
if (!post.value) {
  throw createError({ statusCode: 404, statusMessage: 'Post not found', fatal: true });
}
```

`fatal: true` matters: it stops rendering and returns the status. Verify with
`curl -sI` on a missing slug.

### T5. Hydration mismatches corrupting SSR output

**Symptom:** console hydration warnings; Googlebot's rendered DOM diverges from
the server HTML; occasionally lost links or text after hydration.

**Detect:** resolve every console hydration mismatch during the audit; common
causes are Date/random rendering, browser-only guards, and invalid HTML nesting
(`<div>` inside `<p>`).

**Fix:** render time/random values only after mount (`onMounted`), or suppress
with care; fix invalid nesting.

### T6. Canonicals and OG URLs built from the request host

**Symptom:** preview/deploy URLs leak into canonicals; www vs apex splits.

**Fix:** derive canonicals from a fixed production origin:

```ts
const config = useRuntimeConfig();
const canonical = computed(() => new URL(route.path, config.public.siteUrl).href);
useSeoMeta({ ogUrl: canonical });
useHead(() => ({ link: [{ rel: 'canonical', href: canonical.value }] }));
```

## Module Note

`@nuxtjs/seo` (nuxtseo) bundles sitemap, robots, OG image, and schema modules with
sane defaults. Prefer it over hand-rolled equivalents, then audit its output the
same way: fetch raw HTML and sitemap XML and check.

## Launch Checklist

- [ ] Global `ssr: true`; client-only surfaces isolated via `routeRules`.
- [ ] `useSeoMeta()` values resolve during SSR (view-source check on 3 routes).
- [ ] No duplicate meta keys across composables.
- [ ] Missing records return real 404 status.
- [ ] Canonicals from a fixed origin env var, never `request.host`.
- [ ] Zero hydration mismatches in console.
- [ ] Sitemap references match actual emitted filenames.
