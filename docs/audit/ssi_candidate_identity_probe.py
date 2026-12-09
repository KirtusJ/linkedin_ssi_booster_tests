#!/usr/bin/env python3
"""Baseline candidate identity controls. Run in a fresh Python process."""
import argparse
import hashlib
import importlib
import json
import sys
import tempfile
from pathlib import Path
from unittest.mock import Mock, patch

from ssi_reconciliation_source_probe import BASE, BLOBS, module


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, default=Path.cwd())
    root = parser.parse_args().source_root.resolve()
    src = root / "services/selection_learning"
    pins = {**BLOBS, "_logging.py": "edbe7c92f3f814eb1f34f32179a0415bf243d8ef"}
    for name, expected in pins.items():
        b = (src / name).read_bytes()
        assert hashlib.sha1(f"blob {len(b)}\0".encode() + b).hexdigest() == expected, name
    network = []
    def guard(event, args):
        if event.startswith("socket."):
            network.append(event)
            raise RuntimeError("Network operation blocked by audit fixture")
    sys.addaudithook(guard)
    module("sqlalchemy", root / "_audit_sqlalchemy_stub")
    module("sqlalchemy.orm", Session=object)
    module("services", root / "services")
    module("services.selection_learning", src)
    module("services.database", root / "services/database")
    module("services.database.repositories", CandidateRecordRepository=Mock(), PublishedRecordRepository=Mock())
    module("services.shared", DATABASE_ENABLED=False)
    module("services.performance", timed_stage=lambda *a, **k: lambda f: f)
    module("services.content_curator", root / "services/content_curator")
    config = module("services.content_curator._config")
    logging = importlib.import_module("services.selection_learning._logging")
    service = logging.CandidateService(Mock())
    store = importlib.import_module("services.selection_learning._storage").JsonlStore
    reconcile = importlib.import_module("services.selection_learning._reconcile").ReconcileService.reconcile_published
    results = []

    def record(case, desired, observed, baseline):
        results.append(dict(case=case, desired=desired, observed=observed,
                            baseline_reproduced=observed == baseline, contract_met=observed == desired))

    with tempfile.TemporaryDirectory(prefix="ssi-candidate-") as temp:
        for case in ("unique", "shared", "replay", "unknown", "conflict", "empty", "write_failure"):
            folder = Path(temp) / case
            cp, pp = folder / "candidates.jsonl", folder / "published.jsonl"
            config.IDEAS_CACHE_PATH = folder / "ideas.json"
            def log(cid, channel="linkedin", text="Alpha supports encryption."):
                return service.log_candidate(candidate_id=cid, article_url="https://example.invalid/article",
                    article_title="Synthetic article", article_source="fixture", ssi_component="establish_brand",
                    channel=channel, post_text=text, buffer_id=None, route="post", run_id="fixture",
                    path=cp, enable_nlp=False)
            def bind(cid, bid):
                return service.update_candidate_buffer_id(cid, bid, path=cp)
            def state():
                return [[r["candidate_id"], r["channel"], r["buffer_id"], r["selected"]] for r in store.read(cp)]
            def observe(bid, channel="linkedin", text="Alpha supports encryption."):
                buffer = Mock()
                buffer.get_published_posts.return_value = [dict(id=bid, text=text)]
                reconcile(buffer, {channel: channel.upper()}, candidates_path=cp, published_path=pp)
            if case == "unique":
                log("a"); bind("a", "L"); log("b", "x", "Beta uses Rust."); bind("b", "X")
                before = state(); observe("L")
                record(case, [["a","linkedin","L",True],["b","x","X",None]], state(),
                       [["a","linkedin","L",True],["b","x","X",None]])
                assert before == [["a","linkedin","L",None],["b","x","X",None]]
            elif case == "shared":
                log("a"); bind("a", "L"); log("a", "x", "Beta uses Rust."); bind("a", "X")
                before = state(); observe("X", "x", "Beta uses Rust.")
                record(case, [["a","linkedin","L",None],["a","x","X",True]], state(),
                       [["a","linkedin","X",True],["a","x",None,True]])
                assert before == [["a","linkedin","X",None],["a","x",None,None]]
            elif case == "replay":
                log("a"); log("a"); bind("a", "L"); observe("L")
                record(case, [["a","linkedin","L",True]], state(),
                       [["a","linkedin","L",True],["a","linkedin",None,True]])
            elif case == "unknown":
                record(case, [False,[]], [bind("missing","L"),state()], [False,[]])
            elif case == "conflict":
                log("a"); bind("a","L"); same=bind("a","L"); other=bind("a","X")
                record(case, [True,False,"L"], [same,other,state()[0][2]], [True,True,"X"])
            elif case == "empty":
                log("a"); bind("a","L"); accepted=bind("a","")
                record(case, [False,"L"], [accepted,state()[0][2]], [True,""])
            else:
                with patch.object(store, "append", side_effect=OSError("synthetic write failure")):
                    returned = log("a")
                record(case, [False,False,[]], [returned is not None,bind("a","L"),state()], [True,False,[]])
    print(json.dumps({"base":BASE,"verified_blobs":len(pins)}))
    for result in results:
        print(json.dumps(result))
    print(json.dumps({"baseline_reproduced":sum(r["baseline_reproduced"] for r in results),
                      "contract_met":sum(r["contract_met"] for r in results),"total":len(results),
                      "network_attempts":len(network)}))
    return 0 if all(r["baseline_reproduced"] for r in results) and not network else 1


if __name__ == "__main__":
    raise SystemExit(main())
