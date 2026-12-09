"""Execute exposed development controls against byte-verified pinned full sources."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory
from typing import Any

PINS = {
    "baseline": "84912b5ec1b9b2542ad038e3866813d26685a1d2",
    "candidate": "99690253a348b078d59b2e53ad2a4ff3b58aabd5",
}


def git(repository: Path, *arguments: str) -> bytes:
    return subprocess.check_output(["git", "-C", str(repository), *arguments])


def extract_verified(repository: Path, commit: str, destination: Path) -> dict[str, Any]:
    resolved = git(repository, "rev-parse", commit).decode().strip()
    if resolved != commit:
        raise ValueError("Commit did not resolve to the declared source pin")
    archive = git(repository, "archive", "--format=tar", commit, "services", "LICENSE")
    with tarfile.open(fileobj=io.BytesIO(archive)) as bundle:
        bundle.extractall(destination, filter="data")
    verified = []
    tree = git(repository, "ls-tree", "-r", "-z", commit, "--", "services", "LICENSE")
    for entry in tree.split(b"\0"):
        if not entry:
            continue
        meta, name = entry.split(b"\t", 1)
        mode, kind, expected = meta.decode().split()
        path = name.decode()
        if kind != "blob":
            raise ValueError(f"Non-blob source entry: {path}")
        data = (destination / path).read_bytes()
        observed = hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()
        if observed != expected:
            raise ValueError(f"Source mismatch before execution: {path}")
        verified.append({"path": path, "mode": mode, "git_blob_sha1": observed,
                         "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)})
    return {"commit": commit, "tree": git(repository, "rev-parse", commit + "^{tree}").decode().strip(),
            "archive_sha256": hashlib.sha256(archive).hexdigest(), "files": verified}


def run_one(repository: Path, name: str, commit: str, output: Path) -> dict[str, Any]:
    case_file = Path(__file__).with_name("public_gate_cases.py").resolve()
    case_digest = hashlib.sha256(case_file.read_bytes()).hexdigest()
    with TemporaryDirectory(prefix=f"director-a-public-{name}-") as temp:
        source = Path(temp)
        manifest = extract_verified(repository, commit, source)
        (output / f"{name}-source-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
        result_path = output / f"{name}-results.json"
        overrides = {
            "PYTHONPATH": str(source), "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
            "MODEL2VEC_ENABLED": "false", "DATABASE_ENABLED": "false",
            "NO_PROXY": "*", "no_proxy": "*", "HF_HUB_OFFLINE": "1",
            "TRANSFORMERS_OFFLINE": "1", "AVATAR_DATA_DIR": str(source / "synthetic-avatar"),
            "TRUTH_GATE_WHITELISTED_PHRASES": "", "CONSOLE_GROUNDING_TECH_KEYWORDS": "python,rust",
            "TRUTH_GATE_BM25_THRESHOLD": "1", "TRUTH_GATE_SPACY_SIM_FLOOR": "0.1",
            "TRUTH_GATE_FACT_SIM_FLOOR": "0.05", "DIRECTOR_A_PROBE_SOURCE_ROOT": str(source),
            "DIRECTOR_A_PROBE_COMMIT": commit, "DIRECTOR_A_PROBE_RESULT": str(result_path),
        }
        command = [sys.executable, "-m", "pytest", str(case_file), "-q", "--tb=short", "-ra",
                   "--rootdir=" + str(source), "--junitxml=" + str(output / f"{name}-junit.xml")]
        start = datetime.now(timezone.utc).isoformat()
        run = subprocess.run(command, cwd=source, env={**os.environ, **overrides},
                             text=True, capture_output=True, timeout=60)
        (output / f"{name}-stdout.txt").write_text(run.stdout)
        (output / f"{name}-stderr.txt").write_text(run.stderr)
        metadata = {"started_utc": start, "ended_utc": datetime.now(timezone.utc).isoformat(),
                    "command": command, "cwd": str(source), "environment_overrides": overrides,
                    "returncode": run.returncode, "case_file_sha256": case_digest,
                    "verified_source_file_count": len(manifest["files"])}
        (output / f"{name}-run.json").write_text(json.dumps(metadata, indent=2) + "\n")
        if run.returncode not in (0, 1) or not result_path.exists():
            raise RuntimeError(f"{name} harness failed, see captured output")
        result = json.loads(result_path.read_text())
        if result["summary"]["cases"] != 18 or result["blocked_network_events"]:
            raise RuntimeError("Incomplete probe or attempted network operation")
        pinned = {item["path"]: item["git_blob_sha1"] for item in manifest["files"]}
        for module in result["imported_source_modules"]:
            if pinned.get(module["path"]) != module["git_blob_sha1"]:
                raise RuntimeError("Imported source differs from the verified archive")
        if not all(result["helper_identity"].values()):
            raise RuntimeError("Gate did not use the full imported deterministic helpers")
        return {"commit": commit, "pytest_exit": run.returncode, **result["summary"]}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    output = args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=False)
    summaries = {name: run_one(args.repository.resolve(), name, commit, output)
                 for name, commit in PINS.items()}
    summary = {"exposure": "ALREADY_PUBLIC_DEVELOPMENT_CASES", "runs": summaries,
               "scope": "Reproduction and comparison of source revisions; not ACR versus ordinary-work evaluation",
               "runner_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    (output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
