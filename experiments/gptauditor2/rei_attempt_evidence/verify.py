#!/usr/bin/env python3
"""Experimental host verifier for a proposed Rei export v2, not a guest port.

Caller must supply independently observed run/stream/loader identity and issue
fresh host challenges before dispatch. SQLite is a single-writer test store.
A successful result means matching guest *reports*, not independently witnessed
filesystem effects. The actual legacy Rei binary emits no such records.
"""
import hashlib
import json
import re
import sqlite3

HEX32 = re.compile(r"[0-9a-f]{32}")
HEX64 = re.compile(r"[0-9a-f]{64}")
MAX_PAYLOAD = 4096
MAX_LINE = 10000


def sha(data):
    return hashlib.sha256(data).hexdigest()


def pairs(items):
    out = {}
    for key, value in items:
        if key in out:
            raise ValueError("duplicate JSON key")
        out[key] = value
    return out


def parse(line):
    if not isinstance(line, bytes) or len(line) > MAX_LINE or not line.endswith(b"\n"):
        raise ValueError("incomplete or oversized record")
    if b"\n" in line[:-1] or b"\r" in line:
        raise ValueError("not one LF-terminated record")
    obj = json.loads(line, object_pairs_hook=pairs)
    common = {"v", "run", "attempt", "phase"}
    if not isinstance(obj, dict) or type(obj.get("v")) is not int or obj["v"] != 2:
        raise ValueError("wrong schema")
    for key in ("run", "attempt"):
        if not isinstance(obj.get(key), str) or HEX32.fullmatch(obj[key]) is None:
            raise ValueError("invalid identity")
    phase = obj.get("phase")
    if phase in ("prepared", "readback"):
        fields = common | {"bytes", "sha256"} | ({"payload_hex"} if phase == "prepared" else set())
        if set(obj) != fields or type(obj.get("bytes")) is not int or not 1 <= obj["bytes"] <= MAX_PAYLOAD:
            raise ValueError("invalid fields or length")
        if not isinstance(obj["sha256"], str) or HEX64.fullmatch(obj["sha256"]) is None:
            raise ValueError("invalid digest")
        if phase == "prepared":
            p = obj["payload_hex"]
            if not isinstance(p, str) or len(p) != obj["bytes"] * 2 or re.fullmatch(r"[0-9a-f]+", p) is None:
                raise ValueError("invalid payload encoding")
            if sha(bytes.fromhex(p)) != obj["sha256"]:
                raise ValueError("payload digest mismatch")
    elif phase in ("failed", "refused"):
        if set(obj) != common:
            raise ValueError("invalid terminal record")
    else:
        raise ValueError("unknown phase")
    return obj


class Verifier:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS runs (run TEXT PRIMARY KEY, stream TEXT UNIQUE NOT NULL, elf TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS attempts (attempt TEXT PRIMARY KEY, run TEXT NOT NULL REFERENCES runs(run), n INTEGER NOT NULL, sha TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS events (attempt TEXT NOT NULL REFERENCES attempts(attempt), body TEXT NOT NULL, PRIMARY KEY(attempt, body));
        """)

    def close(self):
        self.db.close()

    def register_run(self, run, stream, expected_elf, observed_elf):
        if not isinstance(run, str) or HEX32.fullmatch(run) is None or not stream or not isinstance(expected_elf, str) or HEX64.fullmatch(expected_elf) is None or expected_elf != observed_elf:
            return "invalid"
        row = self.db.execute("SELECT stream, elf FROM runs WHERE run=?", (run,)).fetchone()
        if row is not None:
            return "replay" if row == (stream, expected_elf) else "conflict"
        try:
            with self.db:
                self.db.execute("INSERT INTO runs VALUES(?,?,?)", (run, stream, expected_elf))
        except sqlite3.IntegrityError:
            return "conflict"
        return "registered"

    def issue(self, run, attempt, expected):
        if not isinstance(attempt, str) or HEX32.fullmatch(attempt) is None or not isinstance(expected, bytes) or not 1 <= len(expected) <= MAX_PAYLOAD:
            return "invalid"
        row = (run, len(expected), sha(expected))
        prior = self.db.execute("SELECT run,n,sha FROM attempts WHERE attempt=?", (attempt,)).fetchone()
        if prior is not None:
            return "replay" if prior == row else "conflict"
        try:
            with self.db:
                self.db.execute("INSERT INTO attempts VALUES(?,?,?,?)", (attempt, *row))
        except sqlite3.IntegrityError:
            return "invalid"
        return "issued"

    def ingest(self, observed_stream, line):
        try:
            obj = parse(line)
        except (ValueError, TypeError, UnicodeError, RecursionError):
            return "invalid"
        row = self.db.execute("SELECT a.run,r.stream FROM attempts a JOIN runs r ON a.run=r.run WHERE a.attempt=?", (obj["attempt"],)).fetchone()
        if row != (obj["run"], observed_stream):
            return "unattributable"
        body = json.dumps(obj, sort_keys=True, separators=(",", ":"))
        with self.db:
            cur = self.db.execute("INSERT OR IGNORE INTO events VALUES(?,?)", (obj["attempt"], body))
        return "recorded" if cur.rowcount else "replay"

    def outcome(self, attempt):
        expected = self.db.execute("SELECT n,sha FROM attempts WHERE attempt=?", (attempt,)).fetchone()
        if expected is None:
            return "unknown"
        events = [json.loads(r[0]) for r in self.db.execute("SELECT body FROM events WHERE attempt=?", (attempt,))]
        prepared = [e for e in events if e["phase"] == "prepared"]
        readbacks = [e for e in events if e["phase"] == "readback"]
        negative = [e for e in events if e["phase"] in ("failed", "refused")]
        if len(prepared) > 1 or len(readbacks) > 1 or len(negative) > 1 or (negative and readbacks):
            return "conflict"
        if any((e["bytes"], e["sha256"]) != expected for e in prepared + readbacks):
            return "payload_mismatch"
        if negative:
            return "reported_" + negative[0]["phase"]
        if prepared and readbacks:
            return "reported_readback_exact"
        return "unknown"
