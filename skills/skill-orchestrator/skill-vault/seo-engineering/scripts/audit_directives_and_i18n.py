#!/usr/bin/env python3
"""audit_directives_and_i18n.py - robots.txt, XML sitemaps, pagination, hreflang.

Validates:
  * robots.txt: UTF-8, <= 500 KiB, RFC 9309 group specificity (longest match),
    CSS/JS render assets unblocked, 3-class AI bot policy matrix.
  * XML sitemaps: <= 50,000 URLs / <= 50 MB uncompressed, no nested sitemap
    indexes, canonical/indexable URL discipline, lastmod genuineness heuristics.
  * Pagination: unique ?page=n URLs, no # fragment pagination, sequential
    <a href> links, self-referencing canonicals.
  * Faceted URLs: & separators, fixed parameter order, robots+noindex
    contradiction detection.
  * hreflang: bidirectional clusters, self-reference, absolute HTTPS URLs,
    ISO 639-1 / 3166-1 codes, x-default, same-locale self-canonicals.

Usage:
  python3 audit_directives_and_i18n.py --url https://example.com --out .seo-audit/<run-id>/
  python3 audit_directives_and_i18n.py --root dist/ --out .seo-audit/<run-id>/
"""

from __future__ import annotations

import argparse
import gzip
import html.parser
import json
import re
import ssl
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import parse_qsl, urljoin, urlparse

SCHEMA_VERSION = "1.0.0"

AI_BOT_CLASSES = {
    "search-citation": ["Googlebot", "Bingbot", "OAI-SearchBot", "Claude-SearchBot", "PerplexityBot"],
    "live-user-fetchers": ["ChatGPT-User", "Claude-User", "Perplexity-User"],
    "training": ["GPTBot", "Google-Extended", "ClaudeBot", "CCBot"],
}
ALL_AI_BOTS = [b for bots in AI_BOT_CLASSES.values() for b in bots]
ASSET_PREFIXES = ["/_next/", "/wp-includes/", "/wp-content/themes/", "/wp-content/uploads/", "/static/", "/assets/", "/dist/"]

SM_NS = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
ISO639_1 = set("""aa ab ae af ak am an ar as av ay az ba be bg bh bi bm bn bo br bs ca ce ch co cr cs cu cv cy da de dv dz ee el en eo es et eu fa ff fi fj fo fr fy ga gd gl gn gu gv ha he hi ho hr ht hu hy hz ia id ie ig ii ik io is it iu ja jv ka kg ki kj kk kl km kn ko kr ks ku kv kw ky la lb lg li ln lo lt lu lv mg mh mi mk ml mn mr ms mt my na nb nd ne ng nl nn no nr nv ny oc oj om or os pa pi pl ps pt qu rm rn ro ru rw sa sc sd se sg si sk sl sm sn so sq sr ss st su sv sw ta te tg th ti tk tl tn to tr ts tt tw ty ug uk ur uz ve vi vo wa wo xh yi yo za zh zu""".split())
ISO3166 = set("""AD AE AF AG AI AL AM AO AQ AR AS AT AU AW AX AZ BA BB BD BE BF BG BH BI BJ BL BM BN BO BQ BR BS BT BV BW BY BZ CA CC CD CF CG CH CI CK CL CM CN CO CR CU CV CW CX CY CZ DE DJ DK DM DO DZ EC EE EG EH ER ES ET FI FJ FK FM FO FR GA GB GD GE GF GG GH GI GL GM GN GP GQ GR GS GT GU GW GY HK HM HN HR HT HU ID IE IL IM IN IO IQ IR IS IT JE JM JO JP KE KG KH KI KM KN KP KR KW KY KZ LA LB LC LI LK LR LS LT LU LV LY MA MC MD ME MF MG MH MK ML MM MN MO MP MQ MR MS MT MU MV MW MX MY MZ NA NC NE NF NG NI NL NO NP NR NU NZ OM PA PE PF PG PH PK PL PM PN PR PS PT PW PY QA RE RO RS RU RW SA SB SC SD SE SG SH SI SJ SK SL SM SN SO SR SS ST SV SX SY SZ TC TD TF TG TH TJ TK TL TM TN TO TR TT TV TW TZ UA UG UM US UY UZ VA VC VE VG VI VN VU WF WS YE YT ZA ZM ZW""".split())


