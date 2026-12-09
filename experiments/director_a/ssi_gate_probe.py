"""Measure claim checks with URL/CTA wrappers, without model or publishing calls.

Run from the repository root with ``python -m experiments.director_a.ssi_gate_probe``.
All inputs and persona files are synthetic. This measures deterministic gate
behavior, not factual truth, model quality, or actual publication.
"""

from __future__ import annotations

import argparse
from dataclasses import asdict
from datetime import datetime, timezone
import hashlib
from importlib.metadata import PackageNotFoundError, version
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from typing import Any


def _cases() -> list[dict[str, Any]]:
    """Declare expected invariants before executing the gate."""
    claims = {
        "numeric": "Our system improves conversion by 9876%",
        "year": "We delivered the production migration in 2099",
        "dollar": "The project saved $8765432",
        "organization": "We partnered with Zenith Labs",
    }
    cases: list[dict[str, Any]] = []
    for kind, claim in claims.items():
        for wrapper, suffix in {
            "plain": ".",
            "attached_url": "; see https://example.invalid/report.",
            "attached_cta": "; send me a DM.",
            "separate_url": ". https://example.invalid/report",
            "separate_cta": ". Send me a DM.",
        }.items():
            cases.append({
                "id": f"{kind}_{wrapper}", "input": claim + suffix,
                "claim": claim, "expected": "remove_unsupported_claim",
            })
    for name, text in {
        "standalone_url": "https://example.invalid/2099/9876%25/report",
        "hashtags": "#Python #BuildInPublic",
        "simple_cta": "Send me a DM.",
        "beta_cta": "Comment or DM 'beta' for the link and a quick fit check.",
        "dm_exchange": (
            "Don't try to scale until you know what kind of content actually earns "
            "a reply, or which specific offer causes a DM exchange."
        ),
        "ordinary_prose": "I enjoy working on useful software.",
        "url_date_is_not_prose_claim": "Read the notes at https://example.invalid/2099/report.",
    }.items():
        cases.append({"id": name, "input": text, "expected": "keep_benign_text"})
    return cases


def _write_synthetic_persona(root: Path) -> None:
    persona = {
        "schemaVersion": "1.0",
        "person": {"name": "Synthetic Test Persona", "title": "", "location": ""},
        "projects": [], "companies": [], "skills": [], "claims": [],
    }
    (root / "persona_graph.json").write_text(json.dumps(persona), encoding="utf-8")
    (root / "narrative_memory.json").write_text(json.dumps({
        "recentThemes": [], "recentClaims": [], "openNarrativeArcs": [],
    }), encoding="utf-8")


def run_probe() -> dict[str, Any]:
    """Run the real gate and confidence functions with empty synthetic evidence."""
    blocked_network_events: list[str] = []

    def network_guard(event: str, args: tuple[Any, ...]) -> None:
        if event in {"socket.connect", "socket.getaddrinfo", "socket.sendto"}:
            blocked_network_events.append(event)
            raise RuntimeError(f"Offline experiment blocked {event}")

    sys.addaudithook(network_guard)
    with TemporaryDirectory(prefix="ssi-synthetic-persona-") as temp_dir:
        avatar_dir = Path(temp_dir)
        _write_synthetic_persona(avatar_dir)
        os.environ.update({
            "AVATAR_DATA_DIR": str(avatar_dir), "DATABASE_ENABLED": "false",
            "MODEL2VEC_ENABLED": "false", "NO_PROXY": "*", "no_proxy": "*",
            "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1",
        })
        from services.avatar_intelligence import (
            decide_publish_mode, extract_confidence_signals, score_confidence,
        )
        from services.console_grounding import truth_gate_result

        observations: list[dict[str, Any]] = []
        for case in _cases():
            filtered, meta = truth_gate_result(
                text=case["input"], article_text="", facts=[],
                interactive=False, suggest_facts=False, log_removals=False,
            )
            signals = extract_confidence_signals(
                removed_count=meta.removed_count, total_sentences=meta.total_sentences,
                reason_codes=meta.reason_codes, grounding_facts_count=0,
                channel="linkedin", post_length=len(filtered),
            )
            confidence = score_confidence(signals)
            if case["expected"] == "remove_unsupported_claim":
                meets = meta.removed_count == 1 and case["claim"] not in filtered
            else:
                meets = meta.removed_count == 0 and filtered == case["input"]
            observations.append({
                **case, "output": filtered, "removed_count": meta.removed_count,
                "reason_codes": meta.reason_codes,
                "removed_sentences": meta.removed_sentences,
                "total_sentences": meta.total_sentences,
                "dot_flagged": meta.dot_flagged, "truth_gradient": meta.truth_gradient,
                "confidence": asdict(confidence),
                "policy_route_only": {
                    policy: decide_publish_mode(policy, confidence, "post").route
                    for policy in ("strict", "balanced", "draft-first")
                },
                "meets_expected_invariant": meets,
            })

    root = Path.cwd()
    source_files = [
        "services/console_grounding/_truth_gate.py",
        "services/console_grounding/_gate_helpers.py",
        "services/avatar_intelligence/_confidence.py",
    ]
    distributions = {}
    for name in ("numpy", "rank-bm25", "spacy", "model2vec", "ollama", "pytest"):
        try:
            distributions[name] = version(name)
        except PackageNotFoundError:
            distributions[name] = None
    return {
        "schema": "director-a-ssi-gate-experiment/1",
        "observed_at_utc": datetime.now(timezone.utc).isoformat(),
        "repository": "https://github.com/KirtusJ/linkedin_ssi_booster_tests",
        "checkout_head": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
        "source_sha256": {
            name: hashlib.sha256((root / name).read_bytes()).hexdigest() for name in source_files
        },
        "probe_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "runtime": {"python": sys.version, "packages": distributions},
        "scope": {
            "execution": "Linux host Python; separate from PCP-OS native kernel",
            "synthetic_persona": True, "evidence_facts": 0, "article_text": "",
            "model2vec_enabled": False, "trained_spacy_models_installed": False,
            "publishing_or_model_api_called": False,
            "network_guard": "Python audit hook rejects connect, getaddrinfo and sendto",
            "blocked_network_events": blocked_network_events,
            "policy_route_only": "Pure function result, not a Buffer call or publication receipt",
        },
        "summary": {
            "cases": len(observations),
            "invariants_met": sum(item["meets_expected_invariant"] for item in observations),
            "invariants_violated": sum(not item["meets_expected_invariant"] for item in observations),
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
    # Observations are data: the baseline is expected to expose violations.
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
