#!/usr/bin/env python3
"""Sub-2ms hybrid 20/80 BM25 + TF-IDF skill router, conflict resolver & Kahn DAG scheduler.

Python 3.11+ standard library only.
"""
from __future__ import annotations

import argparse
import collections
import json
import math
import os
import re
import sys
import time
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
ORCH_ROOT = SCRIPT_DIR.parent
sys.path.insert(0, str(SCRIPT_DIR))

from text_utils import expand_query_tokens, tokenize  # noqa: E402

DEFAULT_PRIMARY = ORCH_ROOT / "references" / "registry.json"
DEFAULT_SECONDARY = ORCH_ROOT / "references" / "registry-packs.json"
DEFAULT_CONFLICT_MATRIX = ORCH_ROOT / "references" / "conflict-matrix.md"


def _resolve_ref(default_path: Path, filename: str) -> Path:
    if default_path.is_file():
        return default_path
    installed = Path(os.environ.get("SKILL_ORCHESTRATOR_HOME", "~/.agents/skills/skill-orchestrator")).expanduser() / "references" / filename
    return installed if installed.is_file() else default_path

EXCLUSIVE_RUNTIME_STACKS: frozenset[str] = frozenset({
    "dotnet", "kotlin", "golang", "rust", "c-cpp", "web3", "gamedev", "clickhouse", "convex",
})

PHASE_ORDER: dict[str, int] = {
    "discovery": 10,
    "design": 20,
    "backend": 30,
    "frontend": 30,
    "implementation": 40,
    "testing": 50,
    "review": 60,
    "security": 65,
    "polish": 70,
    "docs": 75,
    "devops": 80,
    "meta": 90,
}

# Precompiled regex to extract the fenced JSON block inside conflict-matrix.md
_JSON_FENCE_RE = re.compile(r"```json\s*(\{.*?\})\s*```", re.DOTALL)