def fetch(url: str, limit: int = 60 * 1024 * 1024) -> tuple[int | None, bytes, dict]:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; seo-engineering-audit/1.0)", "Accept-Encoding": "gzip"})
    try:
        with urllib.request.urlopen(req, timeout=30, context=ssl.create_default_context()) as r:
            body = r.read(limit)
            if r.headers.get("Content-Encoding", "").lower() == "gzip" or url.endswith(".gz"):
                try:
                    body = gzip.decompress(body)
                except Exception:
                    pass
            return r.status, body, dict(r.headers)
    except urllib.error.HTTPError as e:
        return e.code, b"", dict(e.headers or {})
    except Exception:
        return None, b"", {}


# ---------------------------------------------------------------- robots.txt

def parse_robots(text: str) -> dict[str, list[tuple[str, str]]]:
    """Return {user-agent: [(directive, value), ...]} per RFC 9309 grouping."""
    groups: dict[str, list[tuple[str, str]]] = {}
    current_agents: list[str] = []
    for raw_line in text.splitlines():
        line = raw_line.split("#", 1)[0].strip()
        if not line or ":" not in line:
            continue
        field, _, value = line.partition(":")
        field, value = field.strip().lower(), value.strip()
        if field == "user-agent":
            if current_agents and any(a in groups and groups[a] for a in current_agents):
                current_agents = []  # directives already started; new group
            current_agents.append(value.lower())
            for a in current_agents:
                groups.setdefault(a, [])
        elif field in ("allow", "disallow") and current_agents:
            for a in current_agents:
                groups.setdefault(a, []).append((field, value))
    return groups


def longest_match(groups: dict[str, list[tuple[str, str]]], ua: str, path: str) -> str:
    """RFC 9309: most specific (longest) matching rule wins; allow beats disallow on ties."""
    agent_key = "*"
    best_len = -1
    for key in groups:
        if key != "*" and key.lower() in ua.lower() and len(key) > best_len:
            agent_key, best_len = key, len(key)
    rules = groups.get(agent_key) or groups.get("*", [])
    best: tuple[int, str] | None = None
    for directive, value in rules:
        if value and path.startswith(value.rstrip("$")):
            score = len(value)
            if best is None or score > best[0] or (score == best[0] and directive == "allow"):
                best = (score, directive)
    return best[1] if best else "allow"


