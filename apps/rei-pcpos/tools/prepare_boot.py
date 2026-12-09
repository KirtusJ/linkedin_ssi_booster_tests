#!/usr/bin/env python3
"""Prepare a new, disposable Rei boot tree from the pinned PCP OS ISO.

Requires Python 3.10+ and pycdlib (``python3 -m pip install pycdlib``).
Usage: prepare_boot.py --iso ORIGINAL.iso --elf rei.elf --output NEW_DIRECTORY
The output contains boot-root/ and manifest.json. Nothing is launched. This is
host-side media preparation; the guest application and its runtime are Rust.
"""
import argparse
import hashlib
from io import BytesIO
import json
from pathlib import Path
import struct
import sys


ISO_SHA256 = "2e76936c78dccb2c269c898651f839b18dd9319b33a3d02b21f501325a741ab3"
ISO_BYTES = 70440960
OS_COMMIT = "92623fa6759bbb4e4f27ce5aa381de213a55ae0c"
CATALOG_COMMIT = "fd42b4f0397e70f0843c48524ac9488fded702f2"
KERNEL_MEASUREMENT = "52f8ab52fbb216fc765c845988a827635b3a1e351de36345b2e39ef0df485550"
INPUTS_SHA256 = "92e14abcdd51fcda2d1de46e6d5ca19cbb98a8a9e4c8e8bde7e70243acf42459"
SOURCE_FILES = {
    "EFI/BOOT/BOOTX64.EFI": "0165d1b6818d2429d73f08ca57751d131fd3a4c5611187abfb60067d7f05d442",
    "EFI/BOOT/grub.cfg": "407053950afb9eb386922aefe38d2fc3a425257e1a784a19975d352ac5aca03c",
    "PCPOS/ASSET-LICENSE.MD": "80b7b0741b3290e739c344f9e641ce6a13cca5869fc5f8c38243e0285f5c8640",
    "PCPOS/ASSET-NOTICES.TXT": "04bb865733036f2f978fce369ba95fe335b5967de5de0abe767b0a47a3f386ca",
    "PCPOS/CLIP.PPM": "f6a1d9a0702f472f5b02cf0a528586e6d4447acbad2bd92eb0fc6d70eea4df4d",
    "PCPOS/CLIP.WAV": "70ca6a81bc6f94db7d14a61630ff02c517d20a65c31273b16ff02e233018e244",
    "PCPOS/GRUB-LICENSE.TXT": "3972dc9744f6499f0f9b2dbf76696f2ae7ad8af9b23dde66d6af86c9dfb36986",
    "PCPOS/KERNEL.ELF": "c362b3b54846f865c28b3e75a8d6875281b8f62f4e9930aa36a74f1818fb9c7a",
    "PCPOS/PCPOS-NOTICE.MD": "329d287bf2bac528afc035145886284908ecd139958223c6cff6477e7372e609",
    "PCPOS/SURF.ELF": "b87f1185f86961ff8afdb21315c811f0c071c474d09737613146be46cbb98b34",
    "PCPOS/TAILOR.ELF": "dbbe37072047aeb56902b7b9d113827f504585b1c531a9d1b22d701f8121ad28",
}


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def digest_file(path):
    h = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def inspect_elf(data):
    """Check a freestanding ELF64 executable; this does not establish behavior."""
    if len(data) < 64 or len(data) > 64 << 20 or data[:7] != b"\x7fELF\x02\x01\x01":
        raise ValueError("Rei must be a little-endian ELF64 file, at most 64 MiB")
    fields = struct.unpack_from("<HHIQQQIHHHHHH", data, 16)
    kind, machine, version, entry, phoff = fields[:5]
    ehsize, phsize, count = fields[7:10]
    if (kind, machine, version, ehsize) != (2, 62, 1, 64):
        raise ValueError("Rei must be a static ET_EXEC executable for x86_64")
    if phsize != 56 or not 1 <= count <= 128 or phoff + count * phsize > len(data):
        raise ValueError("Rei has an invalid ELF program-header table")
    segments = []
    for index in range(count):
        typ, flags, offset, virtual, _physical, stored, memory, align = struct.unpack_from(
            "<IIQQQQQQ", data, phoff + index * phsize
        )
        if typ in (2, 3):
            raise ValueError("Dynamic ELF loading is outside this native-app build profile")
        if typ != 1 or memory == 0:
            continue
        if stored > memory or offset + stored > len(data) or virtual + memory >= 1 << 64:
            raise ValueError("Rei has an invalid loadable segment")
        if flags & 3 == 3:
            raise ValueError("Rei requests a writable and executable segment")
        if align > 1 and (align & (align - 1) or virtual % align != offset % align):
            raise ValueError("Rei has a misaligned loadable segment")
        segments.append({"address": virtual, "memory_bytes": memory,
                         "file_offset": offset, "file_bytes": stored, "flags": flags})
    if not segments or not any(
        s["flags"] & 1 and s["address"] <= entry < s["address"] + s["memory_bytes"]
        for s in segments
    ):
        raise ValueError("Rei's entry point is outside its executable segments")
    return {"format": "ELF64 little-endian ET_EXEC", "machine": "x86_64",
            "entry": hex(entry), "segments": segments, "bytes": len(data),
            "sha256": sha256(data), "check_scope": "File format only; guest execution is separate."}


