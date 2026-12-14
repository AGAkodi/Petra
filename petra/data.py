"""MultiHop-RAG loader. Field names are confirmed on first load (see tests/test_data.py)."""
from __future__ import annotations

import hashlib
import json
import random
from datetime import datetime, timezone
from functools import lru_cache

from petra import config

DATASET = "yixuantt/MultiHopRAG"
CORPUS_FILE = config.DATA_RAW / "corpus.json"
QUERIES_FILE = config.DATA_RAW / "MultiHopRAG.json"


def download() -> None:
    """Fetch both configs from Hugging Face into data/raw as JSON (idempotent)."""
    from datasets import load_dataset

    config.DATA_RAW.mkdir(parents=True, exist_ok=True)
    for name, path in (("corpus", CORPUS_FILE), ("MultiHopRAG", QUERIES_FILE)):
        if path.exists():
            continue
        ds = load_dataset(DATASET, name, split="train")
        path.write_text(json.dumps([_plain(dict(r)) for r in ds], ensure_ascii=False), encoding="utf-8")


def _plain(v):
    """JSON-safe copy. `published_at` is a naive timestamp[s] in the dataset: store it as UTC ISO text."""
    if isinstance(v, datetime):
        return v.replace(tzinfo=timezone.utc).isoformat()
    if isinstance(v, dict):
        return {k: _plain(x) for k, x in v.items()}
    if isinstance(v, list):
        return [_plain(x) for x in v]
    return v


@lru_cache(maxsize=1)
def load_corpus() -> list[dict]:
    if not CORPUS_FILE.exists():
        download()
    return json.loads(CORPUS_FILE.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def load_queries() -> list[dict]:
    if not QUERIES_FILE.exists():
        download()
    return json.loads(QUERIES_FILE.read_text(encoding="utf-8"))


# ---- question ids and seeded splits -------------------------------------------
# The dataset has no id field: a question's id is its position in the HF "train" order,
# "q0000".."q2555". The split files also store a hash of each query so a reordered
# dataset is caught by the tests instead of silently changing the sample.

SPLIT_SIZES = {"dev": 60, "test": 300}
TEST_SUBSET = 200  # stratified subset of test for the Ollama fallback path
DEV_FILE = config.SPLITS_DIR / "dev.json"
TEST_FILE = config.SPLITS_DIR / "test.json"


def qid(i: int) -> str:
    return f"q{i:04d}"


def query_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]


def questions_by_id() -> dict[str, dict]:
    return {qid(i): {**q, "id": qid(i)} for i, q in enumerate(load_queries())}


def allocate(counts: dict[str, int], total: int) -> dict[str, int]:
    """Largest-remainder proportional allocation of `total` across strata."""
    n = sum(counts.values())
    exact = {k: total * v / n for k, v in counts.items()}
    out = {k: int(x) for k, x in exact.items()}
    for k in sorted(exact, key=lambda k: (-(exact[k] - out[k]), k))[: total - sum(out.values())]:
        out[k] += 1
    return out


def make_splits(seed: int = config.EVAL_SEED) -> dict[str, dict]:
    """Stratified by question_type: test (300, with a nested 200 subset) then dev (60), no overlap."""
    qs = load_queries()
    by_type: dict[str, list[int]] = {}
    for i, q in enumerate(qs):
        by_type.setdefault(q["question_type"], []).append(i)
    rng = random.Random(seed)
    for t in sorted(by_type):
        rng.shuffle(by_type[t])
    counts = {t: len(v) for t, v in by_type.items()}
    n_test = allocate(counts, SPLIT_SIZES["test"])
    n_dev = allocate(counts, SPLIT_SIZES["dev"])
    n_sub = allocate(n_test, TEST_SUBSET)
    test, dev, sub = [], [], []
    for t in sorted(by_type):
        idx = by_type[t]
        test += idx[: n_test[t]]
        sub += idx[: n_sub[t]]
        dev += idx[n_test[t]: n_test[t] + n_dev[t]]

    def pack(idx: list[int]) -> list[dict]:
        return [{"id": qid(i), "query_sha": query_hash(qs[i]["query"])} for i in sorted(idx)]

    meta = {"dataset": DATASET, "seed": seed, "stratified_by": "question_type"}
    return {
        "dev": {**meta, "size": len(dev), "per_type": n_dev, "questions": pack(dev)},
        "test": {**meta, "size": len(test), "per_type": n_test, "questions": pack(test),
                 "subset_200": [qid(i) for i in sorted(sub)], "subset_200_per_type": n_sub},
    }


def write_splits(seed: int = config.EVAL_SEED) -> None:
    """Write data/splits/{dev,test}.json. Refuses to overwrite: splits are frozen after Phase 2."""
    s = make_splits(seed)
    for name, path in (("dev", DEV_FILE), ("test", TEST_FILE)):
        if path.exists():
            if json.loads(path.read_text(encoding="utf-8")) != s[name]:
                raise SystemExit(f"{path} exists and differs from a fresh build; splits are frozen, not overwriting")
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(s[name], indent=1) + "\n", encoding="utf-8")


def load_split(name: str, n: int | str | None = None) -> list[dict]:
    """Questions of a split, in id order. Used by the eval harness only.

    n=None: the whole split. n=200 on test: the committed stratified 200 subset.
    Smaller n (10, 20 for dev smoke runs): a seeded, type-balanced pick from the split.
    """
    path = DEV_FILE if name == "dev" else TEST_FILE
    spec = json.loads(path.read_text(encoding="utf-8"))
    byid = questions_by_id()
    ids = [q["id"] for q in spec["questions"]]
    if n == 200 and name == "test":
        ids = spec["subset_200"]
    elif isinstance(n, int) and n < len(ids):
        ids = stratified_head(ids, byid, n)
    return [byid[i] for i in ids]


def stratified_head(ids: list[str], byid: dict[str, dict], n: int) -> list[str]:
    """A deterministic, type-balanced pick of n ids (for N=10/N=20 dev smoke runs)."""
    by_type: dict[str, list[str]] = {}
    for i in ids:
        by_type.setdefault(byid[i]["question_type"], []).append(i)
    rng = random.Random(config.EVAL_SEED)
    for t in sorted(by_type):
        rng.shuffle(by_type[t])
    take = allocate({t: len(v) for t, v in by_type.items()}, n)
    return sorted(i for t in sorted(by_type) for i in by_type[t][: take[t]])


def main() -> None:
    import sys

    cmd = sys.argv[1] if len(sys.argv) > 1 else "data"
    if cmd == "data":
        download()
        print(f"corpus: {len(load_corpus())} articles, queries: {len(load_queries())}")
    elif cmd == "splits":
        write_splits()
        for name in ("dev", "test"):
            spec = json.loads((DEV_FILE if name == "dev" else TEST_FILE).read_text(encoding="utf-8"))
            print(name, spec["size"], spec["per_type"])


if __name__ == "__main__":
    main()
