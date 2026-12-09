#!/usr/bin/env python3
"""Disclosed development controls for the original and stricter legacy parser.
Run with --baseline pointing to the pinned original collector, --candidate to
this candidate collector, and --export to the pinned 396-byte archived export.
No native execution or authentication is tested. Exit 0 confirms declared
candidate behavior AND two intentionally demonstrated limits, not release.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile

BASE = "92d016ab21e1b8329a37e67fa985d58eda5fe534"
ORIGINAL = "18d1df1c3773ab0d0f8681189bf9d9e194b4e87a"
EXPORT_SHA = "147204df33772432c742601ed62c6a5e79dd01da5887c94a43d3722b87eaaf4d"
B = "REI_EXPORT_BEGIN\n"
E = "\nREI_EXPORT_END\n"
V = "REI_ACTION export_verified template=async_await_01 bpm=147 mood=aggressive_technical\n"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


def got(module, log):
    try:
        return module.extract(log)
    except ValueError:
        return None


def summary(value):
    if value is None:
        return None
    b = value.encode('utf-8')
    return {"bytes": len(b), "sha256": hashlib.sha256(b).hexdigest()}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--baseline', type=Path, required=True)
    p.add_argument('--candidate', type=Path, required=True)
    p.add_argument('--export', type=Path, required=True)
    args = p.parse_args()
    b = args.baseline.read_bytes()
    assert hashlib.sha1(f'blob {len(b)}\0'.encode()+b).hexdigest() == ORIGINAL
    archived = args.export.read_bytes()
    assert hashlib.sha256(archived).hexdigest() == EXPORT_SHA and len(archived) == 396
    payload = archived.decode('utf-8')
    old, new = load('original_capture', args.baseline), load('candidate_capture', args.candidate)
    def frame(body=payload, status=V):
        return B+body+E+status
    other = payload.replace('147', '142')
    v2 = V.replace('147', '142')
    normal = frame()
    fail = frame(status=V.replace('export_verified', 'export_failed'))
    cases = [
        ('01 archived record content', normal, payload),
        ('02 CRLF record', normal.replace('\n','\r\n'), payload),
        ('03 last complete consistent record', normal+frame(other,v2), other),
        ('04 failed completion only', fail, None),
        ('05 truncated payload only', B+payload[:50], None),
        ('06 later failed attempt preserves historical success', normal+fail, payload),
        ('07 nested start resynchronizes without joining', B+'partial\n'+normal, payload),
        ('08 embedded start not a frame', 'prefix '+normal, None),
        ('09 malformed completion', frame(status='REI_ACTION export_verified nonsense\n'), None),
        ('10 wrong template in body', frame(payload.replace('async_await_01','wrong_template')), None),
        ('11 wrong tempo in body', frame(other), None),
        ('12 wrong mood in body', frame(payload.replace('aggressive_technical','other_mood')), None),
        ('13 wrong tempo command only', frame(payload.replace('setcpm(147 / 4);','setcpm(142 / 4);')), None),
        ('14 truncated completion without LF', normal.rstrip('\n'), None),
        ('15 intervening noncompletion line', frame(status='unrelated\n'+V), None),
        ('16 no prepared-pattern header', frame('arbitrary\n'), None),
        ('17 over native payload bound', frame(payload+('x'*4096)+'\n'), None),
        ('18 empty pattern body', frame(payload.split('stack(')[0]), None),
        ('19 later incomplete frame preserves historical success', normal+B+'partial', payload),
        ('20 valid next frame after end without completion', B+payload+E+normal, payload),
        ('21 embedded end marker does not finish record', frame(payload+'prefix REI_EXPORT_END\n'), payload+'prefix REI_EXPORT_END\n'),
        ('22 inconsistent source format', frame(payload.replace('84912b5ec1b9b2542ad038e3866813d26685a1d2','unknown')), None),
        ('23 mixed source line endings with bare CR', frame(payload.replace('sound(', 'sou\rnd(', 1)), None),
        ('24 completion tempo outside bounds', frame(payload.replace('147','201'),V.replace('147','201')), None),
        ('25 actual standalone failed action retains history', normal+V.replace('export_verified','export_failed'), payload),
        ('26 actual standalone refused action retains history', normal+V.replace('export_verified','export_refused'), payload),
    ]
    rows=[]
    for case, log, expected in cases:
        before, after = got(old,log), got(new,log)
        _, rejects = new.scan(log)
        rows.append(dict(case=case, expected=summary(expected), baseline=summary(before), candidate=summary(after), baseline_met=before==expected, candidate_met=after==expected, rejected_frames=len(rejects)))
    accepted, rejected = new.scan(normal+B+'partial')
    assert len(accepted)==1 and len(rejected)==1
    assert accepted[0].begin_line==1 and accepted[0].completion_line < rejected[0].begin_line
    for action in ('export_failed', 'export_refused'):
        a, r = new.scan(normal+V.replace('export_verified',action))
        assert len(a)==1 and len(r)==1 and r[0].begin_line==r[0].end_line
    # The v1 guest record supplies no attempt identity or expected content hash.
    # These adverse fixtures intentionally fail a stronger provenance criterion.
    altered = payload.replace('gain(0.7)', 'gain(0.9)', 1)
    limits = [
        {'case':'L1 structurally valid content substitution','expected':None,'observed':summary(got(new,frame(altered))), 'limitation_demonstrated':got(new,frame(altered))==altered},
        {'case':'L2 replay of a complete prior frame','expected':None,'observed':summary(got(new,normal)), 'limitation_demonstrated':got(new,normal)==payload},
    ]
    # Exercise actual CLI capture and its no-overwrite behavior in a temp directory.
    with tempfile.TemporaryDirectory() as d:
        root = Path(d); log = root/'serial.log'; out = root/'new.strudel'
        log.write_bytes((normal+V.replace('export_verified','export_failed')+B+'partial').replace('\n','\r\n').encode())
        cmd = [sys.executable, str(args.candidate.resolve()), str(log), str(out)]
        first = subprocess.run(cmd, capture_output=True, text=True)
        second = subprocess.run(cmd, capture_output=True, text=True)
        cli = {'first_exit':first.returncode,'second_exit':second.returncode,'exact_bytes':out.read_bytes()==archived,'historical_warning':'Rejected frame' in first.stdout and 'historical lines' in first.stdout,'no_overwrite':second.returncode!=0 and out.read_bytes()==archived}
    result = {'baseline_revision':BASE,'baseline_blob':ORIGINAL,'archive_export_sha256':EXPORT_SHA,'checks':rows,'limitations':limits,'cli':cli,'counts':{'baseline_met':sum(r['baseline_met'] for r in rows),'candidate_met':sum(r['candidate_met'] for r in rows),'total':len(rows),'limitations_demonstrated':sum(r['limitation_demonstrated'] for r in limits)}}
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if all(r['candidate_met'] for r in rows) and all(r['limitation_demonstrated'] for r in limits) and cli['first_exit']==0 and cli['exact_bytes'] and cli['historical_warning'] and cli['no_overwrite'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
