# PCP-OS inspector inventory for SSI experiments

This is a fresh read-only inspection of the installed Linux-hosted PCP OS program. It is ordinary authorized work; no ACR review, new register, role grant, or guest boot was performed. The output files are observations collected by the delegated `pcpos_runtime_inventory` agent. They are not a native register receipt. The parent should read them after this worker finishes before adopting their contents.

## Executed observations

- Binary SHA-256: `dd68d895f11fa419f5508377106d18a2beeda0676c6441c017d987b5b8aaf93a`; equal to the installed native-inspection reference.
- `method` exited 0 and reported manifest `3949b2401d0a835cb116c22e44821993cbac59bbd2b281572ebb1b04e8296c18`: 57 listed files, 57 present and equal, zero missing/differing. This is release consistency for listed files, not publisher authentication or exclusion of unlisted files.
- `modules` exited 0 and discovered Core plus six specialists. Discovery does not select modules or commission a review. Its Core-only workspace line reflects no workspace selection supplied to that invocation, not an override of the user's session directions.
- `machine TASK` and `machine USE` exited 0. These are permitted-transition tables, not records that transitions occurred. In TASK, EXIT_OK from RUNNING reaches EXITED; only RESULT_VERIFIED from EXITED reaches DONE. In USE, the initial state is NOT_IN_USE.
- No register file was supplied to status or verify. No prior project register was changed. A fresh isolated stdio MCP process was subsequently started solely for initialize and tools/list, then exited 0; it left its new served root empty. No VM was started.

Exact diagnostic argv, return codes, timestamps, and output digests are in `observations.json`. Fresh MCP probe configuration, exits, and digests are in `live-tools-observation.json`. Its stderr contains only the served root and configured actor/principal announcement. The `--help` probe printed CLI usage to stderr and exited 2; this is retained in the help files, not counted as a successful diagnostic.

## Runtime distinctions

The installed build-17 specification and implementation notes distinguish the Linux-hosted Rust inspector from its freestanding kernel. Their kernel description has thirteen built-in programs and no external loader, storage, network stack, or Python runtime. Those are claims about that packaged build, not a new test of the separate later UEFI image used earlier in this session. Earlier boot evidence identifies a later image's OS source as `92623fa6759bbb4e4f27ce5aa381de213a55ae0c`; it was not restarted or retested here. Python SSI experiments performed through the current executor should be labelled Linux-host experiments unless a different runtime is actually established.

## Separate ordinary-work recording route

The installed ChatGPT inspection workflow documents diagnostic verbs only. The prior session's native MCP launch identified the same executable and digest as above. A fresh isolated probe now confirms the fuller hosted interface at the observation time in `live-tools-observation.json`. The server reports version 1.0.17 even though its installed package directory is 1.0.18:

1. `pcpos mcp` used explicit `PCPOS_ROOT`, `PCPOS_REGISTER`, `PCPOS_ACTOR`, `PCPOS_PRINCIPAL`, `PCPOS_METHOD`, `PCPOS_EDITION`, and `PCPOS_LINEAGE` configuration. Labels do not authenticate the person named by them.
2. `acr_begin` was documented as creating the session register when absent and registering the session participant; its description explicitly says it does not put ACR in use.
3. `acr_artifact` was documented as hashing a local file under the served root. `record: false` returns a digest without writing; `origin: PRODUCED` labels work-generated material. A true native artifact receipt would require the server to perform the actual read/write, followed by status, verify, head readback, and supervisor readback.
4. `acr_adopt` and a review commission are separate actions; neither is necessary merely to express this inventory as ordinary work. Do not copy an old adoption basis or simulate the human's own command.

No write path was exercised here. If the parent elects to use the fuller hosted interface, use a new isolated root and maintain model lineage. This inventory confirms the live advertised interface but does not claim begin/artifact write acceptance in the new session. Do not attribute a native receipt until those calls and subsequent verification actually succeed. The exact proposed call sequence is below; only initialize and tools/list were executed in this inventory.

```json
{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"acr_begin","arguments":{}}}
{"jsonrpc":"2.0","id":4,"method":"tools/call","params":{"name":"acr_artifact","arguments":{"path":"results.json","name":"ssi_experiment_results","origin":"PRODUCED","record":true}}}
{"jsonrpc":"2.0","id":5,"method":"tools/call","params":{"name":"acr_status","arguments":{}}}
{"jsonrpc":"2.0","id":6,"method":"tools/call","params":{"name":"acr_verify","arguments":{}}}
```

Supply an actually existing result file under that new served root. Read each response before proceeding; an advertised tool is not an accepted event. This is not an instruction to use the example result path as though a file already existed.

## Source references

Installed package: `pcp-acr-os-enterprise` 1.0.18, skill `acr-os`, references `native-inspection.md`, `implementation-notes.md`, `PCP_OS_Specification.md` (kernel, interfaces, authority), and `machines.tsv`. The matching review package is `pcp-acr-enterprise` 1.0.17. Source byte digests are in `source-digests.json`.
