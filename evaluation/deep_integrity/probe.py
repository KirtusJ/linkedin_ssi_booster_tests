#!/usr/bin/env python3
"""Disclosed source-excerpt controls; no external service or GPU is used."""
import asyncio
import hashlib
import json
import logging
import os
import platform
import tempfile
import uuid
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from enum import Enum
from pathlib import Path
from threading import Lock
from types import SimpleNamespace
from typing import Any, Dict, Generator, List, Optional
from unittest.mock import patch

import sqlalchemy as sa
from sqlalchemy import Column, String, Text, TIMESTAMP, JSON, func, create_engine, select
from sqlalchemy.orm import Session, declarative_base

HERE = Path(__file__).resolve().parent
PINS = {
    'gpu': '07d96f60f04baac6208c1fc1a6f1abb0fd192849618382deda4fa2d8c3c0cfa8',
    'gpu_model': '01fe2a55effddf0d4d5cd9de20a12ff4f8b0b1c95550d6e8d576330c65b5c61d',
    'db': 'c85f676846852eda359bf43270635ce7e8f1c850bbdf2e91fe1a496bfea20dde',
    'db_repo': '309c62b4ed2f1445406826c986a9d1f1c67819a4c7103b0c0344d34bf899fffa',
    'db_model': '07aa459ba06fd844807fe38a890b7c46785e169137dee47711d55903bb2e6d0b',
    'suno': 'd0b0543c57a9519b7b47213fa63511ff076eb517a9508f1f0b618247834ac366',
    'suno_submit': '3c914d85df1bfa96ff7862ac488f22a03fbdb71be305ca10cdff4a060b9ab799',
    'suno_model': 'b60fe58e109a7c78dc8f86074788b09df3921dabd978d173b9090406f5d17dea',
    'storage': '859a9d21b0fb7aef6ee73bae61f0db0619a774fb0c5dfdb24e022b158fcdef57',
}
rows = []
logging.disable(logging.CRITICAL)


def source(name):
    data = (HERE / 'sources' / (name + '.txt')).read_bytes()
    if hashlib.sha256(data).hexdigest() != PINS[name]:
        raise RuntimeError('source hash mismatch: ' + name)
    if name == 'db_model':
        # Independently compared the connector's excerpt length and FNV-1a.
        h = 2166136261
        for c in data.decode():
            h = ((h ^ ord(c)) * 16777619) & 0xffffffff
        if len(data) != 749 or h != 0x74f2f90c:
            raise RuntimeError('db model source-origin check failed')
    return data.decode('utf-8')


def run_source(name, ns, prefix=''):
    exec(compile(prefix + source(name), name + '.txt', 'exec'), ns)


def observe(case, observed, baseline, criterion):
    if observed != baseline:
        raise AssertionError(f'{case}: expected baseline {baseline!r}; observed {observed!r}')
    rows.append({'case': case, 'observed': observed, 'proposed_criterion': criterion,
                 'baseline_reproduced': True, 'criterion_met': observed == criterion})


def gpu():
    # Replace only sleeping; state transitions use the real lock and methods.
    ns = dict(UTC=UTC, datetime=datetime, dataclass=dataclass, field=field, Enum=Enum,
              Optional=Optional, Generator=Generator, Lock=Lock, uuid=uuid,
              time=SimpleNamespace(sleep=lambda _: None), contextmanager=contextmanager,
              logger=logging.getLogger('gpu'))
    run_source('gpu_model', ns)
    run_source('gpu', ns, 'class GPUOrchestrator:\n')
    O, P = ns['GPUOrchestrator'], ns['GPUPolicy']
    def grant(o, name):
        return o.request_flux_slot(name, 1)[0].value
    o = O(P())
    observe('GPU-01 idle grant', grant(o, 'F'), 'allowed', 'allowed')
    observe('GPU-02 occupied FLUX blocks second', grant(o, 'G'), 'text_only', 'text_only')
    o.release_flux_slot('wrong')
    observe('GPU-03 wrong release preserves owner', grant(o, 'G'), 'text_only', 'text_only')
    o.release_flux_slot('F')
    observe('GPU-04 release enables next', grant(o, 'G'), 'allowed', 'allowed')
    o = O(P()); o.mark_ollama_start('A')
    observe('GPU-05 Ollama blocks FLUX', grant(o, 'F'), 'text_only', 'text_only')
    o.mark_ollama_done('A')
    observe('GPU-06 matching done enables FLUX', grant(o, 'F'), 'allowed', 'allowed')
    o = O(P()); o.mark_ollama_start('A'); o.mark_ollama_start('B'); o.mark_ollama_done('A')
    observe('GPU-07 completion of A while B remains active', grant(o, 'F'), 'allowed', 'text_only')
    o = O(P()); o.mark_ollama_start('B'); o.mark_ollama_done('unknown')
    observe('GPU-08 unknown completion while B active', grant(o, 'F'), 'allowed', 'text_only')
    o = O(P()); grant(o, 'F'); o.mark_ollama_start('A'); o.mark_ollama_done('A')
    observe('GPU-09 first FLUX not released after Ollama lifecycle', grant(o, 'G'), 'allowed', 'text_only')
    # Disabled policy intentionally bypasses; preserve as a scope control, not a defect.
    o = O(P(ollama_first=False)); o.mark_ollama_start('A')
    observe('GPU-10 explicit policy bypass', grant(o, 'F'), 'allowed', 'allowed')


