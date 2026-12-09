#!/usr/bin/env python3
"""Offline replay of pinned SSI Booster Strudel client/bridge excerpts (MIT)."""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import logging
import os
import re
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any, Dict, List, Optional
from unittest.mock import patch

BASELINE = "c8bcac3671e02625de67f7221b59724940605ae7"
UPSTREAM = "84912b5ec1b9b2542ad038e3866813d26685a1d2"
HERE = Path(__file__).resolve().parent
SOURCES = {
    "pipeline": ("services/rei_toei/_strudel_pipeline.py", "10ed32b99bba6e97a63c25dea2f565a53d1034c5",
                 "2b815f9053245d2697814e6a922b313eb22dfc09ad9234119a70af22cc9ef41d", [(31,35),(36,39),(42,48),(51,56),(436,595)]),
    "bridge": ("services/rei_toei/strudel_ws_bridge.py", "0672547db27db1c32640e9c32d170f417e599678",
               "c352a98d87c4d50d75bd32625ae5e7d9ed814e42dc6f6b81b0652e85ae74d2b4", [(33,34),(37,75)]),
    "model": ("services/rei_toei/_models.py", "995a209b90b864b3c1b98334be0e77dd9b16e928",
              "5b1a9126bad1efb1a07df67f6fac19d218ffa6d62c436fa6b0fd38bec16db043", [(194,201)]),
}
ORIGINAL = "sound('bd')"
INVALID = 'note("c2 e2").wrap("128")'
SUBSTITUTE = "sound('bd*2,hh*3').gain(1).fast(1)"


def normalized(text):
    return "\n".join(line.rstrip() for line in text.splitlines()).rstrip("\n")


def load_sources(snapshot_only):
    sources = {}
    root = HERE.parents[1]
    for name, (path, blob, digest, ranges) in SOURCES.items():
        snippet = normalized((HERE / (name + ".txt")).read_text(encoding="utf-8"))
        if hashlib.sha256(snippet.encode()).hexdigest() != digest:
            raise RuntimeError(f"snapshot digest mismatch: {name}")
        if not snapshot_only:
            raw = (root / path).read_bytes()
            actual_blob = hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()
            if actual_blob != blob:
                raise RuntimeError(f"pinned source blob mismatch: {path}")
            lines = raw.decode("utf-8").splitlines()
            extracted = "\n\n".join(normalized("\n".join(lines[a-1:b])) for a,b in ranges)
            if extracted != snippet:
                raise RuntimeError(f"source excerpt mismatch: {path}")
        sources[name] = snippet
    return sources


# (ID, scenario, bridge result, direct stdio result, invalid pattern, baseline observation,
# proposed contract observation). Observation: (success, ws send count, bridge MCP calls,
# direct stdio calls, substitute code sent). The strict proposal allows unknown to be
# reported non-success; it does not yet require a new enum in the legacy result.
CASES = [
    ("REI-01", "bridge", True, False, False, (True,1,1,0,False), (True,1,1,0,False)),
    ("REI-02", "bridge", False, False, False, (True,1,1,0,False), (False,1,1,0,False)),
    ("REI-03", "timeout", False, False, False, (True,1,0,0,False), (False,1,0,0,False)),
    ("REI-04", "wrong_pattern", False, False, False, (True,1,0,0,False), (False,1,0,0,False)),
    ("REI-05", "malformed", False, False, False, (False,1,0,1,False), (False,1,0,0,False)),
    ("REI-06", "disabled", False, True, False, (True,0,0,1,False), (True,0,0,1,False)),
    ("REI-07", "disabled", False, False, False, (False,0,0,1,False), (False,0,0,1,False)),
    ("REI-08", "bridge", True, False, True, (True,1,1,0,True), (True,1,1,0,True)),
    ("REI-09", "missing_metadata", False, False, False, (True,1,0,0,False), (False,1,0,0,False)),
    ("REI-10", "pong", False, False, False, (True,1,0,0,False), (False,1,0,0,False)),
    ("REI-11", "null", False, False, False, (True,1,0,0,False), (False,1,0,0,False)),
    ("REI-12", "connect_failure", False, True, False, (True,0,0,1,False), (True,0,0,1,False)),
    ("REI-13", "processed_then_malformed", True, True, False, (True,1,1,1,False), (False,1,1,0,False)),
    ("REI-14", "processed_then_disconnect", True, True, False, (True,1,1,1,False), (False,1,1,0,False)),
    ("REI-15", "processed_then_timeout", True, True, False, (True,1,1,0,False), (False,1,1,0,False)),
    ("REI-16", "stale_same_pattern", False, False, False, (True,1,0,0,False), (False,1,0,0,False)),
]
FIELDS = ["success", "ws_sends", "bridge_calls", "direct_stdio_calls", "substitute_sent"]


