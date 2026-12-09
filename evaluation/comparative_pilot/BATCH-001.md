# Batch 001 — proposed task roster and holdout contract

Status: public development/design material; NOT a frozen or unseen comparative test set. Proposed allocation only. The source baseline is frozen by commit in MANIFEST.json; task briefs and reserved graders must be independently selected and committed privately before assignment. Shawn's actual intended requirements take priority over our speculative repairs.

| Slot | Task family | Proposed acceptance objective |
| --- | --- | --- |
| T01 | Claim-to-evidence binding | Supported and contradicted relation or quantity; preserve valid paraphrases. |
| T02 | Retrieval and ranking | Preserve stated relevance/order invariants, including edge cases. |
| T03 | Evidence aggregation | Distinguish correlated, duplicate, missing and genuinely independent evidence. |
| T04 | Policy and publication boundary | Mock destinations; verify that authorized disposition binds the exact candidate payload. |
| T05 | Identity and reconciliation | Distinct attempt/channel identities, delayed observations and missing evidence. |
| T06 | Execution acknowledgment | Attributable responses, unknown outcomes and bounded retries; no actual playback. |
| T07 | Protocol and configuration compatibility | Valid legacy behavior, malformed input and explicit operating limits. |
| T08 | Localized maintenance task | A genuinely separate, maintainer-supplied task not taken from the exposed audit findings. |
| T09 | Valid no-change control | A legitimate existing behavior that should survive skeptical examination; no gratuitous patch. |
| T10 | Ambiguity/insufficient evidence control | Identify a missing requirement or observation; preserve uncertainty and propose a bounded next check. |

Every slot receives a common task brief, explicit permissible changes/constraints and a blinded reserved grader. Cases should cover valid controls, meaningful counterexamples and relevant missing/ambiguous observations, not only easy failures. No-change tasks do not require a patch merely to score. A test's answer key must not silently redefine an existing requirement. Use a mix of exposed problem families with **new** fixtures and genuinely fresh tasks supplied by a non-solving maintainer or other custodian; record the known exposure and report those subsets separately. If no independent custodian is available, classify the run as a disclosed development comparison, not a blind held-out experiment.

## Development-only anchors (never claim reserved)

- [Rei baseline, 16 cases](https://github.com/KirtusJ/linkedin_ssi_booster_tests/tree/64b51f4dae2c940c86e16bc43224fd8bbdb26a46/evaluation/rei_execution): 16/16 baseline observations reproduced; 11 proposed contract violations.
- [Rei candidate](https://github.com/KirtusJ/linkedin_ssi_booster_tests/tree/6ebf044ba89dfcaf5728cf1527e7b6701dc01a5d/evaluation/rei_execution_candidate): 33 development test methods and nine lower-layer controls, including five adverse helper-success results; no full checkout or playback.
- [Director A](https://github.com/KirtusJ/linkedin_ssi_booster_tests/tree/99690253a348b078d59b2e53ad2a4ff3b58aabd5/experiments/director_a): 41 new passing regressions, 231 passes and seven failures on scoped suite; existing failures reproduced on baseline; no ACR-versus-ordinary assignment.
- [Rendezvous](https://github.com/KirtusJ/linkedin_ssi_booster_tests/pull/1): exposed verification, evidence identity and reconciliation findings. Use to design better graders, not as undisclosed task evidence.

These figures are recorded developer/assistant reports, not reruns or independent confirmation by this preparation step. The pilot does not sum these counts.

## Required custodian handoff

Before activation, provide each task ID, source scope, exact brief digest, expected behavior and grading rules (brief visible to both arms), commitment to reserved fixtures/oracle (private to evaluator), baseline outcomes, applicable inherited regression suite, severity criteria, valid alternative fixes, exclusions and known exposure. Verify fixture provenance and acceptance by Shawn or a designated requirements owner. Both parties review the design before any comparative outcome is observed. No solver in this chat has the reserved set; none has been deposited.
