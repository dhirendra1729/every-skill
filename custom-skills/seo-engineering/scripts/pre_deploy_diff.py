#!/usr/bin/env python3
"""pre_deploy_diff.py - Snapshot and diff SEO attributes across build outputs.

Snapshot mode records per-route SEO attributes (title, meta description,
canonical, robots meta, h1, visible word count, internal link count, rendered
dates, JSON-LD @types) for every route in a build directory. Diff mode compares
a candidate build against the baseline and flags silent regressions before they
ship. This pattern caught 821 off-by-one UTC blog dates and an empty SVG-wrapped
<h1> in a 5,500-page Astro deployment.

Usage:
  python3 pre_deploy_diff.py --snapshot --root dist/ --out .seo-audit/<run-id>/
  python3 pre_deploy_diff.py --baseline <baseline.json> --root dist-new/ --out .seo-audit/<run-id>/
"""

from __future__ import annotations

import argparse
import html.parser
import json
import re
import sys
from pathlib import Path

SCHEMA_VERSION = "1.0.0"

DATE_RE = re.compile(r"\b(20\d{2}[-/][01]?\d[-/][0-3]?\d|[A-Z][a-z]+ \d{1,2}, 20\d{2}|\d{1,2} [A-Z][a-z]+ 20\d{2})\b")


