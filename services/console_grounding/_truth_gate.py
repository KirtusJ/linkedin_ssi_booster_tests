"""Public truth gate API: truth_gate_result and truth_gate."""

from __future__ import annotations

import logging
import re
from typing import TYPE_CHECKING

import numpy as np
from colorama import Fore, Style

from services.console_grounding._config import (
    _normalize_phrase,
    get_console_grounding_keywords,
    get_truth_gate_bm25_threshold,
    get_truth_gate_fact_sim_floor,
    get_truth_gate_spacy_sim_floor,
    get_whitelisted_phrases,
)
from services.console_grounding._gate_exemptions import (
    _is_likely_false_positive_org,
    _is_project_like_org_mention,
    _is_valid_social_cta_sentence,
    _without_url_spans,
)
from services.console_grounding._gate_helpers import (
    _BM25_AVAILABLE,
    _DOLLAR_RE,
    _NUMERIC_CLAIM_RE,
    _ORG_NAME_RE,
    _SENTENCE_SPLIT_RE,
    _YEAR_RE,
    _build_allowed_tokens,
    _build_evidence_paths_for_sentence,
    _build_project_tech_map,
    _check_project_claim,
    _extract_spacy_orgs,
    _score_sentence_bm25,
    build_bm25_index,
    get_all_persona_facts_from_avatar_state,
    get_domain_facts_from_avatar_state,
    get_project_names_from_avatar_state,
)
from services.console_grounding._models import ProjectFact, TruthGateMeta
from services.performance import timed_stage

logger = logging.getLogger(__name__)


def _get_model2vec_service():
    """Return the optional shared Model2Vec service."""
    try:
        from services.model2vec_service import get_model2vec_service

        return get_model2vec_service()
    except Exception as exc:
        logger.debug("Model2Vec truth-gate service skipped: %s", exc)
        return None


def _compute_vectorized_cosine_similarity(
    source_embeddings: np.ndarray, target_embeddings: np.ndarray
) -> np.ndarray:
    """Compute cosine similarity matrix between source and target embedding matrices.
    
    Args:
        source_embeddings: Array of shape (S, D)
        target_embeddings: Array of shape (F, D)
        
    Returns:
        Similarity matrix of shape (S, F) with values in range [-1.0, 1.0].
    """
    if source_embeddings.size == 0 or target_embeddings.size == 0:
        return np.array([])

    # Normalize embedding vectors along vector dimension D
    source_norm = np.linalg.norm(source_embeddings, axis=1, keepdims=True)
    target_norm = np.linalg.norm(target_embeddings, axis=1, keepdims=True)

    # Avoid divide-by-zero for zero vectors
    source_norm = np.where(source_norm == 0, 1e-10, source_norm)
    target_norm = np.where(target_norm == 0, 1e-10, target_norm)

    normalized_source = source_embeddings / source_norm
    normalized_target = target_embeddings / target_norm

    # Matrix multiplication (S, D) @ (D, F) -> (S, F)
    return np.dot(normalized_source, normalized_target.T)


