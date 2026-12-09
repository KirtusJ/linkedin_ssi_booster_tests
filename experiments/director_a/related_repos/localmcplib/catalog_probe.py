"""Offline observations of the pinned operation catalog, without an MCP server.

Run with aiosqlite==0.22.1 and the unmodified checkout's src on sys.path.
Assertions establish the probe's observations, not an application safety claim.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import importlib.metadata
import json
import math
import platform
import sqlite3
import subprocess
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("source_root", nargs="?", type=Path, default=Path(__file__).resolve().parents[2])
ROOT = parser.parse_args().source_root.resolve()
SOURCE_SHA256 = "75b0cffa50a11c3c1bc45255ca2e28ae00280be21cb479ebd0356069c9a6d3b7"
source_path = ROOT / "src/localmcp/workflows/catalog.py"
if hashlib.sha256(source_path.read_bytes()).hexdigest() != SOURCE_SHA256:
    raise SystemExit("catalog source digest differs from the recorded baseline")
sys.path.insert(0, str(ROOT / "src"))

from localmcp.workflows.catalog import (  # noqa: E402
    OperationCatalogError,
    OperationNotFoundError,
    SQLiteOperationCatalog,
)


def encoded_float(value: float | None) -> str | float | None:
    if value is None or math.isfinite(value):
        return value
    return "NaN" if math.isnan(value) else ("Infinity" if value > 0 else "-Infinity")


async def create(catalog: SQLiteOperationCatalog, name: str) -> None:
    await catalog.create(
        operation_id=name,
        owner_uid=42,
        label="Synthetic local experiment",
        status="queued",
        request={"synthetic": True},
    )


async def observe_lease(path: Path, duration: float, *, renew: bool = False) -> dict:
    catalog = await SQLiteOperationCatalog.open(path)
    result = {"duration": encoded_float(duration), "entry": "renew" if renew else "claim"}
    try:
        await create(catalog, "lease")
        with patch("localmcp.workflows.catalog.time.time", return_value=100.0):
            if renew:
                assert await catalog.claim("lease", "worker-a", lease_seconds=10.0)
            try:
                action = catalog.renew if renew else catalog.claim
                result["accepted"] = await action("lease", "worker-a", lease_seconds=duration)
            except OperationCatalogError as exc:
                result["accepted"] = False
                result["error"] = str(exc)
            result["competing_claim_at_100"] = await catalog.claim("lease", "worker-b", lease_seconds=10.0)
        row = await catalog.get("lease")
        assert row is not None
        result["persisted_expiry_after_input"] = encoded_float(row.lease_expires)
        with patch("localmcp.workflows.catalog.time.time", return_value=111.0):
            result["competing_claim_at_111"] = await catalog.claim("lease", "worker-b", lease_seconds=10.0)
        with patch("localmcp.workflows.catalog.time.time", return_value=1_000_000_000_000.0):
            result["competing_claim_at_1e12"] = await catalog.claim("lease", "worker-c", lease_seconds=10.0)
    finally:
        await catalog.close()
    return result


async def observe_budget_and_boundaries(path: Path) -> dict:
    first = await SQLiteOperationCatalog.open(path)
    second = await SQLiteOperationCatalog.open(path)
    try:
        await create(first, "budget")
        claims = await asyncio.gather(*[
            (first if index % 2 else second).claim_tool_call("budget", 3)
            for index in range(20)
        ])
        assert sum(value is not None for value in claims) == 3
        assert sorted(value for value in claims if value is not None) == [0, 1, 2]
        row = await second.get("budget")
        assert row is not None and row.tool_calls_used == 3
        errors = []
        for identifier, owner in (("budget", 7), ("missing", 42)):
            try:
                await first.require_owned(identifier, owner)
            except OperationNotFoundError as exc:
                errors.append(str(exc))
        assert len(errors) == 2 and errors[0] == errors[1]
        await create(first, "cancel")
        await first.request_cancel("cancel")
        cancel_flag = await second.is_cancel_requested("cancel")
        remaining = await second.claim_tool_call("cancel", 2)
        assert cancel_flag and remaining == 1
    finally:
        await second.close()
        await first.close()
    reopened = await SQLiteOperationCatalog.open(path)
    try:
        row = await reopened.get("budget")
        assert row is not None and row.tool_calls_used == 3
        return {
            "connections": 2,
            "concurrent_requests": 20,
            "budget": 3,
            "successful_claims": 3,
            "denied_claims": 17,
            "persisted_used_after_reopen": row.tool_calls_used,
            "wrong_owner_and_missing_share_error": errors[0],
            "cancellation_flag_visible": cancel_flag,
            "budget_claim_after_cancel_remaining": remaining,
            "cancellation_interpretation": "Record flag; consumers must enforce cancellation before side effects.",
        }
    finally:
        await reopened.close()


async def main() -> None:
    source = ROOT / "src/localmcp/workflows/catalog.py"
    report = {
        "schema": "director-a.catalog-probe.v1",
        "generated_at": datetime.now(UTC).isoformat(),
        "repository": "https://github.com/samjd-zz/localmcplib",
        "repository_origin": "Fork of salesforce-misc/localmcplib; no authorship inference from fork owner.",
        "source_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "source_path": str(source.relative_to(ROOT)),
        "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "runtime": {"python": platform.python_version(), "sqlite": sqlite3.sqlite_version, "aiosqlite": importlib.metadata.version("aiosqlite")},
        "scope": "Linux-host direct catalog API calls against disposable local SQLite databases; no MCP server, model, network, external action, or native PCP-OS kernel execution.",
        "clock": "time.time patched to 100, 111, and 1e12 for deterministic lease arithmetic; real database reads/writes.",
    }
    with tempfile.TemporaryDirectory(prefix="director-a-catalog-") as directory:
        root = Path(directory)
        inputs = [("finite", 10.0, False), ("zero", 0.0, False), ("negative", -1.0, False), ("nan", math.nan, False), ("infinity", math.inf, False), ("negative-infinity", -math.inf, False), ("renew-nan", math.nan, True)]
        report["leases"] = {
            name: await observe_lease(root / f"{name}.sqlite3", duration, renew=renew)
            for name, duration, renew in inputs
        }
        report["catalog_controls"] = await observe_budget_and_boundaries(root / "budget.sqlite3")
    leases = report["leases"]
    assert leases["finite"]["accepted"]
    assert not leases["finite"]["competing_claim_at_100"]
    assert leases["finite"]["competing_claim_at_111"]
    for name in ("zero", "negative", "negative-infinity"):
        assert not leases[name]["accepted"] and "error" in leases[name]
    for name in ("nan", "infinity", "renew-nan"):
        assert leases[name]["accepted"]
        assert not leases[name]["competing_claim_at_1e12"]
    assert leases["nan"]["persisted_expiry_after_input"] is None
    assert leases["renew-nan"]["persisted_expiry_after_input"] is None
    print(json.dumps(report, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    asyncio.run(main())