def source_snapshot(root):
    """Bind local app inputs without claiming a source-to-binary attestation."""
    if not root.is_dir():
        raise ValueError("Source root must be an existing directory")
    excluded = {".git", "target", "build", "runtime", "dist", "evidence", "__pycache__"}
    binary_suffixes = {".elf", ".iso", ".ppm", ".png", ".zip", ".pyc"}
    files = []
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root)
        if excluded.intersection(relative.parts) or path.suffix.lower() in binary_suffixes:
            continue
        if path.is_symlink():
            raise ValueError("Source snapshot contains a symlink: " + relative.as_posix())
        if path.is_file():
            files.append({"path": relative.as_posix(), "bytes": path.stat().st_size,
                          "sha256": digest_file(path)})
    if not files:
        raise ValueError("Source snapshot is empty")
    return {"kind": "local source-file digests", "files": files,
            "excluded_directories": sorted(excluded),
            "excluded_binary_suffixes": sorted(binary_suffixes),
            "source_to_binary_attestation": "not performed"}


def prepare(args):
    # Reserve no destination until all source material has been validated.
    output = args.output.absolute()
    if output.exists() or output.is_symlink():
        raise FileExistsError("Output must not already exist: " + str(output))
    if not args.iso.is_file() or args.iso.stat().st_size != ISO_BYTES or digest_file(args.iso) != ISO_SHA256:
        raise ValueError("Original ISO does not match the pinned model-free release")
    with args.elf.open("rb") as source:
        app = source.read((64 << 20) + 1)
    elf = inspect_elf(app)
    try:
        import pycdlib
    except ImportError as exc:
        raise RuntimeError("pycdlib is required; install it or set PYTHONPATH to an existing installation") from exc
    image = pycdlib.PyCdlib()
    image.open(str(args.iso))
    payload = {}
    try:
        for name, expected in sorted(SOURCE_FILES.items()):
            stream = BytesIO()
            image.get_file_from_iso_fp(stream, joliet_path="/" + name)
            data = stream.getvalue()
            if sha256(data) != expected:
                raise ValueError("Extracted source differs from its pin: " + name)
            payload[name] = data
    finally:
        image.close()
    config = payload["EFI/BOOT/grub.cfg"].decode("ascii")
    if config.count("\nboot\n") != 1 or "Rei" in config:
        raise ValueError("Unexpected source boot configuration")
    config = config.replace("\nboot\n", "\nmodule /PCPOS/REI.ELF Rei\nboot\n")
    if args.auto_start:
        first, rest = config.split("\n", 1)
        config = first + " auto=Rei then=menu\n" + rest
    payload["EFI/BOOT/grub.cfg"] = config.encode("ascii")
    payload["PCPOS/REI.ELF"] = app
    sources = source_snapshot(args.source_root.resolve())
    output.mkdir()  # Atomic reservation; an existing path is never reused.
    boot = output / "boot-root"
    boot.mkdir()
    inventory = []
    for name, data in sorted(payload.items()):
        path = boot / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as target:
            target.write(data)
        actual = digest_file(path)
        if actual != sha256(data):
            raise IOError("Boot-tree readback differs: " + name)
        inventory.append({"path": name, "bytes": len(data), "sha256": actual,
                          "original_sha256": SOURCE_FILES.get(name),
                          "changed": name not in SOURCE_FILES or actual != SOURCE_FILES[name]})
    manifest = {
        "format": "rei-pcpos-boot-tree/1", "runtime": "native PCP OS guest; x86_64 UEFI",
        "source_release": {"iso_sha256": ISO_SHA256, "iso_bytes": ISO_BYTES,
                           "inputs_sha256": INPUTS_SHA256, "os_commit": OS_COMMIT,
                           "catalog_commit": CATALOG_COMMIT,
                           "kernel_measurement": KERNEL_MEASUREMENT,
                           "url": "https://github.com/KirtusJ/pcp-os/blob/" + CATALOG_COMMIT
                                  + "/examples/release-media/daily-driver/image.json"},
        "application": elf, "source_snapshot": sources, "boot_files": inventory,
        "auto_start": args.auto_start,
        "status": "Prepared and byte-checked; no guest launched by this helper.",
        "storage": "Read-only boot media; application exports are volatile guest-session files.",
    }
    with (output / "manifest.json").open("x", encoding="utf-8") as target:
        json.dump(manifest, target, indent=2, sort_keys=True)
        target.write("\n")
    return boot


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--iso", type=Path, required=True)
    parser.add_argument("--elf", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source-root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--auto-start", action="store_true", help="Run Rei at boot, then return to the menu when it exits")
    args = parser.parse_args()
    try:
        boot = prepare(args)
    except (OSError, ValueError, RuntimeError) as exc:
        parser.exit(1, "prepare_boot: " + str(exc) + "\n")
    print(boot)


if __name__ == "__main__":
    main()
