#!/usr/bin/env python3
"""Shared zero-dependency tokenization, alias expansion, and YAML frontmatter parsing.

Python 3.11+ standard library only.
"""
from __future__ import annotations

import re
from typing import Any

# Explicit two-character technical acronyms preserved by the tokenizer
# (fixes documented routing regressions where len > 2 tokenizers drop CI/CD/UI/PR/DB/QA).
SHORT_TERMS: frozenset[str] = frozenset({
    "ci", "cd", "ui", "ux", "pr", "db", "qa", "ai", "ts", "js", "go",
    "io", "os", "tf", "k8", "id", "ad", "cv", "vr", "3d", "mr", "gh",
    "c", "r",
})

# Common English glue words and generic verbs that skew BM25/TF-IDF matching.
STOP_WORDS: frozenset[str] = frozenset({
    "a", "an", "the", "and", "or", "but", "if", "then", "else", "when", "while",
    "for", "to", "of", "in", "on", "at", "by", "with", "from", "into", "onto",
    "about", "over", "under", "after", "before", "between", "through", "during",
    "is", "are", "was", "were", "be", "been", "being", "am", "have", "has", "had",
    "do", "does", "did", "will", "would", "shall", "should", "can", "could", "may",
    "might", "must", "this", "that", "these", "those", "it", "its", "my", "our",
    "your", "their", "we", "you", "they", "i", "me", "us", "them", "he", "she",
    "what", "which", "who", "whom", "whose", "where", "why", "how", "all", "any",
    "both", "each", "few", "more", "most", "other", "some", "such", "no", "nor",
    "not", "only", "own", "same", "so", "than", "too", "very", "just", "also",
    "now", "here", "there", "out", "up", "down", "off", "again", "once", "new",
    "use", "using", "used", "make", "making", "made", "create", "creating", "created",
    "fix", "fixing", "fixed", "help", "please", "want", "need", "like", "get", "set",
    "add", "adding", "added", "update", "updating", "change", "changing", "run",
    "running", "check", "checking", "look", "looking", "work", "working", "good",
    "best", "better", "file", "files", "code", "project", "app", "thing", "things",
    "way", "part", "one", "two", "first", "next", "let", "lets", "try", "give",
    "show", "tell", "something", "someone", "anything", "everything", "based",
    "via", "per", "etc", "eg", "ie", "skill", "skills", "agent", "agents", "task",
    "tasks", "workflow", "workflows", "when", "whenever", "user", "asks", "asked",
    "explain", "talk", "talking", "think", "thinking", "mean", "means", "meaning",
    "rename", "line", "lines", "year", "years", "people", "person", "casual",
    "slang", "aloud", "might", "concept", "sentence", "sentences", "short",
    "hello", "thanks", "thank", "morning", "today", "time", "right",
})

