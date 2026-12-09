#!/usr/bin/env python3
"""GPTAuditor2: isolated real-source controls, no Buffer or DB connections.

Run from a fresh Python process: python ssi_reconciliation_source_probe.py --source-root .
A zero exit reproduces pinned behavior, NOT product acceptance. Six source blobs
are checked before import; package initialization and external services are fenced.
"""
import argparse
import hashlib
import importlib
import json
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import ModuleType
from unittest.mock import Mock

BASE = "84912b5ec1b9b2542ad038e3866813d26685a1d2"
BLOBS = {
    "_constants.py": "29839252f32b4b93a0e0e0e75e8805bf4ab2e88c",
    "_reconcile.py": "3e8da232bf53ce88db3beff81b89cf92173500d8",
    "_storage.py": "7cea5cded988f37c58b4dac1f57520d828cbd43f",
    "_text.py": "27fdf048a87764426cd5e9b2ec28b64f5657f9d3",
    "_published.py": "af8f0d8aea2443d40bc9e2e8a332daf31ebb18bc",
    "_models.py": "5169c71f5141f9ce35893bf4c512d1d30be99d98",
}


def module(name, path=None, **attrs):
    m = ModuleType(name)
    if path is not None:
        m.__path__ = [str(path)]
    m.__dict__.update(attrs)
    sys.modules[name] = m
    return m


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-root", type=Path, default=Path.cwd())
    root = p.parse_args().source_root.resolve()
    src = root / "services/selection_learning"
    for name, expected in BLOBS.items():
        b = (src / name).read_bytes()
        actual = hashlib.sha1(f"blob {len(b)}\0".encode() + b).hexdigest()
        if actual != expected:
            raise SystemExit(f"Source pin mismatch: {name}: {actual} != {expected}")
    print(json.dumps({"base": BASE, "verified_blobs": len(BLOBS)}))
    module("services", root / "services")
    module("services.selection_learning", src)
    module("services.database", root / "services/database")
    module("services.database.repositories", PublishedRecordRepository=Mock())
    module("services.shared", DATABASE_ENABLED=False)
    module("services.content_curator", root / "services/content_curator")
    config = module("services.content_curator._config")
    reconcile = importlib.import_module("services.selection_learning._reconcile").ReconcileService.reconcile_published
    store = importlib.import_module("services.selection_learning._storage").JsonlStore
    matcher = importlib.import_module("services.selection_learning._text").TextMatcher
    results = []

    def row(cid, channel="linkedin", bid=None, age=30, text="Alpha can support encryption."):
        return dict(candidate_id=cid, channel=channel, buffer_id=bid,
                    timestamp=(datetime.now(timezone.utc)-timedelta(days=age)).isoformat(),
                    selected=None, text_snippet=text, article_url="", article_title=cid)

    def post(bid, text="Alpha can support encryption."):
        return dict(id=bid, text=text)

    def record(name, desired, observed, reproduced):
        results.append(dict(control=name, desired=desired, observed=observed, reproduced=reproduced))

    with tempfile.TemporaryDirectory(prefix="ssi-audit-") as d:
        base = Path(d)
        for case in ("exact", "recent", "failure", "shared", "late-link"):
            folder = base / case
            cp, pp = folder/"candidates.jsonl", folder/"published.jsonl"
            config.IDEAS_CACHE_PATH = folder/"ideas.json"
            def run(response):
                buf = Mock()
                if isinstance(response, Exception):
                    buf.get_published_posts.side_effect = response
                else:
                    buf.get_published_posts.return_value = response
                return reconcile(buf, {"linkedin": "LI"}, candidates_path=cp, published_path=pp)
            if case == "exact":
                store.rewrite(cp, [row("one", bid="P1")])
                run([post("P1")]); observed=store.read(cp)[0]["selected"]
                record(case, True, observed, observed is True)
            elif case == "recent":
                store.rewrite(cp, [row("recent", age=1)])
                run([]); observed=store.read(cp)[0]["selected"]
                record(case, None, observed, observed is None)
            elif case == "failure":
                store.rewrite(cp, [row("lost", bid="P2")])
                first=run(RuntimeError("synthetic history unavailable")); a=store.read(cp)[0]["selected"]
                second=run([post("P2")]); b=store.read(cp)[0]["selected"]
                observed=[a,b,first["labelled_rejected"],second["fetched"],second["matched"]]
                record(case, [None,True,0,1,1], observed, observed==[False,False,1,1,0])
            elif case == "shared":
                store.rewrite(cp, [row("shared", bid="P3"),row("shared",channel="x",bid="P4",age=1)])
                run([post("P3")]); observed=[r["selected"] for r in store.read(cp)]
                record(case, [True,None], observed, observed==[True,True])
            else:
                store.rewrite(cp, []); run([post("P5")])
                store.rewrite(cp, [row("late",bid="P5",age=1)])
                stats=run([post("P5")]); observed=[stats["matched"],store.read(pp)[0]["candidate_id"],store.read(cp)[0]["selected"]]
                record(case, [1,"late",True], observed, observed==[1,None,None])
    # Fallback tests use distinct IDs and no authoritative matching ID.
    a=row("affirmative"); a["text_snippet"]="Alpha can support encryption."
    observed=matcher.match_candidate({"buffer_id":"different","text_snippet":"Alpha can not support encryption."},[a])
    record("negation-fallback", None, observed, observed=="affirmative")
    a=row("wrong-channel",channel="x"); b=row("correct-channel",channel="linkedin")
    a["article_url"]=b["article_url"]="https://example.invalid/article"
    observed=matcher.match_candidate({"buffer_id":"P6","channel":"linkedin","text_snippet":"Read https://example.invalid/article"},[a,b])
    record("url-channel-ambiguity", "correct-channel or abstain", observed, observed=="wrong-channel")
    for result in results:
        print(json.dumps(result))
    print(json.dumps({"reproduced":sum(r["reproduced"] for r in results),"total":len(results),"live_calls":0}))
    return 0 if all(r["reproduced"] for r in results) else 1

if __name__ == "__main__":
    raise SystemExit(main())
