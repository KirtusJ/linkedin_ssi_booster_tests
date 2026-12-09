# Rei Pattern Workbench — observed guest execution

This evidence records the first native Rust Rei application running inside PCP OS kernel 0.3.1 through QEMU/OVMF UEFI at 1920×1080.

## Contents

- `serial.log`: raw kernel and application serial output, including native loader identity, state changes, export, successful exit and relaunch.
- `qmp-transcript.json`: issued guest-control commands and their tool results, including final running status.
- `command.sh` and `initial-firmware.sha256`: actual emulator invocation and initial firmware-file identities. Firmware itself is not included.
- `screenshots/`: native framebuffer captures of Programs, the application, sources, clean exit and the final relaunched view.
- `Rei_Interleaved_Async.strudel`: exact 396-byte guest export, captured after successful readback. It matched the host Rust CLI byte for byte.
- `preparation-manifest.json`: original boot-tree preparation receipt and its preparation-time source cutoff. The later launcher correction changed the drive attachment to virtio, without changing the guest ELF or boot files.
- `final-source-manifest.json`: final committed app and pinned input identities, with the executable and source-archive scope.
- `execution-receipt.json`: concise observations and stated limits.
- `SHA256SUMS`: hashes for the archived evidence files.

## Observed result

Rei launched from Programs, changed tempo and mood, matched `event loop` to the upstream Interleaved Async template, exported and read back the pattern, displayed sources, exited successfully and relaunched. The kernel reported 291 frames returned and the same free-frame count before and after. The final QMP query reported the guest running.

The application prepares offline Strudel text. It does not run an LLM, submit to Suno, or play audio. Guest exports live in volatile session storage; this archive preserves the captured export separately.

This is functional development evidence. Kernel self-test messages in the raw log are the kernel's own reports, not an independent security certification. No physical hardware testing, independent native boot replication, or source-to-binary attestation is asserted. The application source and executable are delivered separately in `Rei_PCP_OS_Rust.zip`.