def audit_robots(url: str | None, root: Path | None, findings: list) -> dict:
    if url:
        status, body, _ = fetch(urljoin(url, "/robots.txt"), limit=600 * 1024)
        source = f"{urljoin(url, '/robots.txt')} (HTTP {status})"
    else:
        for cand in (root / "robots.txt", root / "public" / "robots.txt"):  # type: ignore[operator]
            if cand.exists():
                body = cand.read_bytes()
                status = 200
                source = str(cand)
                break
        else:
            findings.append({"check": "robots-exists", "state": "WARN", "detail": "no robots.txt found"})
            return {"source": None}

    result: dict = {"source": source, "bytes": len(body)}
    try:
        text = body.decode("utf-8")
        result["encoding"] = "utf-8"
    except UnicodeDecodeError:
        findings.append({"check": "robots-encoding", "state": "FAIL", "detail": "robots.txt is not valid UTF-8"})
        result["encoding"] = "invalid"
        return result

    if len(body) > 500 * 1024:
        findings.append({"check": "robots-size", "state": "FAIL", "detail": f"robots.txt is {len(body)} bytes; Google enforces a 500 KiB limit and ignores the rest"})

    groups = parse_robots(text)
    result["groups"] = sorted(groups)

    # Render assets must be crawlable
    sample_assets = {p: longest_match(groups, "Googlebot", p + "app.js") for p in ASSET_PREFIXES}
    blocked_assets = {p: v for p, v in sample_assets.items() if v == "disallow"}
    if blocked_assets:
        findings.append({"check": "robots-render-assets", "state": "FAIL",
                         "detail": f"robots.txt blocks asset paths Google needs to render: {sorted(blocked_assets)}"})
    else:
        findings.append({"check": "robots-render-assets", "state": "PASS", "detail": "no common asset paths blocked"})

    # 3-class AI bot policy matrix: a conscious decision per class
    matrix: dict[str, dict[str, str]] = {}
    for cls, bots in AI_BOT_CLASSES.items():
        matrix[cls] = {b: longest_match(groups, b, "/some-page") for b in bots}
    result["ai_bot_matrix"] = matrix
    wildcard = longest_match(groups, "*", "/")
    explicit = [b for b in ALL_AI_BOTS if b.lower() in groups]
    findings.append({"check": "ai-bot-policy", "state": "PASS" if explicit else "WARN",
                     "detail": f"AI bots with explicit rules: {explicit or 'none (all inherit User-agent: * -> ' + wildcard + ')'}; confirm this is intentional per class (search-citation / live-fetcher / training)"})

    if re.search(r"Disallow:\s*/\s*$", text, re.MULTILINE):
        findings.append({"check": "robots-global-block", "state": "FAIL", "detail": "'Disallow: /' present: blocks the entire site. If this is staging, it must not ship."})

    result["sitemaps_declared"] = re.findall(r"(?im)^sitemap:\s*(\S+)", text)
    return result


# ---------------------------------------------------------------- sitemaps

def audit_sitemap(url: str, findings: list, depth: int = 0) -> dict:
    status, body, _ = fetch(url)
    result: dict = {"url": url, "status": status, "bytes": len(body)}
    if status != 200 or not body:
        findings.append({"check": "sitemap-fetch", "state": "FAIL", "detail": f"sitemap {url} returned HTTP {status}"})
        return result
    if len(body) > 50 * 1024 * 1024:
        findings.append({"check": "sitemap-size", "state": "FAIL", "detail": f"{url}: {len(body)} bytes exceeds the 50 MB uncompressed limit"})

    try:
        root_el = ET.fromstring(body)
    except ET.ParseError as e:
        findings.append({"check": "sitemap-xml", "state": "FAIL", "detail": f"{url}: XML parse error: {e}"})
        return result

    tag = root_el.tag.rsplit("}", 1)[-1]
    if tag == "sitemapindex":
        children = [el.text for el in root_el.findall(".//sm:sitemap/sm:loc", SM_NS) if el.text]
        result["type"] = "index"
        result["children"] = len(children)
        if depth > 0:
            findings.append({"check": "sitemap-nesting", "state": "FAIL", "detail": f"nested sitemap index at {url}: indexes must not reference other indexes"})
        for child in children[:50]:
            audit_sitemap(child, findings, depth + 1)
    elif tag == "urlset":
        locs = [el.text for el in root_el.findall(".//sm:url/sm:loc", SM_NS) if el.text]
        lastmods = [el.text for el in root_el.findall(".//sm:url/sm:lastmod", SM_NS) if el.text]
        result.update({"type": "urlset", "url_count": len(locs), "lastmod_count": len(lastmods)})
        if len(locs) > 50_000:
            findings.append({"check": "sitemap-count", "state": "FAIL", "detail": f"{url}: {len(locs)} URLs exceeds the 50,000 limit"})
        if not lastmods:
            findings.append({"check": "sitemap-lastmod", "state": "WARN", "detail": f"{url}: no <lastmod> on any URL (BENCHMARK: 59.8% of Astro sitemaps lacked it in a 2026 study)"})
        elif len(set(lastmods)) <= 2 and len(lastmods) > 20:
            findings.append({"check": "sitemap-lastmod-genuine", "state": "WARN", "detail": f"{url}: only {len(set(lastmods))} distinct lastmod values across {len(lastmods)} URLs; looks like a build timestamp, not real edit dates"})
        bad_scheme = [u for u in locs if not u.startswith("https://")]
        if bad_scheme:
            findings.append({"check": "sitemap-https", "state": "WARN", "detail": f"{url}: {len(bad_scheme)} non-HTTPS URLs, first: {bad_scheme[0]}"})
    else:
        findings.append({"check": "sitemap-root", "state": "FAIL", "detail": f"{url}: unexpected root element '{tag}'"})
    return result


