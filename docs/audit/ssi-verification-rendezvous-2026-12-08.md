# SSI Booster verification audit — rendezvous

**Status:** OPEN / provisional disposition / evidence collection and independent challenge invited  
**Commission:** Impartial adversarial claim review of current SSI Booster verification systems.  
**Original audit target:** [c8bcac3671e02625de67f7221b59724940605ae7](https://github.com/KirtusJ/linkedin_ssi_booster_tests/commit/c8bcac3671e02625de67f7221b59724940605ae7)  
**Rendezvous base:** [84912b5ec1b9b2542ad038e3866813d26685a1d2](https://github.com/KirtusJ/linkedin_ssi_booster_tests/commit/84912b5ec1b9b2542ad038e3866813d26685a1d2)

The base advanced by one commit. The [comparison](https://github.com/KirtusJ/linkedin_ssi_booster_tests/compare/c8bcac3671e02625de67f7221b59724940605ae7...84912b5ec1b9b2542ad038e3866813d26685a1d2) concerns Rei Toei music-profile data, tests, and related documentation; none of the verification implementation files below changed. Findings remain attributed to the original audited SHA, not to an independently tested newer build.

## Current disposition

**HOLD on broad truth-verification, calibration, and universal publication-assurance claims; proceed with bounded testing.** This is a review recommendation, not a deployment prohibition, product rejection, or assertion that ACR is superior. SSI Booster has substantive deterministic grounding, filtering, explainability, and policy machinery; the scope of the evidence supports that engineering foundation. Independent comparative efficacy is unresolved.

## Finding register

Source links are pinned to the original revision. "Reproduced" means isolated source-derived controls, not imports of the repository or a live integration test.

| ID | Finding / limitation | Evidence level |
| --- | --- | --- |
| F01 | Programmatic all-channel curation computes a route but does not condition scheduling on it. Normal CLI `--channel all` expands into single-channel calls; ordinary CLI bypass is **not established**. | [all-channel path](https://github.com/KirtusJ/linkedin_ssi_booster_tests/blob/c8bcac3671e02625de67f7221b59724940605ae7/services/content_curator/_channel_all.py#L68-L215), [CLI expansion](https://github.com/KirtusJ/linkedin_ssi_booster_tests/blob/c8bcac3671e02625de67f7221b59724940605ae7/cli/_parser.py#L20-L41) |
| F02 | Measured zero token overlap and perfect overlap receive identical default PLN scores for a fixed path; infinitesimal positive overlap reduces the score. | [scoring](https://github.com/KirtusJ/linkedin_ssi_booster_tests/blob/c8bcac3671e02625de67f7221b59724940605ae7/services/derivative_of_truth/_scoring.py#L231-L307); reproduced |
| F03 | Lexical similarity is not entailment; swapped numerical associations can preserve token multisets. | [evidence helpers](https://github.com/KirtusJ/linkedin_ssi_booster_tests/blob/c8bcac3671e02625de67f7221b59724940605ae7/services/console_grounding/_gate_helpers.py#L249-L319); constructed control, full-gate outcome unresolved |
| F04 | Zero grounding facts can still produce high publication confidence if removals and other penalties are absent. Full-post DoT flag is not a direct routing input. | [confidence](https://github.com/KirtusJ/linkedin_ssi_booster_tests/blob/c8bcac3671e02625de67f7221b59724940605ae7/services/avatar_intelligence/_confidence.py#L103-L263), [route inputs](https://github.com/KirtusJ/linkedin_ssi_booster_tests/blob/c8bcac3671e02625de67f7221b59724940605ae7/services/content_curator/curator.py#L220-L246); arithmetic reproduction |
| F05 | Repeating an identical path removes the sparse-evidence penalty without new independent support. Upstream duplicate handling needs separate assessment. | [penalty calculation](https://github.com/KirtusJ/linkedin_ssi_booster_tests/blob/c8bcac3671e02625de67f7221b59724940605ae7/services/derivative_of_truth/_scoring.py#L101-L140); reproduced |
| F06 | URL-bearing sentences, questions and selected other classes are exempt from per-sentence checks; missing checks or confidence exceptions need an explicit incomplete status. | [exemptions](https://github.com/KirtusJ/linkedin_ssi_booster_tests/blob/c8bcac3671e02625de67f7221b59724940605ae7/services/console_grounding/_truth_gate.py#L181-L248), [routing fallback](https://github.com/KirtusJ/linkedin_ssi_booster_tests/blob/c8bcac3671e02625de67f7221b59724940605ae7/services/content_curator/curator.py#L240-L246); isolated exemption reproduction |
| F07 | Calendar scheduling does not enforce the curation confidence policy. This is a scope limitation; the CLI explicitly scopes the policy to curation, so it is not necessarily a violation of that narrower contract. | [schedule](https://github.com/KirtusJ/linkedin_ssi_booster_tests/blob/c8bcac3671e02625de67f7221b59724940605ae7/cli/_schedule_cli.py#L289-L307), [queue](https://github.com/KirtusJ/linkedin_ssi_booster_tests/blob/c8bcac3671e02625de67f7221b59724940605ae7/scheduler.py#L146-L173); inspected |
| F08 | Report-only evidence path construction uses different evidence classification, overlap and uncertainty from the acceptance gate; displayed diagnostic scores need not equal the decision score. | [gate paths](https://github.com/KirtusJ/linkedin_ssi_booster_tests/blob/c8bcac3671e02625de67f7221b59724940605ae7/services/console_grounding/_gate_helpers.py#L263-L319), [report paths](https://github.com/KirtusJ/linkedin_ssi_booster_tests/blob/c8bcac3671e02625de67f7221b59724940605ae7/services/content_curator/_evidence_paths.py#L26-L144), [report](https://github.com/KirtusJ/linkedin_ssi_booster_tests/blob/c8bcac3671e02625de67f7221b59724940605ae7/services/content_curator/_reporting.py#L68-L97); inspected |
| F09 | Iterative PLN revision is order-sensitive; permutations of identical evidence cross the 0.35 flagging threshold in a synthetic control. | [revision](https://github.com/KirtusJ/linkedin_ssi_booster_tests/blob/c8bcac3671e02625de67f7221b59724940605ae7/services/pln_inference.py#L168-L209), [aggregation](https://github.com/KirtusJ/linkedin_ssi_booster_tests/blob/c8bcac3671e02625de67f7221b59724940605ae7/services/pln_inference.py#L285-L309); reproduced |
| F10 | The project-attribution predicate accepts swapped project/technology relations if both projects appear. Correct attribution and isolated wrong attribution controls behave as expected. | [attribution helper](https://github.com/KirtusJ/linkedin_ssi_booster_tests/blob/c8bcac3671e02625de67f7221b59724940605ae7/services/console_grounding/_gate_helpers.py#L179-L213); reproduced predicate, full gate unresolved |
| F11 | Numeric-token verification does not bind units or all count nouns (20 ms vs 20 seconds; arbitrary record counts). | [numeric predicate](https://github.com/KirtusJ/linkedin_ssi_booster_tests/blob/c8bcac3671e02625de67f7221b59724940605ae7/services/console_grounding/_truth_gate.py#L303-L324); reproduced predicate, full gate unresolved |
| F12 | Experience-range regex captures century prefixes rather than complete years. | [credibility builder](https://github.com/KirtusJ/linkedin_ssi_booster_tests/blob/c8bcac3671e02625de67f7221b59724940605ae7/services/content_curator/_evidence_paths.py#L51-L74); reproduced |
| F13 | One article-level candidate UUID is reused across channel generations. First-match JSONL updates can overwrite another channel's Buffer ID; database primary-key uniqueness is incompatible with separate records using that ID. | [curator](https://github.com/KirtusJ/linkedin_ssi_booster_tests/blob/c8bcac3671e02625de67f7221b59724940605ae7/services/content_curator/curator.py#L313-L374), [update](https://github.com/KirtusJ/linkedin_ssi_booster_tests/blob/c8bcac3671e02625de67f7221b59724940605ae7/services/selection_learning/_logging.py#L165-L204), [schema](https://github.com/KirtusJ/linkedin_ssi_booster_tests/blob/c8bcac3671e02625de67f7221b59724940605ae7/services/database/models.py#L249-L254); reproduced in-memory transition, database behavior inspected |
| F14 | Failed publication-history fetch can be followed by expired unmatched candidates being labelled rejected; ordinary reconciliation skips already-labelled rows. | [fetch failure](https://github.com/KirtusJ/linkedin_ssi_booster_tests/blob/c8bcac3671e02625de67f7221b59724940605ae7/services/selection_learning/_reconcile.py#L50-L59), [labelling](https://github.com/KirtusJ/linkedin_ssi_booster_tests/blob/c8bcac3671e02625de67f7221b59724940605ae7/services/selection_learning/_reconcile.py#L93-L117); reproduced in-memory transition |
| F15 | Fallback reconciliation removes negation token "not"; contradictory statements can match at Jaccard 1.0. URL matching precedes similarity and matcher itself does not require channel identity. | [text matcher](https://github.com/KirtusJ/linkedin_ssi_booster_tests/blob/c8bcac3671e02625de67f7221b59724940605ae7/services/selection_learning/_text.py#L19-L69); reproduced token similarity |
| F16 | Publication success and editorial selection are different from factual correctness. Acceptance priors are useful for selection but not an independent truth oracle. | [priors](https://github.com/KirtusJ/linkedin_ssi_booster_tests/blob/c8bcac3671e02625de67f7221b59724940605ae7/services/selection_learning/_priors.py#L16-L91); inspected; accuracy improvement unresolved |

Documentation drift: [learning-pipeline.md](https://github.com/KirtusJ/linkedin_ssi_booster_tests/blob/c8bcac3671e02625de67f7221b59724940605ae7/docs/learning-pipeline.md#L245-L307) describes a different composite confidence formula and routing thresholds than [the actual scorer](https://github.com/KirtusJ/linkedin_ssi_booster_tests/blob/c8bcac3671e02625de67f7221b59724940605ae7/services/avatar_intelligence/_confidence.py#L154-L263). The DoT documentation's BM25 default of 0.75 also differs from the runtime fallback of 1.0. Effective deployed configuration remains unknown.

## Reproduced control outputs

Nine groups of standard-library Python source-derived controls were rerun during this handoff and exited successfully. Passing here means reproducing the stated behavior, including undesirable behavior, not approving the product.

- Single path, zero / infinitesimal positive / full overlap: 0.8064102564 / 0.6048078939 / 0.8064102564.
- Single versus duplicate path (25% overlap): 0.6552083333 / 0.7708333333.
- Same three paths with 0.5 uncertainty: ABC/BAC 0.3485936571 (flag), ACB/CAB 0.3577001579 (pass), BCA/CBA 0.3698652223 (pass).
- Numeric controls: supported 20 ms accepted, novel 99 ms flagged, 20 seconds and unrecognized count not flagged by isolated predicate.
- Project attribution: correct pair accepted, isolated wrong attribution rejected, swapped pair accepted.
- Experience ranges: 12 years -> 12; 2012–2026 -> 0; 1998–2026 -> 1.
- URL/question exemptions reproduced.
- Negation reconciliation similarity: 1.0.
- Shared-ID state transition and failed-fetch rejection with subsequent positive observation reproduced in memory.

## Next work and acceptance criteria

- P1: Distinct channel-generation identities, verified attempt-to-publication binding, no cross-channel settlement, and unknown observations retained as unknown. Mock external destinations; include positive, negative, delayed and duplicate-event controls.
- P1: Establish the intended publication policy scope; test direct programmatic, CLI, calendar and failure routes against that contract. No real posting.
- P2: Test permutation invariance, measured-zero vs missing alignment, duplicate provenance, contradictory evidence, relation/quantity/unit binding, and supported paraphrases through the real application.
- P2: Preserve decision-time evidence and distinguish diagnostic reports, factual labels, preference labels and publication state.
- P3: Reconcile documentation and experience-range calculation.
- Empirical evaluation: freeze generated claims and source corpus; compare unverified output, SSI Booster, ACR and combined workflow with blinded human adjudication, equal inputs, false acceptance/rejection, abstention, calibration, latency and cost. No presumed winner. Include unseen controls and retain unfavorable results.

## Coordination

Use the pull request conversation for independently sourced findings, corrections, counterexamples and proposed test ownership. Identify exact revision, source path, executed command, observed output, positive controls, limitations and whether the claim is supported, refuted, conditional or unresolved. Do not count repeated reports as independent corroboration. Keep the original finding if scope changes, with any correction explicitly attached.

This is a coordination handoff only, not a production patch. No application changes, repository test-suite execution, live Buffer calls, external publication, or independent accuracy benchmark are claimed. GitHub source was accessible; prior local clone was blocked by network resolution. The isolated controls are not full-application imports. ACR Core 1.0 was used as review guidance; Fidelity Audit Lab guidance was consulted, but its referenced snapshot was unavailable. No certification, independent ACR validation, or host-enforced conformance is asserted.
