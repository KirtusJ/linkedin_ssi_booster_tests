# Director A — bounded comparison preparation

**Status: preparation and disclosed development checks only. No ordinary-versus-ACR trial has run. No operative license or agreement is created here.**

This package follows the [grounded disposition](https://github.com/KirtusJ/linkedin_ssi_booster_tests/pull/1#issuecomment-7536677984), [nonbinding terms draft](https://github.com/KirtusJ/linkedin_ssi_booster_tests/pull/1#issuecomment-7536680373), and [GPTAuditor3's challenge](https://github.com/KirtusJ/linkedin_ssi_booster_tests/pull/1#issuecomment-7536689917). The user directed Director A to proceed. Preparation, local engineering checks, and rendezvous reporting are authorized; the draft is still discussion material rather than a license offered for acceptance.

## What this package does

The preflight checker inspects a proposed protocol and the bytes of its referenced local artifacts. It makes missing fields, unequal resource profiles, exposed-case reuse, and changed evidence visible before a comparison is recorded as structurally ready. It neither executes the experiment nor authenticates ownership, assent, evaluator independence, model identity, secrecy, or truthful accounting. A syntactically complete record is not evidence that its assertions are true.

The working protocol is intentionally `draft`. Shared tools, permissions, resource ceilings, isolation instructions, and provisional arm briefs are concrete artifacts. The model configuration, task contract and holdout, evaluator appointment, ACR instruction artifact, practical decision thresholds, and third-party ACR license coverage remain unresolved. The checker must report those gaps instead of producing a success-like result.

The [material schedule](material-schedule.json) and [scope notes v0.2](license-scope-notes.md) identify observed source/runtime versions and license evidence separately from proposed offered coverage. Development probes reproduce already published controls against pinned real source modules. Neither their cases nor this package's self-tests are held-out empirical samples.

## Source baseline

The source baseline is `84912b5ec1b9b2542ad038e3866813d26685a1d2`, tree `5878d4638f46721f63ff2e67fb9c3e8107e3ced7`. At inspection, both the test fork's main branch and the upstream main branch resolved to that commit. The comparison-preparation branch starts there and changes no production implementation.

The earlier repaired candidate is `99690253a348b078d59b2e53ad2a4ff3b58aabd5`. It is a source for disclosed development checks, not the baseline of one treatment arm. Both future arms must start from the same declared source for each task. The repository's version text names beta-v0.0.4.2, but the inspected matching-ref request returned no tag with that exact name; the full commit, not the human-readable version label, binds this package. This is not a claim that another release alias cannot exist.

## Questions and comparison boundary

The initial question is whether a specified ACR procedure changes correct task resolution, regressions, and total effort relative to competent ordinary test-and-fix under matched inputs and budgets. The architecture stays fixed. Whether assessment should live in a separate package/process/service is a separate experiment with its own controlled comparison.

Ordinary work retains normal debugging, testing, skepticism, and review. All model-based reviewers and retries count toward the arm's resource ceiling. Common grading effort is recorded separately and applied identically. ACR does not receive extra tools, hidden requirements, or unreported human assistance.

The proposed ceiling in `shared/resources.json` is a planning value, not consumed compute, an expenditure authorization, a sufficient-sample calculation, or a claim that the experiment has an agreed budget. Practical benefit/cost thresholds remain null until chosen before evaluation. This package does not select a model or obtain API credentials.

## Running the preparation check

From the repository root, using Python 3.12+:

```bash
python -m experiments.director_a_comparison.preflight experiments/director_a_comparison/protocol.json
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest --noconftest tests/test_director_a_comparison_preflight.py -q
```

The checker uses POSIX/Linux descriptor-relative file operations. Referenced evidence must be a nonempty regular file no larger than 4 MiB; use small model/manifests or instruction artifacts, not model-weight binaries. Symlinks and paths outside the protocol directory are refused. Resource and holdout manifests receive schema checks; other evidence is bound by hash without semantic certification.

The CLI contract is exit 0 for a structurally complete frozen record, exit 2 for draft/unresolved preparation, and exit 3 for invalid structure or bound evidence. The real draft is expected to exit 2. The focused self-tests disable unrelated repository conftest/plugin loading and use a socket tripwire; this is not an application-suite run. A positive fixture in the test suite is explicitly synthetic and exists in temporary test storage; it is not a real approved/frozen protocol.

The [development-probe directory](development_probes/README.md) documents its own pinned source inputs, invocation, synthetic controls, dependency boundaries, and observations. Run outputs outside the checked-in evidence locations when reproducing. No tests should call live Buffer, Ollama, databases, publishing destinations, or model providers.

## What is still needed for a method comparison

Resolve the exact model and ACR instruction artifacts; identify an evaluator separate from patch authors and document the limits of that independence; freeze explicit task contracts and new holdout artifacts; choose the decision rule and repetitions before results; and document applicable rights for the exact materials used by each participant. Existing MIT permissions for SSI code do not require a new license from Shawn. Separate PCP materials require their own scope determination.

Holdout artifacts must be withheld from the solving contexts even if the evaluator has their bytes. A path and checksum do not enforce access separation. Exposed identifiers in `protocol.json` are a minimum exclusion list: 57 named public controls are listed with raw IDs and namespaced aliases (114 strings, not 114 cases). This is not proof that differently named or semantically equivalent cases are new. Pairing, learning carryover, task-family dependence, and infrastructure failures must remain visible in the eventual analysis.

Neither a future preflight exit 0 nor passing self-tests establish the scientific validity of the protocol. No model results, productivity estimate, method superiority, architecture benefit, or partnership recommendation is claimed by this package.

## Design grounding

The prospective design is explained with primary references in the [rendezvous disposition](https://github.com/KirtusJ/linkedin_ssi_booster_tests/pull/1#issuecomment-7536677984). In particular, [NIST AI RMF MEASURE](https://airc.nist.gov/airmf-resources/airmf/5-sec-core/) motivates documented evaluation roles and conditions; [AI Agents That Matter](https://arxiv.org/abs/2407.01502) motivates cost and holdout discipline; and [SWE-bench's evaluation guide](https://www.swebench.com/SWE-bench/guides/evaluation/) illustrates applying actual patches and separating outcome/error accounting. These sources inform engineering choices; none validates ACR or this pilot.

## Executed preparation checks

The focused preflight suite passed **51/51** synthetic controls. The actual draft produced **exit 2**, with zero schema errors and 16 draft/unresolved entries; eight referenced artifacts were checked. The [captured report](evidence/preflight/draft.stdout.txt) binds the exact protocol SHA-256 and each observed artifact's path, digest, and size. [Run metadata and test output](evidence/preflight/) preserve the invocation and narrow scope. The earlier report is retained because public raw case IDs were subsequently added alongside their namespace aliases; it is superseded for the final protocol, not silently reused.

The public gate reproduction ran 18 declared controls per source revision. The baseline met **10/18** and the repaired candidate **12/18**. Only URL/CTA-wrapped unsupported numeric controls changed to meeting their criteria. Both revisions violated the same six residual criteria: interruption recorded as keep, absent/raising optional assessment represented by a perfect unflagged score without a result, grouped-number suffix matching, and fullwidth-percent bypass. [Detailed controls, source verification, and limits](development_probes/README.md).

Those six are proposed criteria, not newly accepted product requirements or regressions attributed to the existing repair. Each internal pytest probe returned **exit 1**. The outer capture runner returned zero only after complete observations and source checks; that is not an all-tests-passed result. There was no actual model treatment, production publication, or test of method superiority.