def load_conflict_matrix(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {
            "mutex_groups": {},
            "mandatory_pairings": [],
            "precedence_edges": [],
            "compositional_hazards": [],
            "max_parallel_per_wave": 3,
        }
    text = path.read_text(encoding="utf-8")
    match = _JSON_FENCE_RE.search(text)
    if not match:
        raise ValueError(f"No fenced ```json block found in {path}")
    return json.loads(match.group(1))


def _build_runtime_index(registry: dict[str, Any]) -> dict[str, Any]:
    """Attach precomputed IDF, inverted posting lists, and TF-IDF vector norms in-memory."""
    cached = registry.get("_runtime_idx")
    if cached is not None:
        return cached
    skills: list[dict[str, Any]] = registry.get("skills", [])
    stats = registry.get("corpus_stats", {})
    n_docs = max(1, int(stats.get("skill_count", len(skills))))
    df_map: dict[str, int] = stats.get("df", {})

    idf_map: dict[str, float] = {}
    bm25_idf_map: dict[str, float] = {}
    for term, df in df_map.items():
        idf_map[term] = math.log((n_docs + 1.0) / (df + 1.0)) + 1.0
        bm25_idf_map[term] = math.log(1.0 + (n_docs - df + 0.5) / (df + 0.5))

    postings: dict[str, list[int]] = collections.defaultdict(list)
    doc_norms: list[float] = []
    doc_tf_maps: list[dict[str, float]] = []
    doc_tfidf_vecs: list[dict[str, float]] = []
    doc_vocabs: list[set[str]] = []

    default_idf = math.log(n_docs + 1.0) + 1.0
    for idx, skill in enumerate(skills):
        tf_map: dict[str, float] = skill.get("tf_weights") or {}
        if not tf_map:
            id_toks = skill.get("id_tokens") or tokenize(skill["id"], keep_duplicates=False)
            all_toks = skill.get("tokens", [])
            tf_map = {t: 1.0 for t in all_toks}
            for t in id_toks:
                tf_map[t] = tf_map.get(t, 0.0) + 2.8
        d_vec: dict[str, float] = {}
        norm_sq = 0.0
        for term, tf in tf_map.items():
            idf = idf_map.get(term, default_idf)
            w = (1.0 + math.log(tf)) * idf
            d_vec[term] = w
            norm_sq += w * w
            postings[term].append(idx)
        doc_norms.append(math.sqrt(norm_sq) or 1.0)
        doc_tf_maps.append(tf_map)
        doc_tfidf_vecs.append(d_vec)
        doc_vocabs.append(set(tf_map.keys()))

    rt = {
        "n_docs": n_docs,
        "avg_dl": max(1.0, float(stats.get("avg_doc_len", 25.0))),
        "idf_map": idf_map,
        "bm25_idf_map": bm25_idf_map,
        "default_idf": default_idf,
        "default_bm25_idf": math.log(1.0 + (n_docs + 0.5) / 0.5),
        "postings": postings,
        "doc_norms": doc_norms,
        "doc_tf_maps": doc_tf_maps,
        "doc_tfidf_vecs": doc_tfidf_vecs,
        "doc_vocabs": doc_vocabs,
    }
    registry["_runtime_idx"] = rt
    return rt


DESTRUCTIVE_INTENT_TOKENS: frozenset[str] = frozenset({
    "deploy", "rollout", "rollback", "checklist", "release", "production", "prod",
    "launch", "deprecate", "deprecation", "sunset", "migration", "migrate",
    "column", "schema", "legacy", "database", "downtime", "api", "staging", "ship",
})

DESTRUCTIVE_NEGATION_RE = re.compile(
    r"\b(do\s+not|don't|dont|never|avoid|without|stop)\s+(?:\w+\s+){0,4}"
    r"(drop|deprecate|delete|migrate|launch|ship|deploy|remove|sunset|publish)\b",
    re.IGNORECASE,
)


def score_skills(
    query: str,
    registry: dict[str, Any],
    *,
    repo_stacks: set[str] | None = None,
    top_k: int = 8,
    min_raw_signal: float = 0.08,
) -> list[dict[str, Any]]:
    """20/80 BM25 + TF-IDF hybrid ranker with SHORT_TERMS, aliases & stack filtering."""
    skills: list[dict[str, Any]] = registry.get("skills", [])
    rt = _build_runtime_index(registry)
    avg_dl: float = rt["avg_dl"]
    idf_map: dict[str, float] = rt["idf_map"]
    bm25_idf_map: dict[str, float] = rt["bm25_idf_map"]
    default_idf: float = rt["default_idf"]
    default_bm25_idf: float = rt["default_bm25_idf"]
    postings: dict[str, list[int]] = rt["postings"]
    doc_norms: list[float] = rt["doc_norms"]
    doc_tf_maps: list[dict[str, float]] = rt["doc_tf_maps"]
    doc_tfidf_vecs: list[dict[str, float]] = rt["doc_tfidf_vecs"]
    doc_vocabs: list[set[str]] = rt["doc_vocabs"]

    raw_q_tokens, q_weights = expand_query_tokens(query)
    if not q_weights:
        return []

    q_lower = query.lower()
    k1 = 1.5
    b = 0.75

    q_vec: dict[str, float] = {}
    q_norm_sq = 0.0
    cand_indices: set[int] = set()
    for term, w in q_weights.items():
        idf = idf_map.get(term, default_idf)
        val = w * idf
        q_vec[term] = val
        q_norm_sq += val * val
        if term in postings:
            cand_indices.update(postings[term])
    if not cand_indices:
        return []
    q_norm = math.sqrt(q_norm_sq) or 1.0

    scored_raw: list[tuple[dict[str, Any], float, float, float, int, bool, bool]] = []
    q_set = set(q_weights.keys())
    direct_q_set = set(raw_q_tokens)

    for idx in cand_indices:
        skill = skills[idx]
        tf_map = doc_tf_maps[idx]
        d_vec = doc_tfidf_vecs[idx]
        doc_vocab = doc_vocabs[idx]
        overlap = q_set.intersection(doc_vocab)
        dl = max(1.0, float(len(doc_vocab)))

        bm25 = 0.0
        dot = 0.0
        for term in overlap:
            tf = tf_map[term]
            b_idf = bm25_idf_map.get(term, default_bm25_idf)
            denom = tf + k1 * (1.0 - b + b * (dl / avg_dl))
            bm25 += q_weights[term] * b_idf * ((tf * (k1 + 1.0)) / denom)
            dot += q_vec[term] * d_vec[term]

        tfidf_cos = dot / (q_norm * doc_norms[idx])

        id_toks: list[str] = skill.get("id_tokens") or []
        stack_list: list[str] = skill.get("stack", [])
        bonus = 0.0
        exact_id_hit = False
        explicit_id_hit = False
        sid_leaf = skill["id"].lower().split("/")[-1]
        if re.search(rf"(?<![a-z0-9-]){re.escape(sid_leaf)}(?![a-z0-9-])", q_lower):
            # Literal hyphenated/exact skill ID named by the user gets decisive priority
            bonus += 0.55 if "-" in sid_leaf else 0.35
            exact_id_hit = True
            explicit_id_hit = "-" in sid_leaf or len(sid_leaf) >= 6
        elif id_toks:
            id_hits = sum(1 for t in id_toks if t in direct_q_set)
            if id_hits == len(id_toks):
                bonus += 0.22
                exact_id_hit = True
            elif id_hits > 0:
                # Extra boost if a high-IDF rare identifier (e.g. solana, cairo, burpsuite) hits
                rare_hit = any(idf_map.get(t, default_idf) >= 4.2 for t in id_toks if t in direct_q_set)
                bonus += (0.12 if rare_hit else 0.08) * (id_hits / len(id_toks))

        direct_hits = len(direct_q_set.intersection(doc_vocab))

        if repo_stacks:
            skill_stacks = set(stack_list)
            if skill_stacks.intersection(repo_stacks):
                bonus += 0.10
            else:
                exclusive_present = skill_stacks.intersection(EXCLUSIVE_RUNTIME_STACKS)
                if exclusive_present and not exclusive_present.intersection(direct_q_set):
                    if not any(ex in q_lower for ex in exclusive_present):
                        bonus -= 0.20

        if skill.get("tier") == "primary":
            bonus += 0.03

        if tfidf_cos + bonus < min_raw_signal and direct_hits == 0:
            continue

        scored_raw.append((skill, bm25, tfidf_cos, bonus, direct_hits, exact_id_hit, explicit_id_hit))

    if not scored_raw:
        return []

    max_bm25 = max(x[1] for x in scored_raw) or 1.0
    max_tfidf = max(x[2] for x in scored_raw) or 1.0

    results: list[dict[str, Any]] = []
    for skill, bm25, tfidf_cos, bonus, direct_hits, exact_id_hit, explicit_id_hit in scored_raw:
        bm25_norm = bm25 / max_bm25
        tfidf_norm = tfidf_cos / max_tfidf
        confidence_scale = min(1.0, tfidf_cos / 0.16)
        hybrid = (0.20 * bm25_norm + 0.80 * tfidf_norm) * (0.45 + 0.55 * confidence_scale) + bonus

        # Destructive skill safety guard: require >=2 distinct direct hits + explicit technical intent
        # and block negated destructive phrases ("do not drop or deprecate").
        if skill.get("invocation_policy") == "destructive":
            tech_intent_hits = len(direct_q_set.intersection(DESTRUCTIVE_INTENT_TOKENS))
            if DESTRUCTIVE_NEGATION_RE.search(q_lower) or direct_hits < 2 or tech_intent_hits < 2 or tfidf_cos < 0.18:
                hybrid -= 0.75

        results.append({
            "id": skill["id"],
            "path": skill["path"],
            "score": round(hybrid, 4),
            "bm25": round(bm25, 3),
            "tfidf": round(tfidf_cos, 4),
            "direct_hits": direct_hits,
            "exact_id_hit": exact_id_hit,
            "explicit_id_hit": explicit_id_hit,
            "sdlc_phase": skill["sdlc_phase"],
            "risk_tier": skill["risk_tier"],
            "invocation_policy": skill["invocation_policy"],
            "capabilities": skill["capabilities"],
            "stack": skill["stack"],
            "est_body_tokens": skill["est_body_tokens"],
            "description": skill["description"][:180],
        })

    results.sort(key=lambda r: (-r["score"], -r["tfidf"], r["id"]))
    return results[:top_k]


def resolve_dag(
    candidates: list[dict[str, Any]],
    registry_by_id: dict[str, dict[str, Any]],
    matrix: dict[str, Any],
    *,
    max_selected: int = 4,
    select_threshold: float = 0.52,
    worktree_isolation: bool = False,
) -> dict[str, Any]:
    """Apply mutex groups, mandatory pairings, compositional security gate & Kahn DAG waves."""
    if not candidates:
        return {
            "selected": [],
            "dropped_rivals": [],
            "auto_inserted": [],
            "waves": [],
            "compositional_warnings": [],
            "requires_plan_approval": False,
        }

    top = candidates[0]
    top_score = top["score"]
    # Near-miss / stays-quiet gate: require either >=2 direct hits, exact ID hit, or strong TF-IDF
    if (
        top_score < select_threshold
        or top["tfidf"] < 0.12
        or (top["direct_hits"] < 2 and not top.get("exact_id_hit") and top["tfidf"] < 0.25)
    ):
        return {
            "selected": [],
            "dropped_rivals": [],
            "auto_inserted": [],
            "waves": [],
            "compositional_warnings": [],
            "requires_plan_approval": False,
        }

    # Select top candidate + close multi-skill companions (within 78% of top score & above floor),
    # always preserving any explicitly named skill (explicit_id_hit).
    picked: list[dict[str, Any]] = []
    for cand in candidates:
        if len(picked) == 0:
            picked.append(cand)
        elif len(picked) < max_selected and (
            cand.get("explicit_id_hit")
            or cand["score"] >= max(select_threshold, top_score * 0.78)
        ):
            if cand["invocation_policy"] != "destructive" or cand["direct_hits"] >= 2:
                picked.append(cand)

    # 1. Mutex group deduplication (explicitly named skills always beat unnamed rivals)
    mutex_groups: dict[str, list[str]] = matrix.get("mutex_groups", {})
    skill_to_groups: dict[str, list[str]] = collections.defaultdict(list)
    for gname, members in mutex_groups.items():
        for m in members:
            skill_to_groups[m].append(gname)

    picked_ordered = sorted(
        picked,
        key=lambda c: (not bool(c.get("explicit_id_hit")), -c["score"], c["id"]),
    )
    claimed_groups: dict[str, str] = {}
    surviving: list[dict[str, Any]] = []
    dropped_rivals: list[dict[str, str]] = []
    for cand in picked_ordered:
        sid = cand["id"]
        conflict_winner = None
        conflict_group = None
        for g in skill_to_groups.get(sid, []):
            if g in claimed_groups:
                conflict_winner = claimed_groups[g]
                conflict_group = g
                break
        if conflict_winner:
            dropped_rivals.append({
                "dropped": sid,
                "kept": conflict_winner,
                "mutex_group": str(conflict_group),
            })
        else:
            surviving.append(cand)
            for g in skill_to_groups.get(sid, []):
                claimed_groups[g] = sid

    # 2. Mandatory pairings / auto-inserted prerequisites
    surviving_ids = {s["id"] for s in surviving}
    auto_inserted: list[dict[str, str]] = []
    for rule in matrix.get("mandatory_pairings", []):
        trig = rule.get("when")
        req = rule.get("require")
        reason = rule.get("reason", "mandatory prerequisite")
        if trig in surviving_ids and req and req not in surviving_ids and req in registry_by_id:
            # Avoid inserting a rival that violates an already-claimed mutex group
            if any(g in claimed_groups for g in skill_to_groups.get(req, [])):
                continue
            r_meta = registry_by_id[req]
            surviving.append({
                "id": r_meta["id"],
                "path": r_meta["path"],
                "score": 0.0,
                "bm25": 0.0,
                "tfidf": 0.0,
                "direct_hits": 0,
                "sdlc_phase": r_meta["sdlc_phase"],
                "risk_tier": r_meta["risk_tier"],
                "invocation_policy": r_meta["invocation_policy"],
                "capabilities": r_meta["capabilities"],
                "stack": r_meta["stack"],
                "est_body_tokens": r_meta["est_body_tokens"],
                "description": r_meta["description"][:180],
            })
            surviving_ids.add(req)
            for g in skill_to_groups.get(req, []):
                claimed_groups[g] = req
            auto_inserted.append({"skill": req, "triggered_by": trig, "reason": reason})

    # 3. Build DAG edges (explicit precedence_edges + SDLC phase ordering)
    node_map = {s["id"]: s for s in surviving}
    adj: dict[str, set[str]] = {sid: set() for sid in node_map}
    indeg: dict[str, int] = {sid: 0 for sid in node_map}

    def add_edge(u: str, v: str) -> None:
        if u in node_map and v in node_map and u != v and v not in adj[u]:
            adj[u].add(v)
            indeg[v] += 1

    # Explicit precedence edges from conflict-matrix.md
    for edge in matrix.get("precedence_edges", []):
        u, v = edge.get("before"), edge.get("after")
        if u in node_map and v in node_map:
            add_edge(u, v)

    # Implicit SDLC phase ordering (only if it doesn't reverse an explicit edge)
    sids = sorted(node_map.keys())
    for i, a in enumerate(sids):
        for b in sids[i + 1 :]:
            pa = PHASE_ORDER.get(node_map[a]["sdlc_phase"], 50)
            pb = PHASE_ORDER.get(node_map[b]["sdlc_phase"], 50)
            if pa < pb and a not in adj[b]:
                add_edge(a, b)
            elif pb < pa and b not in adj[a]:
                add_edge(b, a)

    # 4. Kahn's topological sort into sequential waves
    max_par = int(matrix.get("max_parallel_per_wave", 3))
    waves_raw: list[list[str]] = []
    ready = collections.deque(sorted([sid for sid, d in indeg.items() if d == 0]))
    visited = 0

    while ready:
        current_layer = list(ready)
        ready.clear()
        # Enforce write-collision serialization unless worktree_isolation is enabled
        if not worktree_isolation:
            write_nodes = [
                sid for sid in current_layer
                if "file_write" in node_map[sid]["capabilities"] or "git_write" in node_map[sid]["capabilities"]
            ]
            read_nodes = [sid for sid in current_layer if sid not in write_nodes]
            sub_waves: list[list[str]] = []
            if read_nodes:
                for idx in range(0, len(read_nodes), max_par):
                    sub_waves.append(read_nodes[idx : idx + max_par])
            for wn in write_nodes:
                sub_waves.append([wn])
            waves_raw.extend(sub_waves)
        else:
            for idx in range(0, len(current_layer), max_par):
                waves_raw.append(current_layer[idx : idx + max_par])

        next_ready: list[str] = []
        for u in current_layer:
            visited += 1
            for v in sorted(adj[u]):
                indeg[v] -= 1
                if indeg[v] == 0:
                    next_ready.append(v)
        for nr in sorted(next_ready):
            ready.append(nr)

    if visited != len(node_map):
        raise ValueError("Cycle detected in skill DAG during Kahn topological sort!")

    # 5. Compositional security risk check
    compositional_warnings: list[dict[str, Any]] = []
    hazards = matrix.get("compositional_hazards", [])
    selected_list = list(node_map.values())
    for i, s1 in enumerate(selected_list):
        c1 = set(s1["capabilities"])
        for s2 in selected_list[i + 1 :]:
            c2 = set(s2["capabilities"])
            for hz in hazards:
                left = set(hz.get("left_caps", []))
                right = set(hz.get("right_caps", []))
                if (c1.intersection(left) and c2.intersection(right)) or (
                    c2.intersection(left) and c1.intersection(right)
                ):
                    compositional_warnings.append({
                        "pair": [s1["id"], s2["id"]],
                        "hazard": hz.get("name", "compositional_exfiltration_risk"),
                        "mitigation": hz.get(
                            "mitigation",
                            "Run network_out skill in ro-zero-secrets subagent and file_read/env_read skill in no-net-rw bwrap sandbox.",
                        ),
                    })

    # Format structured waves
    waves_out: list[dict[str, Any]] = []
    for idx, lane_ids in enumerate(waves_raw, start=1):
        waves_out.append({
            "wave": idx,
            "mode": "parallel" if len(lane_ids) > 1 else "sequential",
            "skills": [
                {
                    "id": sid,
                    "path": node_map[sid]["path"],
                    "phase": node_map[sid]["sdlc_phase"],
                    "risk_tier": node_map[sid]["risk_tier"],
                    "sandbox_profile": (
                        "ro-zero-secrets"
                        if ("network_out" in node_map[sid]["capabilities"] and compositional_warnings)
                        else ("no-net-rw" if "file_write" in node_map[sid]["capabilities"] else "read-only")
                    ),
                }
                for sid in lane_ids
            ],
            "handoff_artifact": f".orchestrator/state.md + .orchestrator/contract.json (wave-{idx})",
        })

    elevated = any(
        s["risk_tier"] in ("high", "critical")
        or s["invocation_policy"] in ("destructive", "manual")
        or "db_write" in s["capabilities"]
        for s in surviving
    )
    requires_plan_approval = len(surviving) > 1 or elevated or bool(compositional_warnings)

    return {
        "selected": [s["id"] for s in surviving],
        "dropped_rivals": dropped_rivals,
        "auto_inserted": auto_inserted,
        "waves": waves_out,
        "compositional_warnings": compositional_warnings,
        "requires_plan_approval": requires_plan_approval,
    }


def load_repo_stacks(fingerprint_path: Path | None, stack_arg: str | None) -> set[str]:
    stacks: set[str] = set()
    if stack_arg:
        for item in stack_arg.split(","):
            s = item.strip().lower()
            if s:
                stacks.add(s)
    if fingerprint_path and fingerprint_path.is_file():
        try:
            fp = json.loads(fingerprint_path.read_text(encoding="utf-8"))
            for item in fp.get("detected_stack", []):
                stacks.add(str(item).lower())
        except Exception:
            pass
    return stacks


def main() -> int:
    parser = argparse.ArgumentParser(description="Match developer prompt to vault skills and emit Kahn DAG plan.")
    parser.add_argument("--query", "-q", required=True, help="Normalized objective or raw prompt")
    parser.add_argument("--registry", type=Path, default=DEFAULT_PRIMARY, help="Path to primary registry.json")
    parser.add_argument("--packs-registry", type=Path, default=DEFAULT_SECONDARY, help="Path to registry-packs.json")
    parser.add_argument("--include-packs", action="store_true", help="Also search secondary mega-packs index")
    parser.add_argument("--conflict-matrix", type=Path, default=DEFAULT_CONFLICT_MATRIX, help="Path to conflict-matrix.md")
    parser.add_argument("--stack", type=str, default=None, help="Comma-separated detected repo stack tags")
    parser.add_argument("--fingerprint", type=Path, default=Path(".orchestrator/fingerprint.json"), help="Cached fingerprint.json")
    parser.add_argument("--top-k", type=int, default=8, help="Max ranked candidates to return")
    parser.add_argument("--max-selected", type=int, default=4, help="Max skills in execution DAG")
    parser.add_argument("--worktree", action="store_true", help="Allow parallel write-capable skills in separate git worktrees")
    parser.add_argument("--json", action="store_true", help="Emit JSON (default output format)")
    args = parser.parse_args()

    t0 = time.perf_counter()
    reg_path = _resolve_ref(args.registry, "registry.json") if args.registry == DEFAULT_PRIMARY else args.registry
    packs_path = _resolve_ref(args.packs_registry, "registry-packs.json") if args.packs_registry == DEFAULT_SECONDARY else args.packs_registry
    registry = json.loads(reg_path.read_text(encoding="utf-8"))
    if args.include_packs and packs_path.is_file():
        packs_reg = json.loads(packs_path.read_text(encoding="utf-8"))
        combined_skills = registry["skills"] + packs_reg.get("skills", [])
        df = collections.Counter(registry["corpus_stats"]["df"])
        df.update(packs_reg.get("corpus_stats", {}).get("df", {}))
        registry = {
            "vault_root": registry["vault_root"],
            "corpus_stats": {
                "skill_count": len(combined_skills),
                "avg_doc_len": registry["corpus_stats"]["avg_doc_len"],
                "df": dict(df),
            },
            "skills": combined_skills,
        }

    repo_stacks = load_repo_stacks(args.fingerprint, args.stack)
    matrix = load_conflict_matrix(args.conflict_matrix)

    t_score = time.perf_counter()
    candidates = score_skills(args.query, registry, repo_stacks=repo_stacks, top_k=args.top_k)
    reg_by_id = {s["id"]: s for s in registry["skills"]}
    dag = resolve_dag(
        candidates,
        reg_by_id,
        matrix,
        max_selected=args.max_selected,
        worktree_isolation=args.worktree,
    )
    elapsed_ms = round((time.perf_counter() - t_score) * 1000.0, 3)
    total_ms = round((time.perf_counter() - t0) * 1000.0, 3)

    output = {
        "query": args.query,
        "vault_root": registry.get("vault_root"),
        "detected_stack": sorted(repo_stacks),
        "rank_latency_ms": elapsed_ms,
        "total_latency_ms": total_ms,
        "candidates": candidates,
        **dag,
    }
    print(json.dumps(output, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
