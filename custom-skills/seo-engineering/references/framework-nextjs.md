# Framework Playbook: Next.js 15 & 16 (App Router)

Load when `fingerprint_repo.py` detects `next` in `package.json` with an `app/`
directory. For Pages Router repos, the `next/head` and `getStaticProps` notes at
the end apply instead.

## Fingerprint Signals

- `package.json` dependency `next` >= 15.
- `app/` directory = App Router; `pages/` = Pages Router; both = mixed (audit the
  boundary, it is a common defect source).
- `next.config.ts|js|mjs`: `output: 'export'` (static), `trailingSlash`,
  `htmlLimitedBots`, `redirects()`.
- `vercel.json` / host config for domains and redirects.

## Rendering Model in One Paragraph

App Router pages are React Server Components by default: fully rendered HTML on
first response, which is what every crawler wants. The failure modes come from
three places: metadata generation (the `metadata` API and `generateMetadata`),
streaming (`loading.tsx` and `<Suspense>`), and escape hatches into client
rendering (`'use client'`, `useEffect` fetching, `next/head` leakage from Pages
Router habits).

## Trap Table

### T1. Missing `metadataBase` in the root layout

**Symptom:** canonicals, Open Graph URLs, and sitemap alternates resolve relative
to nothing; social cards and Search Console show wrong or localhost origins.

**Detect:** `grep -n "metadataBase" app/layout.tsx` returns nothing while
`metadata` or `generateMetadata` exists anywhere.

**Fix:**

```ts
// app/layout.tsx
import type { Metadata } from 'next';

export const metadata: Metadata = {
  metadataBase: new URL('https://www.example.com'),
  title: { default: 'Example', template: '%s | Example' },
  openGraph: { siteName: 'Example', type: 'website' },
};
```

**Verify:** `diff_raw_vs_rendered.py` shows absolute canonical and `og:url` on
every sampled route.

### T2. Root-layout canonical or `openGraph.url` inherited by every child route

**Symptom:** dozens of pages canonicalize to `/`. A classic root-cause find: the
surface symptom is "42 pages canonicalize to /", the root cause is one line.

**Detect:** `grep -n "canonical" app/layout.tsx`; if `alternates: { canonical: '/' }`
or `openGraph: { url: ... }` sits in the root layout, every child inherits it.

**Fix:** set canonicals per page only, and spread shared Open Graph fields instead
of redeclaring the object:

```ts
// app/blog/[slug]/page.tsx
export async function generateMetadata({ params }): Promise<Metadata> {
  const post = await getPost(params.slug);
  return {
    title: post.title,
    alternates: { canonical: `/blog/${post.slug}` },
    openGraph: { title: post.title, images: [post.ogImage] },
  };
}
```

### T3. Child `openGraph` wiping layout images

**Symptom:** generated `opengraph-image` files stop appearing on child routes.

**Detect:** child metadata sets `openGraph: { title }` or `images: undefined`,
which replaces the inherited object instead of merging.

**Fix:** never set `images: undefined`; spread shared fields or omit the key.

### T4. `loading.tsx` wrapping public pages in `<Suspense>`

**Symptom:** streaming copy lands inside hidden DOM blocks that non-JS AI bots
never see. One documented 2026 audit found this hid 97 of 433 sitemap URLs from
GPTBot-class crawlers.

**Detect:** `find app -name 'loading.tsx'` on public routes; confirm with
`diff_raw_vs_rendered.py` (raw HTML word count near zero while rendered count is
high).

**Fix:** remove `loading.tsx` from public SEO routes, or confine `<Suspense>` to
non-critical widgets (recommendations, comments) so primary copy streams in the
first flush.

### T5. Streaming metadata into `<body>` for limited bots

**Symptom:** Next.js 15.2+ streams `generateMetadata` output into `<body>` for
bots absent from `htmlLimitedBots`. As of October 2026, GPTBot, ClaudeBot, and
PerplexityBot were NOT in the default list, so AI crawlers receive metadata in the
body, where it is ignored.

**Detect:** fetch a page as `GPTBot` and check whether `<title>`/meta tags appear
in `<head>` of the raw response.

**Fix:** configure the regex in `next.config.ts` to match AI bots (or `/.*/` to
disable streaming metadata entirely):

