"""Offline execution-contract development controls, standard library only.

Run from the repository root: python evaluation/rei_execution_candidate/test_execution_contract.py
Optional REI_TEST_SOURCE_ROOT selects a local source excerpt tree for bounded replay.
This extracts selected AST nodes; it is not a complete package/import or playback test.
"""
from __future__ import annotations

import ast
import asyncio
import hashlib
import json
import logging
import os
import re
import sys
import time
import unittest
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any, Dict, List, Optional
from unittest.mock import patch

ROOT = Path(os.getenv("REI_TEST_SOURCE_ROOT", str(Path(__file__).resolve().parents[2])))
BASE = ROOT / "services/rei_toei"
ORIGINAL = "sound('bd')"
INVALID = 'note("c2 e2").wrap("128")'
SUBSTITUTE = "sound('bd*2,hh*3').gain(1).fast(1)"


def extract(path, names):
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    def name(node):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            return node.name
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            return node.target.id
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            return node.targets[0].id
        return None
    selected = [node for node in tree.body if name(node) in names]
    if sorted(map(name, selected)) != sorted(names):
        raise RuntimeError(f"Missing or duplicate source nodes: {path}")
    return compile(ast.Module(body=selected, type_ignores=[]), str(path), "exec")


PIPELINE = extract(BASE / "_strudel_pipeline.py", ["KNOWN_RUNTIME_INVALID_CONSTRUCTS", "SAFE_AUDIBLE_FALLBACK_PATTERN", "_find_runtime_invalid_constructs", "_get_safe_audible_fallback_pattern", "execute_strudel_pattern"])
BRIDGE = extract(BASE / "strudel_ws_bridge.py", ["_json_response", "_handle_message"])
MODEL = extract(BASE / "_models.py", ["ExecutionResult"])


class Replay:
    def __init__(self, scenario="bridge", bridge_ok=True, direct_ok=True, invalid=False):
        self.scenario, self.bridge_ok, self.direct_ok, self.invalid = scenario, bridge_ok, direct_ok, invalid
        self.ws, self.bridge_calls, self.direct_calls, self.timeouts = [], [], [], []
        self.stale = None

    async def run(self, timeout="300", pattern_id="P-1", disabled=False):
        modules = {name: ModuleType(name) for name in (
            "services", "services.rei_toei", "services.rei_toei._models", "agents",
            "agents.strudel_mcp_agent", "websockets")}
        common = dict(dataclass=dataclass, Optional=Optional, Dict=Dict, Any=Any, List=List,
                      json=json, time=time, asyncio=asyncio, os=os, re=re, logger=logging.getLogger("rei-probe"))
        model = vars(modules["services.rei_toei._models"])
        model.update(common)
        def bridge_mcp(code):
            self.bridge_calls.append(code)
            if isinstance(self.bridge_ok, Exception):
                raise self.bridge_ok
            return self.bridge_ok
        def direct_mcp(code):
            self.direct_calls.append(code)
            if isinstance(self.direct_ok, Exception):
                raise self.direct_ok
            return self.direct_ok
        modules["agents.strudel_mcp_agent"].send_to_strudel_mcp = direct_mcp
        bridge_ns = dict(common, send_to_strudel_mcp=bridge_mcp)
        pipeline_ns = dict(common)
        replay = self
        class Socket:
            async def __aenter__(sock):
                if replay.scenario == "connect_failure":
                    raise ConnectionError("fixture pre-dispatch")
                return sock
            async def __aexit__(sock, *args):
                if replay.scenario == "close_failure":
                    raise ConnectionError("fixture close failure")
                return False
            async def send(sock, raw):
                replay.ws.append(json.loads(raw))
                if replay.scenario == "send_failure":
                    raise ConnectionError("fixture partial send")
            async def recv(sock):
                scenario = replay.scenario
                payload = replay.ws[-1]
                md = payload["metadata"].copy()
                if scenario in ("bridge", "close_failure", "capture"):
                    response = await bridge_ns["_handle_message"](json.dumps(payload))
                    if scenario == "capture":
                        replay.stale = response
                    return response
                if scenario.startswith("processed_then_"):
                    await bridge_ns["_handle_message"](json.dumps(payload))
                if scenario in ("timeout", "processed_then_timeout"):
                    raise asyncio.TimeoutError()
                if scenario == "processed_then_disconnect":
                    raise ConnectionError("fixture disconnect after processing")
                if scenario in ("malformed", "processed_then_malformed"):
                    return "not-json"
                if scenario == "null":
                    return "null"
                if scenario == "pong":
                    return '{"status":"ok","type":"pong"}'
                if scenario == "missing_metadata":
                    return '{"status":"ok","transport":"mcp-stdio"}'
                if scenario == "stale_same_pattern":
                    return replay.stale
                if scenario == "wrong_pattern":
                    md["pattern_id"] = "OTHER"
                elif scenario == "wrong_attempt":
                    md["attempt_id"] = "OTHER"
                elif scenario == "wrong_digest":
                    md["code_sha256"] = "0" * 64
                elif scenario == "missing_attempt":
                    del md["attempt_id"]
                elif scenario == "wrong_transport":
                    return json.dumps(dict(status="ok", transport="other", metadata=md))
                elif scenario == "unbound_error":
                    return '{"status":"error","error":"unbound"}'
                else:
                    raise RuntimeError(scenario)
                return json.dumps(dict(status="ok", transport="mcp-stdio", metadata=md))
        modules["websockets"].connect = lambda *a, **kw: Socket()
        pattern = SimpleNamespace(pattern_id=pattern_id, strudel_code=INVALID if self.invalid else ORIGINAL,
                                  title="Fixture", theme="Synthetic", bpm=120, duration_bars=1, generated_at="fixed")
        original_wait_for = asyncio.wait_for
        async def track_timeout(awaitable, timeout):
            self.timeouts.append(timeout)
            return await original_wait_for(awaitable, timeout)
        with patch.dict(sys.modules, modules), patch.dict(os.environ, {"STRUDEL_SAFE_FALLBACK_PATTERN":SUBSTITUTE,"STRUDEL_WS_ACK_TIMEOUT_SECONDS":timeout}), patch.object(asyncio,"wait_for",track_timeout):
            exec(MODEL, model)
            exec(BRIDGE, bridge_ns)
            exec(PIPELINE, pipeline_ns)
            return await pipeline_ns["execute_strudel_pattern"](pattern, "off" if disabled else "ws://fixture.invalid")


