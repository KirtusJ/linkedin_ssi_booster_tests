#!/usr/bin/env python3
"""Development-only, in-memory reference contract; not an SSI Booster patch.
Run: python ssi_identity_contract_prototype.py
The caller supplies attributable observations; this does not authenticate them.
"""
from dataclasses import dataclass, field
import hashlib
import json


def digest(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


@dataclass(frozen=True)
class Candidate:
    article_id: str
    channel: str
    payload_sha256: str


@dataclass
class Ledger:
    candidates: dict = field(default_factory=dict)
    bindings: dict = field(default_factory=dict)
    owners: dict = field(default_factory=dict)
    observations: dict = field(default_factory=dict)
    conflicts: set = field(default_factory=set)

    def register(self, generation, article, channel, payload):
        if not all((generation, article, channel)):
            return 'invalid'
        record = Candidate(article, channel, digest(payload))
        if generation in self.candidates:
            if self.candidates[generation] == record:
                return 'replay'
            self.conflicts.add(('generation', generation, record))
            return 'conflict'
        self.candidates[generation] = record
        return 'registered'

    def bind(self, generation, channel, remote_id):
        if generation not in self.candidates or not remote_id or not channel:
            return 'invalid'
        if self.candidates[generation].channel != channel:
            return 'conflict'
        key = (channel, remote_id)
        if generation in self.bindings:
            if self.bindings[generation] == key:
                return 'replay'
            self.conflicts.add(('binding', generation, key))
            return 'conflict'
        if key in self.owners:
            self.conflicts.add(('owner', generation, key))
            return 'conflict'
        self.bindings[generation] = key
        self.owners[key] = generation
        return 'bound'

    def observe(self, channel, remote_id, status, payload=None):
        # Non-SENT and missing-ID observations cannot establish publication.
        if not channel or not remote_id:
            return 'invalid'
        if status != 'SENT':
            return 'unknown'
        key = (channel, remote_id)
        observed = None if payload is None else digest(payload)
        values = self.observations.setdefault(key, set())
        if observed in values:
            return 'replay'
        values.add(observed)
        return 'observed'

    def outcome(self, generation):
        # No time-based inference, fuzzy association, or inferred rejection.
        if generation not in self.bindings:
            return 'unknown'
        values = self.observations.get(self.bindings[generation], set())
        if not values:
            return 'unknown'
        known = values - {None}
        if len(known) > 1:
            return 'payload_conflict'
        if not known:
            return 'published_payload_unknown'
        if self.candidates[generation].payload_sha256 in known:
            return 'published_exact'
        return 'published_payload_mismatch'


def run():
    results = []
    def check(case, got, want):
        results.append(dict(case=case, observed=got, expected=want, met=got == want))
    def one():
        l = Ledger()
        l.register('a', 'article', 'linkedin', 'Alpha supports encryption.')
        return l
    a = one()
    check('01 exact registration replay', [a.register('a','article','linkedin','Alpha supports encryption.'),len(a.candidates)], ['replay',1])
    check('02 conflicting generation reuse', [a.register('a','article','x','Beta uses Rust.'),a.candidates['a'].channel], ['conflict','linkedin'])
    check('03 first binding', a.bind('a','linkedin','L'), 'bound')
    check('04 identical binding replay', a.bind('a','linkedin','L'), 'replay')
    check('05 different ID cannot overwrite', [a.bind('a','linkedin','X'),a.bindings['a'][1]], ['conflict','L'])
    check('06 blank ID cannot erase', [a.bind('a','linkedin',''),a.bindings['a'][1]], ['invalid','L'])
    check('07 unknown generation', a.bind('missing','linkedin','Q'), 'invalid')
    a.register('b','article','x','Beta uses Rust.')
    check('08 wrong channel refused', a.bind('b','linkedin','L'), 'conflict')
    a.register('c','article','linkedin','Different text.')
    check('09 second owner refused', a.bind('c','linkedin','L'), 'conflict')
    a.bind('b','x','X')
    check('10 non-SENT remains unknown', [a.observe('linkedin','L','SCHEDULED'),a.outcome('a')], ['unknown','unknown'])
    check('11 observation settles only bound generation', [a.observe('linkedin','L','SENT','Alpha supports encryption.'),a.outcome('a'),a.outcome('b'),a.outcome('c')], ['observed','published_exact','unknown','unknown'])
    check('12 duplicate delivery idempotent', [a.observe('linkedin','L','SENT','Alpha supports encryption.'),len(a.observations[('linkedin','L')])], ['replay',1])
    b = one()
    b.observe('linkedin','L','SENT','Alpha supports encryption.')
    check('13 early observation remains unlinked', b.outcome('a'), 'unknown')
    b.bind('a','linkedin','L')
    check('14 late exact binding recovers', b.outcome('a'), 'published_exact')
    c = one(); c.bind('a','linkedin','L')
    c.observe('x','L','SENT','Alpha supports encryption.')
    check('15 other channel cannot settle', c.outcome('a'), 'unknown')
    check('16 unavailable history leaves pending', c.outcome('a'), 'unknown')
    c.observe('linkedin','L','SENT')
    check('17 missing payload is explicit', c.outcome('a'), 'published_payload_unknown')
    c.observe('linkedin','L','SENT','Alpha does not support encryption.')
    check('18 edited payload is not exact', c.outcome('a'), 'published_payload_mismatch')
    c.observe('linkedin','L','SENT','Alpha supports encryption.')
    check('19 incompatible payload observations remain visible', [c.outcome('a'),len(c.observations[('linkedin','L')]-{None})], ['payload_conflict',2])
    d = one(); d.bind('a','linkedin','L')
    d.observe('linkedin','L','SENT','Alpha supports encryption.')
    d.observe('linkedin','L','SENT')
    check('20 missing later payload cannot erase known payload', d.outcome('a'), 'published_exact')
    for row in results:
        print(json.dumps(row,sort_keys=True))
    print(json.dumps({'met':sum(r['met'] for r in results),'total':len(results),'scope':'in-memory development prototype'},sort_keys=True))
    return 0 if all(r['met'] for r in results) else 1


if __name__ == '__main__':
    raise SystemExit(run())
