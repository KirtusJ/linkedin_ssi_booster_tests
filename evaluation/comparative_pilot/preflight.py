#!/usr/bin/env python3
"""Read-only pilot source qualification. Never launches a solver or grants authority."""
import argparse
import hashlib
import json
import os
import platform
import re
import stat
import subprocess
import sys
from pathlib import Path, PurePosixPath

BASE_COMMIT = "84912b5ec1b9b2542ad038e3866813d26685a1d2"
BASE_TREE = "5878d4638f46721f63ff2e67fb9c3e8107e3ced7"
ACR_COMMIT = "532032da7f9b6182f3da14076672cb0a590ec90f"
DESCRIPTOR = "method/RELEASE/Core_Descriptor.json"
ACR_PINS = {
    DESCRIPTOR: "9f5998dd75e921afe490687783787847916428f7ee7bcea410a88dad04646fb0",
    "LICENSE.md": "5db7085b8f1fe5270b22552b0c43c782288f426df765b402db8fd9a604f0084f",
    "method/MODULES/01_Core/SOURCE/Specification.md": "649211ff2d765e06b5d5eb31dc80af6f97aedea242f2dcb5b77b3fa270ef34d6",
    "method/SUPPLEMENTS/Core_Conditional/Command_Interface.md": "001871e7e3ffae3314b37c54cd4d923a83bf62331947e9731a60de0da2a0c68b",
    "method/SUPPLEMENTS/Core_Conditional/Methods_Catalog.md": "b80d9b7ee61afa93d761ae51c8f07f5eddfad599ba787ed3baae2230954bf621",
    "method/SUPPLEMENTS/Core_Conditional/Record_Contracts.md": "7f487b1f0f1c94c702a80b08ec32d24adff9771faefea2440fc7baeff35294b9",
}


def git(root, *args):
    # Do not trust inherited Git repository/object/index selection variables.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_OPTIONAL_LOCKS="0", GIT_NO_REPLACE_OBJECTS="1", GIT_TERMINAL_PROMPT="0",
               GIT_NO_LAZY_FETCH="1", GIT_CONFIG_COUNT="1", GIT_CONFIG_KEY_0="protocol.allow",
               GIT_CONFIG_VALUE_0="never")
    return subprocess.run(["git", "-c", "core.fsmonitor=false", "-C", str(root), *args],
                          env=env, check=True, capture_output=True, timeout=60).stdout


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def git_blob(data):
    return hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()


def safe_regular(root, relative):
    p = PurePosixPath(relative)
    if p.is_absolute() or any(x in ("..", ".", "") for x in p.parts):
        raise ValueError("unsafe path")
    if not p.parts:
        raise ValueError("empty path")
    cur = root
    for part in p.parts:
        cur = cur / part
        if cur.is_symlink():
            raise ValueError("symlink in regular source path")
    if not cur.is_file():
        raise ValueError("not a regular file")
    return cur


def checkout(root, commit, tree=None):
    if root is None:
        return {"status": "NOT_CHECKED", "reason": "checkout not supplied"}
    root = Path(root).resolve()
    report = {"status": "FAIL", "problems": [], "checked_blobs": 0}
    problems = report["problems"]
    try:
        if Path(os.fsdecode(git(root, "rev-parse", "--show-toplevel").rstrip(b"\n"))).resolve() != root:
            raise ValueError("not the checkout root")
        actual_commit = git(root, "rev-parse", "HEAD").decode().strip()
        actual_tree = git(root, "rev-parse", "HEAD^{tree}").decode().strip()
        report.update(commit=actual_commit, tree=actual_tree)
        if actual_commit != commit:
            problems.append("wrong commit")
        if tree is not None and actual_tree != tree:
            problems.append("wrong tree")
        if git(root, "status", "--porcelain=v1", "-z", "--untracked-files=all", "--ignored=matching"):
            problems.append("working tree contains changes, untracked or ignored files")
        # Verify actual worktree bytes, not only Git status (assume-unchanged,
        # skip-worktree, and line-ending transformations cannot bypass this check).
        entries = git(root, "ls-tree", "-rz", "--full-tree", commit).split(b"\0")
        for entry in filter(None, entries):
            meta, name = entry.split(b"\t", 1)
            mode, kind, expected = meta.decode("ascii").split()
            if kind != "blob" or mode not in ("100644", "100755"):
                problems.append("unsupported nonregular tracked entry")
                continue
            try:
                file = safe_regular(root, os.fsdecode(name))
                data = file.read_bytes()
                if git_blob(data) != expected:
                    problems.append("tracked byte mismatch: " + os.fsdecode(name))
                if bool(file.stat().st_mode & stat.S_IXUSR) != (mode == "100755"):
                    problems.append("tracked executable bit mismatch: " + os.fsdecode(name))
                report["checked_blobs"] += 1
            except (OSError, ValueError) as exc:
                problems.append("tracked entry unavailable: " + os.fsdecode(name) + " (" + type(exc).__name__ + ")")
        if report["checked_blobs"] == 0:
            problems.append("no tracked regular files checked")
    except (OSError, ValueError, subprocess.SubprocessError, UnicodeError) as exc:
        problems.append("checkout inspection failed: " + type(exc).__name__)
    if not problems:
        report["status"] = "PASS"
    return report


