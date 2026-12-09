# Hybrid retrieval normalization experiment

The source at SSI fork commit `84912b5ec1b9b2542ad038e3866813d26685a1d2` normalized raw BM25 scores by dividing by their maximum. Actual `rank_bm25` 0.2.2 returned negative values for a small synthetic corpus, so this division reversed the library's ordering. Mixed positive and negative raw scores also yielded normalized values outside the advertised unit range.

## Observed controls

The same probe was executed before and after the correction, without replacing the BM25 scorer or tokenizer. spaCy was installed but its trained English model was absent, so the application used its lexical fallback. Model2Vec was disabled. The probe's Python audit hook rejected network connection, DNS lookup, and datagram-send attempts; none occurred.

| Corpus case | Original observation | Corrected observation |
| --- | --- | --- |
| Positive score plus zeros | Ordering and range preserved | Unchanged |
| All zero scores | All zero | Unchanged |
| Two unequal negative scores | Order reversed; maximum normalized score 1.096774 | Raw order preserved; scores 1 and 0 |
| Three unequal negative scores | Order reversed; maximum normalized score 1.148148 | Raw order preserved; range 0 to 1 |
| Equal negative scores | Equal scores of 1 | Equal scores of 0 |
| Mixed signs | Some normalized scores below zero | Raw order preserved; range 0 to 1 |

For `query="orchid"` and corpus `["orchid", "orchid orchid"]`, raw scores were `[-0.47336409189238254, -0.5191735201400324]`. The original normalized scores were `[1.0, 1.096774193548387]`, and `find_facts` returned the second item first with only the BM25 weight active. The corrected scores were `[1.0, 0.0]`, preserving the raw ranking.

This is a ranking-arithmetic result, not a measurement of semantic relevance or a probability calibration. In particular, preserving the raw ordering does not establish that raw BM25 ranks every real corpus appropriately.

## Correction and verification

The correction shifts a score domain only when its minimum is negative, then divides by the resulting maximum. A flat negative domain becomes all zeros. Nonnegative domains keep the previous max-normalization behavior.

- Baseline actual-library probe: 3 of 6 invariants met, 3 violated; process exit 0 means observations were captured.
- Corrected actual-library probe: 6 of 6 invariants met.
- New regression tests against original code: 7 failed, 5 passed, exit 1.
- New regression tests plus existing `tests/test_knowledge_graph.py` against corrected code: 52 passed, exit 0. One external pytest-plugin deprecation warning was preserved.
- `py_compile` succeeded for the modified service, new test file, and probe.

Source SHA-256 before: `29410479bd18dd9d7be73eb799afab235048c86757b9df68ac4fa700b184a0bd`.

Source SHA-256 after: `52c7ce2ad0d0503cc642b2ff6f19bd0096928acebec1c1137fb867329fd69a37`.

The canonical `hybrid-baseline.json` and `hybrid-repaired.json` bind the same probe SHA-256, `8f1b907a31c0a8d2b2b595241fa347d0d6ea33ff4bd853e81fa22eff1397accf`. The preserved `hybrid-baseline-attempt1.json` came from an earlier version whose `find_facts_order` reporting conflated identical candidate texts. Its raw and normalized score observations were unaffected; use the canonical baseline for the corrected identity-based order report.

Exact argv, cwd, exits, stdout and stderr are preserved alongside the JSON observations. These were Linux-host experiments, not execution inside the native PCP-OS kernel. No model service or social publishing endpoint was invoked.

## Reproduction

From the repository root, with the recorded dependencies installed:

```bash
python -m experiments.director_a.hybrid_probe --output /tmp/hybrid-result.json
MODEL2VEC_ENABLED=false DATABASE_ENABLED=false NO_PROXY='*' no_proxy='*' \
  python -m pytest tests/test_hybrid_score_normalization.py tests/test_knowledge_graph.py -q
```