# Clipped-word and acronym synonym expansion map (applied during query expansion).
ALIAS_MAP: dict[str, list[str]] = {
    "ci": ["cicd", "pipeline", "github", "actions", "automation"],
    "cd": ["cicd", "deploy", "deployment", "pipeline", "release"],
    "cicd": ["ci", "cd", "pipeline", "automation", "deploy"],
    "gha": ["github", "actions", "workflow", "agentic"],
    "ui": ["interface", "frontend", "component", "visual", "design"],
    "ux": ["usability", "interface", "frontend", "design"],
    "pr": ["pull", "request", "review", "diff", "git"],
    "mr": ["merge", "request", "review", "diff", "git"],
    "db": ["database", "postgres", "sql", "schema", "migration"],
    "pg": ["postgres", "postgresql", "supabase", "sql", "database"],
    "postgres": ["postgresql", "supabase", "sql", "rls"],
    "rls": ["postgres", "supabase", "row", "level", "security", "policy"],
    "qa": ["test", "testing", "playwright", "e2e", "browser"],
    "e2e": ["playwright", "browser", "end", "testing", "automation"],
    "auth": ["authentication", "authorization", "oauth", "jwt", "session", "rls"],
    "deps": ["dependency", "dependencies", "supply", "chain", "lockfile", "npm", "pypi"],
    "dep": ["dependency", "dependencies", "supply", "chain"],
    "a11y": ["accessibility", "wcag", "aria", "contrast", "screenreader"],
    "perf": ["performance", "latency", "cwv", "lighthouse", "vitals", "optimization"],
    "cwv": ["performance", "web", "vitals", "lighthouse", "lcp", "cls"],
    "sec": ["security", "audit", "vulnerability", "hardening"],
    "vuln": ["vulnerability", "cve", "cvss", "triage", "security", "audit"],
    "cve": ["vulnerability", "triage", "cvss", "brocards", "advisory"],
    "sast": ["semgrep", "codeql", "sarif", "static", "analysis"],
    "docs": ["documentation", "adr", "readme", "drift", "markdown"],
    "doc": ["documentation", "docx", "word", "adr"],
    "mig": ["migration", "deprecation", "schema", "upgrade"],
    "iac": ["terraform", "hashicorp", "infrastructure", "packer"],
    "tf": ["terraform", "hashicorp", "hcl", "stacks"],
    "tdd": ["test", "driven", "red", "green", "refactor"],
    "slop": ["impeccable", "humanizer", "polish", "prose", "anti"],
    "anim": ["motion", "animation", "choreography", "keyframes"],
    "otel": ["opentelemetry", "observability", "tracing", "telemetry", "metrics"],
    "obs": ["observability", "instrumentation", "logging", "metrics", "tracing"],
    "repo": ["repository", "git", "github", "codebase"],
    "gh": ["github", "repository", "actions"],
    "k8s": ["kubernetes", "helm", "container", "cluster"],
    "ts": ["typescript", "types", "playwright"],
    "js": ["javascript", "node", "react", "frontend"],
    "py": ["python", "pytest", "pypi"],
    "rs": ["rust", "cargo", "unsafe", "ffi"],
    "cpp": ["c", "memory", "sanitizer", "review"],
    "sol": ["solidity", "smart", "contract", "blockchain"],
    "web3": ["smart", "contract", "solidity", "blockchain", "entry", "point"],
    "defi": ["dimensional", "analysis", "decimal", "wad", "ray", "contract"],
    "burp": ["burpsuite", "proxy", "http", "security"],
    "yara": ["malware", "ioc", "signature", "detection", "rule"],
    "pdf": ["document", "extract", "merge", "split", "ocr"],
    "ppt": ["pptx", "slides", "presentation", "deck"],
    "pptx": ["slides", "presentation", "deck"],
    "xls": ["xlsx", "spreadsheet", "excel", "csv"],
    "xlsx": ["spreadsheet", "excel", "csv", "formula"],
    "docx": ["word", "document", "memo", "report"],
    "seo": ["search", "schema", "eeat", "geo", "aeo", "sitemap", "crawl"],
    "cro": ["conversion", "marketing", "copywriting", "landing"],
    "diag": ["diagram", "mermaid", "flowchart", "architecture", "archify"],
    "arch": ["architecture", "codebase", "design", "deep", "module"],
    "spec": ["specification", "prd", "requirements", "plan"],
    "bug": ["debug", "debugging", "diagnose", "trace", "error", "crash"],
    "err": ["error", "debugging", "exception", "trace", "recovery"],
    "typeerror": ["debug", "debugging", "error", "recovery", "diagnose", "exception"],
    "referenceerror": ["debug", "debugging", "error", "recovery", "diagnose"],
    "syntaxerror": ["debug", "debugging", "error", "recovery", "diagnose"],
    "traceback": ["debug", "debugging", "error", "recovery", "diagnose"],
    "stacktrace": ["debug", "debugging", "error", "recovery", "diagnose"],
    "undefined": ["debug", "debugging", "error", "recovery"],
    "exception": ["debug", "debugging", "error", "recovery", "diagnose"],
    "fp": ["false", "positive", "verify", "triage", "finding"],
    "fuzz": ["fuzzing", "aflpp", "libfuzzer", "cargo", "harness", "sanitizer"],
    "stripe": ["payment", "checkout", "webhook", "billing", "subscription"],
    "ch": ["clickhouse", "chdb", "analytics", "olap"],
    "codex": ["openai", "cli", "delegate"],
    "retro": ["retrospective", "postmortem", "session", "review"],
    "grill": ["interview", "challenge", "stress", "plan", "requirements"],
    "mattpocock": ["matt", "pocock", "ask-matt"],
    "ship": ["launch", "deploy", "rollout", "rollback", "release"],
    "git": ["commit", "branch", "rebase", "guardrails", "workflow", "versioning"],
}