def core_bytes(root, pins=ACR_PINS):
    if root is None:
        return {"status": "NOT_CHECKED", "reason": "Core source not supplied"}
    root = Path(root).resolve()
    rows = []
    for path, expected in pins.items():
        try:
            actual = sha256(safe_regular(root, path).read_bytes())
            rows.append({"path": path, "expected_sha256": expected, "observed_sha256": actual,
                         "status": "PASS" if actual == expected else "FAIL"})
        except (OSError, ValueError):
            rows.append({"path": path, "expected_sha256": expected, "status": "FAIL"})
    expected_files = {p.removeprefix("method/"): h for p, h in pins.items()
                      if p not in (DESCRIPTOR, "LICENSE.md")}
    try:
        descriptor = json.loads(safe_regular(root, DESCRIPTOR).read_bytes())
        descriptor_ok = (descriptor.get("component_id") == "acr.core" and descriptor.get("version") == "1.0"
                         and descriptor.get("files") == expected_files)
    except (OSError, ValueError, AttributeError):
        descriptor_ok = False
    return {"status": "PASS" if descriptor_ok and all(r["status"] == "PASS" for r in rows) else "FAIL",
            "descriptor_mapping_matches": descriptor_ok, "files": rows}


def inspect_manifest(path):
    if path is None:
        return {"status": "NOT_CHECKED", "reason": "manifest not supplied"}
    try:
        data = Path(path).read_bytes()
        m = json.loads(data)
        p = m["pilot"]
        slots = p["task_slots"]
        ids = [s["id"] for s in slots]
        checks = {
            "baseline_pin": m["baseline"]["commit"] == BASE_COMMIT and m["baseline"]["tree"] == BASE_TREE,
            "treatment_pin": m["treatment"]["commit"] == ACR_COMMIT and
                m["treatment"]["specification_sha256"] == ACR_PINS["method/MODULES/01_Core/SOURCE/Specification.md"],
            "two_arms": p["arms"] == ["ordinary", "acr"],
            "unique_task_ids": bool(ids) and len(ids) == len(set(ids)) and all(re.fullmatch(r"T[0-9]{2}", s) for s in ids),
            "attempt_count": type(p["repetitions_per_task_arm"]) is int and p["repetitions_per_task_arm"] > 0 and
                type(p["planned_assigned_attempts"]) is int and p["planned_assigned_attempts"] == len(ids) * 2 * p["repetitions_per_task_arm"],
            "preparation_only": m["status"] == "PREPARATION_ONLY" and m["comparison_execution_authorized"] is False and p["spend_authorized"] is False and m["results"] == [],
            "core_only": m["treatment"]["selected_specialists"] == [] and m["treatment"]["pcp_os"] is False,
        }
        pending = sorted(k for k, v in m["readiness"].items() if v is not True)
        return {"status": "PASS" if all(checks.values()) else "FAIL", "checks": checks,
                "reported_pending": pending, "readiness_claims_are_not_verified_authority": True,
                "manifest_sha256": sha256(data)}
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return {"status": "FAIL", "reason": "manifest unreadable or malformed"}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--baseline-root", type=Path)
    p.add_argument("--acr-root", type=Path)
    p.add_argument("--manifest", type=Path, default=Path(__file__).with_name("MANIFEST.json"))
    a = p.parse_args(argv)
    checks = {"manifest": inspect_manifest(a.manifest),
              "baseline_checkout": checkout(a.baseline_root, BASE_COMMIT, BASE_TREE),
              "acr_checkout": checkout(a.acr_root, ACR_COMMIT),
              "acr_core_bytes": core_bytes(a.acr_root)}
    passed = all(r["status"] == "PASS" for r in checks.values())
    report = {"schema_version": 1, "checks": checks, "technical_sources_qualified": passed,
              "environment": {"python": sys.version.split()[0], "os": platform.system(), "machine": platform.machine()},
              "environment_lock_verified": False, "baseline_suite_executed": False,
              "pilot_authorized_by_this_tool": False, "decision": "HOLD",
              "limitations": ["No application code, dependencies or tests executed; no solver or network call requested.",
                              "Source checks do not establish isolation, authorship, rights, readiness or current approval.",
                              "Use disposable checkout roots; keep environments, caches, credentials and outputs outside them."]}
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
