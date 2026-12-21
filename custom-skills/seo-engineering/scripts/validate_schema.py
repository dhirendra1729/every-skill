#!/usr/bin/env python3
"""validate_schema.py - Structured data validation for built or live HTML.

Extracts JSON-LD from every page and checks: JSON syntax, @graph/@id entity
connectivity, duplicate entity collisions across blocks, unescaped `<` in inline
scripts, required Google properties for active rich-result types, parity against
visible page text, and retired rich-result types (FAQPage, HowTo, SearchAction,
EnergyConsumptionDetails, and the 2025-2026 phased-out set).

Microdata and RDFa are detected but not fully validated without `extruct`:
those checks report UNMEASURED, never a silent pass.

Usage:
  python3 validate_schema.py --root dist/ --out .seo-audit/<run-id>/
  python3 validate_schema.py --url https://example.com/page --out .seo-audit/<run-id>/
"""

from __future__ import annotations

import argparse
import html.parser
import json
import re
import ssl
import sys
import urllib.request
from pathlib import Path

SCHEMA_VERSION = "1.0.0"

RETIRED_TYPES = {
    "FAQPage": "rich results permanently removed May 7, 2026 (docs and Search Console report removed June 2026)",
    "HowTo": "rich results retired September 2023",
    "SearchAction": "sitelinks search box retired November 2024",
    "EnergyConsumptionDetails": "phased out; use Certification instead",
    "CourseInfo": "phased out 2025-2026",
    "ClaimReview": "phased out 2025-2026",
    "EstimatedSalary": "phased out 2025-2026",
    "LearningVideo": "phased out 2025-2026",
    "SpecialAnnouncement": "phased out 2025-2026",
    "VehicleListing": "phased out 2025-2026",
}

# Minimal required Google properties for active rich-result types (late-2026 docs).
REQUIRED_PROPS: dict[str, list[str]] = {
    "Article": ["headline", "image", "datePublished", "author"],
    "NewsArticle": ["headline", "image", "datePublished", "author"],
    "BlogPosting": ["headline", "image", "datePublished", "author"],
    "Product": ["name", "image"],
    "LocalBusiness": ["name", "address"],
    "Organization": ["name", "url"],
    "BreadcrumbList": ["itemListElement"],
    "VideoObject": ["name", "description", "thumbnailUrl", "uploadDate"],
    "Event": ["name", "startDate", "location"],
    "Review": ["itemReviewed", "reviewRating", "author"],
    "Person": ["name"],
    "WebSite": ["name", "url"],
}

# Product needs at least one of these to qualify for rich results.
PRODUCT_ONE_OF = ["offers", "review", "aggregateRating"]


class Extractor(html.parser.HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=False)
        self.jsonld_raw: list[str] = []       # raw text exactly as served
        self.microdata_types: list[str] = []  # itemtype values seen
        self.rdfa_seen = False
        self.visible_text: list[str] = []
        self._in_jsonld = False
        self._buf: list[str] = []
        self._skip_depth = 0

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        if tag == "script":
            self._skip_depth += 1
            if a.get("type", "").lower() == "application/ld+json":
                self._in_jsonld = True
                self._buf = []
        elif tag == "style" or tag == "noscript":
            self._skip_depth += 1
        if "itemtype" in a:
            self.microdata_types.append(a["itemtype"])
        if "vocab" in a or "typeof" in a:
            self.rdfa_seen = True

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript"):
            self._skip_depth = max(0, self._skip_depth - 1)
            if tag == "script" and self._in_jsonld:
                self._in_jsonld = False
                self.jsonld_raw.append("".join(self._buf))

    def handle_data(self, data):
        if self._in_jsonld:
            self._buf.append(data)
        elif self._skip_depth == 0 and data.strip():
            self.visible_text.append(data)


