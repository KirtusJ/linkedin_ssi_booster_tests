"""References and social CTAs must not exempt surrounding factual claims."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from services.console_grounding import ProjectFact
from services.console_grounding import _truth_gate as gate


# NOTE: synthetic claim fixtures, unrelated to any real persona or SSI score.
CLAIMS = [
    ("Our service delivered 97% growth", "unsupported_numeric"),
    ("Our service launched in 2099", "unsupported_year"),
    ("Our team saved $98765", "unsupported_dollar"),
    ("We work with Imaginary Holdings", "unsupported_org"),
]
SUFFIXES = ["; see https://example.invalid/brief.", "; send me a DM."]


@pytest.fixture(autouse=True)
def isolated_gate(monkeypatch: pytest.MonkeyPatch) -> None:
    """Exercise deterministic checks without models or an operator's persona."""
    monkeypatch.setenv("MODEL2VEC_ENABLED", "false")
    monkeypatch.setenv("DATABASE_ENABLED", "false")
    monkeypatch.setattr(gate, "get_domain_facts_from_avatar_state", lambda: [])
    monkeypatch.setattr(gate, "get_all_persona_facts_from_avatar_state", lambda: [])
    monkeypatch.setattr(gate, "get_project_names_from_avatar_state", set)
    monkeypatch.setattr(gate, "get_whitelisted_phrases", set)
    monkeypatch.setattr(gate, "_get_model2vec_service", lambda: None)
    monkeypatch.setattr("services.spacy_nlp.get_spacy_nlp", lambda: None)
    # Optional BM25 is tested separately below; these cases isolate strict checks.
    monkeypatch.setattr(gate, "_BM25_AVAILABLE", False)


@pytest.mark.parametrize("claim,reason", CLAIMS)
@pytest.mark.parametrize("suffix", SUFFIXES)
def test_attached_reference_or_cta_keeps_factual_checks(
    claim: str, reason: str, suffix: str,
) -> None:
    text = claim + suffix
    filtered, meta = gate.truth_gate_result(text, "", [])

    assert filtered == ""
    assert meta.removed_count == 1
    assert meta.reason_codes == [reason]
    assert meta.removed_sentences == [text]


@pytest.mark.parametrize("claim,reason", CLAIMS)
@pytest.mark.parametrize("suffix", SUFFIXES)
def test_supported_factual_prose_preserves_original_reference_or_cta(
    claim: str, reason: str, suffix: str,
) -> None:
    text = claim + suffix
    filtered, meta = gate.truth_gate_result(text, claim + ".", [])

    assert filtered == text
    assert meta.removed_count == 0
    assert meta.reason_codes == []


@pytest.mark.parametrize("text", [
    "https://example.invalid/2099/97%/$98765",
    "https://example.invalid/2099 https://example.invalid/97%",
    "Read the release at https://example.invalid/2099/97%/$98765.",
    "Send me a DM for https://example.invalid/2099/97%/$98765.",
])
def test_url_path_tokens_are_not_factual_prose(text: str) -> None:
    filtered, meta = gate.truth_gate_result(text, "", [])

    assert filtered == text
    assert meta.removed_count == 0


@pytest.mark.parametrize("text", [
    "Comment or DM 'beta' for the link and a quick fit check.",
    (
        "If you are done wading through general platitudes and need material that "
        "demonstrably links back to proven operational reality, comment or DM 'beta'."
    ),
    (
        "Don't try to scale until you know what kind of content actually earns a reply, "
        "or which specific offer causes a DM exchange."
    ),
])
def test_ordinary_cta_remains_exempt_from_soft_relevance(
    text: str, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(gate, "_BM25_AVAILABLE", True)
    monkeypatch.setattr(gate, "build_bm25_index", Mock(return_value=None))
    score = Mock(return_value=0.0)
    monkeypatch.setattr(gate, "_score_sentence_bm25", score)
    nlp = SimpleNamespace(
        compute_similarity=Mock(return_value=0.01),
        compute_similarity_batch=Mock(return_value=[0.01]),
    )
    monkeypatch.setattr("services.spacy_nlp.get_spacy_nlp", lambda: nlp)
    monkeypatch.setattr(gate, "_extract_spacy_orgs", lambda *args: ["DM"])
    fact = ProjectFact("Orion", "", "", "A local editor.", "avatar:orion", set())
    filtered, meta = gate.truth_gate_result(text, "Unrelated material.", [fact])

    assert filtered == text
    assert meta.removed_count == 0
    score.assert_not_called()
    nlp.compute_similarity.assert_not_called()
    nlp.compute_similarity_batch.assert_not_called()


@pytest.mark.parametrize("supported", [False, True])
def test_cta_ner_exception_applies_to_dm_not_other_organizations(
    supported: bool, monkeypatch: pytest.MonkeyPatch,
) -> None:
    text = "We work with Acme Corp; send me a DM."
    monkeypatch.setattr("services.spacy_nlp.get_spacy_nlp", lambda: object())
    monkeypatch.setattr(gate, "_extract_spacy_orgs", lambda *args: ["DM", "Acme Corp"])
    article = "We work with Acme Corp." if supported else ""

    filtered, meta = gate.truth_gate_result(text, article, [])

    assert filtered == (text if supported else "")
    assert meta.removed_count == (0 if supported else 1)
    assert meta.reason_codes == ([] if supported else ["unsupported_org"])


@pytest.mark.parametrize("suffix", SUFFIXES)
def test_project_technology_attribution_survives_reference_and_cta_exemptions(
    suffix: str, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(gate, "get_console_grounding_keywords", lambda: {"python", "rust"})
    fact = ProjectFact("Orion", "", "", "Uses Python.", "avatar:orion", {"python"})
    text = "Orion uses Rust" + suffix

    filtered, meta = gate.truth_gate_result(text, "", [fact])

    assert filtered == ""
    assert meta.reason_codes == ["project_claim"]


@pytest.mark.parametrize("trailer", [
    "https://example.invalid/brief",
    "Send me a DM.",
])
def test_separate_reference_or_cta_survives_removed_claim(trailer: str) -> None:
    claim = "Our service delivered 97% growth."
    filtered, meta = gate.truth_gate_result(claim + " " + trailer, "", [])

    assert filtered == trailer
    assert meta.removed_sentences == [claim]
    assert meta.reason_codes == ["unsupported_numeric"]
