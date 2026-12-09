#!/usr/bin/env python3
"""Disclosed development controls; no native app, network, or real readback."""
import itertools
import json
from pathlib import Path
import sqlite3
import tempfile

from verify import Verifier, sha

R = '1' * 32
S = '2' * 32
A = 'a' * 32
B = 'b' * 32
C = 'c' * 32
ELF = 'e' * 64
P = b'prepared offline\n'
Q = b'changed content\n'


def record(phase, run=R, attempt=A, payload=P, **kw):
    d = dict(v=2, run=run, attempt=attempt, phase=phase)
    if phase in ('prepared', 'readback'):
        d.update(bytes=len(payload), sha256=sha(payload))
    if phase == 'prepared':
        d['payload_hex'] = payload.hex()
    d.update(kw)
    return (json.dumps(d, sort_keys=True) + '\n').encode()


def main():
    rows = []
    def check(name, got, expected, limitation=False):
        rows.append(dict(case=name, observed=got, expected=expected, met=got == expected, limitation=limitation))
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        def fresh(name):
            v = Verifier(root / name)
            assert v.register_run(R, 'stream-one', ELF, ELF) == 'registered'
            assert v.issue(R, A, P) == 'issued'
            return v
        v = fresh('one.db')
        check('01 run replay', v.register_run(R,'stream-one',ELF,ELF), 'replay')
        check('02 mismatching loader identity', v.register_run(S,'stream-two',ELF,'f'*64), 'invalid')
        check('03 stream reuse', v.register_run(S,'stream-one',ELF,ELF), 'conflict')
        check('04 attempt replay', v.issue(R,A,P), 'replay')
        check('05 attempt reused with changed payload', v.issue(R,A,Q), 'conflict')
        check('06 no registered run', v.issue(S,C,P), 'invalid')
        check('07 no observation', v.outcome(A), 'unknown')
        check('08 unregistered attempt', v.ingest('stream-one',record('prepared',attempt=B)), 'unattributable')
        check('09 wrong capture stream', v.ingest('other',record('prepared')), 'unattributable')
        check('10 wrong run', v.ingest('stream-one',record('prepared',run=S)), 'unattributable')
        check('11 truncated frame', v.ingest('stream-one',record('prepared')[:-1]), 'invalid')
        check('12 duplicate JSON key', v.ingest('stream-one',record('prepared').replace(b'{',b'{"v":2,',1)), 'invalid')
        check('13 version confusion', v.ingest('stream-one',record('prepared',v=True)), 'invalid')
        check('14 declared length mismatch', v.ingest('stream-one',record('prepared',bytes=len(P)+1)), 'invalid')
        check('15 body digest mismatch', v.ingest('stream-one',record('prepared',sha256=sha(Q))), 'invalid')
        check('16 concatenated records', v.ingest('stream-one',record('prepared')+record('readback')), 'invalid')
        check('17 unknown status', v.ingest('stream-one',record('complete')), 'invalid')
        check('18 prepared alone', [v.ingest('stream-one',record('prepared')),v.outcome(A)], ['recorded','unknown'])
        check('19 prepared replay', v.ingest('stream-one',record('prepared')), 'replay')
        check('20 matching readback report', [v.ingest('stream-one',record('readback')),v.outcome(A)], ['recorded','reported_readback_exact'])
        check('21 duplicate completion', v.ingest('stream-one',record('readback')), 'replay')
        v.close(); v=Verifier(root/'one.db')
        check('22 restart preserves receipt and deduplication', [v.outcome(A),v.ingest('stream-one',record('readback'))], ['reported_readback_exact','replay'])
        check('23 new attempt does not inherit old report', [v.issue(R,B,P),v.ingest('stream-one',record('readback')),v.outcome(B)], ['issued','replay','unknown'])
        check('24 late contradictory failure invalidates positive', [v.ingest('stream-one',record('failed')),v.outcome(A)], ['recorded','conflict'])
        v.close()
        v=fresh('other.db'); v.ingest('stream-one',record('readback'))
        check('25 completion alone', v.outcome(A), 'unknown')
        v.ingest('stream-one',record('prepared'))
        check('26 delayed matching prepared report', v.outcome(A), 'reported_readback_exact'); v.close()
        v=fresh('changed.db'); v.ingest('stream-one',record('prepared',payload=Q)); v.ingest('stream-one',record('readback',payload=Q))
        check('27 self-consistent substituted payload', v.outcome(A), 'payload_mismatch'); v.close()
        v=fresh('mismatch.db'); v.ingest('stream-one',record('prepared')); v.ingest('stream-one',record('readback',payload=Q))
        check('28 mismatching readback digest', v.outcome(A), 'payload_mismatch'); v.close()
        for i, order in enumerate(itertools.permutations([record('prepared'),record('readback'),record('readback',payload=Q)]),1):
            v=fresh(f'conflict-{i}.db')
            for item in order: v.ingest('stream-one',item)
            check(f'29.{i} conflicting readback arrival order', v.outcome(A), 'conflict'); v.close()
        v=fresh('negative.db'); v.ingest('stream-one',record('refused'))
        check('30 attributable refusal report', v.outcome(A), 'reported_refused'); v.close()
        v=fresh('max.db'); maximum=b'x'*4096; v.issue(R,B,maximum)
        check('31 native size boundary', [v.ingest('stream-one',record('prepared',attempt=B,payload=maximum)),v.ingest('stream-one',record('readback',attempt=B,payload=maximum)),v.outcome(B)], ['recorded','recorded','reported_readback_exact'])
        check('32 oversized payload', v.ingest('stream-one',record('prepared',attempt=B,payload=b'x'*4097)), 'invalid'); v.close()
        v=fresh('write-fail.db'); v.ingest('stream-one',record('prepared'))
        v.db.execute("CREATE TRIGGER deny_event BEFORE INSERT ON events BEGIN SELECT RAISE(ABORT, 'fixture write failure'); END")
        raised=False
        try: v.ingest('stream-one',record('readback'))
        except sqlite3.IntegrityError: raised=True
        check('33 failed transaction does not settle', [raised,v.outcome(A)], [True,'unknown']); v.close()
        # Oracle says no guest write or readback took place. Identical records from
        # the assigned stream cannot distinguish a lying producer from a true one.
        v=fresh('false.db'); v.ingest('stream-one',record('prepared')); v.ingest('stream-one',record('readback'))
        check('L1 invented readback from assigned producer',v.outcome(A),'unknown',True); v.close()
        # Oracle says observer mislabels an old captured record as belonging to a
        # fresh run/attempt. The unkeyed JSON fields are editable by that observer.
        v=fresh('relabel.db'); v.register_run(S,'stream-two',ELF,ELF); v.issue(S,B,P)
        for item in (record('prepared'),record('readback')):
            edited=item.replace(R.encode(),S.encode()).replace(A.encode(),B.encode())
            v.ingest('stream-two',edited)
        check('L2 relabelled replay at compromised capture boundary',v.outcome(B),'unknown',True); v.close()
    for row in rows: print(json.dumps(row,sort_keys=True))
    controls=[r for r in rows if not r['limitation']]; limits=[r for r in rows if r['limitation']]
    print(json.dumps(dict(controls_met=sum(r['met'] for r in controls),controls_total=len(controls),limitations_demonstrated=sum(not r['met'] for r in limits),limitations_total=len(limits)),sort_keys=True))
    return 0 if all(r['met'] for r in controls) and all(not r['met'] for r in limits) else 1


if __name__ == '__main__':
    raise SystemExit(main())
