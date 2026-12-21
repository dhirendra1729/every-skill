#!/usr/bin/env python3
"""diff_raw_vs_rendered.py - Diff raw HTTP HTML against the rendered DOM.

Fetches each URL as Googlebot, GPTBot, OAI-SearchBot, ClaudeBot (and a plain
baseline), then optionally renders it with Playwright. Detects WAF bot
challenges, >2 MB uncompressed HTML (Googlebot's fetch ceiling), empty CSR
shells, hidden streaming blocks, and head-tag placement problems.

Three-state honesty: the rendered-DOM side is UNMEASURED (not skipped silently)
when Playwright is not installed.

Usage:
  python3 diff_raw_vs_rendered.py --url https://example.com/ [--url ...] \
      --out .seo-audit/<run-id>/ [--rendered]

Prints compact triage JSON to stdout; full bodies go to <out>/raw/.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import re
import ssl
import sys
import urllib.error
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

SCHEMA_VERSION = "1.0.0"
GOOGLEBOT_HTML_LIMIT = 2 * 1024 * 1024  # 2 MB uncompressed (Google, Feb 2026 docs)

BOTS = {
    "baseline": "Mozilla/5.0 (compatible; seo-engineering-audit/1.0)",
    "Googlebot": "Mozilla/5.0 (Linux; Android 6.0.1; Nexus 5X Build/MMB29P) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)",
    "GPTBot": "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; GPTBot/1.1; +https://openai.com/gptbot",
    "OAI-SearchBot": "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; OAI-SearchBot/1.0; +https://openai.com/searchbot",
    "ClaudeBot": "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; ClaudeBot/1.0; +claudebot@anthropic.com",
}

WAF_PATTERNS = [
    "cf-chl", "cf-browser-verification", "challenge-platform", "just a moment",
    "attention required", "ddos-guard", "akamai", "perimeterx", "_abck",
]


class HeadParser(HTMLParser):
    """Extract SEO-relevant signals from HTML without pulling raw text into chat."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.title = ""
        self._in_title = False
        self.meta: dict[str, str] = {}
        self.canonical = ""
        self.robots_meta = ""
        self.h1s: list[str] = []
        self._in_h1 = False
        self._h1_buf = ""
        self.links: list[str] = []
        self.jsonld_blocks: list[str] = []
        self._in_jsonld = False
        self._jsonld_buf = ""
        self.word_count = 0
        self._skip_depth = 0  # inside script/style/noscript
        self.head_end_seen = False
        self.meta_in_body: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = {k.lower(): (v or "") for k, v in attrs}
        if tag == "head":
            self.head_end_seen = False
        if tag in ("script", "style", "noscript"):
            self._skip_depth += 1
            if tag == "script" and a.get("type", "").lower() == "application/ld+json":
                self._in_jsonld = True
                self._jsonld_buf = ""
        if tag == "title":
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
                if self.head_end_seen and key in ("description", "og:title", "og:description", "og:url", "twitter:card"):
                    self.meta_in_body.append(key)
        elif tag == "link":
            rel = (a.get("rel") or "").lower()
            if "canonical" in rel:
                self.canonical = a.get("href", "")
            if self.head_end_seen and ("canonical" in rel or "alternate" in rel):
                self.meta_in_body.append(f"link:{rel}")
        elif tag == "a" and a.get("href"):
            self.links.append(a["href"])

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style", "noscript"):
            self._skip_depth = max(0, self._skip_depth - 1)
            if tag == "script" and self._in_jsonld:
                self._in_jsonld = False
                self.jsonld_blocks.append(self._jsonld_buf.strip())
        if tag == "title":
            self._in_title = False
        elif tag == "h1":
            self._in_h1 = False
            if self._h1_buf.strip():
                self.h1s.append(re.sub(r"\s+", " ", self._h1_buf.strip()))
        elif tag == "head":
            self.head_end_seen = True

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title += data
        if self._in_h1:
            self._h1_buf += data
        if self._in_jsonld:
            self._jsonld_buf += data
            return
        if self._skip_depth == 0 and data.strip():
            self.word_count += len(data.split())


def parse_html(html: str) -> HeadParser:
    p = HeadParser()
    try:
        p.feed(html)
    except Exception:
        pass
    return p