def node_types(node, acc):
    """Collect every @type in a JSON-LD tree."""
    if isinstance(node, dict):
        t = node.get("@type")
        if isinstance(t, str):
            acc.append(t)
        elif isinstance(t, list):
            acc.extend(x for x in t if isinstance(x, str))
        for v in node.values():
            node_types(v, acc)
    elif isinstance(node, list):
        for item in node:
            node_types(item, acc)


def flatten_graph(doc):
    """Return all entity dicts in a JSON-LD doc (top level + @graph)."""
    entities = []
    if isinstance(doc, dict):
        if "@graph" in doc and isinstance(doc["@graph"], list):
            entities.extend(e for e in doc["@graph"] if isinstance(e, dict))
        if "@type" in doc:
            entities.append(doc)
    elif isinstance(doc, list):
        entities.extend(e for e in doc if isinstance(e, dict))
    return entities


def validate_page(name: str, html_text: str) -> dict:
    ex = Extractor()
    try:
        ex.feed(html_text)
    except Exception:
        pass

    findings: list[dict] = []

    def add(check: str, state: str, detail: str, missing: str | None = None) -> None:
        row = {"check": check, "state": state, "detail": detail}
        if missing:
            row["missing_dependency"] = missing
        findings.append(row)

    if not ex.jsonld_raw and not ex.microdata_types and not ex.rdfa_seen:
        add("structured-data-present", "WARN", "no JSON-LD, Microdata, or RDFa found on the page")
        return {"page": name, "findings": findings}

    visible = " ".join(ex.visible_text).lower()
    visible_norm = re.sub(r"\s+", " ", visible)

    all_entities: list[dict] = []
    all_ids: set[str] = set()
    id_refs: set[str] = set()
    type_counter: dict[str, int] = {}

    for i, raw in enumerate(ex.jsonld_raw):
        # Unescaped '<' inside the script body (XSS/parser risk, PDF trap T8)
        for m in re.finditer(r"<", raw):
            ctx = raw[max(0, m.start() - 40): m.start() + 40]
            if "<" in raw and not re.search(r"<\\u", raw):  # crude: any raw '<'
                add("jsonld-escaping", "WARN", f"block {i}: literal '<' in JSON-LD; escape as \\u003c (context: ...{ctx.strip()[:60]}...)")
                break

        try:
            doc = json.loads(raw)
        except json.JSONDecodeError as e:
            add("jsonld-syntax", "FAIL", f"block {i}: invalid JSON ({e})")
            continue

        entities = flatten_graph(doc)
        all_entities.extend(entities)
        for ent in entities:
            ent_id = ent.get("@id")
            if isinstance(ent_id, str):
                all_ids.add(ent_id)

    # Gather @id references used as link values
    def collect_refs(node):
        if isinstance(node, dict):
            for k, v in node.items():
                if k == "@id" and isinstance(v, str):
                    id_refs.add(v)
                else:
                    collect_refs(v)
        elif isinstance(node, list):
            for item in node:
                collect_refs(item)

    for ent in all_entities:
        collect_refs({k: v for k, v in ent.items() if k != "@id"})
        types: list[str] = []
        node_types(ent, types)
        for t in set(types):
            type_counter[t] = type_counter.get(t, 0) + 1

    # @graph/@id connectivity: referenced IDs should resolve within the page
    dangling = sorted(r for r in id_refs if r not in all_ids and not r.startswith("http"))
    external_ok = sorted(r for r in id_refs if r.startswith("http"))
    if dangling:
        add("graph-connectivity", "WARN", f"@id references with no matching entity on the page: {dangling[:10]}")
    elif id_refs:
        add("graph-connectivity", "PASS", f"{len(id_refs)} @id references resolve ({len(external_ok)} external)")

    # Retired types
    retired_found = sorted(set(type_counter) & set(RETIRED_TYPES))
    for t in retired_found:
        add("retired-type", "FAIL", f"'{t}' present: {RETIRED_TYPES[t]}")

    # Duplicate entity collisions across blocks
    dupes = sorted(t for t, n in type_counter.items() if n > 1 and t not in ("BreadcrumbList", "ListItem"))
    if dupes:
        add("duplicate-entities", "WARN", f"@type emitted more than once on the page (possible theme/plugin collision): {dupes}")

    # Required properties for active types
    for ent in all_entities:
        types: list[str] = []
        node_types(ent, types)
        top_type = ent.get("@type")
        if isinstance(top_type, list):
            top_type = top_type[0] if top_type else None
        if not isinstance(top_type, str):
            continue
        if top_type in REQUIRED_PROPS:
            missing = [p for p in REQUIRED_PROPS[top_type] if p not in ent]
            if top_type == "Product" and not any(p in ent for p in PRODUCT_ONE_OF):
                missing.append("one of offers/review/aggregateRating")
            if missing:
                add("required-properties", "FAIL", f"{top_type} missing required Google properties: {missing}")
        # Visible-content parity: name/headline must appear in visible text
        for prop in ("name", "headline"):
            val = ent.get(prop)
            if isinstance(val, str) and len(val) >= 8:
                probe = re.sub(r"\s+", " ", val.lower()).strip()
                if probe[:60] not in visible_norm:
                    add("visible-parity", "FAIL", f"{top_type}.{prop} not found in visible page text: '{val[:60]}...' (markup must match visible content)")
                break  # one parity probe per entity is enough signal

    if ex.microdata_types:
        add("microdata", "UNMEASURED", f"Microdata present ({len(ex.microdata_types)} itemtypes); full validation requires extruct", missing="pip install extruct")
    if ex.rdfa_seen:
        add("rdfa", "UNMEASURED", "RDFa attributes present; full validation requires extruct", missing="pip install extruct")

    if not any(f["state"] == "FAIL" for f in findings):
        add("overall", "PASS" if findings else "WARN", "no failing schema checks" if findings else "nothing to validate")

    return {"page": name, "entities": len(all_entities), "types": type_counter, "findings": findings}


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; seo-engineering-audit/1.0)"})
    with urllib.request.urlopen(req, timeout=30, context=ssl.create_default_context()) as r:
        return r.read().decode("utf-8", errors="replace")