class AttrParser(html.parser.HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title = ""
        self._in_title = False
        self.meta: dict[str, str] = {}
        self.canonical = ""
        self.robots_meta = ""
        self.h1s: list[str] = []
        self._in_h1 = False
        self._h1_buf = ""
        self.internal_links = 0
        self.word_count = 0
        self._skip = 0
        self.jsonld_types: list[str] = []
        self._in_jsonld = False
        self._buf = ""
        self.text_chunks: list[str] = []

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        if tag in ("script", "style", "noscript"):
            self._skip += 1
            if tag == "script" and a.get("type", "").lower() == "application/ld+json":
                self._in_jsonld = True
                self._buf = ""
        elif tag == "title":
            self._in_title = True
        elif tag == "h1":
            self._in_h1 = True
            self._h1_buf = ""
        elif tag == "meta":
            key = (a.get("name") or a.get("property") or "").lower()
            if key:
                self.meta[key] = a.get("content", "")
                if key == "robots":
                    self.robots_meta = a.get("content", "")
        elif tag == "link" and "canonical" in (a.get("rel") or "").lower():
            self.canonical = a.get("href", "")
        elif tag == "a":
            href = a.get("href", "")
            if href and not href.startswith(("http://", "https://", "mailto:", "tel:")):
                self.internal_links += 1

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript"):
            self._skip = max(0, self._skip - 1)
            if tag == "script" and self._in_jsonld:
                self._in_jsonld = False
                for m in re.finditer(r'"@type"\s*:\s*"(\w+)"', self._buf):
                    self.jsonld_types.append(m.group(1))
        elif tag == "title":
            self._in_title = False
        elif tag == "h1":
            self._in_h1 = False
            self.h1s.append(re.sub(r"\s+", " ", self._h1_buf.strip()))

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        if self._in_h1:
            self._h1_buf += data
        if self._in_jsonld:
            self._buf += data
            return
        if self._skip == 0 and data.strip():
            self.text_chunks.append(data)
            self.word_count += len(data.split())


def route_key(root: Path, f: Path) -> str:
    rel = "/" + str(f.relative_to(root)).replace("\\", "/")
    rel = rel.removesuffix("index.html").removesuffix(".html")
    return rel.rstrip("/") or "/"


def snapshot(root: Path) -> dict:
    pages: dict[str, dict] = {}
    for f in sorted(root.rglob("*.html")):
        if not f.is_file():
            continue
        p = AttrParser()
        try:
            p.feed(f.read_text(encoding="utf-8", errors="replace"))
        except Exception:
            pass
        text = " ".join(p.text_chunks)
        pages[route_key(root, f)] = {
            "title": p.title.strip(),
            "meta_description": p.meta.get("description", ""),
            "canonical": p.canonical,
            "robots_meta": p.robots_meta,
            "h1": p.h1s[0] if p.h1s else "",
            "h1_count": len([h for h in p.h1s if h]),
            "word_count": p.word_count,
            "internal_links": p.internal_links,
            "dates": sorted(set(DATE_RE.findall(text)))[:10],
            "jsonld_types": sorted(set(p.jsonld_types)),
        }
    return {"schema_version": SCHEMA_VERSION, "root": str(root), "pages": pages}


def diff(baseline: dict, candidate: dict) -> list[dict]:
    findings: list[dict] = []

    def add(route: str, attr: str, state: str, before, after):
        findings.append({"route": route, "attribute": attr, "state": state,
                         "before": before, "after": after})

    base_pages = baseline.get("pages", {})
    cand_pages = candidate.get("pages", {})

    for route in sorted(set(base_pages) | set(cand_pages)):
        b = base_pages.get(route)
        c = cand_pages.get(route)
        if b is None:
            add(route, "route", "WARN", None, "NEW ROUTE")
            continue
        if c is None:
            add(route, "route", "FAIL", "existed", "REMOVED (verify a 301 is mapped)")
            continue

        if b["title"] != c["title"]:
            state = "FAIL" if (not c["title"] or not b["title"]) else "WARN"
            add(route, "title", state, b["title"][:80], c["title"][:80])
        if b["meta_description"] != c["meta_description"]:
            add(route, "meta_description", "WARN", b["meta_description"][:80], c["meta_description"][:80])
        if b["canonical"] != c["canonical"]:
            add(route, "canonical", "FAIL", b["canonical"], c["canonical"])
        if b["robots_meta"] != c["robots_meta"]:
            severity = "FAIL" if "noindex" in c["robots_meta"].lower() else "WARN"
            add(route, "robots_meta", severity, b["robots_meta"], c["robots_meta"])
        if b["h1"] != c["h1"]:
            state = "FAIL" if not c["h1"] else "WARN"
            add(route, "h1", state, b["h1"][:80], c["h1"][:80])
        if b["word_count"] and c["word_count"] is not None:
            if c["word_count"] == 0 and b["word_count"] > 0:
                add(route, "word_count", "FAIL", b["word_count"], 0)
            elif abs(c["word_count"] - b["word_count"]) / max(b["word_count"], 1) > 0.5:
                add(route, "word_count", "WARN", b["word_count"], c["word_count"])
        if b["internal_links"] and abs(c["internal_links"] - b["internal_links"]) / max(b["internal_links"], 1) > 0.5:
            add(route, "internal_links", "WARN", b["internal_links"], c["internal_links"])
        if b["dates"] != c["dates"]:
            add(route, "rendered_dates", "WARN", b["dates"][:5], c["dates"][:5])
        lost_types = sorted(set(b["jsonld_types"]) - set(c["jsonld_types"]))
        if lost_types:
            add(route, "jsonld_types", "FAIL", b["jsonld_types"], c["jsonld_types"])

    return findings


def main() -> int:
    ap = argparse.ArgumentParser(description="Snapshot or diff per-route SEO attributes between builds.")
    ap.add_argument("--snapshot", action="store_true", help="record a baseline snapshot of --root")
    ap.add_argument("--baseline", help="path to a baseline snapshot JSON (diff mode)")
    ap.add_argument("--root", required=True, help="build directory to snapshot or diff")
    ap.add_argument("--out", required=True, help=".seo-audit/<run-id>/ output directory")
    args = ap.parse_args()

    root = Path(args.root).resolve()
    if not root.is_dir():
        print(json.dumps({"error": f"not a directory: {root}"}))
        return 2

    out_dir = Path(args.out)
    (out_dir / "verify").mkdir(parents=True, exist_ok=True)

    cand = snapshot(root)

    if args.snapshot:
        path = out_dir / "verify" / "pre-deploy-baseline.json"
        path.write_text(json.dumps(cand, indent=2), encoding="utf-8")
        print(json.dumps({"mode": "snapshot", "routes": len(cand["pages"]), "baseline": str(path)}, indent=2))
        return 0

    if not args.baseline:
        print(json.dumps({"error": "diff mode requires --baseline <snapshot.json>"}))
        return 2

    baseline = json.loads(Path(args.baseline).read_text(encoding="utf-8"))
    findings = diff(baseline, cand)
    fails = [f for f in findings if f["state"] == "FAIL"]

    payload = out_dir / "verify" / "post-fix-diff.json"
    payload.write_text(json.dumps({"schema_version": SCHEMA_VERSION, "findings": findings}, indent=2), encoding="utf-8")

    summary = {
        "mode": "diff",
        "routes_compared": len(set(baseline.get("pages", {})) | set(cand["pages"])),
        "total_findings": len(findings),
        "fails": len(fails),
        "fail_routes": sorted({f"{f['route']}:{f['attribute']}" for f in fails})[:40],
        "payload": str(payload),
    }
    print(json.dumps(summary, indent=2))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
