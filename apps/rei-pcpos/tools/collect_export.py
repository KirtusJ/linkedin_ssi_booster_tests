#!/usr/bin/env python3
"""Capture a structurally consistent historical Rei export from a serial log.

Legacy guest markers carry neither an authenticated attempt ID nor a digest.
This parser checks framing and metadata consistency, not execution provenance,
source authenticity, durable storage, or musical playback. CRLF is normalized
as in the original host capture tool. A new destination is required.
"""
import argparse
from dataclasses import dataclass
from pathlib import Path
import re

BEGIN = "REI_EXPORT_BEGIN"
END = "REI_EXPORT_END"
TOKEN = r"[a-z0-9_]+"
STATUS = re.compile(rf"REI_ACTION export_verified template=({TOKEN}) bpm=([0-9]{{1,3}}) mood=({TOKEN})")
HEADER_TEMPLATE = re.compile(rf"// Template: ({TOKEN})")
HEADER_TEMPO = re.compile(rf"// Tempo: ([0-9]{{1,3}}) BPM; mood: ({TOKEN})")
HEADER_SOURCE = re.compile(r"// Source: [0-9a-f]{40}")
MAX_PAYLOAD = 4096  # native App.pattern Buffer<4096>


@dataclass(frozen=True)
class Export:
    text: str
    begin_line: int
    completion_line: int
    template: str
    bpm: int
    mood: str


@dataclass(frozen=True)
class Rejection:
    begin_line: int
    end_line: int
    reason: str


def _validate(body: list[str], completion: str, start: int, finish: int) -> Export:
    status = STATUS.fullmatch(completion)
    if status is None:
        raise ValueError("missing or malformed verified completion")
    template, tempo, mood = status.groups()
    bpm = int(tempo)
    if not 60 <= bpm <= 200 or tempo != str(bpm):
        raise ValueError("invalid completion tempo")
    text = "\n".join(body)
    if "\r" in text or len(text.encode("utf-8")) > MAX_PAYLOAD:
        raise ValueError("invalid payload encoding or size")
    # The native renderer emits a canonical seven-line header and a trailing LF.
    if len(body) < 9 or not text.endswith("\n") or not any(x.strip() for x in body[7:]):
        raise ValueError("missing prepared pattern body")
    if not body[0].startswith("// Rei Toei / ") or not body[0][len("// Rei Toei / "):].strip():
        raise ValueError("missing title header")
    t = HEADER_TEMPLATE.fullmatch(body[1])
    m = HEADER_TEMPO.fullmatch(body[3])
    if not t or not m or t.group(1) != template or m.groups() != (tempo, mood):
        raise ValueError("payload and completion metadata disagree")
    if (body[2] != "// Prepared offline from upstream defaults; not executed."
            or HEADER_SOURCE.fullmatch(body[4]) is None
            or body[5] != "// Tempo convention: 4 beats per cycle"
            or body[6] != f"setcpm({bpm} / 4);"):
        raise ValueError("invalid prepared-pattern header")
    return Export(text, start, finish, template, bpm, mood)


def scan(log: str) -> tuple[list[Export], list[Rejection]]:
    """Resynchronize only at a complete begin line; retain rejected frame spans.

    A valid frame has a complete begin, payload, end and immediate verified
    completion line. Nested begins discard the earlier incomplete frame. The
    last successful historical record is not proof the last attempt succeeded.
    """
    lines = log.replace("\r\n", "\n").split("\n")
    accepted: list[Export] = []
    rejected: list[Rejection] = []
    start = None
    waiting = False
    body: list[str] = []
    for number, line in enumerate(lines[:-1], 1):  # only terminated lines
        if line == BEGIN:
            if start is not None:
                rejected.append(Rejection(start, number - 1, "superseded incomplete frame"))
            start, waiting, body = number, False, []
            continue
        if start is None:
            if line.startswith(("REI_ACTION export_failed ", "REI_ACTION export_refused ")):
                rejected.append(Rejection(number, number, "guest reported unsuccessful export action"))
            continue
        if waiting:
            try:
                accepted.append(_validate(body, line, start, number))
            except ValueError as exc:
                rejected.append(Rejection(start, number, str(exc)))
            start, waiting, body = None, False, []
        elif line == END:
            waiting = True
        elif line.startswith("REI_ACTION "):
            rejected.append(Rejection(start, number, "action before end marker"))
            start, waiting, body = None, False, []
        else:
            body.append(line)
    if start is not None:
        rejected.append(Rejection(start, len(lines), "unterminated frame or completion"))
    return accepted, rejected


def extract(log: str) -> str:
    accepted, _ = scan(log)
    if not accepted:
        raise ValueError("No complete structurally consistent legacy export was observed")
    return accepted[-1].text


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("serial_log", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        accepted, rejected = scan(args.serial_log.read_bytes().decode("utf-8"))
        if not accepted:
            raise ValueError("No complete structurally consistent legacy export was observed")
        record = accepted[-1]
        with args.output.open("x", encoding="utf-8", newline="") as file:
            file.write(record.text)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"collect_export: {exc}\n")
    print(f"Captured {len(record.text.encode('utf-8'))} bytes from historical lines "
          f"{record.begin_line}-{record.completion_line} into {args.output}")
    for item in rejected:
        print(f"Rejected frame/action lines {item.begin_line}-{item.end_line}: {item.reason}")
    print("Legacy capture: no authenticated attempt or execution proof.")


if __name__ == "__main__":
    main()