def fetch(url: str, ua: str, timeout: int = 30) -> dict:
    req = urllib.request.Request(url, headers={
        "User-Agent": ua,
        "Accept": "text/html,application/xhtml+xml",
        "Accept-Encoding": "gzip",
    })
    ctx = ssl.create_default_context()
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
            raw = resp.read()
            if resp.headers.get("Content-Encoding", "").lower() == "gzip":
                raw = gzip.decompress(raw)
            return {
                "status": resp.status,
                "final_url": resp.geturl(),
                "headers": dict(resp.headers),
                "body_bytes": len(raw),
                "body": raw.decode("utf-8", errors="replace"),
                "error": None,
            }
    except urllib.error.HTTPError as e:
        body = ""
        try:
            body = e.read().decode("utf-8", errors="replace")[:50_000]
        except Exception:
            pass
        return {"status": e.code, "final_url": url, "headers": dict(e.headers or {}),
                "body_bytes": len(body), "body": body, "error": f"HTTP {e.code}"}
    except Exception as e:
        return {"status": None, "final_url": url, "headers": {}, "body_bytes": 0,
                "body": "", "error": str(e)}


def detect_waf(r: dict) -> str | None:
    server = (r["headers"].get("Server", "") + " " + r["headers"].get("server", "")).lower()
    haystack = (r["body"][:20_000] + " " + server).lower()
    for pat in WAF_PATTERNS:
        if pat in haystack:
            return pat
    if r["status"] == 403 and ("cloudflare" in server or "cf-ray" in {k.lower() for k in r["headers"]}):
        return "cloudflare-403"
    return None


def analyze(url: str, out_dir: Path, want_rendered: bool) -> dict:
    result: dict = {"url": url, "bots": {}, "checks": []}

    bodies: dict[str, str] = {}
    for bot, ua in BOTS.items():
        r = fetch(url, ua)
        waf = detect_waf(r)
        entry = {
            "status": r["status"],
            "body_bytes": r["body_bytes"],
            "error": r["error"],
            "waf_challenge": waf,
        }
        if r["body"]:
            p = parse_html(r["body"])
            bodies[bot] = r["body"]
            entry.update({
                "title": p.title.strip()[:120],
                "meta_description": p.meta.get("description", "")[:200],
                "canonical": p.canonical,
                "robots_meta": p.robots_meta,
                "h1": p.h1s[:2],
                "link_count": len(p.links),
                "jsonld_blocks": len(p.jsonld_blocks),
                "word_count": p.word_count,
                "meta_tags_in_body": p.meta_in_body,
                "over_2mb": r["body_bytes"] > GOOGLEBOT_HTML_LIMIT,
            })
            digest = hashlib.sha256(r["body"].encode()).hexdigest()[:12]
            (out_dir / "raw").mkdir(parents=True, exist_ok=True)
            (out_dir / "raw" / f"raw-{bot}-{digest}.html").write_text(r["body"], encoding="utf-8")
        result["bots"][bot] = entry

    base = result["bots"].get("baseline", {})
    checks: list[dict] = []

    def check(name: str, state: str, detail: str, missing: str | None = None) -> None:
        row = {"check": name, "state": state, "detail": detail}
        if missing:
            row["missing_dependency"] = missing
        checks.append(row)

    if base.get("error"):
        check("fetch", "FAIL", f"baseline fetch failed: {base['error']}")
    else:
        check("fetch", "PASS", f"HTTP {base.get('status')}")

    if base.get("waf_challenge"):
        check("waf-challenge", "FAIL", f"bot challenge detected ({base['waf_challenge']}); keep the raw response for diagnosis")

    challenged = [b for b, e in result["bots"].items() if e.get("waf_challenge") or (e.get("status") == 403)]
    ok_bots = [b for b, e in result["bots"].items() if e.get("status") == 200]
    if challenged and ok_bots:
        check("bot-divergence", "WARN", f"differing treatment across bots: blocked/challenged={challenged}, ok={ok_bots}")
    elif challenged:
        check("bot-divergence", "FAIL", f"all crawlers challenged/blocked: {challenged}")

    if base.get("over_2mb"):
        check("html-size", "FAIL", f"uncompressed HTML {base.get('body_bytes')} bytes exceeds Googlebot's 2 MB fetch ceiling; content past the cut is lost")
    elif base.get("body_bytes", 0) > int(0.8 * GOOGLEBOT_HTML_LIMIT):
        check("html-size", "WARN", f"uncompressed HTML {base.get('body_bytes')} bytes is over 80% of the 2 MB ceiling")
    else:
        check("html-size", "PASS", f"{base.get('body_bytes')} bytes")

    wc = base.get("word_count", 0)
    if base.get("status") == 200:
        if wc < 30:
            check("raw-content", "FAIL", f"raw HTML has ~{wc} visible words: empty CSR shell or fully streamed content invisible to non-rendering AI crawlers")
        elif wc < 150:
            check("raw-content", "WARN", f"raw HTML has ~{wc} visible words; confirm primary copy is in the initial response")
        else:
            check("raw-content", "PASS", f"~{wc} visible words in raw HTML")

    if base.get("meta_tags_in_body"):
        check("head-placement", "FAIL", f"SEO tags emitted in <body> (ignored by crawlers): {base['meta_tags_in_body']}")

    if base.get("status") == 200 and not base.get("canonical"):
        check("canonical", "WARN", "no canonical link tag found")

    # Bot byte-count divergence (cached/different pages per UA)
    counts = {b: e.get("body_bytes") for b, e in result["bots"].items() if e.get("status") == 200}
    if len(counts) >= 2:
        lo, hi = min(counts.values()), max(counts.values())
        if hi > 0 and (hi - lo) / hi > 0.5:
            check("bot-content-divergence", "WARN", f"bot responses differ >50% in size: {counts}")

    # Rendered side (optional Playwright)
    rendered_state = "UNMEASURED"
    if want_rendered:
        try:
            from playwright.sync_api import sync_playwright  # type: ignore

            with sync_playwright() as pw:
                browser = pw.chromium.launch()
                page = browser.new_page()
                page.goto(url, wait_until="domcontentloaded", timeout=45_000)
                page.wait_for_timeout(2500)
                html = page.content()
                browser.close()
            rp = parse_html(html)
            digest = hashlib.sha256(html.encode()).hexdigest()[:12]
            (out_dir / "raw" / f"rendered-{digest}.html").write_text(html, encoding="utf-8")
            result["rendered"] = {"word_count": rp.word_count, "title": rp.title.strip()[:120],
                                  "link_count": len(rp.links), "jsonld_blocks": len(rp.jsonld_blocks)}
            delta = rp.word_count - wc
            if wc < 30 and rp.word_count > 150:
                check("raw-vs-rendered", "FAIL", f"CSR shell confirmed: raw ~{wc} words vs rendered ~{rp.word_count}. Non-rendering AI crawlers see an empty page.")
            elif rp.word_count > 0 and delta / max(rp.word_count, 1) > 0.5:
                check("raw-vs-rendered", "WARN", f"rendered DOM adds {delta} words ({wc} raw vs {rp.word_count} rendered); verify what is hidden behind JS/streaming")
            else:
                check("raw-vs-rendered", "PASS", f"raw ~{wc} words vs rendered ~{rp.word_count}")
            rendered_state = "MEASURED"
        except ImportError:
            check("raw-vs-rendered", "UNMEASURED", "rendered DOM not captured", missing="playwright (pip install playwright && playwright install chromium)")
        except Exception as e:
            check("raw-vs-rendered", "UNMEASURED", f"render failed: {e}", missing="working headless browser")
    else:
        check("raw-vs-rendered", "UNMEASURED", "rendered DOM not requested (--rendered not set)", missing="--rendered flag + playwright")

    result["rendered_state"] = rendered_state
    result["checks"] = checks
    worst = "PASS"
    for c in checks:
        if c["state"] == "FAIL":
            worst = "FAIL"
            break
        if c["state"] in ("WARN", "UNMEASURED") and worst == "PASS":
            worst = c["state"]
    result["verdict"] = worst
    return result