async def run_case(case, sources):
    ident, scenario, bridge_ok, direct_ok, invalid, baseline, criterion = case
    ws, bridge_calls, direct = [], [], []
    modules = {name: ModuleType(name) for name in (
        "services", "services.rei_toei", "services.rei_toei._models", "agents",
        "agents.strudel_mcp_agent", "websockets")}
    common = dict(dataclass=dataclass, Optional=Optional, Dict=Dict, Any=Any, List=List,
                  json=json, time=time, asyncio=asyncio, os=os, re=re, logger=logging.getLogger("rei-probe"))
    # Execute the real result dataclass in a registered synthetic module.
    model_ns = vars(modules["services.rei_toei._models"])
    model_ns.update(common)
    def bridge_mcp(code):
        bridge_calls.append(code)
        return bridge_ok
    def direct_mcp(code):
        direct.append(code)
        return direct_ok
    modules["agents.strudel_mcp_agent"].send_to_strudel_mcp = direct_mcp
    bridge_ns = dict(common, send_to_strudel_mcp=bridge_mcp)
    pipeline_ns = dict(common)
    class Socket:
        async def __aenter__(self):
            if scenario == "connect_failure":
                raise ConnectionError("fixture connection failure before dispatch")
            return self
        async def __aexit__(self, *args):
            return False
        async def send(self, raw):
            ws.append(raw)
        async def recv(self):
            if scenario == "bridge":
                return await bridge_ns["_handle_message"](ws[-1])
            if scenario.startswith("processed_then_"):
                await bridge_ns["_handle_message"](ws[-1])
            if scenario in ("timeout", "processed_then_timeout"):
                raise asyncio.TimeoutError()
            if scenario == "processed_then_disconnect":
                raise ConnectionError("fixture connection loss after processing")
            if scenario in ("malformed", "processed_then_malformed"):
                return "not-json"
            if scenario == "wrong_pattern":
                return json.dumps({"status":"ok", "metadata":{"pattern_id":"P-OTHER"}})
            if scenario == "missing_metadata":
                return '{"status":"ok"}'
            if scenario == "pong":
                return await bridge_ns["_handle_message"]('{"type":"ping"}')
            if scenario == "null":
                return "null"
            if scenario == "stale_same_pattern":
                # Stipulate a prior positive reply carrying the same pattern metadata.
                return json.dumps({"status":"ok", "transport":"mcp-stdio", "metadata":json.loads(ws[-1])["metadata"]})
            raise RuntimeError(f"unknown scenario {scenario}")
    modules["websockets"].connect = lambda *a, **kw: Socket()
    pattern = SimpleNamespace(pattern_id="P-1", strudel_code=INVALID if invalid else ORIGINAL,
                              title="Fixture", theme="Synthetic", bpm=120, duration_bars=1,
                              generated_at="fixed-fixture")
    with patch.dict(sys.modules, modules), patch.dict(os.environ, {"STRUDEL_SAFE_FALLBACK_PATTERN":SUBSTITUTE}):
        for name, ns in [("model",model_ns),("bridge",bridge_ns),("pipeline",pipeline_ns)]:
            exec(compile(sources[name], name + ".txt", "exec"), ns)
        result = await pipeline_ns["execute_strudel_pattern"](pattern, "off" if scenario == "disabled" else "ws://fixture.invalid")
    sent = [json.loads(x)["code"] for x in ws] + direct
    actual = (result.success,len(ws),len(bridge_calls),len(direct),SUBSTITUTE in sent)
    # Successful substitute execution must be distinguished in the returned message.
    substitution_label = not actual[-1] or not result.success or "safe fallback" in result.message.lower()
    return dict(id=ident, scenario=scenario, bridge_ok=bridge_ok, direct_ok=direct_ok,
                invalid_pattern=invalid, observed=dict(zip(FIELDS,actual)),
                expected_baseline=dict(zip(FIELDS,baseline)), criterion=dict(zip(FIELDS,criterion)),
                baseline_reproduced=actual==baseline and substitution_label,
                contract_met=actual==criterion and substitution_label,
                message=result.message.replace(f"{result.execution_time_ms}ms", "<elapsed>ms"),
                error=result.error, bridge_codes=bridge_calls, direct_codes=direct)


async def evaluate(sources):
    return [await run_case(case,sources) for case in CASES]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--snapshot-only",action="store_true",help="verify bundled excerpt digests only, not full source blobs")
    p.add_argument("--require-contract",action="store_true",help="exit 2 for any proposed contract violation after successful baseline reproduction")
    args=p.parse_args()
    logging.disable(logging.CRITICAL)
    sources=load_sources(args.snapshot_only)
    rows=asyncio.run(evaluate(sources))
    reproduced=sum(r["baseline_reproduced"] for r in rows)
    conforming=sum(r["contract_met"] for r in rows)
    print(json.dumps(dict(schema_version=1, baseline=BASELINE, upstream=UPSTREAM,
                         source_verification="excerpt_sha256" if args.snapshot_only else "git_blob_and_excerpt_sha256",
                         python_version=sys.version.split()[0], cases=len(rows), baseline_reproduced=reproduced,
                         contract_met=conforming, contract_violations=len(rows)-conforming, results=rows),indent=2))
    if reproduced != len(rows):
        return 1
    if args.require_contract and conforming != len(rows):
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
