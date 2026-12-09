"""Synthetic offline checker controls, not trial runs or agreed protocols.

Every apparently frozen/ready example is a synthetic_structural_example built
inside pytest's temporary directory. No fixture represents anyone's assent.
"""

from __future__ import annotations

from copy import deepcopy
import hashlib
import json
from pathlib import Path
import socket
from typing import Any

import pytest

from experiments.director_a_comparison.preflight import main, validate_protocol


def _artifact(directory: Path, name: str, data: Any) -> dict[str, str]:
    content = data.encode() if isinstance(data, str) else json.dumps(data).encode()
    (directory / name).write_bytes(content)
    return {"path": name, "sha256": hashlib.sha256(content).hexdigest()}


def _write(directory: Path, protocol: dict[str, Any]) -> Path:
    path = directory / "synthetic_structural_example.json"
    path.write_text(json.dumps(protocol), encoding="utf-8")
    return path


@pytest.fixture(autouse=True)
def forbid_network(monkeypatch: pytest.MonkeyPatch) -> None:
    def forbidden(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("preflight must not attempt network access")

    monkeypatch.setattr(socket, "create_connection", forbidden)
    monkeypatch.setattr(socket, "getaddrinfo", forbidden)
    monkeypatch.setattr(socket.socket, "connect", forbidden)
    monkeypatch.setattr(socket.socket, "connect_ex", forbidden)


@pytest.fixture
def synthetic_structural_example(tmp_path: Path) -> tuple[Path, dict[str, Any]]:
    profiles = {
        field: _artifact(tmp_path, f"{field}.txt", f"SYNTHETIC {field} profile\n")
        for field in ("model", "tools", "permissions")
    }
    profiles["resources"] = _artifact(tmp_path, "resources.json", {
        "max_model_tokens": 10000, "max_model_calls": 10,
        "max_wall_seconds": 60.5, "max_human_minutes": 5,
    })
    ordinary = {"id": "ordinary", **deepcopy(profiles), "instructions": _artifact(
        tmp_path, "ordinary.txt", "SYNTHETIC ordinary test-and-fix procedure\n")}
    acr = {"id": "acr", **deepcopy(profiles), "instructions": _artifact(
        tmp_path, "acr.txt", "SYNTHETIC ACR procedure\n"), "acr_artifact": _artifact(
        tmp_path, "acr-material.txt", "SYNTHETIC ACR material; no real permission\n")}
    cases = [{"id": f"holdout-{kind}", "kind": kind, "artifact": _artifact(
        tmp_path, f"{kind}.txt", f"SYNTHETIC {kind} task\n")}
        for kind in ("positive", "adversarial", "no_change")]
    protocol = {
        "schema_version": 1, "status": "frozen",
        "baseline": {"repository": "https://example.invalid/synthetic/repository", "commit": "a" * 40},
        "arms": [ordinary, acr],
        "tasks": {"contract": _artifact(tmp_path, "contract.txt", "SYNTHETIC task contract\n"),
                  "holdout": _artifact(tmp_path, "holdout.json", {"cases": cases}),
                  "development_ids": ["exposed-development-case"]},
        "evaluator": {"id": "synthetic-evaluator", "patch_author_ids": ["synthetic-author"],
                      "appointment": _artifact(tmp_path, "appointment.txt", "SYNTHETIC role note\n")},
        "design": {"repetitions": 2, "order": "randomized_within_task", "seed": 42,
                   "isolation": _artifact(tmp_path, "isolation.txt", "SYNTHETIC isolation plan\n"),
                   "primary_metric": "correct_resolution_within_budget", "min_success_delta": 0.1,
                   "max_cost_ratio": 1.2, "max_serious_regressions": 0,
                   "decision_rules": _artifact(tmp_path, "decision.txt", "SYNTHETIC decision rule\n")},
        "licenses": [{"material": material, "status": "documented",
                      "terms": _artifact(tmp_path, f"{material}-terms.txt", "SYNTHETIC terms\n"),
                      "acknowledgment": _artifact(tmp_path, f"{material}-scope.txt", "SYNTHETIC scope note\n")}
                     for material in ("baseline", "acr_artifact")],
    }
    return tmp_path, protocol


def test_synthetic_structure_passes_without_claiming_authorization(
    synthetic_structural_example: tuple[Path, dict[str, Any]],
) -> None:
    directory, protocol = synthetic_structural_example
    before = {path.name: path.read_bytes() for path in directory.iterdir()}
    report = validate_protocol(_write(directory, protocol))
    assert report["exit_code"] == 0
    assert report["status"] == "structurally_ready"
    assert report["errors"] == report["blockers"] == []
    assert report["experiment_executed"] is False
    assert report["authorization_verified"] is False
    assert any("license coverage" in item for item in report["limitations"])
    assert all((directory / name).read_bytes() == data for name, data in before.items())


def test_draft_is_blocked_even_when_all_pointers_exist(
    synthetic_structural_example: tuple[Path, dict[str, Any]],
) -> None:
    directory, protocol = synthetic_structural_example
    protocol["status"] = "draft"
    report = validate_protocol(_write(directory, protocol))
    assert report["exit_code"] == 2
    assert report["blockers"] == [{"path": "status", "message": "protocol is declared draft"}]


def test_frozen_label_does_not_replace_missing_evidence(
    synthetic_structural_example: tuple[Path, dict[str, Any]],
) -> None:
    directory, protocol = synthetic_structural_example
    protocol["arms"][1]["acr_artifact"] = None
    protocol["evaluator"]["appointment"] = None
    protocol["tasks"]["holdout"] = None
    report = validate_protocol(_write(directory, protocol))
    assert report["exit_code"] == 2
    assert len(report["blockers"]) == 3


def test_unequal_budgets_are_rejected(
    synthetic_structural_example: tuple[Path, dict[str, Any]],
) -> None:
    directory, protocol = synthetic_structural_example
    budget = json.loads((directory / "resources.json").read_text())
    budget["max_model_tokens"] *= 2
    protocol["arms"][1]["resources"] = _artifact(directory, "larger-budget.json", budget)
    report = validate_protocol(_write(directory, protocol))
    assert report["exit_code"] == 3
    assert any(error["path"] == "arms.resources" for error in report["errors"])


@pytest.mark.parametrize("value", [-1, 0, float("nan"), float("inf"), float("-inf"), True, "1000"])
def test_invalid_shared_budget_cannot_pass(
    synthetic_structural_example: tuple[Path, dict[str, Any]], value: Any,
) -> None:
    directory, protocol = synthetic_structural_example
    budget = json.loads((directory / "resources.json").read_text())
    budget["max_model_tokens"] = value
    ref = _artifact(directory, "resources.json", budget)
    for arm in protocol["arms"]:
        arm["resources"] = deepcopy(ref)
    assert validate_protocol(_write(directory, protocol))["exit_code"] == 3


def test_null_budget_is_unresolved_not_ready(
    synthetic_structural_example: tuple[Path, dict[str, Any]],
) -> None:
    directory, protocol = synthetic_structural_example
    budget = json.loads((directory / "resources.json").read_text())
    budget["max_human_minutes"] = None
    ref = _artifact(directory, "resources.json", budget)
    for arm in protocol["arms"]:
        arm["resources"] = deepcopy(ref)
    assert validate_protocol(_write(directory, protocol))["exit_code"] == 2


@pytest.mark.parametrize("collision", ["duplicate", "development"])
def test_holdout_ids_cannot_duplicate_or_overlap_development(
    synthetic_structural_example: tuple[Path, dict[str, Any]], collision: str,
) -> None:
    directory, protocol = synthetic_structural_example
    manifest = json.loads((directory / "holdout.json").read_text())
    manifest["cases"][1]["id"] = (manifest["cases"][0]["id"] if collision == "duplicate"
                                    else protocol["tasks"]["development_ids"][0])
    protocol["tasks"]["holdout"] = _artifact(directory, "holdout.json", manifest)
    report = validate_protocol(_write(directory, protocol))
    assert report["exit_code"] == 3
    assert any("overlapping" in error["message"] for error in report["errors"])


def test_duplicate_development_ids_are_rejected(
    synthetic_structural_example: tuple[Path, dict[str, Any]],
) -> None:
    directory, protocol = synthetic_structural_example
    protocol["tasks"]["development_ids"] *= 2
    assert validate_protocol(_write(directory, protocol))["exit_code"] == 3


@pytest.mark.parametrize("damage", ["missing", "tampered", "empty"])
def test_absent_or_damaged_artifact_cannot_pass(
    synthetic_structural_example: tuple[Path, dict[str, Any]], damage: str,
) -> None:
    directory, protocol = synthetic_structural_example
    path = directory / "acr-material.txt"
    if damage == "missing":
        path.unlink()
    else:
        path.write_text("" if damage == "empty" else "changed bytes", encoding="utf-8")
    assert validate_protocol(_write(directory, protocol))["exit_code"] == 3


@pytest.mark.parametrize("field", ["terms", "acknowledgment"])
def test_documented_license_label_without_evidence_is_blocked(
    synthetic_structural_example: tuple[Path, dict[str, Any]], field: str,
) -> None:
    directory, protocol = synthetic_structural_example
    protocol["licenses"][1][field] = None
    report = validate_protocol(_write(directory, protocol))
    assert report["exit_code"] == 2
    assert report["authorization_verified"] is False


def test_unresolved_license_stays_blocked_despite_existing_pointers(
    synthetic_structural_example: tuple[Path, dict[str, Any]],
) -> None:
    directory, protocol = synthetic_structural_example
    protocol["licenses"][1]["status"] = "unresolved"
    assert validate_protocol(_write(directory, protocol))["exit_code"] == 2


@pytest.mark.parametrize("mutation", ["same_evaluator", "duplicate_arm", "missing_field", "unknown_approval"])
def test_invalid_roles_or_declaration_overrides_cannot_pass(
    synthetic_structural_example: tuple[Path, dict[str, Any]], mutation: str,
) -> None:
    directory, protocol = synthetic_structural_example
    if mutation == "same_evaluator":
        protocol["evaluator"]["id"] = protocol["evaluator"]["patch_author_ids"][0]
    elif mutation == "duplicate_arm":
        protocol["arms"][1]["id"] = "ordinary"
    elif mutation == "missing_field":
        del protocol["design"]["decision_rules"]
    else:
        protocol["approved"] = True
    assert validate_protocol(_write(directory, protocol))["exit_code"] == 3


@pytest.mark.parametrize("bad_path", ["../outside.txt", "/tmp/outside.txt", "nested/../outside.txt", "C:\\outside.txt"])
def test_artifact_path_escape_is_rejected(
    synthetic_structural_example: tuple[Path, dict[str, Any]], bad_path: str,
) -> None:
    directory, protocol = synthetic_structural_example
    protocol["arms"][1]["acr_artifact"]["path"] = bad_path
    report = validate_protocol(_write(directory, protocol))
    assert report["exit_code"] == 3
    assert any("confined relative" in error["message"] for error in report["errors"])


@pytest.mark.parametrize("nested", [False, True])
def test_symlinks_cannot_escape_evidence_directory(
    synthetic_structural_example: tuple[Path, dict[str, Any]], nested: bool,
) -> None:
    directory, protocol = synthetic_structural_example
    external = directory.parent / f"{directory.name}-external"
    external.mkdir()
    reference = _artifact(external, "outside.txt", "outside evidence")
    if nested:
        (directory / "linked").symlink_to(external, target_is_directory=True)
        reference["path"] = "linked/outside.txt"
    else:
        (directory / "linked.txt").symlink_to(external / "outside.txt")
        reference["path"] = "linked.txt"
    protocol["arms"][1]["acr_artifact"] = reference
    assert validate_protocol(_write(directory, protocol))["exit_code"] == 3


@pytest.mark.parametrize("manifest_name", ["resources", "holdout"])
@pytest.mark.parametrize("content", ["null", "[]", '{"cases": [], "cases": []}'])
def test_structured_evidence_cannot_be_null_or_duplicate_key_json(
    synthetic_structural_example: tuple[Path, dict[str, Any]], manifest_name: str, content: str,
) -> None:
    directory, protocol = synthetic_structural_example
    ref = _artifact(directory, f"{manifest_name}.json", content)
    if manifest_name == "resources":
        for arm in protocol["arms"]:
            arm["resources"] = deepcopy(ref)
    else:
        protocol["tasks"]["holdout"] = ref
    assert validate_protocol(_write(directory, protocol))["exit_code"] == 3


@pytest.mark.parametrize("field,value", [("repetitions", True), ("seed", -1),
                                         ("min_success_delta", 1.1), ("max_cost_ratio", 0),
                                         ("max_serious_regressions", 0.5)])
def test_invalid_predeclared_design_values_are_rejected(
    synthetic_structural_example: tuple[Path, dict[str, Any]], field: str, value: Any,
) -> None:
    directory, protocol = synthetic_structural_example
    protocol["design"][field] = value
    assert validate_protocol(_write(directory, protocol))["exit_code"] == 3


@pytest.mark.parametrize("status,expected", [("frozen", 0), ("draft", 2), ("approved", 3)])
def test_cli_returns_one_json_report_and_expected_exit_code(
    synthetic_structural_example: tuple[Path, dict[str, Any]], capsys: pytest.CaptureFixture[str],
    status: str, expected: int,
) -> None:
    directory, protocol = synthetic_structural_example
    protocol["status"] = status
    assert main([str(_write(directory, protocol))]) == expected
    output = capsys.readouterr()
    assert json.loads(output.out)["exit_code"] == expected
    assert output.err == ""


def test_missing_cli_argument_returns_json_error(capsys: pytest.CaptureFixture[str]) -> None:
    assert main([]) == 3
    report = json.loads(capsys.readouterr().out)
    assert report["status"] == "invalid"
    assert report["protocol_sha256"] is None
    assert report["artifact_bindings"] == []


@pytest.mark.parametrize("text", ['{"status":"draft","status":"frozen"}', "not json", "NaN"])
def test_invalid_protocol_json_returns_report(tmp_path: Path, text: str) -> None:
    path = tmp_path / "invalid.json"
    path.write_text(text, encoding="utf-8")
    assert validate_protocol(path)["exit_code"] == 3


def test_deeply_nested_protocol_returns_finite_json_error(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    # Bounded 4,097-byte input exercises the existing RuntimeError/RecursionError guard.
    data = ("[" * 2048 + "0" + "]" * 2048).encode()
    path = tmp_path / "deeply_nested.json"
    path.write_bytes(data)
    assert main([str(path)]) == 3
    output = capsys.readouterr()
    report = json.loads(output.out)
    assert report["status"] == "invalid"
    assert report["protocol_sha256"] == hashlib.sha256(data).hexdigest()
    assert report["artifact_bindings"] == []
    assert report["experiment_executed"] is report["authorization_verified"] is False
    assert output.err == ""


def test_valid_changed_inputs_have_distinct_observed_report_bindings(
    synthetic_structural_example: tuple[Path, dict[str, Any]],
) -> None:
    directory, protocol = synthetic_structural_example
    path = _write(directory, protocol)
    original_protocol = path.read_bytes()
    original = validate_protocol(path)
    assert original["exit_code"] == 0
    assert original["protocol_sha256"] == hashlib.sha256(original_protocol).hexdigest()
    assert original["checked_artifacts"] == len(original["artifact_bindings"])
    for binding in original["artifact_bindings"]:
        observed = (directory / binding["path"]).read_bytes()
        assert binding == {"path": binding["path"], "sha256": hashlib.sha256(observed).hexdigest(),
                           "size": len(observed)}

    budget = json.loads((directory / "resources.json").read_text())
    budget["max_model_tokens"] += 1000
    changed_ref = _artifact(directory, "resources.json", budget)
    for arm in protocol["arms"]:
        arm["resources"] = deepcopy(changed_ref)
    protocol["design"]["seed"] += 1
    changed = validate_protocol(_write(directory, protocol))
    assert changed["exit_code"] == 0
    assert changed["protocol_sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()
    assert changed["protocol_sha256"] != original["protocol_sha256"]
    assert changed["artifact_bindings"] != original["artifact_bindings"]
    assert changed["checked_artifacts"] == len(changed["artifact_bindings"])
    for binding in changed["artifact_bindings"]:
        observed = (directory / binding["path"]).read_bytes()
        assert binding["sha256"] == hashlib.sha256(observed).hexdigest()
        assert binding["size"] == len(observed)
    assert changed["authorization_verified"] is changed["experiment_executed"] is False