def database():
    # Same ExtractedFact column declarations, with JSON used for SQLite, as the
    # repository JSONType does on non-PostgreSQL. No external database.
    Base = declarative_base()
    ns = dict(Base=Base, Column=Column, String=String, Text=Text, TIMESTAMP=TIMESTAMP,
              JSONType=JSON, func=func, Session=Session, Any=Any, Dict=Dict,
              List=List, Optional=Optional, datetime=datetime, logger=logging.getLogger('db'))
    for name in ('db_model', 'db_repo', 'db'):
        run_source(name, ns)
    Model, writer = ns['ExtractedFact'], ns['write_extracted_knowledge_to_db']
    def batch(seed, ids):
        engine = create_engine('sqlite:///:memory:')
        Base.metadata.create_all(engine)
        try:
            with Session(engine) as session:
                if seed:
                    writer(session, {'facts': [{'id': x, 'statement': x} for x in seed]})
                count = writer(session, {'facts': [{'id': x, 'statement': x} for x in ids]})
                actual = sorted(session.scalars(select(Model.id)).all())
                return {'reported_new': count, 'durable_ids': actual}
        finally:
            engine.dispose()
    observe('DB-01 unique batch', batch([], ['A', 'B']),
            {'reported_new': 2, 'durable_ids': ['A','B']}, {'reported_new': 2, 'durable_ids': ['A','B']})
    observe('DB-02 duplicate preexisting first', batch(['D'], ['D','A']),
            {'reported_new': 1, 'durable_ids': ['A','D']}, {'reported_new': 1, 'durable_ids': ['A','D']})
    observe('DB-03 duplicate preexisting middle', batch(['D'], ['A','D','B']),
            {'reported_new': 2, 'durable_ids': ['B','D']}, {'reported_new': 2, 'durable_ids': ['A','B','D']})
    observe('DB-04 duplicate within batch', batch([], ['A','A','B']),
            {'reported_new': 2, 'durable_ids': ['B']}, {'reported_new': 2, 'durable_ids': ['A','B']})
    observe('DB-05 duplicate preexisting last', batch(['D'], ['A','B','D']),
            {'reported_new': 2, 'durable_ids': ['D']}, {'reported_new': 2, 'durable_ids': ['A','B','D']})