```ts
// next.config.ts
export default {
  htmlLimitedBots: /Mediapartners-Google|Slurp|DuckDuckBot|baiduspider|yandex|sogou|bitlybot|tumblr|vkShare|quora link preview|redditbot|ia_archiver|Bingbot|BingPreview|applebot|facebookexternalhit|facebookcatalog|Twitterbot|LinkedInBot|Slackbot|Discordbot|WhatsApp|SkypeUriPreview|GPTBot|OAI-SearchBot|ChatGPT-User|ClaudeBot|Claude-SearchBot|Claude-User|PerplexityBot|Perplexity-User|Google-Extended/,
};
```

### T6. `notFound()` after suspending = soft 404

**Symptom:** missing records emit HTTP 200 + `noindex` instead of a real 404,
because `notFound()` ran after a `<Suspense>` boundary already flushed a 200.

**Fix:** call `notFound()` before any suspending work, or in Next.js 16 do it in
`proxy.ts` (formerly `middleware.ts`) for the whole route class:

```ts
// app/blog/[slug]/page.tsx
const post = await getPost(params.slug); // awaited before any Suspense boundary renders
if (!post) notFound();
```

**Verify:** `curl -sI` a missing slug returns 404, not 200.

### T7. `useEffect` fetching primary text or JSON-LD

**Symptom:** the raw HTML shell is empty; only Google's second-wave render sees
content; AI crawlers see nothing.

**Detect:** `grep -rn "useEffect" app/ | grep -i fetch` on components rendering
primary copy.

**Fix:** fetch in the Server Component and pass data down. Client fetching is for
interactions, not primary content.

### T8. Unescaped `<` in JSON-LD

**Symptom:** inline JSON-LD containing `</script>`-like sequences or raw `<`
breaks the HTML parser or opens an XSS hole.

**Fix:**

```tsx
<script
  type="application/ld+json"
  dangerouslySetInnerHTML={{
    __html: JSON.stringify(jsonLd).replace(/</g, '\\u003c'),
  }}
/>
```

`validate_schema.py` flags unescaped `<` in inline scripts.

### T9. Blocking `/_next/` in robots.txt

**Symptom:** Googlebot cannot fetch JS/CSS chunks; rendering fails sitewide.

**Fix:** remove the rule. `audit_directives_and_i18n.py` checks for it.

### T10. `permanent: false` emitting 307 instead of 308/301

**Symptom:** `redirects()` entries with `permanent: false` emit 307 (temporary),
so link equity never consolidates.

**Fix:** `permanent: true` (308) for all SEO moves; prefer host-level 301s for
large maps.

### T11. Mixing Pages Router `next/head` into App Router

**Symptom:** tags silently not rendered; duplicated or missing titles.

**Fix:** App Router uses only the `metadata` API. Delete `next/head` imports under
`app/`.

### T12. Dynamic params without a fixed set

**Symptom:** on-demand rendering of every slug; slow TTFB, soft 404 risk.

**Fix:** pair `generateStaticParams` with `dynamicParams = false` on fixed sets:

```ts
export const dynamicParams = false;
export async function generateStaticParams() {
  return (await getPosts()).map((p) => ({ slug: p.slug }));
}
```

## Pages Router Notes

- `next/head` is correct there; the equivalent traps are missing canonical per
  page and `_document.tsx` misused for page-level tags.
- `getStaticProps` + `revalidate` (ISR) is fine for crawlers; `getServerSideProps`
  on every page hurts TTFB but not crawlability.

## Launch Checklist

- [ ] `metadataBase` set in root layout; no root-layout canonical or `og:url`.
- [ ] Per-page canonicals on sampled routes (script-verified).
- [ ] No `loading.tsx` on public routes, or Suspense confined to widgets.
- [ ] `htmlLimitedBots` covers GPTBot, ClaudeBot, PerplexityBot classes.
- [ ] Missing slugs return real 404 status.
- [ ] JSON-LD escaped with `.replace(/</g, '\\u003c')`.
- [ ] robots.txt does not block `/_next/`.
- [ ] All permanent redirects emit 301/308.
- [ ] `pre_deploy_diff.py` clean against the pre-change baseline.