@timed_stage(logger, "truth_gate")
def truth_gate_result(
    text: str,
    article_text: str,
    facts: list[ProjectFact],
    interactive: bool = False,
    article_ref: str = "",
    channel: str = "linkedin",
    suggest_facts: bool = True,
    dot_facts: list[ProjectFact] | None = None,
    log_removals: bool = True,
) -> tuple[str, TruthGateMeta]:
    """Truth gate that returns both the filtered text and scoring metadata.

    ``log_removals=False`` keeps removal lines at DEBUG, for callers that only
    want the scores (console /verify, /avatar-explain, /dot-report).
    """
    if not text:
        return text, TruthGateMeta(removed_count=0, total_sentences=0)

    logger.debug("Truth gate called for channel=%s", channel)

    domain_facts = get_domain_facts_from_avatar_state()
    all_facts = facts + domain_facts
    all_persona_facts = get_all_persona_facts_from_avatar_state()
    allowed = _build_allowed_tokens(article_text, all_facts + all_persona_facts)
    known_project_names = get_project_names_from_avatar_state()
    tech_keywords = get_console_grounding_keywords()
    project_map = _build_project_tech_map(all_facts + all_persona_facts, article_text)
    sentences = _SENTENCE_SPLIT_RE.split(text)
    kept: list[str] = []
    removed: list[tuple[str, str]] = []

    spacy_nlp = None
    try:
        from services.spacy_nlp import get_spacy_nlp
        spacy_nlp = get_spacy_nlp()
    except Exception as _nlp_exc:
        logger.debug("spaCy NLP unavailable: %s", _nlp_exc)

    bm25_threshold = get_truth_gate_bm25_threshold()
    spacy_sim_floor = get_truth_gate_spacy_sim_floor()
    fact_sim_floor = get_truth_gate_fact_sim_floor()

    dot_per_sentence_scores: list[float] = []
    spacy_sim_scores: dict[str, float] = {}
    fact_sim_scores: dict[str, float] = {}

    _dot_score_fn = None
    try:
        from services.derivative_of_truth import score_claim_with_truth_gradient as _dot_score_fn
    except ImportError:
        logger.debug("DoT unavailable — per-sentence and full-post scoring skipped")

    whitelisted_phrases = get_whitelisted_phrases()

    _bm25_index = None
    if _BM25_AVAILABLE and (article_text or all_facts):
        _bm25_index = build_bm25_index(article_text, all_facts)

    _fact_texts = [
        f"{f.project} {f.details}".strip()
        for f in all_facts
        if (f.project or f.details)
    ]

    # Pre-compute Model2Vec embeddings with NumPy matrix acceleration if available
    m2v_service = _get_model2vec_service()
    m2v_fact_embeddings: np.ndarray | None = None
    if m2v_service is not None and _fact_texts:
        encode_fn = getattr(m2v_service, "encode", None)
        if callable(encode_fn):
            try:
                m2v_fact_embeddings = np.asarray(encode_fn(_fact_texts))
            except Exception as _enc_exc:
                logger.debug("Model2Vec fact pre-embedding failed: %s", _enc_exc)

    for sentence in sentences:
        stripped = sentence.strip()
        if not stripped:
            kept.append(sentence)
            continue
        if _normalize_phrase(stripped) in whitelisted_phrases:
            kept.append(sentence)
            continue
        if all(word.startswith("#") for word in stripped.split()):
            kept.append(sentence)
            continue
        url_pattern = re.compile(r"^(https?://\S+)$")
        if all(url_pattern.match(word) for word in stripped.split()):
            kept.append(sentence)
            continue
        if stripped.endswith("?"):
            kept.append(sentence)
            continue

        # A reference or CTA does not excuse factual claims in surrounding prose.
        assessment = _without_url_spans(sentence)
        is_social_cta = _is_valid_social_cta_sentence(assessment)
        reason: str | None = None

        # CTA wording is exempt from soft relevance checks, not strict claims.
        # BM25 evidence strength check
        if not is_social_cta and _BM25_AVAILABLE and (article_text or all_facts):
            bm25_score = _score_sentence_bm25(
                assessment, article_text, all_facts, index=_bm25_index
            )
            if bm25_score < bm25_threshold:
                reason = f"weak_evidence_bm25: score={bm25_score:.2f} < threshold={bm25_threshold}"

        # Part C: spaCy semantic similarity floor (numeric/org sentences only, vs article)
        if not reason and not is_social_cta and spacy_nlp and article_text:
            _has_specific_claim = (
                _NUMERIC_CLAIM_RE.search(assessment)
                or _YEAR_RE.search(assessment)
                or _DOLLAR_RE.search(assessment)
                or _ORG_NAME_RE.search(assessment)
            )
            if _has_specific_claim:
                _sim = spacy_nlp.compute_similarity(assessment, article_text)
                spacy_sim_scores[sentence] = _sim
                if 0.0 < _sim < spacy_sim_floor:
                    model2vec_sim = 0.0
                    if m2v_service is not None and hasattr(m2v_service, "semantic_similarity"):
                        model2vec_sim = m2v_service.semantic_similarity(assessment, article_text)
                    if model2vec_sim < spacy_sim_floor:
                        reason = f"low_semantic_similarity: sim={_sim:.3f} < floor={spacy_sim_floor:.2f}"

        # Part E: Vectorized similarity vs persona/domain fact pool using NumPy
        if not reason and not is_social_cta and spacy_nlp and all_facts and _fact_texts:
            try:
                _sims = spacy_nlp.compute_similarity_batch(assessment, _fact_texts)
                # Fast NumPy vector max computation
                sims_array = np.asarray(_sims, dtype=np.float32)
                _best_fact_sim = float(np.max(sims_array)) if sims_array.size > 0 else 0.0
                fact_sim_scores[sentence] = _best_fact_sim

                if 0.0 < _best_fact_sim < fact_sim_floor:
                    model2vec_best = 0.0
                    encode_fn = getattr(m2v_service, "encode", None) if m2v_service is not None else None
                    if encode_fn is not None and m2v_fact_embeddings is not None and callable(encode_fn):
                        sent_emb = np.asarray(encode_fn([assessment]))
                        sim_matrix = _compute_vectorized_cosine_similarity(sent_emb, m2v_fact_embeddings)
                        model2vec_best = float(np.max(sim_matrix)) if sim_matrix.size > 0 else 0.0
                    elif m2v_service is not None and hasattr(m2v_service, "batch_semantic_similarity"):
                        m2v_sims = m2v_service.batch_semantic_similarity(assessment, _fact_texts)
                        model2vec_best = float(np.max(m2v_sims)) if m2v_sims else 0.0

                    if model2vec_best < fact_sim_floor:
                        reason = f"low_fact_similarity: sim={_best_fact_sim:.3f} < floor={fact_sim_floor:.2f}"
            except Exception as _fsim_exc:
                logger.debug("Fact-pool spaCy sim failed: %s", _fsim_exc)

        # Strict token-matching checks
        if not reason:
            for m in _NUMERIC_CLAIM_RE.finditer(assessment):
                full_token = m.group(0).lower().strip()
                num_token = re.match(r"[\d,.]+", m.group(0))
                if num_token and full_token not in allowed and num_token.group(0).lower().rstrip(".") not in allowed:
                    reason = f"unsupported_numeric: '{m.group(0)}'"
                    break

        if not reason:
            for m in _YEAR_RE.finditer(assessment):
                if m.group(0) not in allowed:
                    reason = f"unsupported_year: '{m.group(0)}'"
                    break

        if not reason:
            for m in _DOLLAR_RE.finditer(assessment):
                nearby = assessment[m.start():m.start() + 20]
                num = re.search(r"\d[\d,.]*", nearby)
                if num and num.group(0).lower().rstrip(".") not in allowed:
                    reason = f"unsupported_dollar: '{nearby.strip()}'"
                    break

        if not reason:
            # Part D: spaCy NER org-name check
            _spacy_orgs = _extract_spacy_orgs(assessment, spacy_nlp) if spacy_nlp else []
            if _spacy_orgs:
                for _org in _spacy_orgs:
                    if _is_project_like_org_mention(assessment, _org):
                        continue
                    if _is_likely_false_positive_org(_org):
                        continue
                    _org_lower = _org.lower()
                    _org_normalised = re.sub(r"^(the|a|an)\s+", "", _org_lower)
                    if any(_org_lower in proj_name for proj_name in known_project_names):
                        continue
                    if any(_org_normalised in proj_name for proj_name in known_project_names):
                        continue
                    if _org_lower not in allowed:
                        _org_words = [w for w in re.findall(r"\w+", _org_lower) if len(w) > 1]
                        if not all(word in allowed for word in _org_words):
                            reason = f"unsupported_org: '{_org}'"
                            break
            else:
                for m in _ORG_NAME_RE.finditer(assessment):
                    if _is_project_like_org_mention(assessment, m.group(1)):
                        continue
                    if _is_likely_false_positive_org(m.group(1)):
                        continue
                    org_phrase = m.group(1).lower()
                    org_normalised = re.sub(r"^(the|a|an)\s+", "", org_phrase)
                    if any(org_phrase in proj_name for proj_name in known_project_names):
                        continue
                    if any(org_normalised in proj_name for proj_name in known_project_names):
                        continue
                    if org_phrase not in allowed:
                        org_words = [w for w in re.findall(r"\w+", org_phrase) if len(w) > 1]
                        if not all(word in allowed for word in org_words):
                            reason = f"unsupported_org: '{m.group(1)}'"
                            break

        if not reason:
            reason = _check_project_claim(assessment, project_map, tech_keywords)

        # Part B: per-sentence DoT scoring
        if not reason and not is_social_cta and all_facts and _dot_score_fn is not None:
            try:
                _sent_paths = _build_evidence_paths_for_sentence(assessment, all_facts)
                if _sent_paths:
                    _sent_dot = _dot_score_fn(assessment, _sent_paths)
                    dot_per_sentence_scores.append(_sent_dot.truth_gradient)
                    if _sent_dot.flagged:
                        reason = f"weak_dot_gradient: gradient={_sent_dot.truth_gradient:.3f}"
            except Exception as _dot_sent_exc:
                logger.debug("Per-sentence DoT failed: %s", _dot_sent_exc)

        if reason:
            if interactive:
                print(f"\n⚠️  Truth gate flagged sentence:")
                print(f"    Reason : {reason}")
                print(f"    Sentence: {sentence}")
                if suggest_facts and spacy_nlp and all_facts:
                    try:
                        fact_texts = [f"{f.project} | {f.details}" for f in all_facts]
                        suggestions = spacy_nlp.suggest_matching_facts(
                            dropped_sentence=sentence,
                            available_facts=fact_texts,
                            top_n=3,
                        )
                        if suggestions:
                            print(f"\n    💡 Suggested facts to support this claim:")
                            for i, sugg in enumerate(suggestions, 1):
                                print(f"       {i}. [{sugg['similarity']:.2f}] {sugg['fact'][:80]}...")
                                print(f"          → {sugg['suggestion']}")
                    except Exception as _sugg_exc:
                        logger.debug("Fact suggestion failed: %s", _sugg_exc)
                try:
                    answer = input("    Remove this sentence? [y/N]: ").strip().lower()
                except (EOFError, KeyboardInterrupt):
                    answer = "n"
                user_removed = answer in ("y", "yes")
                if user_removed:
                    removed.append((sentence, reason))
                else:
                    kept.append(sentence)
                decision = "removed" if user_removed else "kept"
                try:
                    from services.avatar_intelligence import record_moderation_event
                    record_moderation_event(
                        sentence=sentence,
                        reason_code=reason.split(":")[0],
                        decision=decision,
                        channel=channel,
                        article_ref=article_ref,
                    )
                except Exception as _log_exc:
                    logger.warning("Failed to record moderation event: %s", _log_exc)
            else:
                removed.append((sentence, reason))
        else:
            kept.append(sentence)

    _log_removal = logger.info if log_removals else logger.debug
    if removed:
        for full_sentence, reason in removed:
            _log_removal(
                "%s🛑 Truth gate removed [channel=%s] [%s]: %s%s",
                str(Fore.RED),
                channel,
                reason,
                full_sentence,
                str(Style.RESET_ALL),
            )
        _log_removal(
            "%s⚖️  Truth gate summary [channel=%s]: removed %d of %d sentences%s",
            str(Fore.YELLOW),
            channel,
            len(removed),
            len(sentences),
            str(Style.RESET_ALL),
        )
    else:
        logger.debug(
            "Truth gate [channel=%s]: no sentences removed (%d total sentences)",
            channel,
            len(sentences),
        )

    # Calculate DoT statistics using NumPy array methods
    dot_array = np.asarray(dot_per_sentence_scores, dtype=np.float32)
    mean_gradient = float(np.mean(dot_array)) if dot_array.size > 0 else 0.0

    meta = TruthGateMeta(
        removed_count=len(removed),
        total_sentences=len(sentences),
        reason_codes=[r.split(":")[0] for _, r in removed],
        removed_sentences=[s for s, _ in removed],
        dot_per_sentence_scores=dot_per_sentence_scores,
        spacy_sim_scores=spacy_sim_scores,
        fact_sim_scores=fact_sim_scores,
    )

    # --- Derivative of Truth scoring on the kept post text (Part A) ---
    try:
        if _dot_score_fn is None:
            raise ImportError("DoT not imported")
        kept_text = " ".join(kept).strip()
        _dot_evidence_facts = dot_facts if dot_facts is not None else all_facts
        ev_paths = (
            _build_evidence_paths_for_sentence(kept_text, _dot_evidence_facts)
            if _dot_evidence_facts
            else []
        )
        _dot = _dot_score_fn(kept_text, ev_paths)
        meta.truth_gradient = _dot.truth_gradient
        meta.dot_uncertainty = _dot.uncertainty
        meta.dot_flagged = _dot.flagged
        meta.dot_uncertainty_sources = _dot.uncertainty_sources
        meta.dot_result = _dot
    except Exception as _dot_exc:
        logger.debug("DoT scoring unavailable: %s", _dot_exc)

    return " ".join(kept).strip(), meta


def truth_gate(
    text: str,
    article_text: str,
    facts: list[ProjectFact],
    interactive: bool = False,
    article_ref: str = "",
    channel: str = "linkedin",
    suggest_facts: bool = True,
) -> str:
    """Lightweight post-generation truth gate."""
    filtered, _ = truth_gate_result(
        text=text,
        article_text=article_text,
        facts=facts,
        interactive=interactive,
        article_ref=article_ref,
        channel=channel,
        suggest_facts=suggest_facts,
    )
    return filtered