async def suno():
    # Stubs are all in memory; actual HTTP function is never loaded.
    prompt = SimpleNamespace(title='Fixture', suno_prompt='style', metadata={}, lyrics='synthetic')
    def ns_for(responses):
        calls = []
        def request(method, url, headers, payload, params):
            calls.append(method)
            if not responses:
                raise RuntimeError('fixture responses exhausted')
            return responses.pop(0)
        ns = dict(dataclass=dataclass, Optional=Optional, List=List, Dict=Dict, Any=Any,
                  os=os, asyncio=asyncio, logger=logging.getLogger('suno'), datetime=datetime,
                  SunoPrompt=SimpleNamespace, _request_json=request)
        for name in ('suno_model','suno','suno_submit'):
            run_source(name, ns)
        return ns, calls
    def status(task, state, tracks):
        return (200, {'code': 200, 'data': {'taskId': task, 'status': state, 'response': {'sunoData': tracks}}})
    track_a = {'title':'A','audioUrl':'https://example.invalid/a.mp3'}
    track_b = {'title':'B','audioUrl':'https://example.invalid/b.mp3'}
    async def query(response):
        ns,calls = ns_for([response]); t = (await ns['query_status_api'](['A'],api_key='fixture'))[0]
        return {'id':t.id,'status':t.status,'audio':t.audio_url,'calls':calls}
    observe('SUNO-01 matching success', await query(status('A','SUCCESS',[track_a])),
            {'id':'A','status':'complete','audio':track_a['audioUrl'],'calls':['GET']},
            {'id':'A','status':'complete','audio':track_a['audioUrl'],'calls':['GET']})
    observe('SUNO-02 wrong task relabeled', await query(status('B','SUCCESS',[track_b])),
            {'id':'A','status':'complete','audio':track_b['audioUrl'],'calls':['GET']},
            {'id':'A','status':'unknown','audio':None,'calls':['GET']})
    observe('SUNO-03 success with no tracks', await query(status('A','SUCCESS',[])),
            {'id':'A','status':'complete','audio':None,'calls':['GET']},
            {'id':'A','status':'unknown','audio':None,'calls':['GET']})
    observe('SUNO-04 documented pending', await query(status('A','FIRST_SUCCESS',[track_a])),
            {'id':'A','status':'pending','audio':track_a['audioUrl'],'calls':['GET']},
            {'id':'A','status':'pending','audio':track_a['audioUrl'],'calls':['GET']})
    observe('SUNO-05 documented failure', await query(status('A','GENERATE_AUDIO_FAILED',[])),
            {'id':'A','status':'error','audio':None,'calls':['GET']},
            {'id':'A','status':'error','audio':None,'calls':['GET']})
    ns,calls = ns_for([(200,{'code':200,'data':{'taskId':None}})])
    task = await ns['submit_to_suno'](prompt,api_key='fixture')
    observe('SUNO-06 null ID accepted', {'id':task.id,'status':task.status,'calls':calls},
            {'id':None,'status':'submitted','calls':['POST']},
            {'id':None,'status':'unknown','calls':['POST']})
    ns,calls = ns_for([(200,{'code':200,'data':{'taskId':'A'}}), status('A','SUCCESS',[track_a])])
    task = await ns['submit_to_suno'](prompt,wait_for_completion=True,api_key='fixture')
    observe('SUNO-07 complete before deadline', {'status':task.status,'calls':calls},
            {'status':'complete','calls':['POST','GET']}, {'status':'complete','calls':['POST','GET']})
    # Deterministic clock: first status is pending, then elapsed is the cap.
    # The final query observes success; current code raises a timeout regardless.
    ns,calls = ns_for([(200,{'code':200,'data':{'taskId':'A'}}),status('A','PENDING',[]),status('A','SUCCESS',[track_a])])
    ticks = iter([datetime(2026,12,8), datetime(2026,12,8)+timedelta(seconds=1)])
    ns['datetime'] = SimpleNamespace(now=lambda:next(ticks))
    try:
        t = await ns['submit_to_suno'](prompt,wait_for_completion=True,api_key='fixture',poll_interval_seconds=0,max_wait_seconds=1)
        result = {'returned':t.status,'calls':calls}
    except TimeoutError as exc:
        result = {'returned':'timeout','final_status_in_error':'complete' if 'Final status: complete.' in str(exc) else 'other','calls':calls}
    observe('SUNO-08 terminal observation at deadline',result,
            {'returned':'timeout','final_status_in_error':'complete','calls':['POST','GET','GET']},
            {'returned':'complete','calls':['POST','GET','GET']})


def storage():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        cfg = SimpleNamespace(flux_subdir='images',stories_subdir='stories')
        def getdir(part,create=True):
            p = root/part
            if create:p.mkdir(parents=True,exist_ok=True)
            return p
        ns = dict(FluxCapacitorConfig=SimpleNamespace,Path=Path,Optional=Optional,Dict=Dict,Any=Any,
                  hashlib=hashlib,json=json,UTC=UTC,datetime=datetime,
                  get_generated_content_dir=getdir,logger=logging.getLogger('storage'))
        run_source('storage',ns)
        ns['_timestamp'] = lambda:'20261208_180000'
        def save(text,req):return ns['save_story_artifact'](text,req,'console','linkedin',None,None,None,cfg)
        a = save('first','A')
        observe('STORE-01 valid story and sidecar', [a[2],Path(a[0]).read_text(),Path(a[1]).exists()], ['saved','first',True], ['saved','first',True])
        b = save('second','B')
        observe('STORE-02 distinct request identity', a[0]!=b[0], True, True)
        c = save('changed','A')
        observe('STORE-03 same identity conflicting content', {'status':c[2],'same_path':c[0]==a[0],'original_text':Path(a[0]).read_text()},
                {'status':'saved','same_path':True,'original_text':'changed'},
                {'status':'conflict','same_path':True,'original_text':'first'})
        dst = ns['build_story_path']('C','linkedin',cfg)
        original = Path.write_text
        def fail_sidecar(self,*a,**kw):
            if self.suffix=='.json':raise OSError('fixture sidecar failure')
            return original(self,*a,**kw)
        with patch.object(Path,'write_text',fail_sidecar):
            failure=save('partial','C')
        observe('STORE-04 sidecar error returns failure but leaves orphan',{'status':failure[2],'story_exists':dst.exists(),'returned_path':failure[0] is not None},
                {'status':'failed','story_exists':True,'returned_path':False},
                {'status':'failed','story_exists':False,'returned_path':False})
        observe('STORE-05 blank story skipped',list(save(' ','D')),[None,None,'skipped'],[None,None,'skipped'])


def main():
    for name in PINS:source(name)
    gpu();database();asyncio.run(suno());storage()
    print(json.dumps({'baseline':'84912b5ec1b9b2542ad038e3866813d26685a1d2',
                      'python':platform.python_version(),'sqlalchemy':sa.__version__,
                      'source_sha256':PINS,'cases':len(rows),'baseline_reproduced':len(rows),
                      'proposed_criteria_met':sum(r['criterion_met'] for r in rows),
                      'observations':rows},indent=2,sort_keys=True))


if __name__=='__main__':main()
