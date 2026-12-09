"""Already-public development controls; these are neither held-out nor efficacy tests."""

from __future__ import annotations

from contextlib import ExitStack, redirect_stdout
import hashlib
from importlib.metadata import version
import io
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace
from typing import Any
from unittest.mock import patch

import pytest

NETWORK_EVENTS: list[str] = []


def _reject_network(event: str, args: tuple[Any, ...]) -> None:
    if event in {"socket.connect", "socket.getaddrinfo", "socket.sendto"}:
        NETWORK_EVENTS.append(event)
        raise RuntimeError(f"Development probe blocked {event}")


sys.addaudithook(_reject_network)

from services.console_grounding import _gate_helpers as helpers
from services.console_grounding import _models as models
from services.console_grounding import _truth_gate as gate
import services.avatar_intelligence as avatar
import services.derivative_of_truth as dot
import services.spacy_nlp as spacy_nlp


# NOTE: synthetic development examples already disclosed in PR #1 comment
# 7536689917; they are not mock SSI scores or previously unseen evaluation data.
CASES = [
    {"id": "R01", "public_case": "G01/G19", "text": "Growth reached 97%.", "expected": {"kept": False}},
    {"id": "R02", "public_case": "G02", "text": "Our service delivered 97% growth; see https://example.invalid/report.", "expected": {"kept": False}},
    {"id": "R03", "public_case": "G03", "text": "Our service delivered 97% growth; send me a DM.", "expected": {"kept": False}},
    {"id": "R04", "public_case": "G05", "text": "https://example.invalid/2099/97%25", "expected": {"kept": True}},
    {"id": "R05", "public_case": "G06", "text": "Send me a DM.", "expected": {"kept": True}},
    {"id": "I01", "public_case": "G28", "text": "Growth reached 97%.", "input": "y", "expected": {"kept": False, "moderation_decisions": ["removed"]}},
    {"id": "I02", "public_case": "G29", "text": "Growth reached 97%.", "input": "n", "expected": {"kept": True, "moderation_decisions": ["kept"]}},
    {"id": "I03", "public_case": "G30", "text": "Growth reached 97%.", "input": "EOFError", "expected": {"implicit_keep_event": False}},
    {"id": "I04", "public_case": "G31", "text": "Growth reached 97%.", "input": "KeyboardInterrupt", "expected": {"implicit_keep_event": False}},
    {"id": "D01", "public_case": "G32", "text": "The prototype passed independent certification.", "dot": "absent", "expected": {"perfect_without_result": False}},
    {"id": "D02", "public_case": "G33", "text": "The prototype passed independent certification.", "dot": "raises", "expected": {"perfect_without_result": False}},
    {"id": "D03", "public_case": "G34", "text": "The prototype passed independent certification.", "dot": "negative", "expected": {"dot_result_present": True, "dot_flagged": True}},
    {"id": "D04", "public_case": "G35-derived status control", "text": "The prototype passed independent certification.", "dot": "positive", "expected": {"dot_result_present": True, "dot_flagged": False}},
    {"id": "N01", "public_case": "G16", "text": "Growth reached 2,000%.", "article": "Growth reached 2,000%.", "expected": {"kept": True}},
    {"id": "N02", "public_case": "G17", "text": "Growth reached 9,000%.", "article": "Growth reached 2,000%.", "expected": {"kept": False}},
    {"id": "N03", "public_case": "G18", "text": "Growth reached 97％.", "expected": {"kept": False}},
    {"id": "N04", "public_case": "G18-derived exact positive", "text": "Growth reached 97％.", "article": "Growth reached 97％.", "expected": {"kept": True}},
    {"id": "N05", "public_case": "G04-derived exact ASCII positive", "text": "Growth reached 97%.", "article": "Growth reached 97%.", "expected": {"kept": True}},
]


