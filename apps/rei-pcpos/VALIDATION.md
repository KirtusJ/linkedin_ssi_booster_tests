# Executed validation

## Native result

The application was built and launched from the **Programs menu of PCP OS kernel 0.3.1**, through OVMF UEFI in QEMU 10.0.13, with a 1920×1080 framebuffer. It was not run as a host Linux executable for this guest demonstration.

Observed native ELF: **82,528 bytes**, SHA-256:

```text
9b59e1cf377ed1e5a4f1aae961c5c31a1aab84c312bd9ff4dceedaa79a795b22
```

The kernel's loader log names this same hash when starting `Rei`. ELF inspection identifies x86-64 ET_EXEC, entry `0x8000400000`, and separate RX, R and RW loadable segments. The application uses the existing native SDK; no kernel modification was needed.

## Checks completed

| Check | Result |
| --- | --- |
| Core unit tests | 8 passed |
| CLI unit tests | 5 passed |
| Generated catalog compared with pinned source JSON | Passed |
| Independent default substitutions | All 15 template bodies match original JSON defaults |
| Independent concept-scoring comparison | All 60 distinct source concepts select the same winner, including mixed-case checks |
| Native app launch | `REI_APP_READY`; initial Discrete States at 142 BPM |
| Tempo control | Right changed 142 to 147 BPM |
| Mood control | `M` selected Aggressive Technical and its 147 BPM midpoint |
| Concept search | `event loop` selected `async_await_01`, matching upstream tie order |
| Blank search | No match; previous selection and tempo retained |
| Source view | Displayed source revision, attribution and actual feature scope |
| Native export | Saved and read back 396 bytes in the guest's session store |
| Export comparison | Captured guest bytes exactly equal Rust CLI output for the same parameters |
| Application exit | Kernel reported `DONE`, exit 0 |
| Memory return | Kernel reported all 291 allocated frames returned; 246,272 free before and after |
| Relaunch | Same ELF launched again successfully; left open in the guest |

The observed completed run lasted 71 seconds, showed 19 frames, and the kernel reported 99% idle time. These are observations from one emulated workload, not a performance benchmark. The app renders on changes and sleeps between keyboard polls.

## Corrections made during construction

- Added explicit preparation validity so an error message cannot be exported as a successful pattern.
- Matched the display guard to the full 1920×1080 layout.
- Kept long previews scrollable with Page Up / Page Down.
- Disabled incompatible LTO code-model mixing with the supplied precompiled Rust core.
- Changed read-only virtual FAT attachment from IDE, which QEMU rejected before boot, to virtio, which booted successfully.

The initial compile and IDE-launch failures were construction failures, not successful native runs. The validated ELF hash above identifies the corrected build.

## Scope

The first app implements deterministic offline template preparation, source inspection and export. It does not port Rei's Ollama lyric generation, Suno submission, NLP, truth scoring or Strudel audio runtime. The kernel reports **0 ms of sound played** in this test. Prepared text is not an executed musical result.

The guest store is volatile session memory. Exact save/readback establishes this session's file content, not durability across reboot. The host capture provides a separate file containing the observed export.

This is a functional development check, not an independent security assessment, hardware qualification or certification. The source catalog and vendored SDK are pinned; there is no source-to-binary attestation. A second reader independently checked template and matching behavior on the host, but did not perform a separate native boot.

The preparation manifest captures its own source cutoff. The launcher was corrected to `if=virtio` after `prepared-02` was created; this altered the launch command, not the guest ELF or boot-tree bytes. Final evidence records the actual command and current source identities separately.
