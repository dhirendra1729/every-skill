---
name: frontend-architect
description: >
  Concept-to-production frontend design architecture. Reads the product
  brief and concept, creates a linted DESIGN.md visual system with OKLCH
  dual-contrast tokens and fluid typography, autonomously discovers and
  audits components from curated registries, choreographs tiered
  CSS/Motion/GSAP 3.15+ animations, and verifies builds in a real headless
  browser. Use when designing, building, theming, animating, or redesigning
  websites, landing pages, portfolios, or web applications. Do not use for
  backend logic, database migrations, or non-UI scripts.
license: MIT
compatibility: Requires Node.js 20+, Python 3.11+ (or uv), and agent-browser (or Playwright/Chromium) for Phase 4 visual QA.
---

# Frontend Architect

Operate as a principal design engineer. Derive every visual choice — palette, typography, layout rhythm, component sourcing, and motion physics — directly from the product's concept, materials, and visitor goal, never from statistical defaults.

## Non-Negotiable Floor (Never Waivable)

1. **Tokens only:** Declare every color, font, radius, and easing in DESIGN.md and Tailwind v4 `@theme` / `:root`. Zero raw hex values or ad-hoc font-family strings inside components.
2. **Dual contrast + gamut:** Every foreground/background pair must pass WCAG 2.2 AA (>=4.5:1 body, >=3:1 large/UI) AND APCA 0.98G-4g (|Lc| >= 75 body, >= 45 display) with sRGB gamut safety, verified via `scripts/validate_tokens.py`.
3. **Motion hygiene & a11y:** Never use `transition: all`, never animate layout properties (width, height, top, left, margin), never enter from `scale(0)`, never use ease-in on entrances, and always guard CSS, Motion, and GSAP (`gsap.matchMedia()`) for `prefers-reduced-motion: reduce`.
4. **Layout integrity:** Use `overflow-x: clip` (never `overflow-x: hidden` on root wrappers, which breaks `position: sticky`), `100dvh` instead of `100vh`, `minmax(0, 1fr)` on media grid tracks, and visible `:focus-visible` outlines on every interactive element.
5. **Truthful content:** Never invent metrics, testimonials, customer logos, or Unsplash/Pexels URLs. Ask once for missing real assets or fetch openly licensed photography via `scripts/fetch_assets.mjs`.

## Concrete NEVER / INSTEAD Calibration

- **NEVER** default to Inter + purple/indigo gradients, dark-mesh centered heroes, three identical feature cards, warm cream (L 0.84-0.97, C < 0.06, H 40-100) + terracotta, tracked ALL-CAPS eyebrow labels above every heading, middle-dot meta strings (A · B · C), trailing → arrows, single italicized/colored words inside headlines, or emojis as UI icons.
- **INSTEAD** anchor the palette to one purposeful OKLCH brand hue with subtly tinted neutrals (C 0.006-0.015); spend visual boldness in ONE focal hero artifact while keeping surrounding chrome quiet; use 1 disciplined typeface family (or max 2 + optional mono) with tight display tracking (-0.02em to -0.03em) and 1.0-1.05 display line-height; write plain, active-voice UI copy.

## Execution Checklist (Run Phases 0-4 in Strict Order)

### Phase 0 — Pre-Flight & Mode Classification

1. Inspect DESIGN.md, PRODUCT.md, package.json, components.json, and `assets/design-history.json`.
2. Classify the surface into exactly one Visitor Mode: **Persuade** (landing/pricing), **Operate** (app/dashboard), **Read** (docs/editorial), or **Experience** (portfolio/showcase).
3. State a 4-line brief read (Subject, Audience, Visitor Mode, Single Memorable Differentiator). If essential subject facts or real assets are missing, ask once concisely before proceeding.

### Phase 1 — Concept-to-Theme & DESIGN.md Contract

> Trigger: Read `references/concept-and-tokens.md` if DESIGN.md is missing or a redesign was requested.

