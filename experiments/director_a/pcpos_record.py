"""Record existing experiment files through the Linux-hosted PCP-OS MCP server.

This creates an ordinary-work register. It does not adopt ACR, commission a
review, grant a role, or run the experiments inside the native kernel.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import select
import subprocess
from typing import Any


EXPECTED_BINARY_SHA256 = "dd68d895f11fa419f5508377106d18a2beeda0676c6441c017d987b5b8aaf93a"


def _validate_response(response: dict[str, Any], expected_id: int) -> str:
    """The native server can report a refusal inside an isError=false envelope."""
    if response.get("id") != expected_id:
        raise RuntimeError("Unexpected JSON-RPC response identifier")
    result = response.get("result", {})
    text = "\n".join(item.get("text", "") for item in result.get("content", []))
    if "error" in response or result.get("isError") or text.startswith("REFUSE"):
        raise RuntimeError(f"PCP-OS refused request {expected_id}: {response}")
    return text


def record(args: argparse.Namespace) -> dict[str, Any]:
    """Read every response before the next request, then reap and record exit."""
    binary = args.binary.resolve()
    binary_digest = hashlib.sha256(binary.read_bytes()).hexdigest()
    if binary_digest != EXPECTED_BINARY_SHA256:
        raise ValueError("PCP-OS executable differs from inspected release")
    root = args.root.resolve()
    output = (root / args.output).resolve()
    output.relative_to(root)
    output.mkdir(parents=True, exist_ok=True)
    (root / args.register).resolve().relative_to(root)
    (root / args.register).parent.mkdir(parents=True, exist_ok=True)
    for path in args.artifact:
        local = (root / path).resolve()
        local.relative_to(root)
        if not local.is_file():
            raise ValueError(f"Artifact is not a regular file: {path}")
    config = {
        "PCPOS_ROOT": str(root), "PCPOS_REGISTER": args.register,
        "PCPOS_ACTOR": "director_a_ssi_experiments", "PCPOS_PRINCIPAL": "user",
        "PCPOS_METHOD": str(args.method.resolve()), "PCPOS_EDITION": "ENTERPRISE",
        "PCPOS_LINEAGE": (
            "OpenAI ChatGPT GPT-6 Astra Pro; session moniker Director A. "
            "Model-operated ordinary-work experiment recording under the user's "
            "SSI repository exploration request. Configured labels do not "
            "authenticate a human. No ACR adoption or role grant requested."
        ),
    }
    requests: list[dict[str, Any]] = []
    responses: list[dict[str, Any]] = []
    completed = False
    started = datetime.now(timezone.utc).isoformat()
    with (output / "stderr.txt").open("w", encoding="utf-8") as stderr:
        process = subprocess.Popen(
            [str(binary), "mcp"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=stderr, text=True, env={**os.environ, **config},
        )

        def call(method: str, params: dict[str, Any]) -> dict[str, Any]:
            request = {"jsonrpc": "2.0", "id": len(requests) + 1,
                       "method": method, "params": params}
            requests.append(request)
            assert process.stdin is not None and process.stdout is not None
            process.stdin.write(json.dumps(request) + "\n")
            process.stdin.flush()
            if not select.select([process.stdout], [], [], 10)[0]:
                raise TimeoutError(f"No response to {method}")
            line = process.stdout.readline()
            response = json.loads(line)
            responses.append(response)
            _validate_response(response, request["id"])
            return response

        try:
            call("initialize", {
                "protocolVersion": "2024-11-05", "capabilities": {},
                "clientInfo": {"name": "director-a-offline-experiments", "version": "1.0"},
            })
            call("tools/call", {"name": "acr_begin", "arguments": {}})
            for path in args.artifact:
                # Bind labels to the complete relative path, not just basename.
                label = f"ssi-{Path(path).stem}-{hashlib.sha256(path.encode()).hexdigest()[:12]}"
                expected = (root / path).read_bytes()
                response = call("tools/call", {"name": "acr_artifact", "arguments": {
                    "path": path, "name": label, "origin": "PRODUCED", "record": True,
                }})
                receipt = _validate_response(response, response["id"])
                if not all(part in receipt for part in (
                    "WRITTEN as event", "ARTIFACT_ADDED",
                    f"sha256 {hashlib.sha256(expected).hexdigest()}", f"size {len(expected)}\n",
                )):
                    raise RuntimeError("Artifact reply did not confirm the expected bytes were recorded")
            call("tools/call", {"name": "acr_status", "arguments": {}})
            call("tools/call", {"name": "acr_verify", "arguments": {}})
            completed = True
        finally:
            assert process.stdin is not None
            process.stdin.close()
            try:
                exit_code = process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.terminate()
                exit_code = process.wait(timeout=5)
            for name, rows in (("requests.jsonl", requests), ("responses.jsonl", responses)):
                (output / name).write_text(
                    "".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8",
                )
            observation = {
                "started_utc": started, "ended_utc": datetime.now(timezone.utc).isoformat(),
                "argv": [str(binary), "mcp"], "binary_sha256": binary_digest,
                "explicit_environment": config, "exit_code": exit_code,
                "process_reaped": process.poll() is not None,
                "requests": len(requests), "responses": len(responses),
                "all_requests_accepted": completed,
            }
            (output / "process.json").write_text(
                json.dumps(observation, indent=2) + "\n", encoding="utf-8",
            )
    if exit_code != 0:
        raise RuntimeError(f"PCP-OS server exited {exit_code}")
    return observation


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--method", type=Path, required=True)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--register", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--artifact", action="append", required=True)
    record(parser.parse_args())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
