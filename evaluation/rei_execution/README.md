# Rei execution assurance — initial baseline

A standalone, standard-library Python evaluation of the pinned SSI Booster execution client and companion bridge. Original implementation: Shawn Jackson Dyck. Test contribution prepared by Scarlett Research with AI assistance. The repository's MIT licence applies, including to the source excerpts. No Scarlett or ACR materials, dependencies, credentials, model calls or live musical output are required.

## Reproduce

From the root of the evaluation branch:

    python evaluation/rei_execution/run.py > baseline-results.json
    python evaluation/rei_execution/run.py --require-contract

The default mode verifies the complete application source blobs against their Git IDs, then matches the extracted, normalized snippets and their SHA-256 hashes. Use `--snapshot-only` for a portable excerpt-only replay; that mode does not verify complete source files. Use Python 3.10+; observed run used 3.13.5. Exact source ranges, blob IDs, and normalized SHA-256 digests are in run.py. Sources are pinned to c8bcac3671e02625de67f7221b59724940605ae7. The three inspected implementation blobs match upstream 84912b5ec1b9b2542ad038e3866813d26685a1d2.

Run this only against trusted, inspected source: the runner compiles the three hash-bound excerpts. It supplies synthetic modules, socket responses, and MCP callbacks; it does not import the application or connect to any service. It is not a security sandbox. The extracted client, bridge handler and result dataclass are exercised; the full package, actual Strudel runtime and audio output are not.

## Acceptance and scope

The two separate columns in each case are the expected existing behaviour and a proposed stricter contract. A baseline reproduction exit 0 is not a finding of contract compliance. Exit 1 indicates a reproduction or input-verification failure; exit 2 (with --require-contract) means baseline reproduced but contract violated. This runner is for the frozen baseline, not for accepting future patched versions.

Proposed criteria for maintainer discussion:
- A positive execution report must depend on an attributable positive execution acknowledgment, or an explicitly selected successful direct stdio call before possible prior dispatch.
- A timeout, absent, unrelated, malformed or stale acknowledgment must not be treated as confirmed execution. Unknown is not necessarily failure or absence of execution.
- After possible dispatch, do not automatically retry through another transport without a verified idempotency/reconciliation contract. A pre-dispatch connection failure is different.
- Report substitute-pattern execution separately; the legacy fallback message is accepted here. A true Boolean is not proof of audio output.

These are proposed requirements, not an assertion that the project currently promises all of them. The stale acknowledgment scenario stipulates an old reply with identical metadata; it tests absence of attempt identity, not a demonstrated stale delivery by a deployed WebSocket server. The malformed/disconnected-after-processing fixtures model two MCP dispatches; they do not prove duplicated audible output.

## Evidence and next decision

See RESULTS.md for the actual local excerpt-only run. All cases are disclosed development controls, not unseen evaluation. No frequency, live reliability, or causal benefit from ACR can be inferred. Neither main nor upstream is changed by this contribution.

Next: agree on the acceptance semantics with the maintainer; then compare a minimal deterministic repair against the unchanged baseline, including normal transport fallback, unknown outcomes, attributable attempt identifiers and fallback substitution. Preserve these cases; create a separately reserved set for candidate testing. No implementation correction or merge is proposed in this baseline-only change.