class ExecutionTests(unittest.IsolatedAsyncioTestCase):
    async def verify(self, scenario, outcome, calls=(1,0,0), **kwargs):
        replay = Replay(scenario, **kwargs)
        result = await replay.run(disabled=scenario == "disabled")
        self.assertEqual(result.outcome, outcome)
        self.assertIs(result.success, outcome == "acknowledged")
        self.assertEqual((len(replay.ws),len(replay.bridge_calls),len(replay.direct_calls)), calls)
        self.assertEqual(result.code_sha256, hashlib.sha256((SUBSTITUTE if replay.invalid else ORIGINAL).encode()).hexdigest())
        return replay, result

    async def test_01_positive(self):
        r, result = await self.verify("bridge", "acknowledged", (1,1,0))
        self.assertEqual(r.ws[0]["metadata"]["attempt_id"], result.attempt_id)
        self.assertIn("playback not observed", result.message)
        self.assertEqual(r.timeouts, [300.0])

    async def test_02_backend_error(self):
        await self.verify("bridge", "backend_reported_error", (1,1,0), bridge_ok=False)

    async def test_03_timeout(self):
        await self.verify("timeout", "unknown")

    async def test_04_wrong_pattern(self):
        await self.verify("wrong_pattern", "unknown")

    async def test_05_malformed(self):
        await self.verify("malformed", "unknown")

    async def test_06_direct_success(self):
        await self.verify("disabled", "acknowledged", (0,0,1))

    async def test_07_direct_error(self):
        await self.verify("disabled", "backend_reported_error", (0,0,1), direct_ok=False)

    async def test_08_substitution(self):
        r, result = await self.verify("bridge", "acknowledged", (1,1,0), invalid=True)
        self.assertTrue(result.substituted)
        self.assertIn("safe fallback", result.message)
        self.assertEqual(r.bridge_calls, [SUBSTITUTE])

    async def test_09_missing_metadata(self):
        await self.verify("missing_metadata", "unknown")

    async def test_10_pong(self):
        await self.verify("pong", "unknown")

    async def test_11_null(self):
        await self.verify("null", "unknown")

    async def test_12_connect_failure(self):
        await self.verify("connect_failure", "acknowledged", (0,0,1))

    async def test_13_processed_then_malformed(self):
        await self.verify("processed_then_malformed", "unknown", (1,1,0))

    async def test_14_processed_then_disconnect(self):
        await self.verify("processed_then_disconnect", "unknown", (1,1,0))

    async def test_15_processed_then_timeout(self):
        await self.verify("processed_then_timeout", "unknown", (1,1,0))

    async def test_16_stale_same_pattern(self):
        r = Replay("capture")
        first = await r.run()
        self.assertTrue(first.success)
        r.scenario = "stale_same_pattern"
        second = await r.run()
        self.assertNotEqual(first.attempt_id, second.attempt_id)
        self.assertEqual(second.outcome,"unknown")
        self.assertFalse(second.success)
        self.assertEqual((len(r.ws),len(r.bridge_calls),len(r.direct_calls)),(2,1,0))

    async def test_17_wrong_attempt(self):
        await self.verify("wrong_attempt", "unknown")

    async def test_18_wrong_digest(self):
        await self.verify("wrong_digest", "unknown")

    async def test_19_missing_attempt(self):
        await self.verify("missing_attempt", "unknown")

    async def test_20_wrong_transport(self):
        await self.verify("wrong_transport", "unknown")

    async def test_21_unbound_error(self):
        await self.verify("unbound_error", "unknown")

    async def test_22_send_failure(self):
        await self.verify("send_failure", "unknown")

    async def test_23_close_failure_after_ack(self):
        await self.verify("close_failure", "acknowledged", (1,1,0))

    async def test_24_bridge_exception(self):
        await self.verify("bridge", "backend_reported_error", (1,1,0), bridge_ok=RuntimeError("fixture"))

    async def test_25_direct_exception(self):
        await self.verify("disabled", "unknown", (0,0,1), direct_ok=RuntimeError("fixture"))

    async def test_26_invalid_timeout(self):
        for value in ("nan", "inf", "0", "-1", "bad"):
            with self.subTest(value=value):
                r = Replay()
                result = await r.run(timeout=value)
                self.assertEqual(result.outcome,"not_dispatched")
                self.assertFalse(result.success)
                self.assertFalse(r.ws or r.bridge_calls or r.direct_calls)

    async def test_27_timeout_override(self):
        r = Replay()
        result = await r.run(timeout="12.5")
        self.assertTrue(result.success)
        self.assertEqual(r.timeouts,[12.5])

    async def test_28_nonboolean_helper(self):
        await self.verify("bridge", "backend_reported_error", (1,1,0), bridge_ok="true")

    async def test_33_pre_dispatch_error_preserved(self):
        _, result = await self.verify("connect_failure", "backend_reported_error", (0,0,1), direct_ok=False)
        self.assertIn("fixture pre-dispatch", result.error)


class BridgeTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.calls = []
        def helper(code):
            self.calls.append(code)
            return True
        self.ns = dict(json=json, asyncio=asyncio, time=time, Dict=Dict, Any=Any,
                       logger=logging.getLogger("bridge"),send_to_strudel_mcp=helper)
        exec(BRIDGE,self.ns)

    async def reply(self,payload):
        return json.loads(await self.ns["_handle_message"](json.dumps(payload)))

    async def test_29_legacy_client(self):
        response = await self.reply(dict(type="eval",code=ORIGINAL,metadata={"song_id":"legacy"}))
        self.assertEqual(response["status"],"ok")
        self.assertEqual(response["metadata"],{"song_id":"legacy"})
        self.assertEqual(self.calls,[ORIGINAL])

    async def test_30_wrong_code_digest(self):
        response = await self.reply(dict(type="eval",code=ORIGINAL,metadata={"attempt_id":"A","code_sha256":"0"*64}))
        self.assertEqual(response["error"],"invalid_attempt_binding")
        self.assertFalse(self.calls)

    async def test_31_invalid_payload_and_metadata(self):
        for payload in (None, [], 42, {"type":"eval","code":ORIGINAL,"metadata":[]}, {"type":"eval","code":ORIGINAL,"metadata":{"attempt_id":"A"}}):
            with self.subTest(payload=payload):
                self.assertEqual((await self.reply(payload))["status"],"error")
        self.assertFalse(self.calls)

    async def test_32_replayed_dispatch_not_deduplicated(self):
        # A negative capability control: this proposal does not promise deduplication.
        payload = dict(type="eval",code=ORIGINAL,metadata={"attempt_id":"A","code_sha256":hashlib.sha256(ORIGINAL.encode()).hexdigest()})
        self.assertEqual((await self.reply(payload))["status"],"ok")
        self.assertEqual((await self.reply(payload))["status"],"ok")
        self.assertEqual(self.calls,[ORIGINAL,ORIGINAL])


if __name__ == "__main__":
    logging.disable(logging.CRITICAL)
    unittest.main(verbosity=2)
