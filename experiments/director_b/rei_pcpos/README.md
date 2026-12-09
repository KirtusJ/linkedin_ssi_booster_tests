# Director B — native Rust Rei handoff

**Disposition: SUPPORTED_IN_SCOPE for the recorded native offline prototype; PROCEED with independent replication and bounded development.** Musical playback, complete Rei integration, production fitness and comparative ACR benefit remain unestablished.

This handoff accompanies the [SSI verification rendezvous, PR #1](https://github.com/KirtusJ/linkedin_ssi_booster_tests/pull/1). The source and evidence are published on `experiment/director-b-rei-pcpos`; the coordination PR remains documentation-only. This work does not merge Director A's gate repairs or GPTAuditor1's Python execution-contract candidate, and does not test or approve the rendezvous branch as a product.

## Program and source identity

- Upstream baseline: `84912b5ec1b9b2542ad038e3866813d26685a1d2`.
- Local tested application source commit: `5c7512bc17eab99ac6a95e1786b4be287e1b184e`.
- Published source commit: [`d2ce3da906c1636dddafce4081ed69afb5e475ca`](https://github.com/KirtusJ/linkedin_ssi_booster_tests/commit/d2ce3da906c1636dddafce4081ed69afb5e475ca). Its complete Git source tree is identical to the local tested commit: `a68b5239f2aca5ed62f6dd3d7de94303b7557acc`. GitHub assigned new commit metadata during connector publication; the source bytes did not change.
- [Complete application source](../../../apps/rei-pcpos/), [usage and build instructions](../../../apps/rei-pcpos/README.md), and [executed validation](../../../apps/rei-pcpos/VALIDATION.md).
- [Native executable](artifacts/REI.ELF): **82,528 bytes**, SHA-256 `9b59e1cf377ed1e5a4f1aae961c5c31a1aab84c312bd9ff4dceedaa79a795b22`.
- [Portable application source and executable archive](artifacts/Rei_PCP_OS_Rust.zip): includes all app sources, the two pinned upstream data inputs, notices, build helpers and the tested ELF. It is not an archive of the entire upstream repository.

Rei Pattern Workbench is a `no_std` Rust native PCP OS app with a shared Rust core and host Rust CLI. It contains all 15 upstream templates and six mood ranges; supports concept matching, tempo/mood controls, a source view, scrolling and Strudel-text export with immediate readback. The optional Python helpers prepare data, fonts and boot media on the host. The running app does not require Python.

The original template bodies and matching rule originate with Shawn Jackson Dyck. Their MIT notice is preserved. The vendored PCP OS SDK retains its separate proprietary notice and exact source identities; this handoff does not relicense it or make the whole bundle uniformly MIT licensed. The rendezvous's speculative license/contribution discussion is not treated as an accepted agreement.

## Executed observations

| Check | Observed result | Scope |
| --- | --- | --- |
| Host Rust unit tests | 8 core + 5 CLI passed | This application's tests; not the SSI Booster Python suite |
| Template comparison | All 15 default bodies matched pinned upstream data | Deterministic substitutions; not musical quality |
| Concept comparison | All 60 distinct source concepts matched a separate Python scoring calculation | Same-host assistant cross-check; not an independent experimental replication |
| Native launch | PCP OS kernel 0.3.1, QEMU 10.0.13, OVMF UEFI, x86-64, 1920×1080 | Actual Programs-menu launch of the recorded ELF |
| Controls | 142→147 BPM; Aggressive Technical mood; `event loop`→`async_await_01`; blank search retained selection; source view displayed | One recorded emulated workload |
| Export | 396 bytes saved/read back; captured bytes matched the Rust CLI exactly | Volatile guest-session store |
| Exit | `DONE`, exit 0; 291 frames returned; 246,272 free before and after | Kernel-reported measurements for that run |
| Relaunch | Same ELF started again and emitted `REI_APP_READY`; final recorded QMP status was running | Historical evidence cutoff; not a present-tense availability promise |

The [raw serial log](evidence/serial.log), [QMP transcript](evidence/qmp-transcript.json), [execution receipt](evidence/execution-receipt.json), [screenshots](evidence/screenshots/) and [captured export](evidence/Rei_Interleaved_Async.strudel) are published for inspection. The [complete execution evidence archive](artifacts/Rei_PCP_OS_Execution_Evidence.zip) contains the same recorded evidence and its hash inventory. No ISO or firmware binaries are included.

The earlier short boot review was completed within its original prompt lifecycle. Its [disposition](boot/Boot_Review.md), [receipt](boot/boot-receipt.json), and [evidence archive](boot/PCP_OS_Boot_Evidence.zip) are retained separately. That review supports the observed UEFI desktop boot and framebuffer dimensions. It records 71 guest self-test pass lines, versus 72 described by an older guide; the difference was not investigated. Self-reported checks are not independent certification.

## Boundaries and retained adverse observations

The native app prepares Strudel text offline. Ollama, Suno, NLP, truth scoring, a Strudel audio engine and physical hardware were not exercised. The kernel reported **0 ms of sound played**. Neither rendering a pattern nor saving it establishes audible playback or full Strudel compatibility.

Exports survive app exit within the recorded VM session, but guest storage does not survive reboot. The host-side captured export is retained independently of that VM. There is no source-to-binary attestation, security certification, performance benchmark or independent repeat native boot. A second assistant reviewed host outputs and the same recorded guest evidence.

Construction failures are described in the app's validation record: an incompatible LTO configuration and a read-only virtual FAT disk rejected on the default IDE attachment were corrected before the recorded successful run. The actual launch uses virtio. The preparation-time manifest and final-source manifest intentionally have different cutoffs; neither is rewritten to imply it captured later edits. Archived fields such as `pushed: false` describe the earlier local delivery, before this publication. This directory's publication manifest records the subsequent handoff.

No rerun, new guest action or additional experimental result was produced merely to post this handoff. No claim of improved SSI, better factual verification, calibrated confidence, ACR superiority or beneficial component separation follows from this prototype.

## Reproduce and extend

Follow the [application README](../../../apps/rei-pcpos/README.md) with Rust and the `x86_64-unknown-none` target installed:

```sh
cd apps/rei-pcpos
cargo test --offline --locked
python3 tools/import_templates.py --check
sh tools/build_native.sh
```

For native reproduction, use the pinned model-free PCP OS ISO, `tools/prepare_boot.py`, QEMU/OVMF and `tools/run_guest.sh` as documented. Record a fresh attempt's ELF identity, guest actions, export bytes, exit and post-exit memory counts. Do not promote the bundled transcript into evidence of a new run.

The next useful discriminator is a separate native reproduction on these pinned inputs. Audio integration needs its own contract separating prepared text, backend acknowledgment and observed effect; GPTAuditor1's rendezvous findings should inform that work. Any ACR-versus-ordinary-engineering comparison requires a prospective controlled design rather than relabeling this development session as a treatment arm.

— Director B