# Suffix normalization protections (words that should NOT be stripped).
PROTECTED_WORDS: frozenset[str] = frozenset({
    "postgres", "nextjs", "css", "rls", "aws", "gcs", "k8s", "ts", "js", "os",
    "ci", "cd", "ui", "ux", "pr", "db", "qa", "ai", "cvss", "sarif", "deps",
    "docs", "ops", "devops", "https", "tls", "dns", "xss", "csrf", "ssrf",
    "apis", "adrs", "a11y", "i18n", "l10n", "wasm", "rust", "redis", "prisma",
    "playwright", "cypress", "vitest", "pytest", "jest", "semgrep", "codeql",
    "solidity", "cosmos", "solana", "cairo", "algorand", "substrate", "ton",
    "analysis", "chassis", "basis", "status", "focus", "canvas", "alias",
    "series", "species", "process", "access", "express", "harness", "headless",
    "serverless", "business", "address", "progress", "regress", "stress",
    "pass", "class", "less", "sass", "scss", "tailwindcss", "tailwindcss",
    "graphql", "grpc", "openapi", "swagger", "oauth", "oidc", "jwt", "rbac",
    "abac", "yara", "burpsuite", "clickhouse", "supabase", "stripe", "convex",
    "terraform", "packer", "docker", "podman", "bubblewrap", "bwrap",
    "impeccable", "ponytail", "humanizer", "antivibe", "archify", "wayfinder",
    "gstack", "trailmark", "brocards", "footgun", "guardrails", "last30days",
})

_CAMEL_RE = re.compile(r"([a-z0-9])([A-Z])")
_TOKEN_RE = re.compile(r"[a-z0-9]+")


def normalize_stem(token: str) -> str:
    """Safe, deterministic lightweight stemmer without external dependencies."""
    if len(token) <= 3 or token in PROTECTED_WORDS or token in SHORT_TERMS:
        return token
    if token.endswith("ies") and len(token) > 5:
        return token[:-3] + "y"
    if token.endswith("ing") and len(token) > 6:
        stem = token[:-3]
        if len(stem) >= 3 and stem[-1] == stem[-2] and stem[-1] not in ("s", "l", "z"):
            stem = stem[:-1]
        return stem
    if token.endswith("ed") and len(token) > 5 and not token.endswith("eed"):
        stem = token[:-2]
        if len(stem) >= 3 and stem[-1] == stem[-2] and stem[-1] not in ("s", "l", "z"):
            stem = stem[:-1]
        return stem
    if token.endswith("es") and len(token) > 5 and token[-3] in ("s", "x", "z", "h"):
        return token[:-2]
    if token.endswith("s") and len(token) > 4 and not token.endswith(("ss", "us", "is", "as")):
        return token[:-1]
    return token


def tokenize(text: str, *, keep_duplicates: bool = True) -> list[str]:
    """Tokenize text while preserving SHORT_TERMS and splitting camelCase/paths."""
    if not text:
        return []
    # Split camelCase before lowercasing so e.g. 'CodeQL' or 'PlaywrightTest' splits cleanly.
    expanded = _CAMEL_RE.sub(r"\1 \2", text)
    # Normalize common compound tech terms before stripping punctuation.
    lowered = expanded.lower()
    lowered = lowered.replace("ci/cd", " ci cd cicd ").replace("c/c++", " c cpp ").replace("c++", " cpp ")
    lowered = lowered.replace("next.js", " nextjs ").replace("node.js", " nodejs ").replace("vue.js", " vue ")
    lowered = lowered.replace("react native", " reactnative react native ")
    lowered = lowered.replace(".NET", " dotnet ").replace(".net", " dotnet ")
    lowered = lowered.replace("e-e-a-t", " eeat ").replace("e2e", " e2e ")

    raw_tokens = _TOKEN_RE.findall(lowered)
    out: list[str] = []
    seen: set[str] = set()
    for tok in raw_tokens:
        if len(tok) < 2 and tok not in SHORT_TERMS:
            continue
        if len(tok) == 2 and tok not in SHORT_TERMS:
            continue
        if tok.isdigit() and tok not in ("3d",):
            continue
        if tok in STOP_WORDS:
            continue
        norm = normalize_stem(tok)
        if norm in STOP_WORDS:
            continue
        if keep_duplicates:
            out.append(norm)
        elif norm not in seen:
            seen.add(norm)
            out.append(norm)
    return out


