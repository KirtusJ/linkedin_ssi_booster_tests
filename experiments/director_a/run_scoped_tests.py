"""Run the SSI experiment's selected regressions with outbound sockets blocked."""

from __future__ import annotations

import argparse
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from typing import Any


TEST_FILES = [
    "tests/test_truth_gate_dot.py", "tests/test_console_gate.py",
    "tests/test_confidence_scoring.py", "tests/test_derivative_of_truth.py",
    "tests/test_knowledge_graph.py", "tests/test_spacy_search_tokenizer.py",
    "tests/test_truth_gate_exemptions.py", "tests/test_hybrid_score_normalization.py",
]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    network_events: list[str] = []

    def reject_network(event: str, values: tuple[Any, ...]) -> None:
        if event in {"socket.connect", "socket.getaddrinfo", "socket.sendto"}:
            network_events.append(event)
            raise RuntimeError(f"Offline regression run blocked {event}")

    sys.addaudithook(reject_network)
    config = {
        "MODEL2VEC_ENABLED": "false", "DATABASE_ENABLED": "false",
        "NO_PROXY": "*", "no_proxy": "*", "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
        "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1",
    }
    os.environ.update(config)
    with TemporaryDirectory(prefix="ssi-regression-persona-") as temp_dir:
        from experiments.director_a.ssi_gate_probe import _write_synthetic_persona
        _write_synthetic_persona(Path(temp_dir))
        os.environ["AVATAR_DATA_DIR"] = temp_dir
        import pytest
        argv = [*TEST_FILES, "-q", "--tb=short", "-ra", f"--junitxml={output / 'junit.xml'}"]
        started = datetime.now(timezone.utc).isoformat()
        with (output / "stdout.txt").open("w", encoding="utf-8") as stdout:
            with (output / "stderr.txt").open("w", encoding="utf-8") as stderr:
                with redirect_stdout(stdout), redirect_stderr(stderr):
                    exit_code = int(pytest.main(argv))
    result = {
        "started_utc": started, "ended_utc": datetime.now(timezone.utc).isoformat(),
        "python": sys.version, "pytest_argv": argv, "exit_code": exit_code,
        "environment_overrides": config, "synthetic_persona": True,
        "blocked_network_events": network_events,
        "test_sha256": {
            name: hashlib.sha256(Path(name).read_bytes()).hexdigest() for name in TEST_FILES
        },
        "runner_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    }
    (output / "run.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
