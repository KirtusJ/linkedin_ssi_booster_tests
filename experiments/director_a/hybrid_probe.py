"""Measure real BM25 score normalization on small synthetic corpora, offline.

Run from the repository root with ``python -m experiments.director_a.hybrid_probe``.
The expected property is preservation of the library's raw ordering and a finite
score range of [0, 1], not proof of semantic relevance or calibrated confidence.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
from importlib.metadata import version
import json
import math
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
from typing import Any


CASES = [
    {"id": "positive", "query": "orchid", "corpus": ["orchid", "birch", "cedar"]},
    {"id": "zero", "query": "maple", "corpus": ["orchid", "birch", "cedar"]},
    {"id": "negative", "query": "orchid", "corpus": ["orchid", "orchid orchid"]},
    {
        "id": "negative_three", "query": "orchid",
        "corpus": ["orchid", "orchid orchid", "orchid orchid orchid"],
    },
    {"id": "negative_tie", "query": "orchid", "corpus": ["orchid", "orchid"]},
    {
        "id": "mixed", "query": "orchid birch",
        "corpus": ["orchid birch", "orchid", "orchid orchid"],
    },
]


def run_probe() -> dict[str, Any]:
    """Call the actual retriever and inspect its actual rank_bm25 index."""
    blocked_events: list[str] = []

    def no_network(event: str, args: tuple[Any, ...]) -> None:
        if event in {"socket.connect", "socket.getaddrinfo", "socket.sendto"}:
            blocked_events.append(event)
            raise RuntimeError(f"Offline experiment blocked {event}")

    sys.addaudithook(no_network)
    os.environ.update({
        "MODEL2VEC_ENABLED": "false", "DATABASE_ENABLED": "false",
        "NO_PROXY": "*", "no_proxy": "*", "HF_HUB_OFFLINE": "1",
        "TRANSFORMERS_OFFLINE": "1",
    })
    from services.hybrid_retriever import HybridRetriever
    from services.spacy_nlp import tokenize_for_search, tokenize_many_for_search

    observations = []
    for case in CASES:
        candidates = [SimpleNamespace(details=text) for text in case["corpus"]]
        retriever = HybridRetriever(
            kg=None, bm25_weight=1.0, semantic_weight=0.0,
            graph_weight=0.0, claim_weight=0.0,
        )
        normalized = retriever._bm25_scores(case["query"], candidates)
        query_tokens = tokenize_for_search(case["query"])
        raw = retriever._bm25_cache.get_scores(query_tokens).tolist()
        ordered = lambda values: sorted(range(len(values)), key=lambda i: values[i], reverse=True)
        raw_order = ordered(raw)
        normalized_order = ordered(normalized)
        candidate_indices = {id(fact): index for index, fact in enumerate(candidates)}
        in_range = all(math.isfinite(score) and 0.0 <= score <= 1.0 for score in normalized)
        monotone = all(
            raw[i] <= raw[j] or normalized[i] > normalized[j]
            for i in range(len(raw)) for j in range(len(raw))
        )
        observations.append({
            **case, "query_tokens": query_tokens,
            "corpus_tokens": tokenize_many_for_search(case["corpus"]),
            "idf": retriever._bm25_cache.idf,
            "raw_scores": raw, "normalized_scores": normalized,
            "raw_order": raw_order, "normalized_order": normalized_order,
            "find_facts_order": [candidate_indices[id(fact)] for fact in retriever.find_facts(
                case["query"], candidates, limit=len(candidates),
            )],
            "in_unit_range": in_range,
            "strict_raw_order_preserved": monotone,
            "meets_expected_invariant": in_range and monotone,
        })

    source = Path("services/hybrid_retriever.py")
    return {
        "schema": "director-a-hybrid-normalization-experiment/1",
        "observed_at_utc": datetime.now(timezone.utc).isoformat(),
        "repository": "https://github.com/KirtusJ/linkedin_ssi_booster_tests",
        "checkout_head": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
        "source_file": str(source),
        "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "probe_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "runtime": {
            "python": sys.version,
            "packages": {name: version(name) for name in ("numpy", "rank-bm25", "spacy")},
        },
        "scope": {
            "execution": "Linux host Python; not native PCP-OS kernel execution",
            "synthetic_corpora": True, "real_rank_bm25": True,
            "model2vec_enabled": False, "blocked_network_events": blocked_events,
            "bm25_weight": 1.0, "other_weights": 0.0,
            "semantic_relevance_or_probability_claim": False,
        },
        "summary": {
            "cases": len(observations),
            "invariants_met": sum(row["meets_expected_invariant"] for row in observations),
            "invariants_violated": sum(not row["meets_expected_invariant"] for row in observations),
        },
        "observations": observations,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = run_probe()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