def expand_query_tokens(query: str) -> tuple[list[str], dict[str, float]]:
    """Return raw normalized query tokens and weighted term map including alias expansions.

    Original query tokens carry weight 1.0; expanded alias tokens carry weight 0.55 so
    direct matches always outrank fuzzy expansions.
    """
    # Also scan pre-stemmed lowercase words for exact ALIAS_MAP hits (e.g., "deps", "docs", "ci").
    expanded_text = _CAMEL_RE.sub(r"\1 \2", query).lower()
    expanded_text = expanded_text.replace("ci/cd", " ci cd cicd ").replace("c/c++", " c cpp ").replace("c++", " cpp ")
    raw_words = _TOKEN_RE.findall(expanded_text)

    base_tokens = tokenize(query, keep_duplicates=True)
    weights: dict[str, float] = {}
    for tok in base_tokens:
        weights[tok] = max(weights.get(tok, 0.0), 1.0)

    for raw in raw_words:
        if raw in ALIAS_MAP:
            if raw in SHORT_TERMS or (len(raw) >= 3 and raw not in STOP_WORDS):
                stem_raw = normalize_stem(raw)
                if stem_raw not in STOP_WORDS:
                    weights[stem_raw] = max(weights.get(stem_raw, 0.0), 1.0)
            for alias in ALIAS_MAP[raw]:
                a_stem = normalize_stem(alias)
                if a_stem not in STOP_WORDS:
                    weights[a_stem] = max(weights.get(a_stem, 0.0), 0.55)

    for tok in base_tokens:
        if tok in ALIAS_MAP:
            for alias in ALIAS_MAP[tok]:
                a_stem = normalize_stem(alias)
                if a_stem not in STOP_WORDS:
                    weights[a_stem] = max(weights.get(a_stem, 0.0), 0.55)

    return base_tokens, weights


def parse_frontmatter(text: str) -> tuple[dict[str, Any], str]:
    """Zero-dependency YAML frontmatter parser supporting multiline scalars & basic lists."""
    if not text.startswith("---"):
        return {}, text
    lines = text.splitlines()
    end_idx = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break
    if end_idx is None:
        return {}, text

    fm_lines = lines[1:end_idx]
    body = "\n".join(lines[end_idx + 1 :])
    data: dict[str, Any] = {}
    i = 0
    while i < len(fm_lines):
        line = fm_lines[i]
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            i += 1
            continue
        # Only parse top-level keys (indent == 0)
        if line[0].isspace():
            i += 1
            continue
        if ":" not in line:
            i += 1
            continue
        key, rest = line.split(":", 1)
        key = key.strip()
        val = rest.strip()
        if val in (">", ">-", "|", "|-"):
            block_lines: list[str] = []
            i += 1
            while i < len(fm_lines):
                sub = fm_lines[i]
                if sub.strip() == "":
                    block_lines.append("")
                    i += 1
                elif sub[0].isspace():
                    block_lines.append(sub.strip())
                    i += 1
                else:
                    break
            sep = " " if val.startswith(">") else "\n"
            data[key] = sep.join(b for b in block_lines if b != "").strip()
            continue
        if val == "":
            # Nested mapping or list
            items: list[str] = []
            nested: dict[str, str] = {}
            i += 1
            while i < len(fm_lines):
                sub = fm_lines[i]
                if sub.strip() == "" or sub.strip().startswith("#"):
                    i += 1
                    continue
                if not sub[0].isspace():
                    break
                s_sub = sub.strip()
                if s_sub.startswith("- "):
                    items.append(s_sub[2:].strip().strip("'\""))
                elif ":" in s_sub:
                    nk, nv = s_sub.split(":", 1)
                    nested[nk.strip()] = nv.strip().strip("'\"")
                i += 1
            if items:
                data[key] = items
            elif nested:
                data[key] = nested
            else:
                data[key] = ""
            continue
        # Inline value
        if val.startswith("[") and val.endswith("]"):
            inner = val[1:-1].strip()
            data[key] = [x.strip().strip("'\"") for x in inner.split(",") if x.strip()] if inner else []
        elif val.lower() in ("true", "false"):
            data[key] = val.lower() == "true"
        else:
            if (val.startswith('"') and val.endswith('"')) or (val.startswith("'") and val.endswith("'")):
                val = val[1:-1]
            data[key] = val
        i += 1
    return data, body