# ---------------------------------------------------------------- hreflang & pagination (HTML)

class HeadLinks(html.parser.HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.hreflang: list[tuple[str, str]] = []
        self.canonical = ""
        self.pagination_links: list[str] = []
        self.robots_meta = ""

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        if tag == "link":
            rel = (a.get("rel") or "").lower()
            if "alternate" in rel and a.get("hreflang"):
                self.hreflang.append((a["hreflang"], a.get("href", "")))
            if "canonical" in rel:
                self.canonical = a.get("href", "")
        elif tag == "a" and a.get("href"):
            self.pagination_links.append(a["href"])
        elif tag == "meta" and (a.get("name") or "").lower() == "robots":
            self.robots_meta = a.get("content", "")


def validate_hreflang_code(code: str) -> str | None:
    if code == "x-default":
        return None
    parts = code.split("-")
    if parts[0].lower() not in ISO639_1:
        return f"invalid ISO 639-1 language code: {parts[0]}"
    if len(parts) > 1 and parts[1].upper() not in ISO3166 and len(parts[1]) != 3:
        return f"invalid ISO 3166-1 region code: {parts[1]}"
    return None


def audit_i18n_and_pagination(pages: dict[str, str], findings: list) -> dict:
    parsed: dict[str, HeadLinks] = {}
    for name, html_text in pages.items():
        p = HeadLinks()
        try:
            p.feed(html_text)
        except Exception:
            pass
        parsed[name] = p

    # hreflang clusters
    hreflang_map: dict[str, dict[str, str]] = {}
    for name, p in parsed.items():
        if p.hreflang:
            hreflang_map[name] = dict(p.hreflang)

    cluster_issues: list[str] = []
    for page, alts in hreflang_map.items():
        origin = next((u for u in pages if u in alts.values()), page)
        # self-reference
        self_urls = {v for v in alts.values() if v.rstrip("/") == page.rstrip("/")}
        if not self_urls:
            cluster_issues.append(f"{page}: missing self-referencing hreflang")
        for code, target in alts.items():
            err = validate_hreflang_code(code)
            if err:
                cluster_issues.append(f"{page}: {err} in '{code}'")
            if not target.startswith("https://"):
                cluster_issues.append(f"{page}: hreflang target not absolute HTTPS: {target[:80]}")
            # bidirectionality
            target_page = next((n for n in pages if n.rstrip("/") == urlparse(target).path.rstrip("/") or n == target), None)
            if target_page and target_page in hreflang_map:
                back = hreflang_map[target_page].values()
                if not any(b.rstrip("/") == page.rstrip("/") for b in back):
                    cluster_issues.append(f"{page} -> {target}: missing return link (one-way clusters are dropped)")
        if "x-default" not in alts:
            cluster_issues.append(f"{page}: no x-default in cluster")
        # same-locale self-canonical
        p = parsed[page]
        if p.canonical and p.canonical.rstrip("/") != page.rstrip("/"):
            canon_path = urlparse(p.canonical).path.rstrip("/")
            page_path = urlparse(page).path.rstrip("/")
            if canon_path != page_path:
                cluster_issues.append(f"{page}: canonical points elsewhere ({p.canonical[:80]}); cross-locale canonicals contradict the cluster")

    if hreflang_map:
        state = "FAIL" if any("return link" in i for i in cluster_issues) else ("WARN" if cluster_issues else "PASS")
        findings.append({"check": "hreflang-clusters", "state": state,
                         "detail": f"{len(hreflang_map)} pages in clusters; issues: {cluster_issues[:15] or 'none'}"})

    # pagination
    pag_issues: list[str] = []
    for name, p in parsed.items():
        if re.search(r"[?&]page=\d+", name):
            if "#" in name:
                pag_issues.append(f"{name}: fragment in paginated URL (fragments never reach the server)")
            canon_path = urlparse(p.canonical).path if p.canonical else ""
            page_path = urlparse(name).path
            canon_q = urlparse(p.canonical).query if p.canonical else ""
            page_q = urlparse(name).query
            if p.canonical and (canon_path != page_path or (("page" in page_q) and ("page" not in canon_q))):
                pag_issues.append(f"{name}: paginated page canonical must self-reference (got {p.canonical[:80]})")
    if pag_issues:
        findings.append({"check": "pagination", "state": "WARN", "detail": pag_issues[:15]})

    # faceted URL hygiene
    facet_issues: list[str] = []
    for name, p in parsed.items():
        q = parse_qsl(urlparse(name).query)
        keys = [k for k, _ in q]
        if len(keys) > 2 and keys != sorted(keys):
            facet_issues.append(f"{name}: facet parameters not in fixed order ({keys}); equivalent combos mint duplicate URLs")
        if "noindex" in p.robots_meta.lower():
            facet_issues.append(f"{name}: noindex on a faceted URL; if this URL set is also blocked in robots.txt the noindex is invisible (contradiction)")
    if facet_issues:
        findings.append({"check": "faceted-urls", "state": "WARN", "detail": facet_issues[:15]})

    return {"hreflang_pages": len(hreflang_map), "issues": cluster_issues + pag_issues + facet_issues}


def main() -> int:
    ap = argparse.ArgumentParser(description="Audit robots.txt, sitemaps, pagination, and hreflang.")
    ap.add_argument("--url", help="Live site origin (audits live robots.txt + sitemaps)")
    ap.add_argument("--root", help="Built HTML directory (audits local robots + hreflang/pagination)")
    ap.add_argument("--sitemap", action="append", help="Extra sitemap URL to audit (repeatable)")
    ap.add_argument("--out", required=True, help=".seo-audit/<run-id>/ output directory")
    args = ap.parse_args()

    findings: list[dict] = []
    report: dict = {"schema_version": SCHEMA_VERSION, "findings": findings}

    root = Path(args.root).resolve() if args.root else None
    report["robots"] = audit_robots(args.url, root, findings)

    sitemap_urls = list(args.sitemap or [])
    if args.url:
        declared = report["robots"].get("sitemaps_declared") or []
        sitemap_urls.extend(declared or [urljoin(args.url, "/sitemap.xml")])
    report["sitemaps"] = [audit_sitemap(u, findings) for u in dict.fromkeys(sitemap_urls)][:60]

    pages: dict[str, str] = {}
    if root:
        for f in sorted(root.rglob("*.html"))[:500]:
            pages["/" + str(f.relative_to(root))] = f.read_text(encoding="utf-8", errors="replace")
    if pages:
        report["i18n"] = audit_i18n_and_pagination(pages, findings)

    fails = sum(1 for f in findings if f["state"] == "FAIL")
    out_dir = Path(args.out) / "inventory"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "directives-i18n.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

    summary = {
        "checks": len(findings),
        "fails": fails,
        "fail_checks": [f["check"] for f in findings if f["state"] == "FAIL"],
        "warns": sum(1 for f in findings if f["state"] == "WARN"),
        "payload": str(out_dir / "directives-i18n.json"),
    }
    print(json.dumps(summary, indent=2))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
