# Rei Pattern Workbench for PCP OS

A native Rust application that turns Rei Toei's recorded musical templates into inspectable Strudel patterns. It runs as a normal user application in the PCP OS x86-64 UEFI desktop at **1920×1080**.

This first application includes all **15 upstream technical-concept templates**, all **six mood ranges**, keyboard concept search, tempo controls, a source view, and export with immediate readback. It uses a dependency-free `no_std` Rust core and a small Rust guest SDK. The compiled application is **82,528 bytes** with the tested Rust 1.100 toolchain.

**This is an offline template-preparation mode.** It does not run Rei's Python service, Ollama, Suno, or Strudel's audio engine. Mood selects a suggested tempo and is recorded as metadata; it does not silently rewrite instrument parameters. Prepared patterns retain `executed: false` in the CLI's JSON output.

Rei's persona, template data, and concept-matching rule originate with **Shawn Jackson Dyck**, under the repository's MIT license. This application was created for **Kirtus Justus / Scarlett Research**. The vendored PCP OS SDK remains separately proprietary to Kirtus Justus; its notices and exact source identity are preserved in `vendor/pcpos-guest/`.

## Use the native app

At the PCP OS desktop press Enter, select **Rei** in Programs, and press Enter.

| Key | Action |
| --- | --- |
| Up / Down | Browse the 15 templates |
| `/`, then text, then Enter | Match a technical concept |
| Left / Right or `-` / `=` | Adjust tempo by 5 BPM within 60–200 |
| `M` | Cycle mood and choose its upstream midpoint tempo |
| `R` | Reset mood and tempo to the app defaults |
| Page Up / Page Down | Scroll long pattern text |
| Tab | Switch between pattern and source views |
| `E` | Save `rei-export.strudel`, then read back and compare the bytes |
| Esc | Cancel search; otherwise return to Programs |

The boot image's file store is **volatile guest-session storage**. An exported file survives app exit during that VM session, but does not survive reboot or VM termination. A successful export also appears between `REI_EXPORT_BEGIN` and `REI_EXPORT_END` in the serial log. Capture it to a new host file with:

```sh
python3 tools/collect_export.py /path/to/state/serial.log exported-pattern.strudel
```

The default selected concept is **state machine**, producing Rei's **Discrete States** template. Search preserves the upstream scoring and original-order ties: `event loop` selects **Interleaved Async**. Blank and unknown searches leave the current selection unchanged.

## Build

Run these commands from `apps/rei-pcpos`. Install Rust with the `x86_64-unknown-none` target. The observed toolchain was Rust 1.100.0; no third-party Rust package download is required.

```sh
rustup target add x86_64-unknown-none
cargo test --offline --locked
sh tools/build_native.sh
```

For a portable Rust installation, set `REI_RUST_TOOLCHAIN` to its root directory. The build produces `build/REI.ELF` using the SDK's high virtual address and separate executable/read-only/writable segments. LTO is disabled because the tested precompiled `core` bitcode uses a different code-model flag from this high-address guest app. The unchanged SDK produces two Rust 1.100 pointer-signature lint warnings for its `memcpy` and `memset` implementations.

The shared core also runs through a host CLI:

```sh
cargo run --offline --locked -p rei-pcpos-cli -- list
cargo run --offline --locked -p rei-pcpos-cli -- moods
cargo run --offline --locked -p rei-pcpos-cli -- show state_machine_01
cargo run --offline --locked -p rei-pcpos-cli -- match "event loop" --bpm 147 --mood aggressive_technical --format json
cargo run --offline --locked -p rei-pcpos-cli -- show state_machine_01 --output new-pattern.strudel
```

CLI exports are opt-in and refuse to overwrite an existing file. The guest's `E` action intentionally replaces its one session export, using a temporary file and rename, followed by exact readback.

## Prepare and boot

Prerequisites: Python 3.10+, `pycdlib`, QEMU x86-64, an unsigned OVMF CODE/VARS pair, and the [published model-free PCP OS ISO](https://github.com/KirtusJ/pcp-os/blob/fd42b4f0397e70f0843c48524ac9488fded702f2/examples/release-media/daily-driver/README.md). The preparation helper pins the original ISO hash and its 11 constituent files.

```sh
python3 -m pip install pycdlib
python3 tools/prepare_boot.py \
  --iso /path/to/pcp-os-x86_64-uefi-model-free.iso \
  --elf build/REI.ELF --output /path/to/new-prepared

bash tools/run_guest.sh \
  /path/to/new-prepared/boot-root /path/to/new-state \
  /path/to/qemu-system-x86_64 \
  /path/to/OVMF_CODE_4M.fd /path/to/OVMF_VARS_4M.fd
```

The launcher boots a read-only virtual FAT disk through **virtio**. The default IDE device rejected a read-only FAT disk in the tested QEMU version, so it is not used. The state directory must be new. Do not change its boot directory while the guest is running.

The launcher uses QMP on stdin/stdout and writes `serial.log`. After the QMP greeting, send `{"execute":"qmp_capabilities"}`; QMP `send-key` can drive the desktop, and `screendump` can capture its native framebuffer. For an interactive window, replace `-display none` with a display backend supported by your QEMU installation. No kernel patch is required. Optional `--auto-start` in the preparation helper configures the kernel's existing `auto=Rei then=menu` path; the recorded validation used normal Programs-menu launch.

## Source and validation

Upstream SSI snapshot: [`84912b5ec1b9b2542ad038e3866813d26685a1d2`](https://github.com/KirtusJ/linkedin_ssi_booster_tests/commit/84912b5ec1b9b2542ad038e3866813d26685a1d2).

PCP SDK/kernel source: [`92623fa6759bbb4e4f27ce5aa381de213a55ae0c`](https://github.com/KirtusJ/pcp-os/commit/92623fa6759bbb4e4f27ce5aa381de213a55ae0c). The kernel image remains the published model-free image; preparation adds one ELF module and a GRUB entry.

`tools/import_templates.py --check` verifies the generated Rust catalog against the pinned original JSON bytes. The optional importer and font builder are host-side data tools; the native app and its runtime are Rust.

Tempo uses Strudel's documented [`setcpm(BPM / 4)` convention](https://strudel.cc/understand/cycles/) for four beats per cycle. Rendering that command does not establish playback compatibility or audible output. The app preserves the original template bodies, including constructs that have not been executed by this workbench.

See [VALIDATION.md](VALIDATION.md) for the executed checks, known limits, artifact identity, and guest evidence.
