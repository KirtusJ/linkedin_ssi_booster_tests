"""Check recorded comparison structure, never authorization or efficacy.

Evidence paths are confined to the protocol directory and may not use symlinks.
Only resource and holdout manifests receive content/schema validation; other
evidence is byte-bound, not semantically certified. No network/model calls occur.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
from pathlib import Path, PurePosixPath
import re
import stat
import sys
from typing import Any, Sequence
from urllib.parse import urlsplit

MAX_FILE_BYTES = 4 * 1024 * 1024
PROFILE_KEYS = {"model", "tools", "permissions", "resources"}
RESOURCE_KEYS = {
    "max_model_tokens", "max_model_calls", "max_wall_seconds", "max_human_minutes"
}
LIMITATIONS = [
    "Structural readiness is not authorization, approval, or permission to run.",
    "Evidence hashes do not authenticate agreements, ownership, license coverage, "
    "appointments, evaluator independence, or holdout secrecy.",
    "Opaque evidence contents, actual resource equality, provider stability, "
    "execution compliance, and statistical power are not certified.",
    "This checker performs no comparative trial, model call, or remote access.",
]


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def _reject_constant(value: str) -> None:
    raise ValueError(f"nonfinite JSON constant: {value}")


def _decode(data: bytes) -> Any:
    return json.loads(data, object_pairs_hook=_unique_object,
                      parse_constant=_reject_constant)


class _Check:
    def __init__(self, base: Path) -> None:
        self.base = base
        self.errors: list[dict[str, str]] = []
        self.blockers: list[dict[str, str]] = []
        self.checked: dict[tuple[str, str], bytes] = {}
        self.declared_status: str | None = None
        self.protocol_sha256: str | None = None

    def error(self, label: str, message: str) -> None:
        self.errors.append({"path": label, "message": message})

    def block(self, label: str, message: str) -> None:
        self.blockers.append({"path": label, "message": message})

    def obj(self, value: Any, keys: set[str], label: str) -> dict[str, Any]:
        if not isinstance(value, dict):
            self.error(label, "expected an object")
            return {}
        missing, extra = keys - value.keys(), value.keys() - keys
        if missing:
            self.error(label, f"missing fields: {', '.join(sorted(missing))}")
        if extra:
            self.error(label, f"unknown fields: {', '.join(sorted(extra))}")
        return value

    def text(self, value: Any, label: str) -> bool:
        if value is None:
            self.block(label, "unresolved")
            return False
        if not isinstance(value, str) or not value.strip() or value != value.strip():
            self.error(label, "expected a nonempty, trimmed string")
            return False
        return True

    def number(self, value: Any, label: str, *, integer: bool = False,
               minimum: float = 0, inclusive: bool = False) -> None:
        if value is None:
            self.block(label, "unresolved")
            return
        valid = type(value) is int if integer else type(value) in (int, float)
        if valid:
            try:
                valid = math.isfinite(value)
            except OverflowError:
                valid = False
        if not valid or (value < minimum if inclusive else value <= minimum):
            self.error(label, "expected a finite number in the declared range"
                       + (" (integer required)" if integer else ""))

    def ids(self, value: Any, label: str) -> list[str]:
        if not isinstance(value, list):
            self.error(label, "expected a list")
            return []
        result: list[str] = []
        for index, item in enumerate(value):
            if self.text(item, f"{label}[{index}]"):
                if item in result:
                    self.error(label, f"duplicate ID: {item}")
                result.append(item)
        if not result:
            self.block(label, "at least one declared ID is required")
        return result

    def read_artifact(self, relative: str) -> bytes:
        """Open beneath the base directory, rejecting symlinks at every step."""
        path = PurePosixPath(relative)
        if (not relative or path.is_absolute() or "\\" in relative or ":" in relative
                or any(part in ("", ".", "..") for part in relative.split("/"))):
            raise ValueError("artifact path must be a confined relative POSIX path")
        directory = os.open(self.base, os.O_RDONLY | os.O_DIRECTORY)
        try:
            for part in path.parts[:-1]:
                child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                                dir_fd=directory)
                os.close(directory)
                directory = child
            descriptor = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                                 dir_fd=directory)
            with os.fdopen(descriptor, "rb") as stream:
                info = os.fstat(stream.fileno())
                if not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= MAX_FILE_BYTES:
                    raise ValueError("artifact must be a nonempty regular file <= 4 MiB")
                data = stream.read(MAX_FILE_BYTES + 1)
                if not data or len(data) > MAX_FILE_BYTES:
                    raise ValueError("artifact size changed outside permitted bounds")
                return data
        finally:
            os.close(directory)

    def artifact(self, value: Any, label: str, *, structured: bool = False) -> Any:
        if value is None:
            self.block(label, "missing evidence pointer")
            return None
        ref = self.obj(value, {"path", "sha256"}, label)
        path, digest = ref.get("path"), ref.get("sha256")
        if not isinstance(path, str) or not isinstance(digest, str):
            self.error(label, "path and sha256 must be strings")
            return None
        if re.fullmatch(r"[0-9a-f]{64}", digest) is None:
            self.error(label, "sha256 must be 64 lowercase hexadecimal characters")
            return None
        try:
            key = (path, digest)
            data = self.checked.get(key)
            if data is None:
                data = self.read_artifact(path)
                if hashlib.sha256(data).hexdigest() != digest:
                    raise ValueError("artifact sha256 mismatch")
                self.checked[key] = data
            if structured:
                decoded = _decode(data)
                if not isinstance(decoded, dict):
                    raise ValueError("structured evidence must contain a JSON object")
                return decoded
            return data
        except (OSError, ValueError, UnicodeError, RecursionError) as exc:
            self.error(label, f"unusable evidence: {exc}")
            return None

    def arms(self, value: Any) -> None:
        if not isinstance(value, list) or len(value) != 2:
            self.error("arms", "exactly two arms (ordinary and acr) are required")
            return
        indexed: dict[str, dict[str, Any]] = {}
        for index, item in enumerate(value):
            label = f"arms[{index}]"
            arm_id = item.get("id") if isinstance(item, dict) else None
            keys = PROFILE_KEYS | {"id", "instructions"}
            if arm_id == "acr":
                keys |= {"acr_artifact"}
            arm = self.obj(item, keys, label)
            if arm_id not in ("ordinary", "acr") or arm_id in indexed:
                self.error(label, "arm IDs must be ordinary and acr, each exactly once")
                continue
            indexed[arm_id] = arm
            for field in sorted(keys - {"id"}):
                data = self.artifact(arm.get(field), f"{label}.{field}",
                                     structured=field == "resources")
                if field == "resources" and data is not None:
                    budget = self.obj(data, RESOURCE_KEYS, f"{label}.resources.content")
                    for name in sorted(RESOURCE_KEYS):
                        self.number(budget.get(name), f"{label}.resources.{name}",
                                    integer=name in {"max_model_calls", "max_model_tokens"})
        if set(indexed) != {"ordinary", "acr"}:
            self.error("arms", "both ordinary and acr must be present")
        else:
            for field in sorted(PROFILE_KEYS):
                if indexed["ordinary"].get(field) != indexed["acr"].get(field):
                    self.error(f"arms.{field}", "both arms must reference the same pinned profile")

    def tasks(self, value: Any) -> None:
        task = self.obj(value, {"contract", "holdout", "development_ids"}, "tasks")
        development = set(self.ids(task.get("development_ids"), "tasks.development_ids"))
        self.artifact(task.get("contract"), "tasks.contract")
        manifest = self.artifact(task.get("holdout"), "tasks.holdout", structured=True)
        if manifest is None:
            return
        holdout = self.obj(manifest, {"cases"}, "tasks.holdout.content")
        cases = holdout.get("cases")
        if not isinstance(cases, list) or not cases:
            self.error("tasks.holdout.cases", "expected a nonempty case list")
            return
        seen: set[str] = set()
        kinds: set[str] = set()
        for index, item in enumerate(cases):
            label = f"tasks.holdout.cases[{index}]"
            case = self.obj(item, {"id", "kind", "artifact"}, label)
            case_id = case.get("id")
            if self.text(case_id, f"{label}.id"):
                if case_id in seen or case_id in development:
                    self.error(f"{label}.id", "duplicate or development-overlapping holdout ID")
                seen.add(case_id)
            kind = case.get("kind")
            if kind not in ("positive", "adversarial", "ambiguous", "no_change"):
                self.error(f"{label}.kind", "invalid case kind")
            else:
                kinds.add(kind)
            self.artifact(case.get("artifact"), f"{label}.artifact")
        if not {"positive", "adversarial", "no_change"} <= kinds:
            self.error("tasks.holdout", "positive, adversarial, and no_change controls are required")

    def evaluator(self, value: Any) -> None:
        role = self.obj(value, {"id", "patch_author_ids", "appointment"}, "evaluator")
        authors = self.ids(role.get("patch_author_ids"), "evaluator.patch_author_ids")
        evaluator_id = role.get("id")
        if self.text(evaluator_id, "evaluator.id") and evaluator_id in authors:
            self.error("evaluator.id", "evaluator must differ from declared patch authors")
        self.artifact(role.get("appointment"), "evaluator.appointment")

    def design(self, value: Any) -> None:
        keys = {"repetitions", "order", "seed", "isolation", "primary_metric",
                "min_success_delta", "max_cost_ratio", "max_serious_regressions", "decision_rules"}
        design = self.obj(value, keys, "design")
        self.number(design.get("repetitions"), "design.repetitions", integer=True)
        self.number(design.get("seed"), "design.seed", integer=True, inclusive=True)
        if design.get("order") != "randomized_within_task":
            self.error("design.order", "expected randomized_within_task")
        if design.get("primary_metric") != "correct_resolution_within_budget":
            self.error("design.primary_metric", "expected correct_resolution_within_budget")
        self.number(design.get("min_success_delta"), "design.min_success_delta")
        delta = design.get("min_success_delta")
        if type(delta) in (int, float) and delta > 1:
            self.error("design.min_success_delta", "success-rate delta must not exceed 1")
        self.number(design.get("max_cost_ratio"), "design.max_cost_ratio")
        self.number(design.get("max_serious_regressions"), "design.max_serious_regressions",
                    integer=True, inclusive=True)
        for field in ("isolation", "decision_rules"):
            self.artifact(design.get(field), f"design.{field}")

    def licenses(self, value: Any) -> None:
        if not isinstance(value, list):
            self.error("licenses", "expected material records for baseline and acr_artifact")
            return
        seen: set[str] = set()
        for index, item in enumerate(value):
            label = f"licenses[{index}]"
            record = self.obj(item, {"material", "status", "terms", "acknowledgment"}, label)
            material = record.get("material")
            if material not in ("baseline", "acr_artifact") or material in seen:
                self.error(f"{label}.material", "expected each required material exactly once")
            else:
                seen.add(material)
            if record.get("status") == "unresolved":
                self.block(f"{label}.status", "material applicability remains unresolved")
            elif record.get("status") != "documented":
                self.error(f"{label}.status", "expected unresolved or documented")
            for field in ("terms", "acknowledgment"):
                self.artifact(record.get(field), f"{label}.{field}")
        if seen != {"baseline", "acr_artifact"}:
            self.error("licenses", "baseline and acr_artifact records are required")

    def validate(self, data: Any) -> None:
        protocol = self.obj(data, {"schema_version", "status", "baseline", "arms", "tasks",
                                   "evaluator", "design", "licenses"}, "protocol")
        if type(protocol.get("schema_version")) is not int or protocol.get("schema_version") != 1:
            self.error("schema_version", "only integer schema version 1 is supported")
        status = protocol.get("status")
        if status in ("draft", "frozen"):
            self.declared_status = status
            if status == "draft":
                self.block("status", "protocol is declared draft")
        else:
            self.error("status", "expected draft or frozen")
        baseline = self.obj(protocol.get("baseline"), {"repository", "commit"}, "baseline")
        repository = baseline.get("repository")
        if self.text(repository, "baseline.repository"):
            try:
                parsed = urlsplit(repository)
                if (parsed.scheme != "https" or not parsed.hostname or not parsed.path.strip("/")
                        or parsed.username or parsed.password or parsed.query or parsed.fragment):
                    self.error("baseline.repository", "expected an uncredentialed HTTPS repository URL")
            except ValueError:
                self.error("baseline.repository", "invalid repository URL")
        commit = baseline.get("commit")
        if self.text(commit, "baseline.commit") and re.fullmatch(r"[0-9a-fA-F]{40}", commit) is None:
            self.error("baseline.commit", "expected a full 40-character commit SHA")
        self.arms(protocol.get("arms"))
        self.tasks(protocol.get("tasks"))
        self.evaluator(protocol.get("evaluator"))
        self.design(protocol.get("design"))
        self.licenses(protocol.get("licenses"))

    def result(self) -> dict[str, Any]:
        code = 3 if self.errors else 2 if self.blockers else 0
        return {"status": {0: "structurally_ready", 2: "blocked", 3: "invalid"}[code],
                "exit_code": code, "declared_status": self.declared_status,
                "protocol_sha256": self.protocol_sha256,
                "errors": self.errors, "blockers": self.blockers,
                "artifact_bindings": [{"path": path, "sha256": digest, "size": len(data)}
                                      for (path, digest), data in sorted(self.checked.items())],
                "checked_artifacts": len(self.checked), "experiment_executed": False,
                "authorization_verified": False, "limitations": LIMITATIONS}


def validate_protocol(path: str | Path) -> dict[str, Any]:
    """Return a JSON-serializable structural report without changing any files."""
    check = _Check(Path.cwd())
    try:
        source = Path(path).resolve()
        check.base = source.parent
        data = check.read_artifact(source.name)
        check.protocol_sha256 = hashlib.sha256(data).hexdigest()
        check.validate(_decode(data))
    except (OSError, ValueError, UnicodeError, RuntimeError) as exc:
        check.error("protocol", f"unreadable or invalid JSON: {exc}")
    return check.result()


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) == 1:
        result = validate_protocol(args[0])
    else:
        check = _Check(Path.cwd())
        check.error("arguments", "usage: python -m experiments.director_a_comparison.preflight PATH")
        result = check.result()
    sys.stdout.write(json.dumps(result, sort_keys=True, allow_nan=False) + "\n")
    return result["exit_code"]


if __name__ == "__main__":
    raise SystemExit(main())
