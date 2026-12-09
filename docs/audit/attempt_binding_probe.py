#!/usr/bin/env python3
"""Offline development fixture, not a production adapter or a cryptographic protocol.
Run: python attempt_binding_probe.py. Keys and trusted observations are synthetic.
"""
import hashlib
import hmac
import json
from collections import defaultdict
from itertools import permutations

KEYS = {"dispatch": b"fixture-dispatch-only", "observe": b"fixture-observe-only"}


def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def canonical(body):
    return json.dumps(body, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def sign(kind, **fields):
    body = {"kind": kind, **fields}
    return body, hmac.new(KEYS[kind], canonical(body), hashlib.sha256).hexdigest()


def verified(receipt, kind):
    try:
        body, mac = receipt
        if body["kind"] != kind or not isinstance(mac, str):
            return None
        expected = hmac.new(KEYS[kind], canonical(body), hashlib.sha256).hexdigest()
        return body if hmac.compare_digest(mac, expected) else None
    except (KeyError, ValueError, TypeError, AttributeError):
        return None


class Ledger:
    def __init__(self):
        self.generations = {}
        self.attempts = {}
        self.bindings = defaultdict(set)
        self.owners = defaultdict(set)
        self.observations = defaultdict(set)

    def register(self, attempt, generation, namespace, payload):
        if not all(isinstance(x, str) and x for x in (attempt, generation, namespace, payload)):
            return "invalid"
        definition = (namespace, sha(payload))
        if generation in self.generations and self.generations[generation] != definition:
            return "conflict"
        row = (generation, *definition)
        if attempt in self.attempts:
            return "replay" if self.attempts[attempt] == row else "conflict"
        self.generations[generation] = definition
        self.attempts[attempt] = row
        return "registered"

    def bind(self, receipt):
        b = verified(receipt, "dispatch")
        if b is None or set(b) != {"kind", "attempt", "generation", "namespace", "payload_sha256", "remote_id"}:
            return "invalid"
        if not all(isinstance(v, str) and v for v in b.values()):
            return "invalid"
        attempt = b["attempt"]
        row = (b["generation"], b["namespace"], b["payload_sha256"])
        if self.attempts.get(attempt) != row:
            return "unattributable"
        key = (b["namespace"], b["remote_id"])
        if key in self.bindings[attempt]:
            return "replay"
        # Retain every valid incompatible receipt; do not select the first writer.
        self.bindings[attempt].add(key)
        self.owners[key].add(attempt)
        return "conflict" if len(self.bindings[attempt]) > 1 or len(self.owners[key]) > 1 else "bound"

    def observe(self, receipt):
        b = verified(receipt, "observe")
        if b is None or set(b) != {"kind", "namespace", "remote_id", "status", "payload_sha256"}:
            return "invalid"
        if not all(isinstance(b[k], str) and b[k] for k in ("namespace", "remote_id", "status")):
            return "invalid"
        value = b["payload_sha256"]
        if value is not None and (not isinstance(value, str) or len(value) != 64 or any(c not in "0123456789abcdef" for c in value)):
            return "invalid"
        if b["status"] != "SENT":
            return "unknown"
        key = (b["namespace"], b["remote_id"])
        if value in self.observations[key]:
            return "replay"
        self.observations[key].add(value)
        return "observed"

    def outcome(self, attempt):
        keys = self.bindings.get(attempt, set())
        if not keys:
            return "unknown"
        if len(keys) != 1:
            return "binding_conflict"
        key = next(iter(keys))
        if len(self.owners[key]) != 1:
            return "binding_conflict"
        values = self.observations.get(key, set())
        if not values:
            return "unknown"
        known = values - {None}
        if len(known) > 1:
            return "payload_conflict"
        if not known:
            return "published_payload_unknown"
        return "published_exact" if self.attempts[attempt][2] in known else "published_payload_mismatch"


N = "tenant1/account1/linkedin"
OTHER = "tenant2/account1/linkedin"
P = "Same generated content."


def binding(a="A", g="G", n=N, p=P, r="R"):
    return sign("dispatch", attempt=a, generation=g, namespace=n, payload_sha256=sha(p), remote_id=r)


def observation(n=N, r="R", p=P, status="SENT"):
    return sign("observe", namespace=n, remote_id=r, status=status, payload_sha256=None if p is None else sha(p))


def fresh():
    l = Ledger()
    l.register("A", "G", N, P)
    l.register("B", "H", N, P)
    return l


def run():
    rows = []
    def check(case, observed, expected, limitation=False):
        rows.append(dict(case=case, observed=observed, expected=expected, met=observed == expected, limitation=limitation))
    l = fresh()
    check("01 registration replay", l.register("A", "G", N, P), "replay")
    check("02 conflicting attempt reuse", l.register("A", "H", N, P), "conflict")
    check("03 conflicting generation payload", l.register("C", "G", N, "changed"), "conflict")
    check("04 distinct retry of same generation", l.register("C", "G", N, P), "registered")
    check("05 valid binding", l.bind(binding()), "bound")
    check("06 identical binding replay", l.bind(binding()), "replay")
    check("07 binding to wrong generation", l.bind(binding(a="B")), "unattributable")
    check("08 binding to wrong namespace", l.bind(binding(n=OTHER)), "unattributable")
    check("09 binding to wrong payload", l.bind(binding(p="changed")), "unattributable")
    check("10 unknown attempt", l.bind(binding(a="Z")), "unattributable")
    body, mac = binding()
    check("11 modified receipt rejected", l.bind((dict(body, attempt="B", generation="H"), mac)), "invalid")
    check("12 observation cannot authorize binding", l.bind(observation()), "invalid")
    check("13 timeout or no observation", [l.outcome("A"), l.outcome("B")], ["unknown", "unknown"])
    check("14 scheduled is not sent", [l.observe(observation(status="SCHEDULED")), l.outcome("A")], ["unknown", "unknown"])
    check("15 namespace isolation", [l.observe(observation(n=OTHER)), l.outcome("A")], ["observed", "unknown"])
    check("16 exact publication", [l.observe(observation()), l.outcome("A"), l.outcome("B"), l.outcome("C")], ["observed", "published_exact", "unknown", "unknown"])
    check("17 publication replay", [l.observe(observation()), len(l.observations[(N, "R")])], ["replay", 1])
    m = fresh(); m.observe(observation())
    check("18 early observation unbound", m.outcome("A"), "unknown")
    check("19 late attributable receipt recovers", [m.bind(binding()), m.outcome("A")], ["bound", "published_exact"])
    m = fresh(); m.bind(binding()); m.observe(observation(p=None))
    check("20 sent without payload", m.outcome("A"), "published_payload_unknown")
    m.observe(observation(p="edited"))
    check("21 edited payload", m.outcome("A"), "published_payload_mismatch")
    m.observe(observation())
    check("22 conflicting observed payloads", m.outcome("A"), "payload_conflict")
    m = fresh(); m.bind(binding()); m.observe(observation()); m.observe(observation(p=None))
    check("23 missing later payload cannot erase", m.outcome("A"), "published_exact")
    m = fresh(); m.bind(binding()); m.observe(observation()); m.bind(binding(r="R2"))
    check("24 second object for same attempt", m.outcome("A"), "binding_conflict")
    # Two equally authenticated, competing receipts: no first-writer privilege.
    for i, order in enumerate(permutations([binding(), binding(a="B", g="H"), observation()]), 1):
        m = fresh()
        for event in order:
            (m.bind if event[0]["kind"] == "dispatch" else m.observe)(event)
        check(f"25.{i} competing binding permutation", [m.outcome("A"), m.outcome("B")], ["binding_conflict", "binding_conflict"])
    m = fresh(); m.bind(binding()); m.observe(observation())
    # External oracle: A's trusted signer is wrong, R actually belongs to B. The
    # consumer cannot infer this absent an independent attempt/object witness.
    check("L1 authentic but false binding", m.outcome("A"), "unknown", limitation=True)
    # External oracle: early observation concerns an earlier object incarnation.
    # Same namespace/ID/payload is insufficient if remote IDs can be recycled.
    m = fresh(); m.observe(observation()); m.bind(binding())
    check("L2 remote object ID reused", m.outcome("A"), "unknown", limitation=True)
    for row in rows:
        print(json.dumps(row, sort_keys=True))
    controls = [r for r in rows if not r["limitation"]]
    limitations = [r for r in rows if r["limitation"]]
    print(json.dumps(dict(controls_met=sum(r["met"] for r in controls), controls_total=len(controls), limitations_demonstrated=sum(not r["met"] for r in limitations), limitations_total=len(limitations)), sort_keys=True))
    return 0 if all(r["met"] for r in controls) and all(not r["met"] for r in limitations) else 1


if __name__ == "__main__":
    raise SystemExit(run())
