#!/usr/bin/env python3
"""audit_link_graph.py - Internal link graph audit for a built site directory.

Builds the directed internal link graph from built HTML (stdlib only; no
networkx required) and reports: broken internal links, broken anchor fragments,
true orphans (0 inlinks), functional orphans (1 buried inlink), click depth from
the homepage, redirect/meta-refresh hops, repetitive anchor text, and whether
informational hubs pass equity to commercial pages.

Optional: if the `lychee` binary is present, runs `lychee --offline` for a
second opinion on broken links; otherwise that check is UNMEASURED.

Usage:
  python3 audit_link_graph.py --root dist/ --out .seo-audit/<run-id>/ \
      [--commercial-prefix /products /pricing] [--hub-prefix /blog /docs]
"""

from __future__ import annotations

import argparse
import html.parser
import json
import re
import shutil
import subprocess
import sys
from collections import defaultdict, deque
from pathlib import Path
from urllib.parse import unquote, urldefrag, urlparse

SCHEMA_VERSION = "1.0.0"


class LinkParser(html.parser.HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.links: list[tuple[str, str]] = []  # (href, anchor_text)
        self.ids: set[str] = set()
        self.meta_refresh: str | None = None
        self.title = ""
        self._in_title = False
        self._anchor_href: str | None = None
        self._anchor_buf: list[str] = []

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        if "id" in a:
            self.ids.add(a["id"])
        if tag == "a" and a.get("href"):
            self._anchor_href = a["href"]
            self._anchor_buf = []
        elif tag == "title":
            self._in_title = True
        elif tag == "meta":
            if a.get("http-equiv", "").lower() == "refresh":
                m = re.search(r"url\s*=\s*(.+)", a.get("content", ""), re.I)
                if m:
                    self.meta_refresh = m.group(1).strip("'\" ")

    def handle_endtag(self, tag):
        if tag == "a" and self._anchor_href is not None:
            text = re.sub(r"\s+", " ", "".join(self._anchor_buf)).strip()
            self.links.append((self._anchor_href, text))
            self._anchor_href = None
        elif tag == "title":
            self._in_title = False

    def handle_data(self, data):
        if self._anchor_href is not None:
            self._anchor_buf.append(data)
        if self._in_title:
            self.title += data


def url_to_route(root: Path, url_path: str) -> str | None:
    """Map a URL path to a route key, or None if not a local page."""
    path = unquote(urlparse(url_path).path)
    if not path or path == "/":
        return "/"
    path = path.rstrip("/")
    candidates = [
        root / (path.lstrip("/") + ".html"),
        root / path.lstrip("/") / "index.html",
        root / path.lstrip("/"),
    ]
    for c in candidates:
        if c.is_file() and c.suffix in (".html", ".htm"):
            return "/" + str(c.relative_to(root)).replace("\\", "/").removesuffix("index.html").removesuffix(".html").rstrip("/") or "/"
    return None


def route_key(root: Path, file: Path) -> str:
    rel = "/" + str(file.relative_to(root)).replace("\\", "/")
    rel = rel.removesuffix("index.html").removesuffix(".html")
    return rel.rstrip("/") or "/"


def main() -> int:
    ap = argparse.ArgumentParser(description="Audit the internal link graph of a built site.")
    ap.add_argument("--root", required=True, help="Built HTML directory (e.g. dist/, public/, _site/)")
    ap.add_argument("--out", required=True, help=".seo-audit/<run-id>/ output directory")
    ap.add_argument("--commercial-prefix", nargs="*", default=[], help="Path prefixes of commercial pages")
    ap.add_argument("--hub-prefix", nargs="*", default=["/blog", "/docs"], help="Path prefixes of informational hubs")
    args = ap.parse_args()

    root = Path(args.root).resolve()
    if not root.is_dir():
        print(json.dumps({"error": f"not a directory: {root}"}))
        return 2

    files = sorted(p for p in root.rglob("*.html") if p.is_file())
    pages: dict[str, dict] = {}
    for f in files:
        parser = LinkParser()
        try:
            parser.feed(f.read_text(encoding="utf-8", errors="replace"))
        except Exception:
            pass
        pages[route_key(root, f)] = {
            "file": str(f.relative_to(root)),
            "title": parser.title.strip()[:120],
            "links": parser.links,
            "ids": parser.ids,
            "meta_refresh": parser.meta_refresh,
        }

    # Build edges (internal only), track external/broken separately
    edges: dict[str, set[str]] = defaultdict(set)
    broken: list[dict] = []
    broken_fragments: list[dict] = []
    anchors: dict[str, list[str]] = defaultdict(list)  # anchor text -> [target routes]
    meta_refresh_pages: list[str] = []

    for route, page in pages.items():
        if page["meta_refresh"]:
            meta_refresh_pages.append(route)
        for href, text in page["links"]:
            if href.startswith(("http://", "https://", "mailto:", "tel:", "javascript:", "data:")):
                continue
            url_only, frag = urldefrag(href)
            if not url_only and frag:
                target = route  # same-page anchor
            else:
                target = url_to_route(root, url_only)
                if target is None:
                    if not re.search(r"\.(css|js|png|jpe?g|webp|avif|svg|ico|woff2?|pdf|xml|txt|json)$", url_only, re.I):
                        broken.append({"from": route, "href": href, "anchor": text[:60]})
                    continue
            edges[route].add(target)
            if text:
                anchors[re.sub(r"\s+", " ", text.lower())].append(target)
            if frag and frag not in pages.get(target, {}).get("ids", set()):
                broken_fragments.append({"from": route, "to": target, "fragment": frag})

    # Inlink counts
    inlinks: dict[str, int] = {r: 0 for r in pages}
    inlink_sources: dict[str, set[str]] = defaultdict(set)
    for src, targets in edges.items():
        for t in targets:
            if t != src and t in inlinks:
                inlinks[t] += 1
                inlink_sources[t].add(src)

    true_orphans = sorted(r for r, n in inlinks.items() if n == 0 and r != "/")
    functional_orphans = sorted(r for r, n in inlinks.items() if n == 1 and r != "/")

    # Click depth from homepage (BFS)
    depth = {"/": 0}
    q: deque[str] = deque(["/"])
    while q:
        cur = q.popleft()
        for nxt in edges.get(cur, ()):
            if nxt not in depth:
                depth[nxt] = depth[cur] + 1
                q.append(nxt)
    deep_commercial = [
        {"route": r, "depth": depth[r]}
        for r in pages
        if any(r.startswith(p) for p in args.commercial_prefix) and depth.get(r, 99) > 3
    ]
    unreachable = sorted(r for r in pages if r not in depth)

    # Repetitive anchors: same text pointing at many targets, or generic text
    generic = {"click here", "read more", "learn more", "here", "more", "link"}
    repetitive = [
        {"anchor": a, "targets": len(set(ts)), "uses": len(ts)}
        for a, ts in anchors.items()
        if len(set(ts)) >= 4 and a not in generic
    ]
    generic_uses = sum(len(ts) for a, ts in anchors.items() if a in generic)

    # Hub -> commercial equity flow
    hub_routes = [r for r in pages if any(r.startswith(p) for p in args.hub_prefix)]
    commercial_routes = [r for r in pages if any(r.startswith(p) for p in args.commercial_prefix)]
    hubs_linking_commercial = sum(
        1 for h in hub_routes if any(t in commercial_routes for t in edges.get(h, ()))
    )
    equity_check = None
    if commercial_routes and hub_routes:
        equity_check = {
            "hub_pages": len(hub_routes),
            "commercial_pages": len(commercial_routes),
            "hubs_linking_to_commercial": hubs_linking_commercial,
            "state": "PASS" if hubs_linking_commercial >= max(1, len(hub_routes) // 3) else "WARN",
        }

    # Optional lychee second opinion
    lychee_state = {"state": "UNMEASURED", "missing_dependency": "lychee binary (https://lychee.cli.rs)"}
    if shutil.which("lychee"):
        try:
            proc = subprocess.run(
                ["lychee", "--offline", "--root-dir", str(root), "--no-progress", "--format", "json", str(root)],
                capture_output=True, text=True, timeout=300,
            )
            lychee_state = {"state": "MEASURED", "exit_code": proc.returncode,
                            "output_tail": proc.stdout[-2000:]}
        except Exception as e:
            lychee_state = {"state": "UNMEASURED", "missing_dependency": f"lychee run failed: {e}"}

    result = {
        "schema_version": SCHEMA_VERSION,
        "root": str(root),
        "pages": len(pages),
        "edges": sum(len(v) for v in edges.values()),
        "broken_internal_links": broken,
        "broken_fragments": broken_fragments,
        "true_orphans": true_orphans,
        "functional_orphans": functional_orphans,
        "deep_commercial_pages": deep_commercial,
        "unreachable_from_homepage": unreachable,
        "meta_refresh_pages": meta_refresh_pages,
        "repetitive_anchors": sorted(repetitive, key=lambda x: -x["targets"])[:20],
        "generic_anchor_uses": generic_uses,
        "equity_flow": equity_check,
        "max_click_depth": max(depth.values(), default=0),
        "lychee": lychee_state,
    }

    out_dir = Path(args.out) / "inventory"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "link-graph.json").write_text(json.dumps(result, indent=2), encoding="utf-8")

    summary = {
        "pages": len(pages),
        "internal_edges": result["edges"],
        "broken_internal_links": len(broken),
        "broken_fragments": len(broken_fragments),
        "true_orphans": len(true_orphans),
        "functional_orphans": len(functional_orphans),
        "deep_commercial_pages": len(deep_commercial),
        "max_click_depth": result["max_click_depth"],
        "meta_refresh_pages": len(meta_refresh_pages),
        "lychee": lychee_state["state"],
        "payload": str(out_dir / "link-graph.json"),
    }
    print(json.dumps(summary, indent=2))
    return 1 if broken or broken_fragments else 0


if __name__ == "__main__":
    sys.exit(main())
