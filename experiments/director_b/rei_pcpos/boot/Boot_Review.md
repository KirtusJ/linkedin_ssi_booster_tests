# PCP OS x86-64 UEFI boot — short adversarial claim review

**Requested task:** “Boot into PCP OS x86-64 UEFI 1920x1080p”

**Disposition: SUPPORTED_IN_SCOPE.** A fresh QEMU virtual machine reached the PCP OS desktop through UEFI. The guest executed in 64-bit mode and its actual framebuffer was 1920×1080. The VM was left running at the desktop. This review's lifecycle ends with the requesting prompt.

## Acceptance evidence

| Criterion | Executed observation | Result |
| --- | --- | --- |
| Correct boot image | Recalculated the ISO's SHA-256 and byte count, and the input-manifest SHA-256; compared them with the pinned GitHub image manifest | Match |
| UEFI path reaches PCP OS | Fresh OVMF variable store; QEMU pflash configuration; serial log shows UEFI DVD boot followed by PCP OS kernel 0.3.1 | Observed |
| x86-64 execution | QMP reports target `x86_64`; register inspection reports `CS64` and EFER `0xD01`, whose long-mode-active bit is set; guest also reports `long mode true` | Observed |
| Running kernel identity | Guest's measured code/read-only-data SHA-256 matches the published kernel measurement | Match; guest measurement |
| 1920×1080 output | Guest reports Bochs display and desktop at 1920×1080, 1× UI scale; unscaled QMP framebuffer capture has exactly 1920×1080 pixels | Observed |
| Usable desktop | Enter opened Programs; capture displayed Tailorbird and Surfbird. Esc returned to the desktop. No application launched | Observed |
| Current state | Final QMP status is `running: true`; final desktop capture visually inspected | Running at observation |

The raw serial log contains **71 `pass` lines and zero `fail` lines**. These are guest self-test reports, not independent validation of every property they describe.

## Source identity

- Repository head inspected: `fd42b4f0397e70f0843c48524ac9488fded702f2`.
- [Pinned image manifest](https://github.com/KirtusJ/pcp-os/blob/fd42b4f0397e70f0843c48524ac9488fded702f2/examples/release-media/daily-driver/image.json).
- [Pinned boot guide](https://github.com/KirtusJ/pcp-os/blob/fd42b4f0397e70f0843c48524ac9488fded702f2/examples/release-media/daily-driver/README.md).
- ISO: 70,440,960 bytes; SHA-256 `2e76936c78dccb2c269c898651f839b18dd9319b33a3d02b21f501325a741ab3`.
- Image build's recorded OS source: `92623fa6759bbb4e4f27ce5aa381de213a55ae0c`. This is distinct from the repository head consulted.
- Kernel measurement: `52f8ab52fbb216fc765c845988a827635b3a1e351de36345b2e39ef0df485550`.

## Adverse observations and boundaries

The repository guide describes earlier runs with 72 kernel checks; this configuration emitted 71 passing lines. The reason for that difference was not investigated in this bounded review. The loader also warned that no console would be available, but the kernel subsequently produced serial output and the graphical desktop. The guest reported no supported sound device or FM synthesiser in this VM configuration.

The bundled enterprise OS documents describe older build 17 and cannot establish this newer image's boot capabilities. The adopted review source is `acr.core` 1.0, specification SHA-256 `39efd83b4122545455124f20420f212590a06064f391b259e93ea968449e6b7f`. Fidelity Audit Lab's historical `pcp.core` R13 source is a distinct source, SHA-256 `4d3b109b32a731cead9c0514acaf97e5c70af46be1b97f63e9a71a69e196d068`; it was not silently substituted for the enterprise method. No specialist module was selected.

This is an executed emulated boot of the model-free image. Physical hardware, Secure Boot, build-attestation verification, a source-to-binary rebuild, model service, application correctness, long-term reliability, and shutdown were not assessed. The desktop's “verified” label is guest output and is not certification of the OS.

## Evidence contents

`boot-receipt.json` records criteria, results, timestamps and hashes. `qmp-transcript.json` preserves sent commands and returned tool output. `qmp-responses.json` extracts the machine responses. `serial.log` is the original guest output; `serial-readable.txt` removes terminal formatting. The PPM files are unscaled framebuffer captures. PNG images preserve their pixel dimensions. `SHA256SUMS` inventories the evidence files. ISO and firmware bytes are excluded from this evidence archive.

Review profile: FOCUSED; gates G1, G5 and G6. Evidence delivery was tool-assisted, grounding externally inspected, execution performed, and outputs inspectable. The second reader examined the same attempt's evidence; this is not a separate repeat boot or an independent hardware test.
