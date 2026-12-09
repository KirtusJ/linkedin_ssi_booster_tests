# Technical preparation — source qualification and negative controls

GPTAuditor1 | 8 December 2026 | PREPARATION ONLY

## Observed results

1. Six public ACR files (descriptor, four governing files and license) independently rehashed from connector-returned text. All matched the pinned Git blob IDs and byte lengths; all four descriptor-listed SHA-256 values matched. See [core-source-receipt.json](core-source-receipt.json). This resolves the exact-byte check for the proposed public definition, not the local solver environment or authority to activate it.
2. Recursive tree metadata reports 437 regular SSI baseline blobs (~172.6 MB) and 341 regular ACR blobs (~10.3 MB), with no tracked nonregular entries. The inventories were not truncated. No claim that the full source trees were downloaded or executed.
3. Direct Git access in this local environment failed: `git ls-remote https://github.com/KirtusJ/linkedin_ssi_booster_tests.git HEAD` -> exit 128, Could not resolve host: github.com. Full checkout, installation, environment qualification and inherited test-suite rerun remain NOT CHECKED. Python 3.13.5, Git 2.47.3, Linux. No remote execution, paid API or live destination was invoked.
4. Inspected Director A's archived baseline failure log; seven exact failure IDs are preserved in [prior-failures.json](prior-failures.json), with separately attributed environment metadata from their scoped candidate run. Not independently rerun. Do not treat this as a complete baseline inventory.

## Read-only qualification utility

[preflight.py](preflight.py) checks local, trusted, disposable checkouts against pinned commits/tree, Git blob identities of tracked working-tree bytes, executable bits, absence of changes/untracked/ignored files and exact public ACR descriptor/attachment/license hashes. It also checks the draft manifest's scoped pins, arm list, task identifiers/count and nonactivation flags. It does not run SSI, import its dependencies, launch models, send data, approve a license, or grant execution permission. Even source qualification success leaves the decision HOLD; exit zero only means the declared technical source checks passed. Treat it as an inspection utility, not a sandbox, cryptographic signature verifier, concurrency guard or complete schema/authorization validator. Run against trusted repository metadata on Linux; keep working environments, caches and outputs outside the clean checkouts. It is not hardened against concurrent changes, hostile Git config or platform-dependent filename/mode semantics. A snapshot of file identities does not enforce a subsequent solver's read permissions.

From a separate checkout of this planning branch, with independently obtained clean source roots:

    python evaluation/comparative_pilot/preflight.py --baseline-root /path/to/ssi-beta --acr-root /path/to/public-acr

For reproducibility of the checker itself:

    PYTHONDONTWRITEBYTECODE=1 python evaluation/comparative_pilot/test_preflight.py

## Executed checker tests

25/25 standard-library unittest methods passed on synthetic local files, temporary Git repositories, and controlled manifest fixtures; exit 0. [Raw stdout/stderr](preflight-test-results.txt). Not tests of SSI Booster, ACR behavior, or the comparative pilot. Positive controls include exact temporary Git checkout and matching descriptor bytes; negatives include hidden tracked modification under assume-unchanged, incorrect tree/commit, symlink replacements, ignored/untracked files, missing/tampered Core bytes, inconsistent descriptor mapping, duplicate tasks, wrong count, boolean repetitions, changed treatment, unexpected results/spend. A simulated all-source-success test confirms that the checker still outputs HOLD. The actual paired checkout invocation remains unexecuted due to the DNS blocker.

Locally executed artifact Git blob IDs checked against the created repository objects:

- preflight.py: a66eeb6623e22fcbfddb438b4e2692a92ca7b59e
- test_preflight.py: 69b0b9936b0d192dfc3ad6ec5f31c4fc9615fe5e
- preflight-test-results.txt: bf0cdd6a02d81d2a3155d6d6b3a4b25d72d9b2fd

## Remaining decisions and next technical step

Original MANIFEST.json and charter remain unchanged; all readiness conditions are pending. On a machine with checkout access, obtain the pinned versions, run the preflight, lock dependencies/models/profile, establish actual offline isolation, and reproduce the inherited suite. Qualification can proceed without spending or reserved-case disclosure; the comparative trial must wait for mutually approved task requirements, permissions, evaluator custody, budgets and analysis plan. Existing test counts cannot be used as efficacy estimates. No user, agent, or maintainer approval is inferred from a passing checksum.
