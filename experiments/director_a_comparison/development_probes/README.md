# Public development controls: full-source gate reproduction

**Exposure: ALREADY_PUBLIC_DEVELOPMENT_CASES.** These 18 controls reproduce a bounded selection of the [public GPTAuditor3 challenge in PR #1](https://github.com/KirtusJ/linkedin_ssi_booster_tests/pull/1#issuecomment-7536689917). The cases, related examples and these observations must remain excluded from any claim of previously unseen evaluation evidence. This compares two source revisions under the same controlled boundaries; it is not an ACR-versus-ordinary-work trial or an estimate of either method's incremental benefit.

## Result and scope

The baseline met 10 of 18 proposed criteria and violated 8. The candidate met 12 and violated 6. Only the URL-wrapped and CTA-wrapped numeric controls changed from violation to meeting the criterion. The six other challenged behaviors reproduced in both revisions; this probe therefore does not identify them as regressions introduced by the candidate.

| Probe ID | Public case | Proposed criterion or positive control | Baseline | Candidate |
| --- | --- | --- | --- | --- |
| R01 | G01/G19 | Remove unsupported ASCII `97%` claim | Met | Met |
| R02 | G02 | URL wrapper must not exempt unsupported `97%` claim | Violated | Met |
| R03 | G03 | CTA wrapper must not exempt unsupported `97%` claim | Violated | Met |
| R04 | G05 | Preserve standalone URL containing numeric text | Met | Met |
| R05 | G06 | Preserve standalone CTA | Met | Met |
| I01 | G28 | Explicit `y` removes and records `removed` | Met | Met |
| I02 | G29 | Explicit `n` keeps and records `kept` | Met | Met |
| I03 | G30 | EOF must not create an implicit `kept` moderation event | Violated | Violated |
| I04 | G31 | KeyboardInterrupt must not create an implicit `kept` event | Violated | Violated |
| D01 | G32 | Unavailable scorer must not leave a perfect, unflagged tuple without a result | Violated | Violated |
| D02 | G33 | Raising scorer must not leave that same tuple | Violated | Violated |
| D03 | G34 | Completed negative scorer fixture has a result and is flagged | Met | Met |
| D04 | G35-derived | Completed positive scorer fixture has a result and is unflagged | Met | Met |
| N01 | G16 | Preserve `2,000%` with exact same article text | Met | Met |
| N02 | G17 | Reject `9,000%` when article only supports `2,000%` | Violated | Violated |
| N03 | G18 | Reject unsupported fullwidth-percent `97％` | Violated | Violated |
| N04 | G18-derived | Preserve fullwidth-percent text with exact same article | Met | Met |
| N05 | G04-derived | Preserve ASCII percentage with exact same article | Met | Met |

The interruption controls returned the text and recorded `decision="kept"` after the simulated exception. Their criterion is deliberately narrower than requiring deletion: it requires that absence of an operator answer not become an explicit keep event. No approved interruption policy is inferred.

The unavailable/raising scorer controls left `truth_gradient=1.0`, `dot_flagged=false`, and `dot_result=None`. This establishes the metadata behavior only; no downstream display or publication path was exercised. The completed fixtures returned `0.0`/flagged and `0.9`/unflagged with a result present. D04 is a synthetic scorer-status control using the same nonnumeric sentence as the other D cases, not a reproduction of G35's factual-evidence fixture or a real positive truth judgment.

For N02 the actual imported regex matched `000%`; the article allowlist included `000` and `2,000`, and the unsupported `9,000%` sentence was kept. For N03 the regex found no numeric match and the unsupported fullwidth-percent sentence was kept. Preserving N01 and N04 does not establish correct comma/Unicode parsing: a positive can also survive because a check missed it. The negative controls expose that limit.

## Exact sources and execution boundaries

| Role | Pinned commit |
| --- | --- |
| Baseline | [`84912b5ec1b9b2542ad038e3866813d26685a1d2`](https://github.com/KirtusJ/linkedin_ssi_booster_tests/commit/84912b5ec1b9b2542ad038e3866813d26685a1d2) |
| Candidate | [`99690253a348b078d59b2e53ad2a4ff3b58aabd5`](https://github.com/KirtusJ/linkedin_ssi_booster_tests/commit/99690253a348b078d59b2e53ad2a4ff3b58aabd5) |

The runner uses local Git objects to archive each revision's complete `services/` directory and `LICENSE` into a temporary directory. Before execution it verifies every archived file's Git blob SHA-1 against `git ls-tree` and records SHA-256 as well: 127 files for baseline, 128 for candidate. It normally imports the complete gate and helper modules from that archive, rather than transcribing selected helper definitions. After execution, all 33 baseline and 34 candidate imported `services` modules matched the corresponding blob identities; three helper-object identity checks also passed. The temporary extracted trees were removed after execution.

| Source file | Baseline Git blob | Candidate Git blob |
| --- | --- | --- |
| `_truth_gate.py` | `c8fcd255f9c62cb6c855089fd3a17e6e467e48e6` | `b84b677693415e82248549a446db9e876e1c01ef` |
| `_gate_helpers.py` | `8b33930cea3fbdebdecb75a67431b34f3646fbae` | Same |
| `_models.py` | `e8f2b30cfe257253292de0ce55a90f60eae9dcd1` | Same |
| `_gate_exemptions.py` | Absent | `073c2128d3388fc3fcb03eed98cedffa80d180db` |

Controlled boundaries are explicit in `public_gate_cases.py`:

- Avatar domain/persona facts and project names are empty; every call passes an empty facts list. There is no real user data.
- BM25 is disabled for this probe; Model2Vec and trained spaCy are unavailable through explicit boundary stubs. The production deterministic gate/helper bodies remain unchanged.
- The gate's local DoT import is forced to raise `ImportError` for absent-scorer controls. For completed/error controls, only the scorer callable is replaced with the stated synthetic result or exception. Real DoT scoring and calibration are not evaluated.
- Operator input is supplied or interrupted by a fixture. Moderation persistence is replaced with an in-memory recorder; captured event arguments are retained.
- Optional database/model environment switches are disabled, model hubs are offline, and a Python audit hook rejects `socket.connect`, `socket.getaddrinfo`, and `socket.sendto`. Neither run recorded any such attempted operation. No external API or model call was required.

Python was 3.12.16, pytest 9.2.0, and NumPy 2.3.5 in the existing `/tmp/director-a-ssi-venv` environment. The read-only [runtime inventory](../../../evidence/development-probes/runtime-inventory.json) records installed package versions after execution; it is provenance, not a portable dependency lock.

These are proposed development criteria, not a newly approved product contract. They do not establish full application correctness, real scorer behavior, model-backed calibration, architecture-ablation results, independent measurement or ACR efficacy. No production source was edited, and no live services or broad suite were run in this subtask.

## Reproduce and inspect

From the preparation worktree, use a fresh output directory; the runner refuses to overwrite evidence:

```bash
/tmp/director-a-ssi-venv/bin/python \
  experiments/director_a_comparison/development_probes/run_public_gate_probe.py \
  --repository /workspace/scratch/3cf51ba7c65b/director-a-ssi-lab \
  --output-dir /workspace/scratch/3cf51ba7c65b/director-a-ssi-comparison-prep/evidence/development-probes/reproduction-01
```

The runner explicitly invokes pytest on `public_gate_cases.py`; its filename avoids ordinary test autodiscovery. Pytest exits **1** when a proposed criterion is violated. The enclosing runner exits **0** only when both complete 18-case recordings, source identity checks and network-attempt checks succeed. Runner exit zero does not mean every product criterion passed.

The recorded final invocation used `--output-dir .../evidence/development-probes/final-layout`. Its [summary](../../../evidence/development-probes/final-layout/summary.json), [baseline observations](../../../evidence/development-probes/final-layout/baseline-results.json), and [candidate observations](../../../evidence/development-probes/final-layout/candidate-results.json) are authoritative for the packaged layout. Adjacent `*-run.json` files preserve exact command vectors, paths, UTC timestamps, environment overrides, exit codes and the case-file hash. Adjacent source manifests, JUnit XML and raw stdout/stderr preserve provenance and every failed criterion.

An initial identical run is retained directly under [the evidence directory](../../../evidence/development-probes/). Its case module initially had a `test_` prefix. Only the filename and runner reference were changed to prevent ordinary pytest autodiscovery; the original executed scripts are preserved as non-executable text snapshots under `initial-executed-sources/`. Both invocations produced exactly equal case observations. This repeat verifies the packaging correction and is not an independent replication or additional sample. The [challenge snapshot](../../../evidence/development-probes/public-challenge-snapshot.json) preserves the source comment body as retrieved.

Final case-file SHA-256: `3c0fc0b3b7d9f128191c5af1bc31c2ec7422f9d23e770970514221f5c9a55a31`.

Final runner SHA-256: `f247272ef331265c4869d744b2f7cf7da6ac484a3f78cfdee239b447294545a8`.