def main() -> int:
    ap = argparse.ArgumentParser(description="Diff raw bot HTML vs rendered DOM for SEO/AI-crawler visibility.")
    ap.add_argument("--url", action="append", required=True, help="URL to audit (repeatable)")
    ap.add_argument("--out", required=True, help=".seo-audit/<run-id>/ output directory")
    ap.add_argument("--rendered", action="store_true", help="also render with Playwright when installed")
    args = ap.parse_args()

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    results = [analyze(u, out_dir, args.rendered) for u in args.url]
    (out_dir / "inventory").mkdir(parents=True, exist_ok=True)
    (out_dir / "inventory" / "raw-vs-rendered.json").write_text(
        json.dumps({"schema_version": SCHEMA_VERSION, "results": results}, indent=2), encoding="utf-8")

    summary = {
        "urls": len(results),
        "worst": max((r["verdict"] for r in results), key=lambda s: {"PASS": 0, "UNMEASURED": 1, "WARN": 2, "FAIL": 3}[s]),
        "per_url": [{"url": r["url"], "verdict": r["verdict"],
                     "fails": [c["check"] for c in r["checks"] if c["state"] == "FAIL"],
                     "unmeasured": [c["check"] for c in r["checks"] if c["state"] == "UNMEASURED"]}
                    for r in results],
        "payload": str(out_dir / "inventory" / "raw-vs-rendered.json"),
    }
    print(json.dumps(summary, indent=2))
    return 1 if summary["worst"] == "FAIL" else 0


if __name__ == "__main__":
    sys.exit(main())
