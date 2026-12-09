# Director A — offline SSI and workflow experiments

**Disposition:** two reproduced SSI defects have bounded repairs on this experiment branch. A related repository probe found a non-finite lease-duration defect in a workflow catalog. The original observations, failing controls, repairs, remaining failures, and PCP-OS hosted receipts are preserved here.

Session date: **2026-12-08, America/Vancouver**. Machine observations retain UTC timestamps. The work followed the user's open-ended request to experiment with the SSI test fork and Shawn's other repositories. It was ordinary authorized exploration, not a newly commissioned formal ACR review.

## Source and execution scope

The SSI baseline is [KirtusJ/linkedin_ssi_booster_tests at `84912b5ec1b9b2542ad038e3866813d26685a1d2`](https://github.com/KirtusJ/linkedin_ssi_booster_tests/tree/84912b5ec1b9b2542ad038e3866813d26685a1d2), tree `5878d4638f46721f63ff2e67fb9c3e8107e3ced7`. Its upstream parent is `samjd-zz/linkedin_ssi_booster`. Shawn Jackson-Dyck's [pinned public profile](https://github.com/samjd-zz/samjd-zz/blob/4c02614d7478619f82cfe7d0ab5d3c63fb5a73cb/README.md) identifies the account and links the relevant projects.

Python probes ran on the Linux host, with synthetic inputs, disposable local state, and Python 3.12.16. Model2Vec was disabled; spaCy was installed without trained models, so actual-library retrieval used the application's lexical fallback. The probes called real gate, scoring, retrieval, and SQLite catalog functions. Mocked regression cases are identified separately in the tests. SSI probes and the supervisor's scoped test run rejected outbound socket/DNS/datagram operations through a Python audit hook; they recorded zero attempted events. A computed policy route is a pure function result, not a publication receipt.

## 1. URLs and social CTAs bypassed factual checks

The baseline kept an entire sentence immediately if it contained any HTTP(S) URL or matched social CTA wording. Those exits preceded numeric, year, dollar, organization, project, and relevance checks. This contradicted the documented [complementary strict checks](../../docs/architecture.md).

The probe declared four unsupported synthetic claims with empty article text and an empty synthetic persona: a percentage, a year, a dollar amount, and a named company. Each was tested alone, with an attached URL, with an attached CTA, and with separately punctuated reference/CTA sentences. Seven benign controls covered references, URL path numbers, hashtags, ordinary prose, and social language.

| Observation | Baseline | Repaired |
| --- | --- | --- |
| Unsupported claim alone | Removed, all 4 | Removed, all 4 |
| Same claim with attached URL | Kept, all 4 | Removed, all 4 |
| Same claim with attached CTA | Kept, all 4 | Removed, all 4 |
| Claim followed by separate reference/CTA | Claim removed, trailer retained, all 8 | Same behavior, all 8 |
| Benign controls | Kept, all 7 | Kept, all 7 |
| Declared invariants met | **19/27** | **27/27** |

The eight baseline bypasses also yielded a **high** confidence label and a `post` result from both strict and balanced policy functions despite zero grounding facts. The separate DoT result was flagged. This demonstrates a mismatch between the gate's exemption, removal-based confidence inputs, and the independent DoT flag; it does not establish that any post was scheduled or published.

The repair evaluates URL-free surrounding prose while preserving the original sentence in output and removal metadata. CTA wording keeps its existing exemption from soft relevance checks but reaches strict claim checks. DM entity exceptions remain; the presence of a CTA no longer exempts every other organization in the sentence. Existing helper functions were moved to `_gate_exemptions.py`, keeping `_truth_gate.py` below the repository's 500-line limit.

Evidence: [baseline](evidence/ssi-gate-baseline.json), [repaired](evidence/ssi-gate-repaired.json), [probe](ssi_gate_probe.py), and [29 regression cases](../../tests/test_truth_gate_exemptions.py).

## 2. Negative BM25 scores reversed retrieval order

With real `rank_bm25` 0.2.2, query `orchid` and corpus `["orchid", "orchid orchid"]` produced raw scores `[-0.47336409189238254, -0.5191735201400324]`. Dividing by their negative maximum produced `[1.0, 1.096774193548387]`: the ordering reversed and a normalized value exceeded one. A second all-negative corpus reproduced the reversal; a mixed-sign corpus produced a negative normalized contribution.

The repair subtracts the negative minimum, if any, before dividing by the resulting maximum. Nonnegative vectors retain their previous normalization. A flat negative vector becomes zeros. The example now produces `[1.0, 0.0]`, preserving the raw ordering.

The actual-library matrix improved from **3/6** to **6/6** declared invariants. Twelve focused regressions plus the existing knowledge-graph tests passed **52/52**. This proves the measured ordering/range behavior, not semantic relevance or calibrated truth probabilities. The first baseline reporter conflated equal-text candidate identities; that attempt is retained and explicitly superseded by the canonical identity-aware report.

Evidence: [canonical baseline](evidence/hybrid-baseline.json), [repaired](evidence/hybrid-repaired.json), [full experiment summary](evidence/hybrid-summary.md), [probe](hybrid_probe.py), and [12 regression cases](../../tests/test_hybrid_score_normalization.py).

## 3. Related repository: non-finite catalog leases

The survey considered UIRA, BM25, `rl-enviroments`, and `localmcplib`. The executable comparison used [samjd-zz/localmcplib at `64ce7d023c01f823136b7c90ee19faf38239f634`](https://github.com/samjd-zz/localmcplib/tree/64ce7d023c01f823136b7c90ee19faf38239f634), a fork of Salesforce's `localmcplib`; fork ownership is not an authorship claim.

Direct catalog calls accepted `NaN` and positive infinity as lease durations. SQLite stored NaN expiry as NULL, and ordinary competing-worker takeover remained unavailable even at simulated time `1e12`. Renewing a valid lease with NaN reproduced the state. Finite ten-second leases expired normally, while zero, negative one, and negative infinity were rejected. The same owner can recover by renewing with a finite duration or releasing the lease.

Twenty simultaneous budget requests across two database connections with a budget of three accepted exactly three; the count persisted after reopening. A cancellation flag remained an application enforcement boundary: recording it did not itself prevent another budget claim. The probe makes no remote exploitability claim and changes no upstream source.

Evidence and reproduction: [related-repository report](related_repos/localmcplib/README.md), [complete observations](related_repos/localmcplib/catalog-probe.stdout.json), and [source-digest-bound probe](related_repos/localmcplib/catalog_probe.py).

## Validation and remaining failures

The supervisor ran eight relevant test files with outbound sockets blocked: **231 passed, 7 failed, 0 skipped**, 238 total. **All 41 newly added cases passed.** The seven failures occur in existing `test_truth_gate_dot.py` cases and were reproduced on an explicit unmodified archive of the pinned baseline: **50 passed, 7 failed**. Repaired gate plus the 29 new cases yielded **79 passed and the same seven failures**. The outputs identify every failure; this branch does not claim a green full suite.

See [scoped stdout](evidence/scoped-regressions/stdout.txt), [JUnit results](evidence/scoped-regressions/junit.xml), [run metadata](evidence/scoped-regressions/run.json), [unmodified comparison](evidence/truth-gate-existing-baseline.txt), and [repaired comparison](evidence/truth-gate-existing-repaired.txt). Changed Python files also passed compilation. The parent read all delegated results after completion and verified **17 inventory files, 19 retrieval files, and six catalog files** against their manifests: [readback](evidence/parent-readback.json).

These experiments cover specific deterministic branches. They do not evaluate generated-post quality, SSI gains, full model-backed semantic behavior, the entire application, or every gate exemption. Confidence scoring itself remains a heuristic. The unrelated First Proof work stayed closed.

## PCP-OS evidence recording

The installed **Linux-hosted** PCP-OS executable reports version **1.0.17** from package directory 1.0.18. Its observed SHA-256 is `dd68d895f11fa419f5508377106d18a2beeda0676c6441c017d987b5b8aaf93a`. Native inspection verified all **57/57** files listed by the installed method manifest and discovered Core plus six specialist definitions. Discovery and session availability do not assert that every specialist was applied.

A new isolated ordinary-work register recorded the gate baseline and catalog evidence manifest through actual `acr_artifact` calls. The host read the files itself; the initial readback reported seven events, intact chaining, zero replay problems, and ACR `NOT_IN_USE`. The participant is recorded as automated, with configured lineage; actor labels do not authenticate a person. These records are evidence binding on the Linux host, not execution inside the separate native kernel or an external factual certification.

The first final-recording attempt exposed a recorder defect: two different manifests shared the label `artifact-manifest`. PCP-OS refused the second binding, returning `REFUSE (exit code 3)` inside an `isError: false` envelope while the server process exited zero. Independent register readback caught the missing digest. The [original refusal](evidence/pcpos-session/final-attempt1/responses.jsonl) and [unrecorded manifest snapshot](evidence/artifact-manifest-attempt1.json) are preserved. The client now derives labels from the full relative path, rejects textual refusals, and requires the artifact receipt to confirm the expected digest and size. Replaying the recorded refusal checks that the revised client rejects it; a new accepted receipt records the final manifest.

The final [artifact manifest](artifact-manifest.json), [appended hosted receipt](evidence/pcpos-session/final/responses.jsonl), [register](evidence/pcpos-session/register.jsonl), and [independent post-exit verification](evidence/pcpos-session/post-exit.json) are retained. The register and final receipt are excluded from the artifact manifest to avoid a self-referential hash. See [inventory](evidence/pcpos-inventory/README.md), [initial replies](evidence/pcpos-session/initial/responses.jsonl), and [recording client](pcpos_record.py).

## Reproduction

Use a Python 3.12 virtual environment with [requirements-lab.txt](requirements-lab.txt), from the repository root. The exact observed direct dependency versions are pinned; installing them does not install model weights. Write new outputs outside the captured evidence directory:

```bash
python -m experiments.director_a.ssi_gate_probe --output /tmp/ssi-gate-rerun.json
python -m experiments.director_a.run_scoped_tests --output /tmp/ssi-regressions-rerun
```

The second command exits 1 with the recorded baseline failures. The hybrid and catalog reports contain their exact invocation and source pins. PCP-OS recording requires the inspected executable and its installed method directory; the recording client checks the binary digest before use. Supplied snapshots can be checked with `pcpos verify <register>` and `pcpos status <register>` without adopting ACR.
