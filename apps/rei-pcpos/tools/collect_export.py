#!/usr/bin/env python3
"""Capture the last completed Rei export from the guest serial log.

This copies an observed guest output; it does not turn a prepared pattern into
an executed one. A new destination is required and is never overwritten.
"""
import argparse
from pathlib import Path


def extract(log: str) -> str:
    log = log.replace("\r\n", "\n")
    begin = "REI_EXPORT_BEGIN\n"
    end = "\nREI_EXPORT_END\n"
    candidates = []
    offset = 0
    while (start := log.find(begin, offset)) >= 0:
        start += len(begin)
        stop = log.find(end, start)
        if stop < 0:
            break
        after = stop + len(end)
        status = log[after:].split("\n", 1)[0]
        if status.startswith("REI_ACTION export_verified "):
            candidates.append(log[start:stop])
        offset = after
    if not candidates:
        raise ValueError("No complete export followed by a successful guest readback was observed")
    return candidates[-1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("serial_log", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        text = extract(args.serial_log.read_text(encoding="utf-8"))
        with args.output.open("x", encoding="utf-8", newline="") as file:
            file.write(text)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"collect_export: {exc}\n")
    print(f"Captured {len(text.encode('utf-8'))} bytes from the guest into {args.output}")


if __name__ == "__main__":
    main()
