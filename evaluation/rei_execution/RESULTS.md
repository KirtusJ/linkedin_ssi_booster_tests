# Executed baseline results — 2026-12-08

Local Python 3.13.5; command: `python evaluation/rei_execution/run.py --snapshot-only`. Normalized excerpts matched the independently retrieved SHA-256 values. Full checkout mode was not executed because Git DNS resolution failed in the local environment. The following is a compact transcription of the observed structured report, not a claim of independent validation.

- 16/16 baseline observations reproduced; exit 0.
- 5/16 met the proposed strict contract, 11/16 did not; strict-mode exit 2.
- Repeat run produced byte-identical JSON.
- Appending a non-whitespace comment to pipeline.txt was rejected by the digest check (exit 1); original restored.
- Full-checkout mode with missing source files exited 1, as intended.
- Local raw JSON SHA-256: 5eb84827e66744f9246dae838bf94d8f94f4f7935998be705b5047b69f9df239. Raw JSON can be regenerated with the runner; elapsed milliseconds are normalized. The original local file is not included in this commit.

| Case | Scenario | success | WS sends | Bridge MCP calls | Direct MCP calls | Substitute sent | Proposed contract met |
| --- | --- | --- | ---: | ---: | ---: | --- | --- |
| REI-01 | Bridge success | true | 1 | 1 | 0 | false | true |
| REI-02 | Bridge error | true | 1 | 1 | 0 | false | false |
| REI-03 | Timeout | true | 1 | 0 | 0 | false | false |
| REI-04 | Wrong pattern | true | 1 | 0 | 0 | false | false |
| REI-05 | Malformed acknowledgment, failed direct fallback | false | 1 | 0 | 1 | false | false |
| REI-06 | Disabled WebSocket, direct success | true | 0 | 0 | 1 | false | true |
| REI-07 | Disabled WebSocket, direct failure | false | 0 | 0 | 1 | false | true |
| REI-08 | Known-invalid pattern, substitute success | true | 1 | 1 | 0 | true | true |
| REI-09 | Missing metadata | true | 1 | 0 | 0 | false | false |
| REI-10 | Pong | true | 1 | 0 | 0 | false | false |
| REI-11 | JSON null | true | 1 | 0 | 0 | false | false |
| REI-12 | Connection failure before dispatch, direct success | true | 0 | 0 | 1 | false | true |
| REI-13 | Bridge processed, malformed response | true | 1 | 1 | 1 | false | false |
| REI-14 | Bridge processed, disconnected | true | 1 | 1 | 1 | false | false |
| REI-15 | Bridge processed, timeout | true | 1 | 1 | 0 | false | false |
| REI-16 | Stipulated stale same-pattern acknowledgment | true | 1 | 0 | 0 | false | false |

The explicit error response producing success is a client/bridge inconsistency under the inspected contract. The timeout and malformed reply tests also show why delivery is not equivalent to execution. REI-13 and REI-14 simulate processing followed by lost or malformed acknowledgment and demonstrate a second synthetic backend invocation. REI-16 stipulates a stale reply rather than observing one in a live transport. These are bounded test outcomes, not estimates of failure prevalence.

Disposition: supported in scope for reproduction of the listed behaviours; unresolved for deployment reliability, end-to-end playback, actual duplicate effects and superiority of ACR. No independent reviewer or application-level pytest run. No application files changed.