def main() -> int:
    ap = argparse.ArgumentParser(description="Validate structured data in built or live HTML.")
    ap.add_argument("--root", help="Built HTML directory")
    ap.add_argument("--url", action="append", help="Live URL (repeatable)")
    ap.add_argument("--out", required=True, help=".seo-audit/<run-id>/ output directory")
    args = ap.parse_args()

    if not args.root and not args.url:
        print(json.dumps({"error": "pass --root and/or --url"}))
        return 2

    pages: list[tuple[str, str]] = []
    if args.root:
        root = Path(args.root).resolve()
        for f in sorted(root.rglob("*.html")):
            pages.append(("/" + str(f.relative_to(root)), f.read_text(encoding="utf-8", errors="replace")))
    for u in args.url or []:
        try:
            pages.append((u, fetch(u)))
        except Exception as e:
            pages.append((u, ""))
            print(json.dumps({"warning": f"fetch failed for {u}: {e}"}), file=sys.stderr)

    results = [validate_page(name, text) for name, text in pages if text]

    out_dir = Path(args.out) / "inventory"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "schema-validation.json").write_text(
        json.dumps({"schema_version": SCHEMA_VERSION, "results": results}, indent=2), encoding="utf-8")

    fails = sum(1 for r in results for f in r["findings"] if f["state"] == "FAIL")
    unmeasured = sum(1 for r in results for f in r["findings"] if f["state"] == "UNMEASURED")
    summary = {
        "pages_checked": len(results),
        "fail_findings": fails,
        "unmeasured_checks": unmeasured,
        "retired_types_found": sorted({f["detail"].split("'")[1] for r in results for f in r["findings"] if f["check"] == "retired-type"}),
        "payload": str(out_dir / "schema-validation.json"),
    }
    print(json.dumps(summary, indent=2))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
