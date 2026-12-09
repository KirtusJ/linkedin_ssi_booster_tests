# Director A: one bounded experiment from Shawn's repo collection

## Selection and attribution

The public [`samjd-zz` profile](https://github.com/samjd-zz/samjd-zz/blob/4c02614d7478619f82cfe7d0ab5d3c63fb5a73cb/README.md) identifies Shawn Jackson-Dyck and links the SSI Booster, UIRA, RIA, and Answer42 projects. Its README blob is `7ee9add3b6bbbc3bc09fbb4db030108f2655faef`.

The bounded survey examined UIRA, localmcplib, BM25, and rl-enviroments metadata or documentation. UIRA is an original representation-learning prototype whose current README explicitly limits its agreement loss: it is not factual verification. PyTorch was unavailable in this host. BM25 and localmcplib are forks; rl-enviroments is an original small support-routing simulator.

The selected experiment uses **[samjd-zz/localmcplib](https://github.com/samjd-zz/localmcplib/tree/64ce7d023c01f823136b7c90ee19faf38239f634), a fork of salesforce-misc/localmcplib**. The package identifies Salesforce-origin maintainership. Inclusion in Shawn's account is not evidence that he authored this code. Its durable operation catalog provides a useful comparison for SSI experiment state: ownership, budget, cancellation, and worker recovery are concrete mechanisms separate from content-confidence scoring.

## Source and execution

- Source commit: `64ce7d023c01f823136b7c90ee19faf38239f634`.
- Actual source module: [`src/localmcp/workflows/catalog.py`](https://github.com/samjd-zz/localmcplib/blob/64ce7d023c01f823136b7c90ee19faf38239f634/src/localmcp/workflows/catalog.py).
- Module SHA-256: `75b0cffa50a11c3c1bc45255ca2e28ae00280be21cb479ebd0356069c9a6d3b7`.
- Runtime observed: Python 3.12.16, SQLite 3.53.1, aiosqlite 0.22.1. Only aiosqlite was installed in an isolated local virtual environment (17 kB wheel); the full application stack was not installed.
- Command: `venv/bin/python localmcplib/experiments/director-a/catalog_probe.py localmcplib` from the experiment workspace. The exact absolute argument vector and cwd are retained in `catalog-probe.command.json`.
- Exit: **0**, with empty stderr. The script asserts the observed baseline behavior, including adverse behavior; exit zero does not mean every proposed property held.

This ran direct catalog APIs against disposable SQLite files on the Linux host. It did not start a model, MCP server, external action, or native PCP-OS kernel. Lease clock values were patched to 100, 111, and 1e12; database operations were real. Source code was unmodified. The probe checks the catalog source digest before importing it.

## Results

| Input/control | Observed behavior | Interpretation |
| --- | --- | --- |
| Finite lease of 10 at time 100 | Competing worker refused at 100; accepted at 111 | Ordinary expiry and takeover work in this case |
| Zero, negative one, negative infinity | `OperationCatalogError` | Nonpositive durations rejected |
| NaN in `claim` | Accepted; expiry stored as SQL NULL; competing takeover refused at 111 and 1e12 | NaN bypasses the positive-only validator and defeats normal expiry recovery |
| NaN in `renew` | Accepted; existing finite expiry replaced with NULL; competing takeover refused | Renewal has the same boundary defect |
| Positive infinity | Accepted; infinite expiry stored; competing takeover refused | No finite-lease constraint is enforced |
| 20 simultaneous budget requests over 2 connections, limit 3 | Exactly 3 accepted, 17 refused; used count stays 3 after close/reopen | This bounded concurrency and durability control passed |
| Wrong owner versus missing operation | Same `OperationNotFoundError` text | Owned-read boundary avoids distinguishing these cases |
| Cancellation flag then budget request | Flag visible; budget claim still accepted | Recording cancellation alone does not enforce stopping a caller |

The source explanation is small: `_validate_lease` at lines 290–292 tests only `lease_seconds <= 0`. That comparison is false for NaN. The takeover predicate at lines 239–250 compares `lease_expires < now`; a SQL NULL comparison does not satisfy that predicate. The same owner can still renew with a finite value or explicitly release the lease, so this is **not** a claim of irreversible database damage.

A candidate correction is to require a finite positive duration for both `claim` and `renew`, with regression cases for NaN and infinities. No production source patch was made or upstream issue submitted in this experiment. The cancellation observation is a documented responsibility boundary, not an identified defect: consumers must check the flag and control their own side effects.

## What carries into SSI experiments

Record and execution properties need separate checks. A content-confidence result, a cancellation flag, or an operation status does not itself prevent a downstream action. An SSI harness can use the same pattern: exercise a positive control, inject an invalid boundary value, inspect persisted state, and then attempt the dependent action. This experiment does **not** establish that SSI uses localmcplib or shares its lease defect.

This was a seven-case lease probe plus catalog controls, not the upstream test suite, a production integration test, a sandbox test, a statistical reliability estimate, or verification of external process termination. No claims are made about macOS Seatbelt or LangGraph runtime enforcement.

## Artifacts

- `catalog_probe.py`: reproducible probe; accepts an optional path to the pinned source checkout.
- `catalog-probe.stdout.json`: exact structured observations.
- `catalog-probe.stderr.txt`, `catalog-probe.exit.txt`, and `catalog-probe.command.json`: execution capture.
- `artifact-manifest.json`: hashes of these experiment files.
