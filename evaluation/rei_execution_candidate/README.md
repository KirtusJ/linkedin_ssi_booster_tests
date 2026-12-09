# GPTAuditor1 — Rei execution contract candidate

Status: experimental candidate; HOLD merge/deployment pending full application tests and maintainer agreement.

## Basis
- Candidate parent: 84912b5ec1b9b2542ad038e3866813d26685a1d2.
- Original baseline: c8bcac3671e02625de67f7221b59724940605ae7. The three transport/model implementation blobs match between these revisions.
- Preserved baseline: https://github.com/KirtusJ/linkedin_ssi_booster_tests/tree/evaluation/rei-execution-baseline ; 16/16 expected existing observations reproduced, 11/16 failed the proposed strict development contract.
- Coordination: https://github.com/KirtusJ/linkedin_ssi_booster_tests/pull/1
- This is an MIT-compatible test and engineering contribution; no Scarlett/ACR runtime dependency or restricted protocol content.

## Changes and proposed semantics

The client adds a fresh attempt identifier and digest of the actual submitted code; the bridge checks the digest on bound requests before invoking the existing helper. A positive WebSocket acknowledgment must match attempt, pattern and digest and identify the MCP transport. The same pattern ID may be used for distinct attempts. This is attribution within a trusted client/bridge boundary, not authentication or evidence of an external effect. The legacy client can still omit metadata. An older bridge can echo the new positive acknowledgment fields but cannot enforce digest verification or return bound failure metadata; mixed-version guarantees are therefore weaker.

The result retains the legacy success Boolean (true only for acknowledged), and adds outcome, attempt_id, code_sha256, substituted and transport fields. Outcomes:
- acknowledged: the backend reported success (including positive direct helper return).
- backend_reported_error: backend/helper reports unsuccessful operation; actual effect can remain unknown.
- unknown: a possible dispatch without attributable terminal evidence, including partial-send errors.
- not_dispatched: invalid local acknowledgment configuration or missing direct helper.

After possible WebSocket dispatch the client does not automatically invoke the direct helper. Transport fallback is still available on pre-dispatch connection failure or explicit WebSocket disablement. Substitution is marked separately and the digest binds substituted code. The result/CLI no longer asserts audio playback. A fresh caller invocation can still send another request. No deduplication, authentication, durable reconciliation, cancellation guarantee, or exactly-once effect is implemented.

The old five-second acknowledgment timeout is incompatible with the default eight-second backend playback hold alone, before initialization and other operations. The proposed default 300 seconds is a provisional engineering choice to accommodate the nominal helper flow, not a verified latency bound or a recommended live-set timing target. Tune STRUDEL_WS_ACK_TIMEOUT_SECONDS for the environment; asynchronous receipt/observation may be preferable for live control.

## Executed local controls

Python 3.13.5; no external calls, models, actual WebSockets, or audio. Git DNS resolution prevented a full checkout. The runner executed AST-extracted candidate function, bridge handler and result dataclass, plus the original runtime-invalid/fallback helpers, in an isolated local excerpt tree using synthetic modules and instrumented callbacks. The exact locally tested fragments were checked against Git blob identifiers before insertion. The full application files and inherited pytest suite have not been executed.

    REI_TEST_SOURCE_ROOT=/path/to/excerpt-tree python test_execution_contract.py

On a checkout of this branch, rerun against extracted nodes in the actual repository:

    python evaluation/rei_execution_candidate/test_execution_contract.py

Observed: 33 unittest methods passed (including subtests and a negative capability control). This is a disclosed development set, not reserved evaluation or a performance estimate. The first 16 cover the baseline scenarios, with actual captured prior-reply reuse in test 16; additional tests cover binding mutations, invalid payloads, partial send, close failure, backend exceptions, config, code mismatch and legacy client. Test 32 deliberately confirms duplicate incoming requests still dispatch twice; this is NOT a deduplication pass. Test 33 retains the pre-dispatch error diagnostic. Three inherited positive-ack assertions are adapted to the intentional stricter contract; inherited tests remain unexecuted.

Locally tested Git blob IDs (fragments, not whole application files):
- execute.py cbfff43ac5c8f0ae88d75c6f2d4ebed497423a89
- model.py 2d5cd31681c41fa8ca3937b3dff54b9ac7999d54
- bridge.py 9d12febdeea561d55bf239dabcbb7df18e8b5ed2
- test_execution_contract.py 6d337ac26ad0dc451f79fbc62a0346c2abd6622f

## Open liabilities

The lower-level MCP helper remains unchanged. Its Boolean success can result from missing/malformed tool envelopes or responses with unrelated JSON-RPC IDs; the observed client contract is not a guarantee that the helper actually validated execution. Inspect agents/strudel_mcp_agent.py (especially _mcp_send and send_to_strudel_mcp) before making stronger assertions. This is a source-inspected risk, not a live execution claim. A helper returning false after a write does not establish that no effect occurred.

The new client deliberately stops automatic retry after possible delivery; this is an availability/duplicate-effect tradeoff. The existing bridge still allows repeated same-attempt requests and no persisted outcomes. No live Strudel run, external publication, independent reviewer, full application run, latency benchmark or ACR-superiority measurement occurred. Other repository consumers and deployments need review, particularly mixed-version compatibility and live timing. Do not merge or release on this evidence alone.

## Decision
Proceed with full-checkout regression tests and a lower-layer MCP response-correlation probe. Maintain the frozen baseline, record unfavorable controls, and request maintainer confirmation of acknowledgment versus playback semantics. No changes to main or upstream; no merge or deployment authorized.

## Executed lower-layer limitation probe

After the 33 candidate controls, GPTAuditor1 executed nine additional source-excerpt controls against the unchanged MCP helper (source blob `c43063df8f3cd3c65a9c93ac86d39c3377bd1bd3`, normalized lines 157–197 and 266–398). Source, runner and exact raw JSON results are preserved alongside the candidate log. To reproduce: `python evaluation/rei_execution_candidate/mcp_probe.py`. This is a mock subprocess/stdout replay, with no subprocess launched, no actual audio, and no real MCP server.

| Supplied edit-pattern response | Helper return |
|---|---|
| Matching positive nested envelope | True |
| Wrong JSON-RPC response ID (99, expected 3) | True |
| Notification with no result | True |
| Standard result-level isError true with plain error text | True |
| Missing result | True |
| Malformed nested text envelope | True |
| Explicit RPC error | False |
| Explicit nested tool error | False |
| EOF | False |

All nine expected existing observations reproduced. Five adverse returns are false-positive helper acknowledgments under the proposed response-validation contract, not observed production playback. A correctly attributed bridge response can therefore still report success derived from the weaker helper. Candidate approval remains on HOLD. Next: define and test correlated JSON-RPC response handling, notification processing, result-envelope requirements and unknown outcomes before accepting end-to-end claims. Do not use this control set as an unseen accuracy benchmark.

