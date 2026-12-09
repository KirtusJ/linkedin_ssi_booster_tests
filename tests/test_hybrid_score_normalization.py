"""Keep BM25 normalization bounded and preserve the raw ranking, including negatives."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import Mock

import numpy as np
import pytest

from services.hybrid_retriever import HybridRetriever


@pytest.fixture(autouse=True)
def lexical_tokens(monkeypatch: pytest.MonkeyPatch) -> None:
    """Control only tokenization; actual-score regressions use the real BM25 library."""
    monkeypatch.setattr("services.spacy_nlp.tokenize_for_search", lambda text: text.split())
    monkeypatch.setattr(
        "services.spacy_nlp.tokenize_many_for_search", lambda texts: [text.split() for text in texts]
    )


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ([1.0, 2.0, 0.0], [0.5, 1.0, 0.0]),
        ([2.0, 2.0], [1.0, 1.0]),
        ([0.0, 0.0], [0.0, 0.0]),
        ([-1.0, -2.0], [1.0, 0.0]),
        ([-2.0, 0.0, 2.0], [0.0, 0.5, 1.0]),
        ([-2.0, 0.0], [0.0, 1.0]),
        ([-2.0, -2.0], [0.0, 0.0]),
        ([-0.5], [0.0]),
    ],
)
def test_normalization_range_and_order(
    monkeypatch: pytest.MonkeyPatch, raw: list[float], expected: list[float]
) -> None:
    index = Mock()
    index.get_scores.return_value = np.asarray(raw)
    monkeypatch.setattr("services.hybrid_retriever._BM25_AVAILABLE", True)
    monkeypatch.setattr("services.hybrid_retriever._BM25Okapi", lambda corpus: index)
    facts = [SimpleNamespace(details=f"fact {i}") for i in range(len(raw))]

    normalized = HybridRetriever()._bm25_scores("fact", facts)

    assert normalized == pytest.approx(expected)
    assert all(0.0 <= score <= 1.0 for score in normalized)
    for i in range(len(raw)):
        for j in range(len(raw)):
            if raw[i] > raw[j]:
                assert normalized[i] > normalized[j]


@pytest.mark.parametrize(
    ("query", "texts"),
    [
        ("orchid", ["orchid", "orchid orchid"]),
        ("orchid birch", ["orchid birch", "orchid", "orchid orchid"]),
    ],
)
def test_actual_okapi_negative_scores_keep_order(query: str, texts: list[str]) -> None:
    pytest.importorskip("rank_bm25")
    facts = [SimpleNamespace(details=text) for text in texts]
    retriever = HybridRetriever()

    normalized = retriever._bm25_scores(query, facts)
    raw = retriever._bm25_cache.get_scores(query.split()).tolist()

    assert any(score < 0.0 for score in raw), "The fixture must reach the adverse score domain"
    assert all(0.0 <= score <= 1.0 for score in normalized)
    assert sorted(range(len(raw)), key=lambda i: raw[i], reverse=True) == sorted(
        range(len(normalized)), key=lambda i: normalized[i], reverse=True
    )


def test_keyword_fallback_keeps_nonnegative_normalization(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("services.hybrid_retriever._BM25_AVAILABLE", False)
    facts = [SimpleNamespace(details=text) for text in ("orchid", "orchid birch", "cedar")]
    assert HybridRetriever()._bm25_scores("orchid birch", facts) == [0.5, 1.0, 0.0]


def test_empty_query_keeps_zero_scores() -> None:
    facts = [SimpleNamespace(details="orchid"), SimpleNamespace(details="birch")]
    assert HybridRetriever()._bm25_scores("", facts) == [0.0, 0.0]