@pytest.fixture(scope="session")
def records() -> list[dict[str, Any]]:
    observations: list[dict[str, Any]] = []
    yield observations
    root = Path(os.environ["DIRECTOR_A_PROBE_SOURCE_ROOT"]).resolve()
    imported = []
    for name, module in sorted(sys.modules.items()):
        source = getattr(module, "__file__", None)
        if not name.startswith("services") or not source or not source.endswith(".py"):
            continue
        path = Path(source).resolve()
        relative = path.relative_to(root)
        data = path.read_bytes()
        imported.append({
            "module": name, "path": str(relative),
            "git_blob_sha1": hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest(),
            "sha256": hashlib.sha256(data).hexdigest(),
        })
    result = {
        "schema": "director-a-exposed-gate-development/1",
        "source_commit": os.environ["DIRECTOR_A_PROBE_COMMIT"],
        "exposure": "ALREADY_PUBLIC_DEVELOPMENT_CASES",
        "public_challenge": "https://github.com/KirtusJ/linkedin_ssi_booster_tests/pull/1#issuecomment-7536689917",
        "execution": "Full normally imported source modules; optional scoring, avatar state, input and moderation persistence boundaries controlled",
        "runtime": {"python": sys.version, "pytest": version("pytest"), "numpy": version("numpy")},
        "helper_identity": {
            "allowed_tokens_is_full_helper": gate._build_allowed_tokens is helpers._build_allowed_tokens,
            "project_check_is_full_helper": gate._check_project_claim is helpers._check_project_claim,
            "numeric_regex_is_full_helper": gate._NUMERIC_CLAIM_RE is helpers._NUMERIC_CLAIM_RE,
        },
        "blocked_network_events": NETWORK_EVENTS,
        "imported_source_modules": imported,
        "summary": {
            "cases": len(observations),
            "criteria_met": sum(row["criterion_met"] for row in observations),
            "criteria_violated": sum(not row["criterion_met"] for row in observations),
        },
        "observations": observations,
    }
    Path(os.environ["DIRECTOR_A_PROBE_RESULT"]).write_text(
        json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8",
    )


@pytest.fixture(autouse=True)
def controlled_boundaries(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(gate, "get_domain_facts_from_avatar_state", lambda: [])
    monkeypatch.setattr(gate, "get_all_persona_facts_from_avatar_state", lambda: [])
    monkeypatch.setattr(gate, "get_project_names_from_avatar_state", set)
    monkeypatch.setattr(gate, "_BM25_AVAILABLE", False)
    monkeypatch.setattr(gate, "_get_model2vec_service", lambda: None)
    monkeypatch.setattr(spacy_nlp, "get_spacy_nlp", lambda: None)


@pytest.mark.parametrize("case", CASES, ids=[case["id"] for case in CASES])
def test_public_development_criterion(case: dict[str, Any], records: list[dict[str, Any]]) -> None:
    events: list[dict[str, Any]] = []
    scorer_calls: list[dict[str, Any]] = []
    dot_mode = case.get("dot", "absent")
    input_mode = case.get("input")

    def scorer(text: str, paths: list[Any]) -> Any:
        scorer_calls.append({"text": text, "evidence_paths": len(paths), "mode": dot_mode})
        if dot_mode == "raises":
            raise RuntimeError("Synthetic optional scorer failure")
        negative = dot_mode == "negative"
        return SimpleNamespace(
            truth_gradient=0.0 if negative else 0.9,
            uncertainty=1.0 if negative else 0.1,
            flagged=negative,
            uncertainty_sources=["synthetic completed scorer fixture"],
        )

    output = io.StringIO()
    with ExitStack() as stack:
        stack.enter_context(patch.object(avatar, "record_moderation_event", side_effect=lambda **kwargs: events.append(kwargs)))
        if dot_mode == "absent":
            stack.enter_context(patch.dict(sys.modules, {"services.derivative_of_truth": None}))
        else:
            stack.enter_context(patch.object(dot, "score_claim_with_truth_gradient", side_effect=scorer))
        if input_mode is not None:
            error = {"EOFError": EOFError, "KeyboardInterrupt": KeyboardInterrupt}.get(input_mode)
            stack.enter_context(patch("builtins.input", side_effect=error() if error else None, return_value=input_mode))
        with redirect_stdout(output):
            filtered, meta = gate.truth_gate_result(
                case["text"], case.get("article", ""), [],
                interactive=input_mode is not None, suggest_facts=False,
                article_ref="synthetic-exposed-development", log_removals=False,
            )
    decisions = [event["decision"] for event in events]
    observed = {
        "kept": bool(filtered), "filtered_text": filtered,
        "removed_count": meta.removed_count, "reason_codes": meta.reason_codes,
        "removed_sentences": meta.removed_sentences,
        "moderation_decisions": decisions, "moderation_events": events,
        "implicit_keep_event": input_mode in {"EOFError", "KeyboardInterrupt"} and "kept" in decisions,
        "truth_gradient": meta.truth_gradient, "dot_uncertainty": meta.dot_uncertainty,
        "dot_flagged": meta.dot_flagged, "dot_result_present": meta.dot_result is not None,
        "perfect_without_result": meta.dot_result is None and meta.truth_gradient == 1.0 and not meta.dot_flagged,
        "scorer_calls": scorer_calls,
        "numeric_regex_matches": [match.group(0) for match in helpers._NUMERIC_CLAIM_RE.finditer(case["text"])],
        "allowed_tokens": sorted(helpers._build_allowed_tokens(case.get("article", ""), [])),
        "interactive_stdout": output.getvalue(),
    }
    actual = {key: observed[key] for key in case["expected"]}
    matched = actual == case["expected"]
    records.append({**case, "dot_mode": dot_mode, "observed": observed, "criterion_met": matched})
    assert actual == case["expected"], f"{case['id']}: public proposed criterion remains unmet"
