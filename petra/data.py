"""MultiHop-RAG loader. Field names are confirmed on first load (see tests/test_data.py)."""
from __future__ import annotations

import json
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
        path.write_text(json.dumps([dict(r) for r in ds], ensure_ascii=False), encoding="utf-8")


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