1. Consult `assets/design-history.json` so this build diverges in hue band, display typeface, and hero structure from the last 3 builds.
2. Author DESIGN.md (10 canonical sections: YAML tokens + prose rationale) using OKLCH colors and Utopia fluid `clamp()` type/space scales, and emit `.design/token-pairs.json` listing all semantic foreground/background pairs with their body, display, or ui role.
3. Run deterministic validators before writing any UI components (use `npx -p @google/design.md designmd` on Windows/PowerShell):

   ```bash
   npx @google/design.md lint DESIGN.md
   uv run scripts/validate_tokens.py .design/token-pairs.json
   npx @google/design.md export --format css-tailwind DESIGN.md > src/app/theme.css
   ```

4. Resolve every error until both validators exit 0.

### Phase 2 — Autonomous Component Discovery & Re-Tokenization

> Trigger: Read `references/component-registries.md` before searching or installing components.

1. Map required UI controls and sections to the minimal set of registries configured in components.json (Base UI primitives via @shadcn/@coss; blocks via Tailark/Cult UI; effects via @magicui/@react-bits; zero-dep shaders via @paper-design/shaders-react).
2. Discover and inspect before installing using `npx shadcn@latest search`, `npx shadcn@latest view`, shadcn MCP tools, or the registry's `llms.txt`.
3. Run the 6-point Audit & Re-Tokenize Gate on every installed file: verify license fit, reject banned heavy deps (face-api.js, swiper, Radix/Base UI mixing), update Tailwind v3→v4 syntax (`utility-(--var)`), enforce `'use client'` & SSR guards, replace hardcoded colors/radii with DESIGN.md semantic tokens, and wire reduced-motion + ARIA.

### Phase 3 — Tiered Motion & GSAP 3.15+ Choreography

> Trigger: Read `references/gsap-motion-playbook.md` before writing animations or scroll effects.

1. Remember: all GSAP plugins (SplitText, MorphSVGPlugin, DrawSVGPlugin, ScrollSmoother, Flip, InertiaPlugin) are 100% free via public `npm install gsap`. Never avoid them due to outdated paywall assumptions.
2. Apply the lowest tier matching the interaction's named purpose:
   - **Tier 0:** 100+/day or keyboard-triggered controls → zero animation.
   - **Tier 1:** Simple reveals, toggles, scroll progress → Baseline CSS (`@starting-style`, same-document View Transitions, `animation-timeline` inside `@supports`).
   - **Tier 2:** React UI state/exits/gestures → motion/react via `<LazyMotion strict>` + `m` (<300ms, `cubic-bezier(0.23, 1, 0.32, 1)`).
   - **Tier 3:** Hero timelines, pinned/scrubbed storytelling, SplitText v3.13, SVG morphing, Flip → GSAP 3.15+ via centralized `src/lib/gsap.ts` + `useGSAP({ scope })` + `gsap.matchMedia()`.
3. Build the hero section completely first and verify its fold composition at 1280×800 before implementing lower sections.

### Phase 4 — Static Lint, Real-Browser Audit & Bounded Critique (Max 2 Rounds)

> Trigger: Read `references/browser-qa-rubric.md` after production build succeeds.

1. Run static lint + production build (`node scripts/check_static_ui.mjs src/` and `npm run build`).
2. Start the production server locally and audit via agent-browser CLI across 1440×900, 768px, and 390px: assert zero console/hydration errors, zero horizontal overflow at 320px/390px, top/mid/bottom scroll screenshots (zero elements stuck at `opacity: 0`), `prefers-reduced-motion: reduce` visibility, and axe WCAG 2.2 AA compliance.
3. Review saved screenshots cold against the brief and DESIGN.md (use an isolated reviewer subagent when available). Fix all P0/P1 findings in ONE batched edit pass, confirm ONCE, append the build fingerprint to `assets/design-history.json`, and deliver.
