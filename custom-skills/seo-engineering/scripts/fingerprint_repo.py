#!/usr/bin/env python3
"""fingerprint_repo.py - Identify the web stack and audit surface of a repository.

Reads repository manifests and configs (never executes project code) and reports:
framework, router mode, rendering defaults, public route inventory, deployed
origin candidates, hosting configs, staging guards, and the single
references/framework-<stack>.md playbook to load next.

Zero-context heavy lifting: prints one compact JSON summary to stdout; the full
evidence payload goes to <out>/inventory/repo-fingerprint.json.

Usage:
  python3 fingerprint_repo.py --repo /path/to/repo --out .seo-audit/<run-id>/
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

SCHEMA_VERSION = "1.0.0"

HOSTING_CONFIGS = [
    "vercel.json", "netlify.toml", "wrangler.toml", "_redirects", "_headers",
    "firebase.json", "app.yaml", "fly.toml", "render.yaml", "Caddyfile",
    "nginx.conf", ".htaccess",
]

ENV_URL_KEYS = [
    "SITE_URL", "SITE_ORIGIN", "PUBLIC_SITE_URL", "NEXT_PUBLIC_SITE_URL",
    "NEXT_PUBLIC_VERCEL_URL", "VERCEL_URL", "NUXT_PUBLIC_SITE_URL",
    "ASTRO_SITE", "BASE_URL", "APP_URL", "URL", "DEPLOY_URL",
]

STAGING_MARKERS = ["staging", "preview", "dev.", ".dev", "test.", "qa."]


def read_json(path: Path) -> dict | None:
    try:
        return json.loads(path.read_text(encoding="utf-8", errors="replace"))
    except Exception:
        return None


def read_text(path: Path, limit: int = 200_000) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")[:limit]
    except Exception:
        return ""


def detect_framework(repo: Path) -> tuple[str, dict]:
    """Return (framework, evidence). Order matters: meta-frameworks first."""
    evidence: dict = {}
    pkg = read_json(repo / "package.json") or {}
    deps = {**pkg.get("dependencies", {}), **pkg.get("devDependencies", {})}
    evidence["dependencies"] = sorted(deps)[:200]

    if (repo / "wp-config.php").exists() or (repo / "wp-content").is_dir():
        plugins_dir = repo / "wp-content" / "plugins"
        plugins = sorted(p.name for p in plugins_dir.iterdir()) if plugins_dir.is_dir() else []
        evidence["wp_plugins"] = plugins
        return "wordpress", evidence
    if (repo / "manage.py").exists():
        return "django", evidence
    for name in ("hugo.toml", "hugo.yaml", "hugo.json", "config.toml"):
        if (repo / name).exists():
            cfg = read_text(repo / name)
            m = re.search(r"baseURL\s*=\s*[\"']([^\"']+)[\"']", cfg)
            if m:
                evidence["baseURL"] = m.group(1)
            return "hugo", evidence
    if "@11ty/eleventy" in deps or (repo / "eleventy.config.js").exists() or (repo / ".eleventy.js").exists():
        return "eleventy", evidence
    if "next" in deps:
        evidence["next_version"] = deps["next"]
        return "nextjs", evidence
    if "astro" in deps:
        evidence["astro_version"] = deps["astro"]
        return "astro", evidence
    if "nuxt" in deps or (repo / "nuxt.config.ts").exists() or (repo / "nuxt.config.js").exists():
        return "nuxt", evidence
    if "@sveltejs/kit" in deps:
        return "sveltekit", evidence
    if "react" in deps and "vite" in deps:
        return "react-vite", evidence
    if deps:
        return "unknown-node", evidence
    return "unknown", evidence


def router_mode(repo: Path, framework: str) -> str:
    if framework == "nextjs":
        has_app = (repo / "app").is_dir() or (repo / "src" / "app").is_dir()
        has_pages = (repo / "pages").is_dir() or (repo / "src" / "pages").is_dir()
        if has_app and has_pages:
            return "mixed-app-and-pages"
        if has_app:
            return "app-router"
        if has_pages:
            return "pages-router"
        return "unknown"
    if framework == "nuxt":
        return "file-based-pages" if (repo / "pages").is_dir() else "app.vue-spa"
    return "n/a"


def rendering_defaults(repo: Path, framework: str) -> dict:
    out: dict = {"ssr_default": None, "evidence": []}
    if framework == "nextjs":
        out["ssr_default"] = True
        for name in ("next.config.ts", "next.config.js", "next.config.mjs"):
            cfg = read_text(repo / name)
            if not cfg:
                continue
            if re.search(r"output\s*:\s*['\"]export['\"]", cfg):
                out["evidence"].append(f"{name}: output export (fully static)")
            if re.search(r"trailingSlash\s*:\s*true", cfg):
                out["evidence"].append(f"{name}: trailingSlash true")
            if "htmlLimitedBots" in cfg:
                out["evidence"].append(f"{name}: htmlLimitedBots configured")
            else:
                out["evidence"].append(f"{name}: htmlLimitedBots NOT configured (AI bots may get streamed metadata in <body>)")
    elif framework == "astro":
        cfg = ""
        for name in ("astro.config.mjs", "astro.config.ts", "astro.config.js"):
            cfg = read_text(repo / name)
            if cfg:
                break
        out["ssr_default"] = False  # static by default
        if cfg:
            if "site" not in cfg:
                out["evidence"].append("astro.config: MISSING `site` (canonicals/sitemap break)")
            m = re.search(r"output\s*:\s*['\"](\w+)['\"]", cfg)
            if m:
                out["evidence"].append(f"astro.config: output={m.group(1)}")
                out["ssr_default"] = m.group(1) in ("server", "hybrid")
            m = re.search(r"trailingSlash\s*:\s*['\"](\w+)['\"]", cfg)
            if m:
                out["evidence"].append(f"astro.config: trailingSlash={m.group(1)}")
            if "@astrojs/sitemap" not in cfg:
                out["evidence"].append("astro.config: @astrojs/sitemap not registered")
    elif framework == "nuxt":
        cfg = read_text(repo / "nuxt.config.ts") or read_text(repo / "nuxt.config.js")
        out["ssr_default"] = True
        if cfg:
            if re.search(r"ssr\s*:\s*false", cfg):
                out["ssr_default"] = False
                out["evidence"].append("nuxt.config: GLOBAL ssr: false (entire site is CSR!)")
            if "routeRules" in cfg:
                out["evidence"].append("nuxt.config: routeRules present")
    elif framework == "sveltekit":
        out["ssr_default"] = True
        for p in repo.rglob("+layout.js"):
            txt = read_text(p)
            if re.search(r"export\s+const\s+ssr\s*=\s*false", txt):
                depth = len(p.relative_to(repo).parts)
                out["evidence"].append(f"{p.relative_to(repo)}: ssr=false (cascades to {('ALL routes' if depth <= 3 else 'child routes')})")
    elif framework == "react-vite":
        out["ssr_default"] = False
        out["evidence"].append("SPA: raw HTML is an empty shell; prerender/SSR required for crawlability")
    elif framework in ("hugo", "eleventy"):
        out["ssr_default"] = False
        out["evidence"].append("Static generator: full HTML at build time")
    elif framework in ("django", "wordpress"):
        out["ssr_default"] = True
        out["evidence"].append("Server-rendered monolith")
    return out


def route_inventory(repo: Path, framework: str) -> dict:
    """Count public page routes without reading their contents."""
    patterns: dict[str, list[str]] = {
        "nextjs": ["app/**/page.*", "src/app/**/page.*", "pages/**/*.*", "src/pages/**/*.*"],
        "astro": ["src/pages/**/*.*"],
        "nuxt": ["pages/**/*.*"],
        "sveltekit": ["src/routes/**/+page.*"],
        "hugo": ["content/**/*.md", "content/**/*.html"],
        "eleventy": ["**/*.njk", "**/*.11ty.js"],
        "django": ["templates/**/*.html"],
        "wordpress": [],
        "react-vite": [],
        "unknown": [], "unknown-node": [],
    }
    skip = {"node_modules", ".git", "dist", "build", ".next", "public", "_site", "vendor"}
    routes: list[str] = []
    for pat in patterns.get(framework, []):
        for p in repo.glob(pat):
            if any(part in skip for part in p.parts):
                continue
            if p.is_file():
                routes.append(str(p.relative_to(repo)))
    return {"count": len(routes), "sample": sorted(routes)[:25]}


def origin_candidates(repo: Path, framework: str, evidence: dict) -> list[str]:
    found: list[str] = []
    if evidence.get("baseURL"):
        found.append(evidence["baseURL"])
    for name in HOSTING_CONFIGS:
        txt = read_text(repo / name)
        for m in re.finditer(r"https?://[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}", txt):
            host = m.group(0)
            if "example." not in host and "localhost" not in host:
                found.append(host)
    for env_name in (".env.example", ".env.sample", ".env"):
        txt = read_text(repo / env_name, limit=50_000)
        if not txt:
            continue
        for line in txt.splitlines():
            m = re.match(r"\s*([A-Z0-9_]+)\s*=\s*(https?://\S+)", line)
            if m and m.group(1) in ENV_URL_KEYS:
                found.append(m.group(2).rstrip('"\''))
    # dedupe preserving order
    seen, out = set(), []
    for u in found:
        if u not in seen:
            seen.add(u)
            out.append(u)
    return out[:10]


def staging_guards(repo: Path, origins: list[str]) -> list[str]:
    warnings: list[str] = []
    for u in origins:
        if any(marker in u.lower() for marker in STAGING_MARKERS):
            warnings.append(f"origin candidate looks like staging/preview: {u}")
    robots = repo / "public" / "robots.txt"
    if robots.exists():
        txt = read_text(robots)
        if re.search(r"Disallow:\s*/\s*$", txt, re.MULTILINE):
            warnings.append("public/robots.txt contains 'Disallow: /' (staging guard? verify it never ships)")
    return warnings


PLAYBOOKS = {
    "nextjs": "references/framework-nextjs.md",
    "astro": "references/framework-astro.md",
    "react-vite": "references/framework-react-vite.md",
    "nuxt": "references/framework-nuxt.md",
    "sveltekit": "references/framework-sveltekit.md",
    "django": "references/framework-django.md",
    "hugo": "references/framework-hugo-11ty.md",
    "eleventy": "references/framework-hugo-11ty.md",
    "wordpress": "references/framework-wordpress.md",
}


def main() -> int:
    ap = argparse.ArgumentParser(description="Fingerprint a web repository's stack and audit surface.")
    ap.add_argument("--repo", required=True, help="Repository root")
    ap.add_argument("--out", required=True, help=".seo-audit/<run-id>/ output directory")
    args = ap.parse_args()

    repo = Path(args.repo).resolve()
    if not repo.is_dir():
        print(json.dumps({"error": f"not a directory: {repo}"}))
        return 2

    framework, evidence = detect_framework(repo)
    origins = origin_candidates(repo, framework, evidence)
    result = {
        "schema_version": SCHEMA_VERSION,
        "repo": str(repo),
        "framework": framework,
        "router_mode": router_mode(repo, framework),
        "rendering": rendering_defaults(repo, framework),
        "route_inventory": route_inventory(repo, framework),
        "origin_candidates": origins,
        "hosting_configs": [n for n in HOSTING_CONFIGS if (repo / n).exists()],
        "staging_warnings": staging_guards(repo, origins),
        "recommended_playbook": PLAYBOOKS.get(framework),
        "evidence": evidence,
    }

    out_dir = Path(args.out) / "inventory"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "repo-fingerprint.json").write_text(json.dumps(result, indent=2), encoding="utf-8")

    summary = {
        "framework": framework,
        "router_mode": result["router_mode"],
        "ssr_default": result["rendering"]["ssr_default"],
        "routes_found": result["route_inventory"]["count"],
        "origins": origins,
        "playbook": PLAYBOOKS.get(framework),
        "warnings": result["staging_warnings"] + result["rendering"]["evidence"][:5],
        "payload": str(out_dir / "repo-fingerprint.json"),
    }
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
